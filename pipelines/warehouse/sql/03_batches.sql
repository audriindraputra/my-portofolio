-- Batches in stock at as_of. Variables: as_of.
-- Months are counted from as_of: negative months are already past (expired, or retest
-- overdue), month 0 is the current month.

create or replace table fct_batch as
select
    b.*,
    m.material_name,
    m.material_type,
    m.category,
    b.qty * m.unit_price as stock_value,
    date_diff('month', date_trunc('month', getvariable('as_of')), date_trunc('month', b.expiry_date))
        as expiry_month,
    date_diff('month', date_trunc('month', getvariable('as_of')), date_trunc('month', b.retest_date))
        as retest_month,
    date_diff('day', b.received_date, getvariable('as_of')) as age_days,
    case
        when date_diff('day', b.received_date, getvariable('as_of')) <= 90 then '0-3 months'
        when date_diff('day', b.received_date, getvariable('as_of')) <= 180 then '3-6 months'
        when date_diff('day', b.received_date, getvariable('as_of')) <= 365 then '6-12 months'
        when date_diff('day', b.received_date, getvariable('as_of')) <= 730 then '1-2 years'
        else 'Over 2 years'
    end as age_bucket,
    case
        when b.blocked_since is null then null
        when date_diff('day', b.blocked_since, getvariable('as_of')) <= 30 then 'Under 1 month'
        when date_diff('day', b.blocked_since, getvariable('as_of')) <= 90 then '1-3 months'
        when date_diff('day', b.blocked_since, getvariable('as_of')) <= 180 then '3-6 months'
        else 'Over 6 months'
    end as blocked_bucket
from stg_batches b
join stg_materials m using (material);
