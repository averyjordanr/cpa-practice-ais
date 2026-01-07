-- Intermediate model: Intercompany transactions
-- Identifies transactions between related entities

with journal_lines as (
    select * from {{ ref('stg_journal_entries') }}
),

entities as (
    select * from {{ source('cpa_ais', 'entities') }}
),

-- Identify intercompany accounts
intercompany_activity as (
    select
        jl.*,
        e.parent_entity_id,
        e.entity_type
    from journal_lines jl
    left join entities e on jl.entity_id = e.id
    where
        lower(jl.account_name) like '%intercompany%'
        or lower(jl.account_name) like '%due from%'
        or lower(jl.account_name) like '%due to%'
        or lower(jl.account_name) like '%investment in%'
),

-- Summarize by entity pair and account
summarized as (
    select
        entity_id,
        entity_code,
        entity_name,
        parent_entity_id,
        entity_type,
        account_id,
        account_number,
        account_name,
        account_type,
        sum(debit) as total_debits,
        sum(credit) as total_credits,
        sum(signed_amount) as net_balance,
        count(distinct journal_entry_id) as transaction_count,
        min(entry_date) as first_transaction_date,
        max(entry_date) as last_transaction_date
    from intercompany_activity
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9
)

select * from summarized
where net_balance != 0
