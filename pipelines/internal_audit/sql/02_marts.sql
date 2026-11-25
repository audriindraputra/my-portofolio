-- Marts for the internal audit dashboard. Variables: as_of, first_year, sla_days.
-- Every mart is keyed by reporting year and area; 'All' rows come from GROUPING SETS.

-- One row per audit with its findings rolled up and a resolution status.
-- An audit is resolved when its last finding is; it is on time when that happens within
-- sla_days of the report reaching the clinic.
create or replace table fct_audit as
with per_audit as (
    select
        audit_id,
        count(*) as findings,
        count(*) filter (where resolved_date is null) as open_findings,
        coalesce(sum(amount_idr), 0) as cash_difference,
        max(resolved_date) as last_resolved
    from stg_findings
    group by audit_id
)
select
    a.audit_id,
    a.clinic_id,
    c.clinic_name,
    c.area,
    c.clinic_type,
    a.audit_type,
    a.audit_date,
    a.report_date,
    'Q' || quarter(a.audit_date) as quarter,
    coalesce(f.findings, 0) as findings,
    coalesce(f.open_findings, 0) as open_findings,
    coalesce(f.cash_difference, 0) as cash_difference,
    if(f.open_findings = 0, f.last_resolved, null) as closed_date,
    if(f.open_findings = 0, date_diff('day', a.report_date, f.last_resolved), null)
        as days_to_close,
    case
        when f.findings is null then 'No findings'
        when f.open_findings > 0
            and date_diff('day', a.report_date, getvariable('as_of')) > getvariable('sla_days')
            then 'Open, overdue'
        when f.open_findings > 0 then 'Open, within SLA'
        when date_diff('day', a.report_date, f.last_resolved) <= getvariable('sla_days')
            then 'On time'
        else 'Late'
    end as resolution_status
from stg_audits a
join stg_clinics c using (clinic_id)
left join per_audit f using (audit_id);

-- Reporting periods. The current year runs to as_of, so it is compared like for like with
-- the same stretch of the previous year rather than the whole of it.
create or replace table dim_period as
select
    range as year,
    least(make_date(range, 12, 31), getvariable('as_of')) as period_end,
    (least(make_date(range, 12, 31), getvariable('as_of')) - interval 1 year)::date
        as previous_end
from range(getvariable('first_year'), year(getvariable('as_of')) + 1);

-- Each audit tagged with the reporting year(s) it belongs to, as 'current' or 'previous'.
create or replace table fct_audit_period as
select
    p.year,
    if(year(a.audit_date) = p.year, 'current', 'previous') as period,
    a.*
from dim_period p
join fct_audit a
    on (year(a.audit_date) = p.year and a.audit_date <= p.period_end)
    or (year(a.audit_date) = p.year - 1 and a.audit_date <= p.previous_end);

create or replace table fct_finding_period as
select ap.year, ap.period, ap.area, ap.quarter, f.finding_type
from fct_audit_period ap
join stg_findings f using (audit_id);

create or replace table mart_audit_kpi as
with active as (
    select p.year, coalesce(c.area, 'All') as area, count(*) as clinics_active
    from dim_period p
    join stg_clinics c on c.opened_date <= p.period_end
    group by grouping sets ((p.year, c.area), (p.year))
),
audits as (
    select
        year,
        coalesce(area, 'All') as area,
        count(*) filter (where period = 'current') as audits,
        count(*) filter (where period = 'previous') as audits_previous,
        count(distinct clinic_id) filter (where period = 'current') as clinics_audited,
        count(*) filter (where period = 'current' and findings > 0) as audits_with_findings,
        coalesce(sum(findings) filter (where period = 'current'), 0) as findings,
        coalesce(sum(findings) filter (where period = 'previous'), 0) as findings_previous,
        coalesce(sum(cash_difference) filter (where period = 'current'), 0) as cash_difference,
        coalesce(sum(cash_difference) filter (where period = 'previous'), 0)
            as cash_difference_previous,
        count(*) filter (where period = 'current' and resolution_status = 'On time') as on_time,
        count(*) filter (where period = 'current' and resolution_status = 'Late') as late,
        count(*) filter (where period = 'current' and resolution_status = 'Open, overdue')
            as open_overdue,
        count(*) filter (where period = 'current' and resolution_status = 'Open, within SLA')
            as open_within_sla,
        median(days_to_close) filter (where period = 'current') as median_days_to_close
    from fct_audit_period
    group by grouping sets ((year, area), (year))
)
select a.*, active.clinics_active
from audits a
join active using (year, area);

create or replace table mart_audits_by_quarter as
select year, coalesce(area, 'All') as area, quarter, clinic_type, count(*) as audits
from fct_audit_period
where period = 'current'
group by grouping sets ((year, area, quarter, clinic_type), (year, quarter, clinic_type));

create or replace table mart_findings_by_quarter as
select
    year,
    coalesce(area, 'All') as area,
    quarter,
    coalesce(sum(findings) filter (where period = 'current'), 0) as findings,
    coalesce(sum(findings) filter (where period = 'previous'), 0) as findings_previous,
    coalesce(sum(cash_difference) filter (where period = 'current'), 0) as cash_difference,
    coalesce(sum(cash_difference) filter (where period = 'previous'), 0)
        as cash_difference_previous
from fct_audit_period
group by grouping sets ((year, area, quarter), (year, quarter));

create or replace table mart_findings_by_type as
select
    year,
    coalesce(area, 'All') as area,
    finding_type,
    count(*) filter (where period = 'current') as findings,
    count(*) filter (where period = 'previous') as findings_previous
from fct_finding_period
group by grouping sets ((year, area, finding_type), (year, finding_type));

-- Findings per audit, so a busy area is not mistaken for a badly run one.
create or replace table mart_findings_by_dimension as
select
    year,
    coalesce(area, 'All') as area,
    'clinic_type' as dimension,
    clinic_type as category,
    count(*) as audits,
    sum(findings) as findings
from fct_audit_period
where period = 'current'
group by grouping sets ((year, area, clinic_type), (year, clinic_type))
union all
select year, 'All', 'area', area, count(*), sum(findings)
from fct_audit_period
where period = 'current'
group by year, area;

create or replace table mart_resolution_by_quarter as
select year, coalesce(area, 'All') as area, quarter, resolution_status, count(*) as audits
from fct_audit_period
where period = 'current' and findings > 0
group by grouping sets ((year, area, quarter, resolution_status), (year, quarter, resolution_status));

create or replace table mart_resolution_by_area as
select
    year,
    area,
    count(*) filter (where resolution_status = 'On time') as on_time,
    count(*) filter (where resolution_status in ('On time', 'Late')) as resolved,
    median(days_to_close) as median_days_to_close
from fct_audit_period
where period = 'current' and findings > 0
group by year, area;

create or replace table mart_clinic_comparison as
select
    year,
    clinic_name,
    area,
    clinic_type,
    count(*) filter (where period = 'current') as audits,
    coalesce(sum(findings) filter (where period = 'current'), 0) as findings,
    coalesce(sum(findings) filter (where period = 'previous'), 0) as findings_previous,
    coalesce(sum(cash_difference) filter (where period = 'current'), 0) as cash_difference,
    coalesce(sum(cash_difference) filter (where period = 'previous'), 0)
        as cash_difference_previous
from fct_audit_period
group by year, clinic_name, area, clinic_type;
