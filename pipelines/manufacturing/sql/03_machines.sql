-- Machines. Variables: as_of, shift_hours.
--   planned utilization      hours run / (shifts x shift_hours x weekdays in the month)
--   theoretical utilization  hours run / (24 x days in the month)
--   performance              standard hours / actual hours for the work done

create or replace table dim_machine_month as
select
    m.*,
    d.month,
    d.weekdays * m.shifts * getvariable('shift_hours') as planned_hours,
    d.days * 24 as calendar_hours
from stg_machines m
cross join (
    select
        date_trunc('month', day) as month,
        count(*) as days,
        count(*) filter (where isodow(day) <= 5) as weekdays
    from range(
        (select min(started_at)::date from stg_operations),
        getvariable('as_of') + interval 1 day,
        interval 1 day
    ) t(day)
    group by all
) d;

create or replace table mart_machine_month as
select
    year(mm.month) as year,
    strftime(mm.month, '%Y-%m') as month,
    mm.machine,
    mm.stage,
    mm.plant,
    mm.shifts,
    mm.planned_hours,
    mm.calendar_hours,
    coalesce(sum(o.actual_hours), 0) as run_hours,
    coalesce(sum(o.std_hours), 0) as std_hours,
    coalesce(sum(o.confirmed_qty), 0) as confirmed_qty
from dim_machine_month mm
left join stg_operations o
    on o.machine = mm.machine
    and date_trunc('month', o.started_at) = mm.month
    and o.ended_at is not null
where year(mm.month) >= getvariable('first_year')
group by all;

-- Orders waiting for, or running on, each machine right now.
create or replace table mart_machine_queue as
select
    m.machine,
    m.stage,
    m.plant,
    count(*) filter (where o.started_at is null) as queued,
    count(*) filter (where o.started_at is not null and o.ended_at is null) as running
from stg_machines m
left join stg_operations o on o.machine = m.machine and o.ended_at is null
group by all;
