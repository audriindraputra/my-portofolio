-- Staging: typed copies of the raw extracts. A malformed value fails the cast here.

create or replace table stg_materials as
select material, material_name, category, batch_size::integer as batch_size
from raw_materials;

create or replace table stg_machines as
select
    machine,
    stage,
    plant,
    shifts::integer as shifts,
    std_output_per_hour::integer as std_output_per_hour
from raw_machines;

create or replace table stg_process_orders as
select
    process_order,
    batch,
    material,
    plant,
    target_qty::bigint as target_qty,
    release_date::date as release_date
from raw_process_orders;

create or replace table stg_operations as
select
    process_order,
    stage,
    machine,
    "start"::timestamp as started_at,
    "end"::timestamp as ended_at,
    std_hours::double as std_hours,
    actual_hours::double as actual_hours,
    confirmed_qty::bigint as confirmed_qty
from raw_operations;

create or replace table stg_goods_receipts as
select process_order, gr_date::date as gr_date, qty::bigint as qty
from raw_goods_receipts;

create or replace table stg_returns as
select
    return_line,
    process_order,
    component,
    component_type,
    storage_area,
    required_qty::bigint as required_qty,
    withdrawn_qty::bigint as withdrawn_qty,
    stock_type,
    recorded_date::date as recorded_date,
    idn_created_date::date as idn_created_date,
    nullif(created_by, '') as created_by
from raw_returns;
