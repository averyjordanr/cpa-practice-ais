-- Consolidated Financial Statements mart
-- Combines parent and subsidiary balances with eliminations

with entities as (
    select * from {{ source('cpa_ais', 'entities') }}
),

trial_balance as (
    select * from {{ ref('trial_balance') }}
),

-- Identify consolidation groups (parent + subsidiaries + elimination entity)
consolidation_groups as (
    select
        coalesce(e.parent_entity_id, e.id) as consolidation_parent_id,
        e.id as entity_id,
        e.code as entity_code,
        e.name as entity_name,
        e.entity_type
    from entities e
    where e.is_active = true
),

-- Get parent entity details
parent_entities as (
    select distinct
        consolidation_parent_id,
        first_value(entity_code) over (
            partition by consolidation_parent_id
            order by case when entity_type = 'holding' then 1 else 2 end
        ) as parent_code,
        first_value(entity_name) over (
            partition by consolidation_parent_id
            order by case when entity_type = 'holding' then 1 else 2 end
        ) as parent_name
    from consolidation_groups
    where entity_type in ('holding', 'operating')
),

-- Join trial balance with consolidation groups
consolidated_detail as (
    select
        cg.consolidation_parent_id,
        pe.parent_code,
        pe.parent_name,
        tb.entity_id,
        tb.entity_code,
        cg.entity_type,
        tb.period_id,
        tb.period_name,
        tb.as_of_date,
        tb.account_number,
        tb.account_name,
        tb.account_type,
        tb.normal_balance,
        tb.fs_line_item,
        tb.balance,
        -- Flag elimination entries
        case when cg.entity_type = 'elimination' then true else false end as is_elimination
    from trial_balance tb
    inner join consolidation_groups cg on tb.entity_id = cg.entity_id
    inner join parent_entities pe on cg.consolidation_parent_id = pe.consolidation_parent_id
),

-- Aggregate to consolidated level
consolidated_totals as (
    select
        consolidation_parent_id,
        parent_code,
        parent_name,
        period_id,
        period_name,
        as_of_date,
        account_number,
        account_name,
        account_type,
        normal_balance,
        fs_line_item,
        sum(case when not is_elimination then balance else 0 end) as combined_balance,
        sum(case when is_elimination then balance else 0 end) as elimination_balance,
        sum(balance) as consolidated_balance,
        count(distinct entity_id) as entity_count,
        string_agg(distinct entity_code, ', ' order by entity_code) as entities_included
    from consolidated_detail
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11
)

select
    consolidation_parent_id,
    parent_code,
    parent_name,
    period_id,
    period_name,
    as_of_date,
    account_number,
    account_name,
    account_type,
    normal_balance,
    fs_line_item,
    combined_balance,
    elimination_balance,
    consolidated_balance,
    entity_count,
    entities_included,
    -- Debit/credit presentation
    case
        when normal_balance = 'debit' and consolidated_balance >= 0 then consolidated_balance
        when normal_balance = 'credit' and consolidated_balance < 0 then abs(consolidated_balance)
        else 0
    end as debit_balance,
    case
        when normal_balance = 'credit' and consolidated_balance >= 0 then consolidated_balance
        when normal_balance = 'debit' and consolidated_balance < 0 then abs(consolidated_balance)
        else 0
    end as credit_balance
from consolidated_totals
where consolidated_balance != 0
order by parent_code, as_of_date, account_number
