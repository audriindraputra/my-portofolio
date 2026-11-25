-- Returns of leftover components from production to the warehouse. Variables: as_of.
-- A line is recorded when its order is received; the return is done once its IDN exists.
-- Stock still in quality inspection cannot go back until it is released.

create or replace table fct_return as
select
    r.*,
    p.plant,
    p.material_name,
    r.withdrawn_qty - r.required_qty as return_qty,
    r.idn_created_date is not null as idn_created,
    date_diff('day', r.recorded_date, r.idn_created_date) as days_to_idn,
    date_diff('month', r.recorded_date, getvariable('as_of')) as months_pending,
    case
        when r.idn_created_date is not null then null
        when date_diff('month', r.recorded_date, getvariable('as_of')) = 0 then 'This month'
        when date_diff('month', r.recorded_date, getvariable('as_of')) = 1 then '1 month'
        when date_diff('month', r.recorded_date, getvariable('as_of')) <= 3 then '2-3 months'
        else 'Over 3 months'
    end as pending_bucket
from stg_returns r
join fct_pro p using (process_order);

create or replace table mart_return_area as
select
    coalesce(storage_area, 'All') as storage_area,
    count(*) filter (where not idn_created) as pending,
    count(*) filter (where not idn_created and stock_type = 'Quality inspection')
        as pending_in_qi,
    coalesce(sum(return_qty) filter (where not idn_created), 0) as pending_qty,
    count(*) filter (where idn_created and year(idn_created_date) = year(getvariable('as_of'))
        ) as created_this_year,
    median(days_to_idn) filter (where year(idn_created_date) = year(getvariable('as_of')))
        as median_days_to_idn
from fct_return
group by grouping sets ((storage_area), ());

create or replace table mart_return_age as
select coalesce(storage_area, 'All') as storage_area, pending_bucket, count(*) as lines
from fct_return
where not idn_created
group by grouping sets ((storage_area, pending_bucket), (pending_bucket));

create or replace table mart_return_planner as
select
    coalesce(storage_area, 'All') as storage_area,
    created_by,
    count(*) as lines,
    median(days_to_idn) as median_days_to_idn
from fct_return
where idn_created and year(idn_created_date) = year(getvariable('as_of'))
group by grouping sets ((storage_area, created_by), (created_by));
