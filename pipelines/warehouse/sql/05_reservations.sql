-- Reservations of raw material (RM) and packaging (PM) for process orders.
-- Variables: as_of, sla_days.
-- A reservation is complete when every required part is fully issued. Its SLA days are the
-- working days (Monday to Friday) from creation to completion, or to as_of while it is
-- still open; it is on time within sla_days.

create or replace table dim_workday as
select
    day::date as day,
    count(*) filter (where isodow(day) <= 5) over (order by day) as workday_index
from range(
    (select min(created_date) from stg_reservations),
    getvariable('as_of') + interval 1 day,
    interval 1 day
) t(day);

create or replace table fct_reservation as
with parts as (
    select
        r.*,
        (not rm_required or rm_issued_date is not null)
            and (not pm_required or pm_issued_date is not null) as is_complete,
        greatest(rm_issued_date, pm_issued_date) as completed_date
    from stg_reservations r
)
select
    p.*,
    case
        when p.process_order is null then 'No PRO'
        when p.is_complete then 'Completed'
        when p.rm_required and p.rm_issued_date is not null then 'RM Completed'
        when p.pm_required and p.pm_issued_date is not null then 'PM Completed'
        when p.rm_progress = 'Partial' then 'RM Partial'
        when p.pm_progress = 'Partial' then 'PM Partial'
        else 'Pending'
    end as reservation_status,
    done.workday_index - made.workday_index as sla_days,
    case
        when done.workday_index - made.workday_index <= getvariable('sla_days')
            and p.is_complete then 'On time'
        when done.workday_index - made.workday_index <= getvariable('sla_days') then 'Open'
        else 'Delayed'
    end as sla_status
from parts p
join dim_workday made on made.day = p.created_date
join dim_workday done
    on done.day = if(p.is_complete, p.completed_date, getvariable('as_of')::date);

create or replace table mart_reservation_monthly as
select
    year(created_date) as year,
    strftime(created_date, '%Y-%m') as month,
    count(*) as reservations,
    count(*) filter (where sla_status = 'On time') as on_time,
    count(*) filter (where sla_status = 'Delayed') as delayed,
    count(*) filter (where sla_status = 'Open') as open_within_sla,
    avg(sla_days) filter (where is_complete) as avg_sla_days
from fct_reservation
where process_order is not null
group by all;
