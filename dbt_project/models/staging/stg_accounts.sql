-- Staging model for chart of accounts
-- Cleans and standardizes account data

with source as (
    select * from {{ source('cpa_ais', 'chart_of_accounts') }}
),

entities as (
    select * from {{ source('cpa_ais', 'entities') }}
),

staged as (
    select
        coa.id as account_id,
        coa.entity_id,
        e.code as entity_code,
        e.name as entity_name,
        coa.account_number,
        coa.name as account_name,
        coa.account_type,
        coa.normal_balance,
        coa.parent_account_id,
        coa.is_header,
        coa.is_active,
        coa.fs_line_item,
        coa.description,
        -- Derive financial statement classification
        case
            when coa.account_type = 'asset' then 'Balance Sheet'
            when coa.account_type = 'liability' then 'Balance Sheet'
            when coa.account_type = 'equity' then 'Balance Sheet'
            when coa.account_type = 'revenue' then 'Income Statement'
            when coa.account_type = 'expense' then 'Income Statement'
        end as financial_statement,
        -- Derive balance sheet classification
        case
            when coa.account_type = 'asset' and coa.account_number like '1%' then 'Current Assets'
            when coa.account_type = 'asset' then 'Non-Current Assets'
            when coa.account_type = 'liability' and coa.account_number like '2%' then 'Current Liabilities'
            when coa.account_type = 'liability' then 'Non-Current Liabilities'
            when coa.account_type = 'equity' then 'Stockholders Equity'
            else null
        end as bs_classification,
        coa.created_at,
        coa.updated_at
    from source coa
    left join entities e on coa.entity_id = e.id
    where coa.is_active = true
)

select * from staged
