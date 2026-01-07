-- CPA Practice AIS Database Schema
-- Enforces accounting integrity through constraints and triggers

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- =============================================================================
-- ENUM TYPES
-- =============================================================================

CREATE TYPE entity_type AS ENUM ('operating', 'holding', 'elimination');
CREATE TYPE account_type AS ENUM ('asset', 'liability', 'equity', 'revenue', 'expense');
CREATE TYPE normal_balance AS ENUM ('debit', 'credit');
CREATE TYPE period_status AS ENUM ('open', 'closed', 'locked');
CREATE TYPE period_type AS ENUM ('month', 'quarter', 'year');
CREATE TYPE entry_type AS ENUM ('standard', 'adjusting', 'closing', 'reversing', 'eliminating');
CREATE TYPE entry_status AS ENUM ('draft', 'posted', 'reversed');
CREATE TYPE scenario_type AS ENUM ('journal_entry', 'adjusting_entry', 'consolidation', 'analysis');
CREATE TYPE difficulty_level AS ENUM ('basic', 'intermediate', 'advanced');
CREATE TYPE audit_action AS ENUM ('insert', 'update', 'delete');

-- =============================================================================
-- CORE TABLES
-- =============================================================================

-- Entities (Companies)
CREATE TABLE entities (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    code VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    entity_type entity_type NOT NULL DEFAULT 'operating',
    parent_entity_id UUID REFERENCES entities(id),
    fiscal_year_end_month INTEGER NOT NULL DEFAULT 12 CHECK (fiscal_year_end_month BETWEEN 1 AND 12),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_entities_parent ON entities(parent_entity_id);
CREATE INDEX idx_entities_code ON entities(code);

-- Chart of Accounts
CREATE TABLE chart_of_accounts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    account_number VARCHAR(20) NOT NULL,
    name VARCHAR(255) NOT NULL,
    account_type account_type NOT NULL,
    normal_balance normal_balance NOT NULL,
    parent_account_id UUID REFERENCES chart_of_accounts(id),
    is_header BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    fs_line_item VARCHAR(100),
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    UNIQUE(entity_id, account_number)
);

CREATE INDEX idx_coa_entity ON chart_of_accounts(entity_id);
CREATE INDEX idx_coa_account_number ON chart_of_accounts(account_number);
CREATE INDEX idx_coa_account_type ON chart_of_accounts(account_type);
CREATE INDEX idx_coa_parent ON chart_of_accounts(parent_account_id);

-- Fiscal Periods
CREATE TABLE fiscal_periods (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    period_name VARCHAR(50) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    status period_status NOT NULL DEFAULT 'open',
    period_type period_type NOT NULL DEFAULT 'month',
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    UNIQUE(entity_id, start_date, end_date),
    CHECK (end_date >= start_date)
);

CREATE INDEX idx_periods_entity ON fiscal_periods(entity_id);
CREATE INDEX idx_periods_dates ON fiscal_periods(start_date, end_date);
CREATE INDEX idx_periods_status ON fiscal_periods(status);

-- Journal Entries (Header)
CREATE TABLE journal_entries (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    period_id UUID NOT NULL REFERENCES fiscal_periods(id),
    entry_number VARCHAR(50) NOT NULL,
    entry_date DATE NOT NULL,
    description TEXT,
    entry_type entry_type NOT NULL DEFAULT 'standard',
    source VARCHAR(50) NOT NULL DEFAULT 'manual',
    status entry_status NOT NULL DEFAULT 'draft',
    posted_at TIMESTAMP WITH TIME ZONE,
    posted_by VARCHAR(100),
    reversed_by_id UUID REFERENCES journal_entries(id),
    reverses_id UUID REFERENCES journal_entries(id),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    UNIQUE(entity_id, entry_number)
);

CREATE INDEX idx_je_entity ON journal_entries(entity_id);
CREATE INDEX idx_je_period ON journal_entries(period_id);
CREATE INDEX idx_je_date ON journal_entries(entry_date);
CREATE INDEX idx_je_status ON journal_entries(status);
CREATE INDEX idx_je_type ON journal_entries(entry_type);

