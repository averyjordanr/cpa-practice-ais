-- Cash Flow Statement mart (Indirect Method)
-- Derives cash flows from changes in balance sheet accounts

with account_balances as (
    select * from {{ ref('int_account_balances') }}
),

income_stmt as (
    select distinct
        entity_id,
        period_id,
        period_end,
        net_income
    from {{ ref('income_statement') }}
),

-- Get beginning and ending balances for working capital accounts
working_capital_changes as (
    select
        entity_id,
        entity_code,
        entity_name,
        period_id,
        period_name,
        period_end,
        account_number,
        account_name,
        account_type,
        bs_classification,
        beginning_balance,
        ending_balance,
        period_change,
        -- Classify for cash flow purposes
        case
            when lower(account_name) like '%depreciation%' then 'depreciation'
            when lower(account_name) like '%amortization%' then 'amortization'
            when lower(account_name) like '%receivable%' then 'receivables'
            when lower(account_name) like '%inventory%' then 'inventory'
            when lower(account_name) like '%prepaid%' then 'prepaid'
            when lower(account_name) like '%payable%' and account_type = 'liability' then 'payables'
            when lower(account_name) like '%accrued%' then 'accrued'
            when lower(account_name) like '%unearned%' or lower(account_name) like '%deferred revenue%' then 'deferred_revenue'
            when lower(account_name) like '%property%' or lower(account_name) like '%equipment%' then 'ppe'
            when lower(account_name) like '%investment%' then 'investments'
            when lower(account_name) like '%note%' or lower(account_name) like '%bond%' or lower(account_name) like '%debt%' then 'debt'
            when lower(account_name) like '%common%' or lower(account_name) like '%capital%' then 'equity_issuance'
            when lower(account_name) like '%treasury%' then 'treasury_stock'
            when lower(account_name) like '%dividend%' then 'dividends'
            else 'other'
        end as cf_category,
        -- Determine cash flow section
        case
            when lower(account_name) like '%depreciation%' then 'Operating'
            when lower(account_name) like '%amortization%' then 'Operating'
            when bs_classification in ('Current Assets', 'Current Liabilities')
                and lower(account_name) not like '%cash%' then 'Operating'
            when lower(account_name) like '%property%' or lower(account_name) like '%equipment%' then 'Investing'
            when lower(account_name) like '%investment%' then 'Investing'
            when lower(account_name) like '%note%' or lower(account_name) like '%bond%' or lower(account_name) like '%debt%' then 'Financing'
            when lower(account_name) like '%common%' or lower(account_name) like '%capital%' then 'Financing'
            when lower(account_name) like '%treasury%' then 'Financing'
            when lower(account_name) like '%dividend%' then 'Financing'
            else 'Operating'
        end as cf_section
    from account_balances
    where lower(account_name) not like '%cash%'
),

-- Summarize by section
section_totals as (
    select
        entity_id,
        entity_code,
        entity_name,
        period_id,
        period_name,
        period_end,
        cf_section,
        cf_category,
        sum(
            case
                -- For operating, adjustments are opposite of balance sheet change
                when cf_section = 'Operating' and account_type = 'asset' then -period_change
                when cf_section = 'Operating' and account_type = 'liability' then period_change
                -- For investing, uses are negative (asset increases)
                when cf_section = 'Investing' and account_type = 'asset' then -period_change
                -- For financing, proceeds are positive (liability/equity increases)
                when cf_section = 'Financing' then period_change
                else period_change
            end
        ) as cash_flow_impact
    from working_capital_changes
    group by 1, 2, 3, 4, 5, 6, 7, 8
),

-- Combine with net income for operating section
final_cf as (
    select
        st.entity_id,
        st.entity_code,
        st.entity_name,
        st.period_id,
        st.period_name,
        st.period_end,
        st.cf_section,
        st.cf_category,
        st.cash_flow_impact,
        coalesce(inc.net_income, 0) as net_income,
        case
            when st.cf_section = 'Operating' then 1
            when st.cf_section = 'Investing' then 2
            when st.cf_section = 'Financing' then 3
            else 4
        end as section_order
    from section_totals st
    left join income_stmt inc
        on st.entity_id = inc.entity_id
        and st.period_id = inc.period_id
),

-- Add section subtotals
with_subtotals as (
    select
        *,
        sum(case when cf_section = 'Operating' then cash_flow_impact else 0 end)
            over (partition by entity_id, period_id) as operating_adjustments,
        sum(case when cf_section = 'Investing' then cash_flow_impact else 0 end)
            over (partition by entity_id, period_id) as investing_activities,
        sum(case when cf_section = 'Financing' then cash_flow_impact else 0 end)
            over (partition by entity_id, period_id) as financing_activities
    from final_cf
)

select
    entity_id,
    entity_code,
    entity_name,
    period_id,
    period_name,
    period_end,
    cf_section,
    cf_category,
    cash_flow_impact,
    net_income,
    net_income + operating_adjustments as cash_from_operations,
    investing_activities as cash_from_investing,
    financing_activities as cash_from_financing,
    net_income + operating_adjustments + investing_activities + financing_activities as net_change_in_cash,
    section_order
from with_subtotals
order by entity_code, period_end, section_order, cf_category
