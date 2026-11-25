-- Staging: typed copies of the raw extracts. A malformed value fails the cast here.

create or replace table stg_suppliers as
select supplier_id, supplier_name, category
from raw_suppliers;

create or replace table stg_po_lines as
select
    po_document,
    po_item::integer as po_item,
    supplier_id,
    po_date::date as po_date,
    delivery_date::date as delivery_date,
    ordered_qty::bigint as ordered_qty,
    received_qty::bigint as received_qty,
    first_gr_date::date as first_gr_date,
    last_gr_date::date as last_gr_date,
    inspected_qty::bigint as inspected_qty,
    rejected_qty::bigint as rejected_qty,
    usage_decision_date::date as usage_decision_date
from raw_po_lines;
