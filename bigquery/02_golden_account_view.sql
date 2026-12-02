-- 02_golden_account_view.sql
-- Unified Account x Tech Stack x Renewal x EAP Eligibility x SOW Conflict Golden View.
-- Consumed by Agent 4.1 (Account Scout), Agent 4.2 (Eligibility Gate), and Agent 0.1 (Director).

CREATE OR REPLACE VIEW `${BQ_PROJECT}.${BQ_DATASET}.v_golden_account_activation` AS
WITH latest_wau AS (
  SELECT
    account_id,
    MAX(snapshot_date) AS latest_snapshot_date,
    SUM(CASE WHEN surface IN ('GE_CLASSIC', 'GEMINI_AGENT_SOBI') THEN contracted_seats ELSE 0 END) AS total_ge_seats,
    SUM(CASE WHEN surface IN ('GE_CLASSIC', 'GEMINI_AGENT_SOBI') THEN activated_seats ELSE 0 END) AS activated_ge_seats,
    SUM(CASE WHEN surface IN ('GE_CLASSIC', 'GEMINI_AGENT_SOBI') THEN wau ELSE 0 END) AS ge_wau,
    MAX(connectors_enabled_count) AS connectors_enabled,
    MAX(plugins_installed_count) AS plugins_installed,
    SUM(estimated_3p_token_spend_usd) AS est_3p_token_spend_monthly_usd,
    SUM(bundled_tokens_used_usd) AS bundled_tokens_used_monthly_usd
  FROM `${BQ_PROJECT}.${BQ_DATASET}.raw_seat_wau_timeseries`
  WHERE snapshot_date = (
    SELECT MAX(snapshot_date) FROM `${BQ_PROJECT}.${BQ_DATASET}.raw_seat_wau_timeseries`
  )
  GROUP BY account_id
),
account_stack AS (
  SELECT
    t.account_id,
    COUNT(DISTINCT t.partner_id) AS detected_partner_count,
    COUNT(DISTINCT CASE WHEN p.rag = 'Green' AND p.tos_signed THEN t.partner_id END) AS launch_ready_partner_count,
    ARRAY_AGG(DISTINCT t.partner_name ORDER BY t.partner_name) AS detected_partners,
    ARRAY_AGG(DISTINCT CASE WHEN p.rag = 'Green' AND p.tos_signed THEN t.partner_name END IGNORE NULLS) AS launch_ready_partners,
    ARRAY_AGG(DISTINCT CASE WHEN p.has_mcp_server = FALSE OR p.sandbox_credentials_valid = FALSE THEN t.partner_name END IGNORE NULLS) AS mock_mcp_needed_partners
  FROM `${BQ_PROJECT}.${BQ_DATASET}.raw_account_technographics` t
  LEFT JOIN `${BQ_PROJECT}.${BQ_DATASET}.raw_partner_catalog` p
    ON t.partner_id = p.partner_id
  WHERE t.confidence_score >= 0.6
  GROUP BY t.account_id
)
SELECT
  a.account_id,
  a.account_name,
  a.region,
  a.sub_region,
  a.vertical,
  a.account_owner_fsr,
  a.account_ce,
  COALESCE(w.total_ge_seats, a.contracted_seats, 0) AS contracted_seats,
  COALESCE(w.activated_ge_seats, 0) AS activated_seats,
  GREATEST(COALESCE(w.total_ge_seats, a.contracted_seats, 0) - COALESCE(w.activated_ge_seats, 0), 0) AS idle_seats,
  SAFE_DIVIDE(COALESCE(w.ge_wau, 0), NULLIF(COALESCE(w.total_ge_seats, a.contracted_seats, 0), 0)) AS wau_utilization_ratio,
  a.renewal_date,
  a.renewal_arr_usd,
  a.churn_risk_tier,
  w.est_3p_token_spend_monthly_usd,

  -- EAP & Technical Eligibility Gate (Agent 4.2)
  COALESCE(e.eap_wave, 'NOT_EAP') AS eap_wave,
  e.stackrank_score,
  e.idp_type,
  COALESCE(e.vpc_sc_enabled, FALSE) AS vpc_sc_enabled,
  e.assigned_fde,
  CASE
    WHEN COALESCE(c.has_active_oce_sow, FALSE) OR COALESCE(c.has_active_gcc_sow, FALSE) THEN 'CONFLICT_ACTIVE_PAID_SOW'
    WHEN COALESCE(e.vpc_sc_enabled, FALSE) OR e.idp_type = 'BYOID_3P' THEN 'HOLD_INFRA_BYOID_OR_VPCSC'
    ELSE 'ELIGIBLE_FAST_TRACK'
  END AS eligibility_gate_status,

  -- Primary Activation Motion Assignment (maps 1:1 to Activation DRIs)
  CASE
    WHEN a.churn_risk_tier = 'HIGH' AND a.renewal_date <= DATE_ADD(CURRENT_DATE(), INTERVAL 15 MONTH)
      THEN 'PHASE_3_AT_RISK_RENEWAL_RESCUE'
    WHEN e.eap_wave IN ('WAVE_1', 'WAVE_2', 'WAVE_3_SAAS')
      THEN 'PHASE_1_EAP_EARLY_ADOPTER'
    WHEN a.churn_risk_tier IN ('NNL_STAGE_1', 'NNL_STAGE_2')
      THEN 'PHASE_4_NNL_INDUSTRY_BUNDLE'
    ELSE 'PHASE_2_CLASSIC_IDLE_SEAT_UNLOCK'
  END AS recommended_workshop_phase,

  -- Two-Surface FinOps Flag (Business on GE + Dev on Antigravity)
  CASE
    WHEN COALESCE(w.est_3p_token_spend_monthly_usd, 0) >= 50000 THEN TRUE
    ELSE FALSE
  END AS trigger_two_surface_agy_finops_play,

  -- Tech Stack & Partner Readiness
  COALESCE(s.detected_partner_count, 0) AS detected_partner_count,
  COALESCE(s.launch_ready_partner_count, 0) AS launch_ready_partner_count,
  s.detected_partners,
  s.launch_ready_partners,
  s.mock_mcp_needed_partners,
  c.engaged_si_partners,

  -- Composite 0-100 Workshop Nomination Priority Score
  ROUND(
    LEAST(35.0, SAFE_DIVIDE(GREATEST(COALESCE(w.total_ge_seats, a.contracted_seats, 0) - COALESCE(w.activated_ge_seats, 0), 0), 5000.0) * 35.0)
    + CASE WHEN a.churn_risk_tier = 'HIGH' THEN 25.0 WHEN e.eap_wave IN ('WAVE_1', 'WAVE_2') THEN 20.0 ELSE 10.0 END
    + LEAST(25.0, COALESCE(s.launch_ready_partner_count, 0) * 6.25)
    + CASE
        WHEN COALESCE(c.has_active_oce_sow, FALSE) OR COALESCE(c.has_active_gcc_sow, FALSE) THEN -40.0
        WHEN COALESCE(e.vpc_sc_enabled, FALSE) OR e.idp_type = 'BYOID_3P' THEN -20.0
        ELSE 15.0
      END,
    1
  ) AS workshop_priority_score
FROM `${BQ_PROJECT}.${BQ_DATASET}.raw_accounts` a
LEFT JOIN latest_wau w ON a.account_id = w.account_id
LEFT JOIN account_stack s ON a.account_id = s.account_id
LEFT JOIN `${BQ_PROJECT}.${BQ_DATASET}.raw_eap_readiness` e ON a.account_id = e.account_id
LEFT JOIN `${BQ_PROJECT}.${BQ_DATASET}.raw_sow_conflicts` c ON a.account_id = c.account_id;
