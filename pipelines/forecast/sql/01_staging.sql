-- Staging: typed copies of the raw extracts. A malformed value fails the cast here.

create or replace table stg_materials as
select material, material_name, category, abc_class
from raw_materials;

create or replace table stg_sales_orders as
select (month || '-01')::date as month, material, channel, so_qty::bigint as so_qty
from raw_sales_orders;

create or replace table stg_rofo as
select
    (forecast_month || '-01')::date as forecast_month,
    (requirement_month || '-01')::date as requirement_month,
    material,
    channel,
    rofo_qty::bigint as rofo_qty
from raw_rofo;
