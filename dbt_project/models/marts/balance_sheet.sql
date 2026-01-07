-- Balance Sheet mart
-- Classified balance sheet by period

with account_balances as (
    select * from {{ ref('int_account_balances') }}
    where financial_statement = 'Balance Sheet'
),

-- Classify accounts for balance sheet presentation
classified as (
    select
        entity_id,
        entity_code,
        entity_name,
        period_id,
        period_name,
        period_end as as_of_date,
        account_id,
        account_number,
        account_name,
        account_type,
        bs_classification,
        fs_line_item,
        ending_balance as balance,
        -- Determine presentation order
        case
            when account_type = 'asset' and bs_classification = 'Current Assets' then 1
            when account_type = 'asset' then 2
            when account_type = 'liability' and bs_classification = 'Current Liabilities' then 3
            when account_type = 'liability' then 4
            when account_type = 'equity' then 5
            else 6
        end as section_order,
        -- Sub-classification for detailed ordering
        case
            when lower(account_name) like '%cash%' then 1
            when lower(account_name) like '%receivable%' then 2
            when lower(account_name) like '%inventory%' then 3
            when lower(account_name) like '%prepaid%' then 4
            when lower(account_name) like '%property%' or lower(account_name) like '%equipment%' then 5
            when lower(account_name) like '%intangible%' or lower(account_name) like '%goodwill%' then 6
            when lower(account_name) like '%payable%' then 1
            when lower(account_name) like '%accrued%' then 2
            when lower(account_name) like '%unearned%' or lower(account_name) like '%deferred%' then 3
            when lower(account_name) like '%note%' or lower(account_name) like '%bond%' then 4
            when lower(account_name) like '%common%' or lower(account_name) like '%capital%' then 1
            when lower(account_name) like '%additional paid%' then 2
            when lower(account_name) like '%retained%' then 3
            when lower(account_name) like '%treasury%' then 4
            else 99
        end as detail_order
    from account_balances
    where ending_balance != 0
),

-- Calculate section totals
with_totals as (
    select
        entity_id,
        entity_code,
        entity_name,
        period_id,
        period_name,
        as_of_date,
        account_number,
        account_name,
        account_type,
        bs_classification,
        fs_line_item,
        balance,
        section_order,
        detail_order,
        -- Section subtotals
        sum(case when bs_classification = 'Current Assets' then balance else 0 end)
            over (partition by entity_id, period_id) as total_current_assets,
        sum(case when bs_classification = 'Non-Current Assets' then balance else 0 end)
            over (partition by entity_id, period_id) as total_noncurrent_assets,
        sum(case when account_type = 'asset' then balance else 0 end)
            over (partition by entity_id, period_id) as total_assets,
        sum(case when bs_classification = 'Current Liabilities' then balance else 0 end)
            over (partition by entity_id, period_id) as total_current_liabilities,
        sum(case when bs_classification = 'Non-Current Liabilities' then balance else 0 end)
            over (partition by entity_id, period_id) as total_noncurrent_liabilities,
        sum(case when account_type = 'liability' then balance else 0 end)
            over (partition by entity_id, period_id) as total_liabilities,
        sum(case when account_type = 'equity' then balance else 0 end)
            over (partition by entity_id, period_id) as total_equity,
        sum(case when account_type in ('liability', 'equity') then balance else 0 end)
            over (partition by entity_id, period_id) as total_liabilities_and_equity
    from classified
)

select * from with_totals
order by entity_code, as_of_date, section_order, detail_order, account_number
