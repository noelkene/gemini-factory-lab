-- 01_raw_tables.sql
-- Parameterized BigQuery DDL for Gemini Agent Factory Swarm raw/staged tables.
-- Usage: envsubst < 01_raw_tables.sql | bq query --use_legacy_sql=false

CREATE SCHEMA IF NOT EXISTS `${BQ_PROJECT}.${BQ_DATASET}`
OPTIONS (
  description = 'Gemini Agent Factory Swarm — Unified Activation, Partner & Eval Data Layer'
);

-- 1. Account Master, Renewal Risk & Motion Classification
CREATE TABLE IF NOT EXISTS `${BQ_PROJECT}.${BQ_DATASET}.raw_accounts` (
  account_id STRING NOT NULL,
  account_name STRING NOT NULL,
  region STRING,                   -- NORTHAM, EMEA, UK, APAC, LATAM, Japan
  sub_region STRING,
  vertical STRING,                 -- FSI, Retail, Energy, Manufacturing, Media, Tech, Legal
  contracted_seats INT64,
  renewal_date DATE,
  renewal_arr_usd NUMERIC,
  churn_risk_tier STRING,          -- HIGH, MEDIUM, LOW, NNL_STAGE_1, NNL_STAGE_2
  account_owner_fsr STRING,
  account_ce STRING,
  updated_at TIMESTAMP
);

-- 2. Time-Series Seat Activation, WAU/MAU & 3P Connector Telemetry
CREATE TABLE IF NOT EXISTS `${BQ_PROJECT}.${BQ_DATASET}.raw_seat_wau_timeseries` (
  snapshot_date DATE NOT NULL,
  account_id STRING NOT NULL,
  surface STRING NOT NULL,         -- GE_CLASSIC, GEMINI_AGENT_SOBI, ANTIGRAVITY
  contracted_seats INT64,
  activated_seats INT64,
  wau INT64,
  mau INT64,
  connectors_enabled_count INT64,
  plugins_installed_count INT64,
  bundled_tokens_used_usd NUMERIC,
  estimated_3p_token_spend_usd NUMERIC
)
PARTITION BY snapshot_date
CLUSTER BY account_id, surface;

-- 3. Technographics & Propensity-to-Buy (HG Insights + P2B + CE Intake)
CREATE TABLE IF NOT EXISTS `${BQ_PROJECT}.${BQ_DATASET}.raw_account_technographics` (
  account_id STRING NOT NULL,
  partner_id STRING NOT NULL,
  partner_name STRING NOT NULL,
  source STRING NOT NULL,          -- HG_INSIGHTS, P2B, CE_VERIFIED, MARKETPLACE_TX
  p2b_propensity STRING,           -- HIGH, MEDIUM, LOW
  confidence_score FLOAT64,        -- 0.0 to 1.0
  observed_at TIMESTAMP
);

-- 4. EAP & Technical Eligibility (IdP/GAIA vs BYOID, VPC-SC, FDE Coverage)
CREATE TABLE IF NOT EXISTS `${BQ_PROJECT}.${BQ_DATASET}.raw_eap_readiness` (
  account_id STRING NOT NULL,
  eap_wave STRING,                 -- WAVE_1, WAVE_2, WAVE_3_SAAS, WAVE_4_HOLD, NOT_EAP
  stackrank_score FLOAT64,         -- 0-100 composite readiness score
  idp_type STRING,                 -- CLOUD_IDENTITY_GAIA, HYBRID, BYOID_3P
  vpc_sc_enabled BOOL,
  saas_allowlisted BOOL,
  assigned_fde STRING,
  assigned_blackbelt STRING,
  g30_or_gcab_tag STRING,
  updated_at TIMESTAMP
);

-- 5. Active Delivery & Paid SOW Conflict Registry (OCE / SI / GCC)
CREATE TABLE IF NOT EXISTS `${BQ_PROJECT}.${BQ_DATASET}.raw_sow_conflicts` (
  account_id STRING NOT NULL,
  has_active_oce_sow BOOL,
  has_active_gcc_sow BOOL,
  has_active_si_funded_build BOOL,
  engaged_si_partners ARRAY<STRING>,
  conflict_notes STRING,
  updated_at TIMESTAMP
);

