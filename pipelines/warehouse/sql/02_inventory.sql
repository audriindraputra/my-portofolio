-- Inventory health at every month end. Variables: fast_months, dead_months,
-- overstock_months, first_year.
--   movement      Fast: consumed within fast_months; Slow: within dead_months; else Dead
--   over stock    stock above overstock_months of the last six months' average consumption
--   out of stock  nothing in stock while next month still needs it

create or replace table fct_stock_status as
with history as (
    select
        s.*,
        max(if(s.consumed_qty > 0, s.month_end, null)) over w as last_consumed,
        avg(s.consumed_qty) over (
            partition by s.material order by s.month_end rows between 5 preceding and current row
        ) as avg_consumption
    from stg_stock_monthly s
    window w as (partition by s.material order by s.month_end)
)
select
    h.month_end,
    h.material,
    m.material_name,
    m.material_type,
    m.category,
    h.closing_qty,
    h.closing_qty * m.unit_price as stock_value,
    h.demand_next_month,
    case
        when h.last_consumed > (h.month_end - to_months(getvariable('fast_months')))::date
            then 'Fast'
        when h.last_consumed > (h.month_end - to_months(getvariable('dead_months')))::date
            then 'Slow'
        else 'Dead'
    end as movement,
    h.closing_qty > getvariable('overstock_months') * h.avg_consumption
        and h.avg_consumption > 0 as over_stock,
    h.closing_qty = 0 and h.demand_next_month > 0 as out_of_stock
from history h
join stg_materials m using (material)
where year(h.month_end) >= getvariable('first_year');

create or replace table mart_inventory_monthly as
select
    strftime(month_end, '%Y-%m') as month,
    coalesce(material_type, 'All') as material_type,
    sum(stock_value) filter (where movement = 'Fast') as fast_value,
    sum(stock_value) filter (where movement = 'Slow') as slow_value,
    sum(stock_value) filter (where movement = 'Dead') as dead_value,
    sum(stock_value) filter (where over_stock) as over_stock_value,
    count(*) filter (where out_of_stock) as out_of_stock_items
from fct_stock_status
group by grouping sets ((month_end, material_type), (month_end));

-- The latest month end, in detail.
create or replace table mart_inventory_now as
select *
from fct_stock_status
where month_end = (select max(month_end) from fct_stock_status)
    and (closing_qty > 0 or out_of_stock);

-- Every month end at which a material ran out while it was still needed.
create or replace table mart_out_of_stock as
select
    year(month_end) as year,
    strftime(month_end, '%Y-%m') as month,
    material,
    material_name,
    material_type,
    category,
    demand_next_month
from fct_stock_status
where out_of_stock;
