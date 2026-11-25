-- Marts for the procurement dashboard. Variables: as_of, first_year.
-- Delivery performance is judged per PO line once its delivery date has passed:
--   on time  the last goods receipt is on or before the delivery date
--   in full  the received quantity covers the ordered quantity
--   OTIF     both at once
-- Quality is the share of inspected quantity that passed inspection.

create or replace table fct_po_line as
with flags as (
    select
        l.*,
        s.supplier_name,
        s.category,
        l.delivery_date <= getvariable('as_of') as is_due,
        l.received_qty > 0 and l.last_gr_date <= l.delivery_date as on_time,
        l.received_qty >= l.ordered_qty as in_full,
        case
            when l.received_qty >= l.ordered_qty then 'Complete'
            when l.received_qty > 0 then 'Partial'
            else 'Open'
        end as complete_status
    from stg_po_lines l
    join stg_suppliers s using (supplier_id)
)
select
    *,
    on_time and in_full as otif,
    case
        when not is_due then 'Not yet due'
        when received_qty = 0 then 'Not delivered'
        when not on_time and not in_full then 'Late and short'
        when not on_time then 'Late'
        when not in_full then 'Short'
        else 'On time in full'
    end as delivery_issue
from flags;

-- Reporting periods. The current year runs to as_of, so it is compared like for like with
-- the same stretch of the previous year rather than the whole of it.
create or replace table dim_period as
select
    range as year,
    least(make_date(range, 12, 31), getvariable('as_of')) as period_end,
    (least(make_date(range, 12, 31), getvariable('as_of')) - interval 1 year)::date
        as previous_end
from range(getvariable('first_year'), year(getvariable('as_of')) + 1);

-- Due lines tagged with the reporting year(s) they belong to, by delivery date.
create or replace table fct_line_period as
select p.year, if(year(l.delivery_date) = p.year, 'current', 'previous') as period, l.*
from dim_period p
join fct_po_line l
    on l.is_due
    and (
        (year(l.delivery_date) = p.year and l.delivery_date <= p.period_end)
        or (year(l.delivery_date) = p.year - 1 and l.delivery_date <= p.previous_end)
    );

create or replace table mart_kpi as
select
    year,
    coalesce(category, 'All') as category,
    count(*) filter (where period = 'current') as lines,
    count(*) filter (where period = 'current' and on_time) as on_time,
    count(*) filter (where period = 'current' and in_full) as in_full,
    count(*) filter (where period = 'current' and otif) as otif,
    coalesce(sum(inspected_qty) filter (where period = 'current'), 0) as inspected_qty,
    coalesce(sum(rejected_qty) filter (where period = 'current'), 0) as rejected_qty,
    count(*) filter (where period = 'previous') as lines_previous,
    count(*) filter (where period = 'previous' and on_time) as on_time_previous,
    count(*) filter (where period = 'previous' and in_full) as in_full_previous,
    count(*) filter (where period = 'previous' and otif) as otif_previous,
    coalesce(sum(inspected_qty) filter (where period = 'previous'), 0) as inspected_qty_previous,
    coalesce(sum(rejected_qty) filter (where period = 'previous'), 0) as rejected_qty_previous
from fct_line_period
group by grouping sets ((year, category), (year));

create or replace table mart_monthly as
select
    year,
    coalesce(category, 'All') as category,
    strftime(date_trunc('month', delivery_date), '%Y-%m') as month,
    count(*) as lines,
    count(*) filter (where on_time) as on_time,
    count(*) filter (where in_full) as in_full,
    count(*) filter (where otif) as otif
from fct_line_period
where period = 'current'
group by grouping sets ((year, category, month), (year, month));

create or replace table mart_supplier as
select
    year,
    coalesce(category, 'All') as category,
    supplier_name,
    count(*) as lines,
    count(*) filter (where on_time) as on_time,
    count(*) filter (where in_full) as in_full,
    count(*) filter (where otif) as otif,
    sum(inspected_qty) as inspected_qty,
    sum(rejected_qty) as rejected_qty
from fct_line_period
where period = 'current'
group by grouping sets ((year, category, supplier_name), (year, supplier_name));

-- Lines a buyer would chase: anything that missed OTIF or had quantity rejected.
create or replace table mart_exceptions as
select
    year,
    po_document,
    po_item,
    supplier_name,
    category,
    delivery_date,
    last_gr_date,
    ordered_qty,
    received_qty,
    rejected_qty,
    complete_status,
    if(otif, 'Rejected at inspection', delivery_issue) as issue
from fct_line_period
where period = 'current' and (not otif or rejected_qty > 0);
