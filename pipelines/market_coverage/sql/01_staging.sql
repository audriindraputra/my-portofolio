-- Staging: typed copies of the raw CSV extracts (loaded as raw_* tables by transform.py).

create or replace table stg_cities as
select
    city_key::integer as city_key,
    city::varchar as city,
    province::varchar as province,
    island::varchar as island,
    latitude::double as latitude,
    longitude::double as longitude
from raw_cities;

create or replace table stg_outlets as
select
    outlet_key::integer as outlet_key,
    outlet_code::varchar as outlet_code,
    outlet_name::varchar as outlet_name,
    city_key::integer as city_key,
    channel::varchar as channel,
    segment::varchar as segment,
    platform::varchar as platform,
    mapped_date::date as mapped_date,
    nullif(registered_date::varchar, '')::date as registered_date
from raw_outlets;

create or replace table stg_invoices as
select
    invoice_no::varchar as invoice_no,
    invoice_date::date as invoice_date,
    outlet_key::integer as outlet_key,
    amount::decimal(18, 0) as amount
from raw_invoices;
