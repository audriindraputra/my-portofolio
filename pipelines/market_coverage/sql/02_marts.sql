-- Marts: the measures behind the two dashboard pages, defined once in SQL.
-- `as_of` is set by transform.py; snapshots run from Dec 2024 (the baseline for
-- year-over-year deltas) to the as-of date.

-- One snapshot per month: the month end, or the as-of date for the running month.
create or replace table dim_snapshot as
with months as (
    select range::date as month_start
    from range(date '2024-12-01', getvariable('as_of') + interval 1 day, interval 1 month)
)
select
    month_start,
    least(last_day(month_start), getvariable('as_of')) as snapshot_date,
    year(month_start) as year,
    month_start = max(month_start) over (partition by year(month_start)) as is_year_end
from months;

-- Every outlet known to the market data at each snapshot, flagged if it is a customer.
create or replace table fct_outlet_snapshot as
select
    s.snapshot_date,
    s.year,
    s.is_year_end,
    o.outlet_key,
    o.city_key,
    o.channel,
    o.segment,
    o.platform,
    coalesce(o.registered_date <= s.snapshot_date, false) as is_registered
from dim_snapshot as s
join stg_outlets as o on o.mapped_date <= s.snapshot_date;

-- Coverage over time; channel = 'All' is the total across channels.
create or replace table mart_coverage_trend as
select
    snapshot_date,
    year,
    is_year_end,
    case when grouping(channel) = 1 then 'All' else channel end as channel,
    count(*) as outlets_in_market,
    count(*) filter (where is_registered) as registered_outlets
from fct_outlet_snapshot
group by grouping sets ((snapshot_date, year, is_year_end, channel), (snapshot_date, year, is_year_end));

-- Year-end coverage broken down by one attribute, for every channel filter.
create or replace table mart_coverage_by_attribute as
with year_end as (
    select * from fct_outlet_snapshot where is_year_end and year >= 2025
),
long as (
    select year, channel, 'segment' as attribute, segment as category, is_registered from year_end
    union all
    select year, channel, 'platform', platform, is_registered from year_end
    union all
    select year, channel, 'channel', channel, is_registered from year_end
)
select
    year,
    case when grouping(channel) = 1 then 'All' else channel end as channel_filter,
    attribute,
    category,
    count(*) as outlets_in_market,
    count(*) filter (where is_registered) as registered_outlets
from long
group by grouping sets ((year, channel, attribute, category), (year, attribute, category));

-- Year-end coverage per city, for every channel filter.
create or replace table mart_coverage_by_city as
select
    year,
    case when grouping(channel) = 1 then 'All' else channel end as channel_filter,
    city_key,
    count(*) as outlets_in_market,
    count(*) filter (where is_registered) as registered_outlets
from fct_outlet_snapshot
where is_year_end and year >= 2025
group by grouping sets ((year, channel, city_key), (year, city_key));

-- Monthly revenue per channel.
create or replace table mart_revenue_trend as
select
    date_trunc('month', i.invoice_date)::date as month_start,
    year(i.invoice_date) as year,
    o.channel,
    sum(i.amount) as revenue,
    count(distinct i.outlet_key) as transacting_outlets
from stg_invoices as i
join stg_outlets as o using (outlet_key)
group by all;

-- City penetration status per year:
--   Tapped      at least one outlet bought from us during the year
--   Untapped    outlets exist in the market data, none bought from us
--   White space no outlet mapped in the city yet
create or replace table mart_city_status as
with years as (
    select distinct year from dim_snapshot where year >= 2025
),
market as (
    select
        year,
        city_key,
        count(*) as outlets_in_market,
        count(*) filter (where is_registered) as registered_outlets
    from fct_outlet_snapshot
    where is_year_end
    group by all
),
activity as (
    select
        year(i.invoice_date) as year,
        o.city_key,
        count(distinct i.outlet_key) as transacting_outlets,
        sum(i.amount) as revenue
    from stg_invoices as i
    join stg_outlets as o using (outlet_key)
    group by all
)
select
    y.year,
    c.city_key,
    c.city,
    c.province,
    c.island,
    c.latitude,
    c.longitude,
    coalesce(m.outlets_in_market, 0) as outlets_in_market,
    coalesce(m.registered_outlets, 0) as registered_outlets,
    coalesce(a.transacting_outlets, 0) as transacting_outlets,
    coalesce(a.revenue, 0) as revenue,
    case
        when coalesce(a.transacting_outlets, 0) > 0 then 'Tapped'
        when coalesce(m.outlets_in_market, 0) > 0 then 'Untapped'
        else 'White space'
    end as status
from years as y
cross join stg_cities as c
left join market as m on m.year = y.year and m.city_key = c.city_key
left join activity as a on a.year = y.year and a.city_key = c.city_key;
