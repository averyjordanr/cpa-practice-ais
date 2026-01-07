-- Staging model for journal entries with lines
-- Combines header and line data for analysis

with entries as (
    select * from {{ source('cpa_ais', 'journal_entries') }}
    where status = 'posted'
),

lines as (
    select * from {{ source('cpa_ais', 'journal_entry_lines') }}
),

accounts as (
    select * from {{ ref('stg_accounts') }}
),

periods as (
    select * from {{ source('cpa_ais', 'fiscal_periods') }}
),

entities as (
    select * from {{ source('cpa_ais', 'entities') }}
),

staged as (
    select
        jel.id as line_id,
        je.id as journal_entry_id,
        je.entity_id,
        e.code as entity_code,
        e.name as entity_name,
        je.period_id,
        p.period_name,
        p.start_date as period_start,
        p.end_date as period_end,
        je.entry_number,
        je.entry_date,
        je.description as entry_description,
        je.entry_type,
        je.source,
        je.posted_at,
        je.posted_by,
        jel.account_id,
        a.account_number,
        a.account_name,
        a.account_type,
        a.normal_balance,
        a.financial_statement,
        a.bs_classification,
        a.fs_line_item,
        jel.debit,
        jel.credit,
        jel.memo as line_memo,
        jel.line_number,
        -- Calculate signed amount based on normal balance
        case
            when a.normal_balance = 'debit' then jel.debit - jel.credit
            else jel.credit - jel.debit
        end as signed_amount,
        -- Extract year and month for grouping
        extract(year from je.entry_date) as entry_year,
        extract(month from je.entry_date) as entry_month,
        to_char(je.entry_date, 'YYYY-MM') as year_month
    from lines jel
    inner join entries je on jel.journal_entry_id = je.id
    left join accounts a on jel.account_id = a.account_id
    left join periods p on je.period_id = p.id
    left join entities e on je.entity_id = e.id
)

select * from staged
