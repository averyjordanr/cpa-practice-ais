-- Trial Balance mart
-- Generates trial balance as of period end

with account_balances as (
    select * from {{ ref('int_account_balances') }}
),

-- Get the most recent period for each entity
latest_periods as (
    select
        entity_id,
        max(period_end) as latest_period_end
    from account_balances
    group by entity_id
),

trial_balance as (
    select
        ab.entity_id,
        ab.entity_code,
        ab.entity_name,
        ab.period_id,
        ab.period_name,
        ab.period_end as as_of_date,
        ab.account_number,
        ab.account_name,
        ab.account_type,
        ab.normal_balance,
        ab.fs_line_item,
        ab.ending_balance as balance,
        -- Show as debit or credit based on normal balance
        case
            when ab.normal_balance = 'debit' and ab.ending_balance >= 0 then ab.ending_balance
            when ab.normal_balance = 'credit' and ab.ending_balance < 0 then abs(ab.ending_balance)
            else 0
        end as debit_balance,
        case
            when ab.normal_balance = 'credit' and ab.ending_balance >= 0 then ab.ending_balance
            when ab.normal_balance = 'debit' and ab.ending_balance < 0 then abs(ab.ending_balance)
            else 0
        end as credit_balance
    from account_balances ab
    inner join latest_periods lp
        on ab.entity_id = lp.entity_id
        and ab.period_end = lp.latest_period_end
    where ab.ending_balance != 0
)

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
    normal_balance,
    fs_line_item,
    balance,
    debit_balance,
    credit_balance
from trial_balance
order by entity_code, account_number
