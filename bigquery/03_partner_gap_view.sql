-- 03_partner_gap_view.sql
-- Joins Partner Program Status, 12-Dim Eval Readiness, Competitor Parity, and Customer Demand.
-- Consumed by Agent 1.3 (Partner Proposal Analyst), Agent 2.2 (MCP Engineer), Agent 4.6 (Partner Ops).

CREATE OR REPLACE VIEW `${BQ_PROJECT}.${BQ_DATASET}.v_partner_upgrade_priorities` AS
WITH latest_eval AS (
  SELECT
    partner_id,
    artifact_type,
    readiness_score,
    p50_latency_sec,
    avg_input_tokens,
    avg_output_tokens,
    missing_tools_recommended,
    security_pass,
    ROW_NUMBER() OVER (PARTITION BY partner_id ORDER BY evaluated_at DESC) AS rn
  FROM `${BQ_PROJECT}.${BQ_DATASET}.raw_eval_benchmarks`
),
partner_demand AS (
  SELECT
    t.partner_id,
    COUNT(DISTINCT t.account_id) AS overlapping_customer_accounts,
    SUM(COALESCE(a.contracted_seats, 0)) AS addressable_seats
  FROM `${BQ_PROJECT}.${BQ_DATASET}.raw_account_technographics` t
  JOIN `${BQ_PROJECT}.${BQ_DATASET}.raw_accounts` a
    ON t.account_id = a.account_id
  WHERE t.confidence_score >= 0.6
  GROUP BY t.partner_id
),
competitor_parity AS (
  SELECT
    partner_id,
    COUNTIF(ships_official_mcp) AS competitor_mcp_count,
    LOGICAL_OR(ships_write_tools) AS competitor_has_write_tools,
    LOGICAL_OR(ships_rich_ui_app) AS competitor_has_rich_ui,
    LOGICAL_OR(ships_enterprise_ema_oauth) AS competitor_has_ema_oauth,
    ARRAY_AGG(DISTINCT competitor_platform) AS competitor_platforms_present
  FROM `${BQ_PROJECT}.${BQ_DATASET}.raw_competitor_partner_intel`
  WHERE snapshot_date = (
    SELECT MAX(snapshot_date) FROM `${BQ_PROJECT}.${BQ_DATASET}.raw_competitor_partner_intel`
  )
  GROUP BY partner_id
)
SELECT
  p.partner_id,
  p.partner_name,
  p.program,
  p.rag,
  p.stage,
  p.has_named_pdm,
  CASE WHEN NOT p.has_named_pdm THEN 'ACTIVATION_TEAM_OWNED' ELSE p.pdm_owner END AS gtm_owner,
  p.factory_eng_owner,
  p.tos_signed,
  p.sandbox_credentials_valid,
  p.has_mcp_server,
  p.has_skill_md,
  p.has_a2ui_or_mcp_app,
  p.connector_mau,
  p.connector_new_users_30d,

  -- Latest Pod 3 Readiness Eval
  e.readiness_score,
  CASE
    WHEN e.readiness_score >= 85 THEN 'CERTIFIED_85_PLUS'
    WHEN e.readiness_score >= 70 THEN 'FIX_LIST_70_84'
    WHEN e.readiness_score IS NOT NULL THEN 'REBUILD_UNDER_70'
    ELSE 'UNEVALUATED'
  END AS readiness_band,
  e.missing_tools_recommended,
  e.avg_input_tokens,
  e.avg_output_tokens,

  -- Demand & Competitive Gap
  COALESCE(d.overlapping_customer_accounts, 0) AS overlapping_customer_accounts,
  COALESCE(d.addressable_seats, 0) AS addressable_seats,
  COALESCE(comp.competitor_mcp_count, 0) AS competitor_mcp_count,
  comp.competitor_platforms_present,

  -- Automated Next-Best-Upgrade Recommendation
  CASE
    WHEN NOT p.tos_signed THEN 'UNBLOCK_TOS_LEGAL_FIRST'
    WHEN NOT p.sandbox_credentials_valid THEN 'ACQUIRE_SANDBOX_CREDS_AND_MOCK_MCP'
    WHEN NOT p.has_skill_md THEN 'AUTHOR_ROLE_BASED_SKILL_MD'
    WHEN COALESCE(e.readiness_score, 0) < 85 THEN 'SHIP_MISSING_WORKFLOW_TOOLS_TO_REACH_85'
    WHEN NOT p.has_a2ui_or_mcp_app AND COALESCE(comp.competitor_has_rich_ui, FALSE) THEN 'BUILD_A2UI_WORKBENCH_TO_BEAT_COMPETITOR'
    WHEN NOT p.has_a2ui_or_mcp_app THEN 'WRAP_IN_GUIDED_A2UI_SKILL'
    ELSE 'SCALE_IN_MULTI_PARTNER_WORKSHOPS'
  END AS recommended_partner_upgrade_play
FROM `${BQ_PROJECT}.${BQ_DATASET}.raw_partner_catalog` p
LEFT JOIN latest_eval e ON p.partner_id = e.partner_id AND e.rn = 1
LEFT JOIN partner_demand d ON p.partner_id = d.partner_id
LEFT JOIN competitor_parity comp ON p.partner_id = comp.partner_id;
