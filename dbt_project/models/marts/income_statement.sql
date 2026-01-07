-- Income Statement mart
-- Multi-step income statement by period

with journal_lines as (
    select * from {{ ref('stg_journal_entries') }}
    where financial_statement = 'Income Statement'
),

-- Aggregate by account for the period
account_totals as (
    select
        entity_id,
        entity_code,
        entity_name,
        period_id,
        period_name,
        period_start,
        period_end,
        entry_year,
        account_id,
        account_number,
        account_name,
        account_type,
        fs_line_item,
        sum(signed_amount) as amount
    from journal_lines
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13
),

-- Categorize for multi-step income statement
categorized as (
    select
        *,
        case
            when account_type = 'revenue' and lower(account_name) like '%sales%' then 'Net Sales'
            when account_type = 'revenue' then 'Other Revenue'
            when lower(account_name) like '%cost of%' or lower(account_name) like '%cogs%' then 'Cost of Goods Sold'
            when account_type = 'expense' and lower(account_name) like '%interest%' then 'Interest Expense'
            when account_type = 'expense' and lower(account_name) like '%tax%' then 'Income Tax Expense'
            when account_type = 'expense' then 'Operating Expenses'
            else 'Other'
        end as line_item_category,
        case
            when account_type = 'revenue' and lower(account_name) like '%sales%' then 1
            when lower(account_name) like '%cost of%' or lower(account_name) like '%cogs%' then 2
            when account_type = 'expense' and lower(account_name) not like '%interest%' and lower(account_name) not like '%tax%' then 3
            when account_type = 'revenue' then 4
            when lower(account_name) like '%interest%' then 5
            when lower(account_name) like '%tax%' then 6
            else 7
        end as sort_order
    from account_totals
),

-- Calculate subtotals
with_subtotals as (
    select
        entity_id,
        entity_code,
        entity_name,
        period_id,
        period_name,
        period_start,
        period_end,
        entry_year,
        line_item_category,
        sort_order,
        sum(amount) as category_total
    from categorized
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
)

select
    entity_id,
    entity_code,
    entity_name,
    period_id,
    period_name,
    period_start,
    period_end,
    entry_year,
    line_item_category,
    category_total as amount,
    -- Calculate cumulative metrics
    sum(case when line_item_category = 'Net Sales' then category_total else 0 end)
        over (partition by entity_id, period_id) as net_sales,
    sum(case when line_item_category = 'Cost of Goods Sold' then category_total else 0 end)
        over (partition by entity_id, period_id) as cogs,
    sum(case when line_item_category in ('Net Sales', 'Cost of Goods Sold') then category_total else 0 end)
        over (partition by entity_id, period_id) as gross_profit,
    sum(case when sort_order <= 4 then category_total else 0 end)
        over (partition by entity_id, period_id) as operating_income,
    sum(category_total) over (partition by entity_id, period_id) as net_income
from with_subtotals
order by entity_code, period_end, sort_order
