-- Process orders. Variables: as_of, first_year, lead_target, tolerance.
--   lead time      release date to the last goods receipt, in days
--   on time        lead time within lead_target days
--   recipe status  GOOD when actual machine hours over all stages are within ±tolerance of
--                  the recipe standard, NOT GOOD otherwise (finished orders only)

create or replace table fct_pro as
with ops as (
    select
        process_order,
        sum(std_hours) as std_hours,
        sum(actual_hours) as actual_hours,
        count(ended_at) as stages_done,
        -- The step an unfinished order is at, or waiting for.
        arg_min(stage, case stage when 'Mixing' then 1 when 'Filling' then 2 else 3 end)
            filter (where ended_at is null) as open_stage
    from stg_operations
    group by process_order
),
gr as (
    select process_order, max(gr_date) as last_gr_date, sum(qty) as delivered_qty
    from stg_goods_receipts
    group by process_order
)
select
    p.*,
    m.material_name,
    m.category,
    o.std_hours,
    o.actual_hours,
    gr.last_gr_date,
    coalesce(gr.delivered_qty, 0) as delivered_qty,
    gr.process_order is not null as is_closed,
    if(gr.process_order is not null, 'CLOSED', 'OPEN') as status,
    case
        when gr.process_order is not null then 'Received'
        when o.open_stage is not null then o.open_stage
        when o.stages_done = 3 then 'QC release'
        else 'Mixing'
    end as current_step,
    date_diff('day', p.release_date, coalesce(gr.last_gr_date, getvariable('as_of')))
        as lead_days,
    case
        when gr.process_order is null
            and date_diff('day', p.release_date, getvariable('as_of')) > getvariable('lead_target')
            then 'Overdue'
        when gr.process_order is null then 'In progress'
        when date_diff('day', p.release_date, gr.last_gr_date) <= getvariable('lead_target')
            then 'On time'
        else 'Delayed'
    end as delivery_status,
    case
        when gr.process_order is null then null
        when abs(o.actual_hours / o.std_hours - 1) <= getvariable('tolerance') then 'GOOD'
        else 'NOT GOOD'
    end as recipe_status
from stg_process_orders p
join stg_materials m using (material)
left join ops o using (process_order)
left join gr using (process_order);

-- Reporting periods. The current year runs to as_of and is compared like for like with the
-- same stretch of the previous year.
create or replace table dim_period as
select
    range as year,
    least(make_date(range, 12, 31), getvariable('as_of')) as period_end,
    (least(make_date(range, 12, 31), getvariable('as_of')) - interval 1 year)::date
        as previous_end
from range(getvariable('first_year'), year(getvariable('as_of')) + 1);

-- Finished orders tagged by the year of their last goods receipt.
create or replace table fct_pro_period as
select p.year, if(year(f.last_gr_date) = p.year, 'current', 'previous') as period, f.*
from dim_period p
join fct_pro f
    on f.is_closed
    and (
        (year(f.last_gr_date) = p.year and f.last_gr_date <= p.period_end)
        or (year(f.last_gr_date) = p.year - 1 and f.last_gr_date <= p.previous_end)
    );

create or replace table mart_pro_kpi as
select
    year,
    coalesce(plant, 'All') as plant,
    count(*) filter (where period = 'current') as closed,
    count(*) filter (where period = 'previous') as closed_previous,
    coalesce(sum(delivered_qty) filter (where period = 'current'), 0) as delivered_qty,
    coalesce(sum(delivered_qty) filter (where period = 'previous'), 0) as delivered_previous,
    count(*) filter (where period = 'current' and delivery_status = 'On time') as on_time,
    count(*) filter (where period = 'previous' and delivery_status = 'On time')
        as on_time_previous,
    count(*) filter (where period = 'current' and recipe_status = 'GOOD') as good,
    count(*) filter (where period = 'previous' and recipe_status = 'GOOD') as good_previous,
    median(lead_days) filter (where period = 'current') as median_lead_days
from fct_pro_period
group by grouping sets ((year, plant), (year));

-- Goods received per month against the plan: the target quantity of orders released that
-- month. The previous year's receipts sit beside each month.
create or replace table mart_delivery_monthly as
with received as (
    select
        year(last_gr_date) as year,
        month(last_gr_date) as month,
        plant,
        sum(delivered_qty) as qty
    from fct_pro
    where is_closed
    group by all
),
planned as (
    select year(release_date) as year, month(release_date) as month, plant, sum(target_qty) as qty
    from fct_pro
    group by all
),
months as (
    select p.year, m.month, pl.plant
    from dim_period p
    cross join range(1, 13) m(month)
    cross join (select distinct plant from stg_process_orders) pl
    where make_date(p.year, m.month, 1) <= p.period_end
)
select
    m.year,
    coalesce(m.plant, 'All') as plant,
    printf('%04d-%02d', m.year, m.month) as month,
    coalesce(sum(r.qty), 0) as delivered_qty,
    coalesce(sum(rp.qty), 0) as delivered_previous,
    coalesce(sum(pl.qty), 0) as planned_qty
from months m
left join received r on r.year = m.year and r.month = m.month and r.plant = m.plant
left join received rp on rp.year = m.year - 1 and rp.month = m.month and rp.plant = m.plant
left join planned pl on pl.year = m.year and pl.month = m.month and pl.plant = m.plant
group by grouping sets ((m.year, m.plant, m.month), (m.year, m.month));

-- Where unfinished orders are right now.
create or replace table mart_open_steps as
select
    coalesce(plant, 'All') as plant,
    current_step,
    count(*) as orders,
    count(*) filter (where delivery_status = 'Overdue') as overdue
from fct_pro
where not is_closed
group by grouping sets ((plant, current_step), (current_step));

create or replace table mart_material_recipe as
select
    year,
    coalesce(plant, 'All') as plant,
    material_name,
    count(*) as closed,
    count(*) filter (where recipe_status = 'NOT GOOD') as not_good
from fct_pro_period
where period = 'current'
group by grouping sets ((year, plant, material_name), (year, material_name));

-- Orders worth a look: finished late or off-recipe this year, or open past the target.
create or replace table mart_pro_exceptions as
select
    p.year,
    f.process_order,
    f.batch,
    f.material_name,
    f.plant,
    strftime(f.release_date, '%Y-%m-%d') as release_date,
    strftime(f.last_gr_date, '%Y-%m-%d') as last_gr_date,
    f.current_step,
    f.lead_days,
    f.delivery_status,
    f.recipe_status,
    if(f.is_closed, round(f.actual_hours / f.std_hours - 1, 3), null) as hours_vs_standard
from dim_period p
join fct_pro f
    on (f.is_closed and year(f.last_gr_date) = p.year
        and (f.delivery_status = 'Delayed' or f.recipe_status = 'NOT GOOD'))
    or (not f.is_closed and f.delivery_status = 'Overdue'
        and p.year = year(getvariable('as_of')));
