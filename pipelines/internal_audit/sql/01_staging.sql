-- Staging: typed copies of the raw extracts. A malformed value fails the cast here.

create or replace table stg_clinics as
select
    clinic_id,
    clinic_name,
    area,
    clinic_type,
    opened_date::date as opened_date
from raw_clinics;

create or replace table stg_audits as
select
    audit_id,
    clinic_id,
    audit_type,
    audit_date::date as audit_date,
    report_date::date as report_date
from raw_audits;

create or replace table stg_findings as
select
    finding_id,
    audit_id,
    finding_type,
    amount_idr::bigint as amount_idr,
    resolved_date::date as resolved_date
from raw_findings;
