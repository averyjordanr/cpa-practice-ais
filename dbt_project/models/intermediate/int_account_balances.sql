-- Intermediate model: Account balances by period
-- Calculates running balances for each account

with journal_lines as (
    select * from {{ ref('stg_journal_entries') }}
),

-- Aggregate by account and period
period_activity as (
    select
        entity_id,
        entity_code,
        entity_name,
        account_id,
        account_number,
        account_name,
        account_type,
        normal_balance,
        financial_statement,
        bs_classification,
        fs_line_item,
        period_id,
        period_name,
        period_start,
        period_end,
        entry_year,
        sum(debit) as period_debits,
        sum(credit) as period_credits,
        sum(signed_amount) as period_change,
        count(distinct journal_entry_id) as entry_count
    from journal_lines
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16
),

-- Calculate cumulative balances
with_running_balance as (
    select
        *,
        sum(period_change) over (
            partition by entity_id, account_id
            order by period_end
            rows between unbounded preceding and current row
        ) as ending_balance,
        sum(period_change) over (
            partition by entity_id, account_id
            order by period_end
            rows between unbounded preceding and 1 preceding
        ) as beginning_balance
    from period_activity
)

select
    entity_id,
    entity_code,
    entity_name,
    account_id,
    account_number,
    account_name,
    account_type,
    normal_balance,
    financial_statement,
    bs_classification,
    fs_line_item,
    period_id,
    period_name,
    period_start,
    period_end,
    entry_year,
    coalesce(beginning_balance, 0) as beginning_balance,
    period_debits,
    period_credits,
    period_change,
    ending_balance,
    entry_count
from with_running_balance