-- Journal Entry Lines (Details)
CREATE TABLE journal_entry_lines (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    journal_entry_id UUID NOT NULL REFERENCES journal_entries(id) ON DELETE CASCADE,
    account_id UUID NOT NULL REFERENCES chart_of_accounts(id),
    debit DECIMAL(19, 4) NOT NULL DEFAULT 0 CHECK (debit >= 0),
    credit DECIMAL(19, 4) NOT NULL DEFAULT 0 CHECK (credit >= 0),
    memo TEXT,
    line_number INTEGER NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    -- Either debit or credit must be zero (not both positive)
    CHECK (debit = 0 OR credit = 0),
    -- At least one must be positive
    CHECK (debit > 0 OR credit > 0)
);

CREATE INDEX idx_jel_entry ON journal_entry_lines(journal_entry_id);
CREATE INDEX idx_jel_account ON journal_entry_lines(account_id);

-- Practice Scenarios
CREATE TABLE practice_scenarios (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scenario_type scenario_type NOT NULL,
    topic VARCHAR(100) NOT NULL,
    difficulty difficulty_level NOT NULL DEFAULT 'intermediate',
    prompt TEXT NOT NULL,
    context_data JSONB,
    expected_entries JSONB NOT NULL,
    explanation TEXT,
    hints JSONB,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_scenarios_type ON practice_scenarios(scenario_type);
CREATE INDEX idx_scenarios_topic ON practice_scenarios(topic);
CREATE INDEX idx_scenarios_difficulty ON practice_scenarios(difficulty);

-- Scenario Attempts (User Practice Tracking)
CREATE TABLE scenario_attempts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scenario_id UUID NOT NULL REFERENCES practice_scenarios(id) ON DELETE CASCADE,
    user_entries JSONB NOT NULL,
    score DECIMAL(5, 2),
    feedback TEXT,
    time_taken_seconds INTEGER,
    completed_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_attempts_scenario ON scenario_attempts(scenario_id);
CREATE INDEX idx_attempts_completed ON scenario_attempts(completed_at);

-- Audit Log
CREATE TABLE audit_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    table_name VARCHAR(100) NOT NULL,
    record_id UUID NOT NULL,
    action audit_action NOT NULL,
    old_values JSONB,
    new_values JSONB,
    changed_by VARCHAR(100),
    changed_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_table ON audit_log(table_name);
CREATE INDEX idx_audit_record ON audit_log(record_id);
CREATE INDEX idx_audit_action ON audit_log(action);
CREATE INDEX idx_audit_changed_at ON audit_log(changed_at);

-- =============================================================================
-- ACCOUNTING INTEGRITY TRIGGERS
-- =============================================================================

-- Trigger function: Validate journal entry balance (debits = credits)
CREATE OR REPLACE FUNCTION validate_journal_entry_balance()
RETURNS TRIGGER AS $$
DECLARE
    total_debits DECIMAL(19, 4);
    total_credits DECIMAL(19, 4);
    entry_status entry_status;
BEGIN
    -- Get entry status
    SELECT status INTO entry_status
    FROM journal_entries
    WHERE id = COALESCE(NEW.journal_entry_id, OLD.journal_entry_id);

    -- Only validate for posted entries
    IF entry_status = 'posted' THEN
        SELECT COALESCE(SUM(debit), 0), COALESCE(SUM(credit), 0)
        INTO total_debits, total_credits
        FROM journal_entry_lines
        WHERE journal_entry_id = COALESCE(NEW.journal_entry_id, OLD.journal_entry_id);

        IF total_debits != total_credits THEN
            RAISE EXCEPTION 'Journal entry is unbalanced: debits (%) != credits (%)',
                total_debits, total_credits;
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger function: Validate entry can be posted (check period status)
CREATE OR REPLACE FUNCTION validate_entry_posting()
RETURNS TRIGGER AS $$
DECLARE
    period_stat period_status;
BEGIN
    -- Only check when status changes to 'posted'
    IF NEW.status = 'posted' AND (OLD.status IS NULL OR OLD.status != 'posted') THEN
        SELECT status INTO period_stat
        FROM fiscal_periods
        WHERE id = NEW.period_id;

        IF period_stat != 'open' THEN
            RAISE EXCEPTION 'Cannot post to a closed or locked period';
        END IF;

        -- Set posted_at timestamp
        NEW.posted_at := NOW();
    END IF;

    -- Prevent modification of posted entries (except for reversal)
    IF OLD.status = 'posted' AND NEW.status != 'reversed' THEN
        IF OLD.description != NEW.description OR OLD.entry_date != NEW.entry_date THEN
            RAISE EXCEPTION 'Cannot modify a posted journal entry. Create a reversing entry instead.';
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger function: Validate account is postable (not header, is active)
CREATE OR REPLACE FUNCTION validate_account_postable()
RETURNS TRIGGER AS $$
DECLARE
    acct_is_header BOOLEAN;
    acct_is_active BOOLEAN;
BEGIN
    SELECT is_header, is_active INTO acct_is_header, acct_is_active
    FROM chart_of_accounts
    WHERE id = NEW.account_id;

    IF acct_is_header THEN
        RAISE EXCEPTION 'Cannot post to a header account';
    END IF;

    IF NOT acct_is_active THEN
        RAISE EXCEPTION 'Cannot post to an inactive account';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger function: Update timestamp on modification
CREATE OR REPLACE FUNCTION update_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger function: Audit log
CREATE OR REPLACE FUNCTION audit_trigger()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO audit_log (table_name, record_id, action, new_values)
        VALUES (TG_TABLE_NAME, NEW.id, 'insert', to_jsonb(NEW));
    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO audit_log (table_name, record_id, action, old_values, new_values)
        VALUES (TG_TABLE_NAME, NEW.id, 'update', to_jsonb(OLD), to_jsonb(NEW));
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO audit_log (table_name, record_id, action, old_values)
        VALUES (TG_TABLE_NAME, OLD.id, 'delete', to_jsonb(OLD));
    END IF;
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- APPLY TRIGGERS
-- =============================================================================

-- Journal entry balance validation (after insert/update/delete on lines)
CREATE TRIGGER trg_validate_je_balance
    AFTER INSERT OR UPDATE OR DELETE ON journal_entry_lines
    FOR EACH ROW
    EXECUTE FUNCTION validate_journal_entry_balance();

-- Entry posting validation
CREATE TRIGGER trg_validate_posting
    BEFORE UPDATE ON journal_entries
    FOR EACH ROW
    EXECUTE FUNCTION validate_entry_posting();

-- Account postable validation
CREATE TRIGGER trg_validate_account
    BEFORE INSERT OR UPDATE ON journal_entry_lines
    FOR EACH ROW
    EXECUTE FUNCTION validate_account_postable();

-- Timestamp updates
CREATE TRIGGER trg_update_entities_ts
    BEFORE UPDATE ON entities
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

CREATE TRIGGER trg_update_coa_ts
    BEFORE UPDATE ON chart_of_accounts
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

CREATE TRIGGER trg_update_periods_ts
    BEFORE UPDATE ON fiscal_periods
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

CREATE TRIGGER trg_update_je_ts
    BEFORE UPDATE ON journal_entries
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

-- Audit triggers for critical tables
CREATE TRIGGER trg_audit_journal_entries
    AFTER INSERT OR UPDATE OR DELETE ON journal_entries
    FOR EACH ROW EXECUTE FUNCTION audit_trigger();

CREATE TRIGGER trg_audit_journal_lines
    AFTER INSERT OR UPDATE OR DELETE ON journal_entry_lines
    FOR EACH ROW EXECUTE FUNCTION audit_trigger();

-- =============================================================================
-- HELPER FUNCTIONS
-- =============================================================================

-- Function: Get account balance for a given period
CREATE OR REPLACE FUNCTION get_account_balance(
    p_account_id UUID,
    p_as_of_date DATE DEFAULT CURRENT_DATE
)
RETURNS DECIMAL(19, 4) AS $$
DECLARE
    total_debits DECIMAL(19, 4);
    total_credits DECIMAL(19, 4);
    acct_normal_balance normal_balance;
BEGIN
    SELECT normal_balance INTO acct_normal_balance
    FROM chart_of_accounts
    WHERE id = p_account_id;

    SELECT COALESCE(SUM(jel.debit), 0), COALESCE(SUM(jel.credit), 0)
    INTO total_debits, total_credits
    FROM journal_entry_lines jel
    JOIN journal_entries je ON jel.journal_entry_id = je.id
    WHERE jel.account_id = p_account_id
      AND je.status = 'posted'
      AND je.entry_date <= p_as_of_date;

    IF acct_normal_balance = 'debit' THEN
        RETURN total_debits - total_credits;
    ELSE
        RETURN total_credits - total_debits;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- Function: Generate next entry number for entity
CREATE OR REPLACE FUNCTION get_next_entry_number(p_entity_id UUID)
RETURNS VARCHAR(50) AS $$
DECLARE
    next_num INTEGER;
    entity_code VARCHAR(20);
BEGIN
    SELECT code INTO entity_code FROM entities WHERE id = p_entity_id;

    SELECT COALESCE(MAX(CAST(SUBSTRING(entry_number FROM '[0-9]+$') AS INTEGER)), 0) + 1
    INTO next_num
    FROM journal_entries
    WHERE entity_id = p_entity_id;

    RETURN entity_code || '-JE-' || LPAD(next_num::TEXT, 6, '0');
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- VIEWS FOR REPORTING
-- =============================================================================

-- Trial Balance View
CREATE OR REPLACE VIEW v_trial_balance AS
SELECT
    e.id AS entity_id,
    e.code AS entity_code,
    e.name AS entity_name,
    coa.id AS account_id,
    coa.account_number,
    coa.name AS account_name,
    coa.account_type,
    coa.normal_balance,
    coa.fs_line_item,
    COALESCE(SUM(jel.debit), 0) AS total_debits,
    COALESCE(SUM(jel.credit), 0) AS total_credits,
    CASE
        WHEN coa.normal_balance = 'debit' THEN COALESCE(SUM(jel.debit), 0) - COALESCE(SUM(jel.credit), 0)
        ELSE COALESCE(SUM(jel.credit), 0) - COALESCE(SUM(jel.debit), 0)
    END AS balance
FROM entities e
JOIN chart_of_accounts coa ON e.id = coa.entity_id
LEFT JOIN journal_entry_lines jel ON coa.id = jel.account_id
LEFT JOIN journal_entries je ON jel.journal_entry_id = je.id AND je.status = 'posted'
WHERE coa.is_header = FALSE AND coa.is_active = TRUE
GROUP BY e.id, e.code, e.name, coa.id, coa.account_number, coa.name,
         coa.account_type, coa.normal_balance, coa.fs_line_item
ORDER BY coa.account_number;

-- Account Activity View
CREATE OR REPLACE VIEW v_account_activity AS
SELECT
    je.entity_id,
    je.id AS journal_entry_id,
    je.entry_number,
    je.entry_date,
    je.description AS entry_description,
    je.entry_type,
    je.status,
    jel.account_id,
    coa.account_number,
    coa.name AS account_name,
    jel.debit,
    jel.credit,
    jel.memo
FROM journal_entries je
JOIN journal_entry_lines jel ON je.id = jel.journal_entry_id
JOIN chart_of_accounts coa ON jel.account_id = coa.id
ORDER BY je.entry_date, je.entry_number, jel.line_number;
