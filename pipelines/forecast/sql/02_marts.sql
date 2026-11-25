-- Marts for the forecast dashboard. Variables: as_of, first_year.
--
-- A requirement month M is scored with the forecast made one month earlier (the run at
-- M-1 that used sales up to M-1). The run before that (M-2) is "last month's forecast",
-- used to measure how much the forecast moves between runs.

-- One row per requirement month, material and channel, plus channel 'All' for the
-- material as a whole (the brand view of the original report).
create or replace table fct_forecast as
with channel_level as (
    select
        coalesce(r.requirement_month, s.month) as month,
        coalesce(r.material, s.material) as material,
        coalesce(r.channel, s.channel) as channel,
        coalesce(r.rofo_qty, 0) as rofo_qty,
        coalesce(r.rofo_lm_qty, 0) as rofo_lm_qty,
        coalesce(s.so_qty, 0) as so_qty
    from (
        select
            requirement_month,
            material,
            channel,
            sum(rofo_qty) filter (where forecast_month = requirement_month - interval 1 month)
                as rofo_qty,
            sum(rofo_qty) filter (where forecast_month = requirement_month - interval 2 month)
                as rofo_lm_qty
        from stg_rofo
        group by all
    ) r
    full join stg_sales_orders s
        on s.month = r.requirement_month and s.material = r.material and s.channel = r.channel
)
select f.*, m.material_name, m.category, m.abc_class
from (
    select * from channel_level
    union all
    select month, material, 'All', sum(rofo_qty), sum(rofo_lm_qty), sum(so_qty)
    from channel_level
    group by month, material
) f
join stg_materials m using (material)
where f.month <= date_trunc('month', getvariable('as_of'));

-- Accuracy is forecast / sales. With no sales, any forecast is an over-forecast, and a
-- month with neither is not scored at all.
create or replace table fct_forecast_status as
select
    f.*,
    t.tolerance,
    if(so_qty > 0, rofo_qty / so_qty, null) as accuracy,
    case
        when so_qty = 0 and rofo_qty = 0 then 'No demand'
        when so_qty = 0 then 'Over ROFO'
        when rofo_qty / so_qty < 1 - t.tolerance / 100 then 'Under ROFO'
        when rofo_qty / so_qty > 1 + t.tolerance / 100 then 'Over ROFO'
        else 'Accurate'
    end as status
from fct_forecast f
cross join (values (20), (30)) t(tolerance);

-- Reporting periods. The current year runs to as_of, so it is compared like for like with
-- the same months of the previous year.
create or replace table dim_period as
select
    range as year,
    least(make_date(range, 12, 1), date_trunc('month', getvariable('as_of'))) as period_end,
    (least(make_date(range, 12, 1), date_trunc('month', getvariable('as_of')))
        - interval 1 year)::date as previous_end
from range(getvariable('first_year'), year(getvariable('as_of')) + 1);

create or replace table fct_status_period as
select p.year, if(year(s.month) = p.year, 'current', 'previous') as period, s.*
from dim_period p
join fct_forecast_status s
    on s.status <> 'No demand'
    and (
        (year(s.month) = p.year and s.month <= p.period_end)
        or (year(s.month) = p.year - 1 and s.month <= p.previous_end)
    );

create or replace table mart_kpi as
select
    year,
    tolerance,
    channel,
    coalesce(abc_class, 'All') as abc_class,
    count(*) filter (where period = 'current') as scored,
    count(*) filter (where period = 'current' and status = 'Accurate') as accurate,
    count(*) filter (where period = 'current' and status = 'Over ROFO') as over_rofo,
    count(*) filter (where period = 'current' and status = 'Under ROFO') as under_rofo,
    coalesce(sum(rofo_qty) filter (where period = 'current'), 0) as rofo_qty,
    coalesce(sum(so_qty) filter (where period = 'current'), 0) as so_qty,
    count(*) filter (where period = 'previous') as scored_previous,
    count(*) filter (where period = 'previous' and status = 'Accurate') as accurate_previous
from fct_status_period
group by grouping sets ((year, tolerance, channel, abc_class), (year, tolerance, channel));

create or replace table mart_status_monthly as
select
    year,
    tolerance,
    channel,
    coalesce(abc_class, 'All') as abc_class,
    strftime(month, '%Y-%m') as month,
    count(*) filter (where status = 'Accurate') as accurate,
    count(*) filter (where status = 'Over ROFO') as over_rofo,
    count(*) filter (where status = 'Under ROFO') as under_rofo
from fct_status_period
where period = 'current'
group by grouping sets (
    (year, tolerance, channel, abc_class, month), (year, tolerance, channel, month)
);

-- One row per material for the year, with its accurate months under both tolerances.
create or replace table mart_material as
select
    year,
    channel,
    material,
    material_name,
    category,
    abc_class,
    count(*) filter (where tolerance = 20) as months_scored,
    count(*) filter (where tolerance = 20 and status = 'Accurate') as accurate_20,
    count(*) filter (where tolerance = 30 and status = 'Accurate') as accurate_30,
    sum(rofo_qty) filter (where tolerance = 20) as rofo_qty,
    sum(so_qty) filter (where tolerance = 20) as so_qty
from fct_status_period
where period = 'current'
group by all;

-- How much a forecast moves between two runs for the same month, relative to the earlier
-- run: sum of absolute revisions over sum of last month's forecast.
create or replace table mart_revision_monthly as
select
    p.year,
    f.channel,
    strftime(f.month, '%Y-%m') as month,
    sum(f.rofo_qty) as rofo_qty,
    sum(f.rofo_lm_qty) as rofo_lm_qty,
    sum(abs(f.rofo_qty - f.rofo_lm_qty)) as revision_qty
from dim_period p
join fct_forecast f on year(f.month) = p.year and f.month <= p.period_end
group by all;

create or replace table mart_revision_category as
select
    p.year,
    f.channel,
    f.category,
    sum(f.rofo_lm_qty) as rofo_lm_qty,
    sum(abs(f.rofo_qty - f.rofo_lm_qty)) as revision_qty
from dim_period p
join fct_forecast f on year(f.month) = p.year and f.month <= p.period_end
group by all;
