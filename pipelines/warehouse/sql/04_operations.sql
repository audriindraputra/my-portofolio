-- Warehouse tasks and storage bins. Durations are work hours, as the source records them.

create or replace table fct_activity as
select
    a.*,
    case
        when a.activity_type = 'Goods Receipt' then 'Receiving'
        when a.activity_type in ('Goods Issue', 'GI Customer', 'GI RF') then 'Issuing'
        when a.activity_type in ('Return Customer', 'IDN') then 'Returns'
        else 'Cancelled'
    end as activity_group
from stg_activities a;

create or replace table mart_activity_monthly as
select
    year(created_date) as year,
    strftime(created_date, '%Y-%m') as month,
    coalesce(activity_group, 'All') as activity_group,
    count(*) as activities,
    count(*) filter (where status = 'Open') as open_activities,
    avg(create_to_confirm_hours) as create_to_confirm_hours,
    avg(confirm_to_gi_hours) as confirm_to_gi_hours,
    avg(gr_to_create_hours) as gr_to_create_hours
from fct_activity
group by grouping sets ((year(created_date), strftime(created_date, '%Y-%m'), activity_group),
                        (year(created_date), strftime(created_date, '%Y-%m')));

create or replace table mart_activity_year as
select
    year(created_date) as year,
    coalesce(activity_group, 'All') as activity_group,
    count(*) as activities,
    count(*) filter (where status = 'Open') as open_activities,
    avg(create_to_confirm_hours) as create_to_confirm_hours,
    avg(confirm_to_gi_hours) as confirm_to_gi_hours,
    avg(gr_to_create_hours) as gr_to_create_hours
from fct_activity
group by grouping sets ((year(created_date), activity_group), (year(created_date)));

create or replace table mart_bins as
select
    coalesce(storage_area, 'All') as storage_area,
    count(*) as bins,
    count(*) filter (where occupied) as occupied
from stg_bins
group by grouping sets ((storage_area), ());