-- 6. Partner Catalog, Hub Program State & Operational Blockers
CREATE TABLE IF NOT EXISTS `${BQ_PROJECT}.${BQ_DATASET}.raw_partner_catalog` (
  partner_id STRING NOT NULL,
  partner_name STRING NOT NULL,
  program STRING,                  -- PLUGIN_TOP_30, AI_SOLUTION_FINDER, A2A, STATEFUL, WAVE_2
  vertical_tags ARRAY<STRING>,
  stage STRING,
  rag STRING,                      -- Green, Amber, Red, Unknown
  has_named_pdm BOOL,
  pdm_owner STRING,
  factory_eng_owner STRING,
  tos_signed BOOL,
  sandbox_credentials_valid BOOL,
  has_mcp_server BOOL,
  has_skill_md BOOL,
  has_a2ui_or_mcp_app BOOL,
  has_a2a_agent BOOL,
  connector_mau INT64,
  connector_new_users_30d INT64,
  updated_at TIMESTAMP
);

-- 7. 12-Dimension Readiness Eval & Token Economics Time-Series (Pod 3 Output)
CREATE TABLE IF NOT EXISTS `${BQ_PROJECT}.${BQ_DATASET}.raw_eval_benchmarks` (
  eval_run_id STRING NOT NULL,
  evaluated_at TIMESTAMP NOT NULL,
  partner_id STRING NOT NULL,
  artifact_type STRING NOT NULL,   -- MCP_ONLY, MCP_PLUS_SKILL, A2UI_SKILL, MOCK_MCP
  tool_count INT64,
  readiness_score FLOAT64,         -- 0-100 weighted 12-dim score
  right_tool_score FLOAT64,
  task_success_score FLOAT64,
  speed_reliability_score FLOAT64,
  governance_score FLOAT64,
  ux_adoption_score FLOAT64,
  p50_latency_sec FLOAT64,
  avg_input_tokens INT64,
  avg_output_tokens INT64,
  missing_tools_recommended ARRAY<STRING>,
  security_pass BOOL
)
PARTITION BY DATE(evaluated_at)
CLUSTER BY partner_id, artifact_type;

-- 8. Competitive Intelligence Matrix (Pod 1 Agent 1.1 / 1.3 Output)
CREATE TABLE IF NOT EXISTS `${BQ_PROJECT}.${BQ_DATASET}.raw_competitor_partner_intel` (
  snapshot_date DATE NOT NULL,
  partner_id STRING NOT NULL,
  competitor_platform STRING NOT NULL, -- ANTHROPIC_CLAUDE, MS_COPILOT_STUDIO, OPENAI, SALESFORCE_AGENTEXCHANGE, SERVICENOW
  ships_official_mcp BOOL,
  ships_write_tools BOOL,
  ships_rich_ui_app BOOL,
  ships_enterprise_ema_oauth BOOL,
  notable_capabilities STRING,
  source_url STRING
)
PARTITION BY snapshot_date
CLUSTER BY partner_id;

-- 9. Workshop Execution & Attribution Ledger (Pod 4 Agent 4.4 Output)
CREATE TABLE IF NOT EXISTS `${BQ_PROJECT}.${BQ_DATASET}.raw_workshop_events` (
  workshop_id STRING NOT NULL,
  workshop_date DATE NOT NULL,
  phase STRING NOT NULL,           -- PHASE_0_FIELD, PHASE_1_EAP, PHASE_2_CLASSIC, PHASE_3_RENEWAL_UK, PHASE_4_NNL
  region STRING,
  account_id STRING,
  bundle_name STRING,
  partner_ids_used ARRAY<STRING>,
  used_mock_mcp BOOL,
  used_a2ui_workbench BOOL,
  attendee_count INT64,
  switched_on_date DATE
);
