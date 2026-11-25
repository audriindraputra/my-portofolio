-- Staging: typed copies of the raw extracts. A malformed value fails the cast here.

create or replace table stg_materials as
select material, material_name, material_type, category, unit_price::double as unit_price
from raw_materials;

create or replace table stg_stock_monthly as
select
    month_end::date as month_end,
    material,
    consumed_qty::bigint as consumed_qty,
    closing_qty::bigint as closing_qty,
    demand_next_month::bigint as demand_next_month
from raw_stock_monthly;

create or replace table stg_batches as
select
    batch,
    material,
    qty::bigint as qty,
    received_date::date as received_date,
    retest_date::date as retest_date,
    expiry_date::date as expiry_date,
    stock_type,
    blocked_since::date as blocked_since
from raw_batches;

create or replace table stg_activities as
select
    activity_id,
    activity_type,
    created_date::date as created_date,
    status,
    gr_to_create_hours::double as gr_to_create_hours,
    create_to_confirm_hours::double as create_to_confirm_hours,
    confirm_to_gi_hours::double as confirm_to_gi_hours
from raw_activities;

create or replace table stg_bins as
select bin, storage_area, occupied::integer = 1 as occupied
from raw_bins;

create or replace table stg_reservations as
select
    reservation,
    nullif(process_order, '') as process_order,
    created_date::date as created_date,
    rm_required::integer = 1 as rm_required,
    rm_issued_date::date as rm_issued_date,
    nullif(rm_progress, '') as rm_progress,
    pm_required::integer = 1 as pm_required,
    pm_issued_date::date as pm_issued_date,
    nullif(pm_progress, '') as pm_progress
from raw_reservations;
