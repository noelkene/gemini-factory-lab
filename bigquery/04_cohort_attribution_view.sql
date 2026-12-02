-- 04_cohort_attribution_view.sql
-- Tracks 30 / 60 / 90-Day Post-Workshop WAU Lift, Plugin Adoption, and Token ROI.
-- Consumed by Agent 4.7 (Cohort Telemetry Auditor), Agent 0.1 (Director), and Marc Reporting.

CREATE OR REPLACE VIEW `${BQ_PROJECT}.${BQ_DATASET}.v_workshop_cohort_attribution` AS
WITH baseline_and_post AS (
  SELECT
    w.workshop_id,
    w.workshop_date,
    w.phase,
    w.region,
    w.account_id,
    w.bundle_name,
    w.used_mock_mcp,
    w.used_a2ui_workbench,
    w.switched_on_date,
    DATE_DIFF(w.switched_on_date, w.workshop_date, DAY) AS days_to_switch_on,

    -- Pre-workshop 7-day baseline WAU
    AVG(CASE WHEN ts.snapshot_date BETWEEN DATE_SUB(w.workshop_date, INTERVAL 7 DAY) AND w.workshop_date
             THEN ts.wau END) AS baseline_wau,
    -- Day 30 post-workshop WAU
    AVG(CASE WHEN ts.snapshot_date BETWEEN DATE_ADD(w.workshop_date, INTERVAL 25 DAY) AND DATE_ADD(w.workshop_date, INTERVAL 35 DAY)
             THEN ts.wau END) AS day30_wau,
    -- Day 60 post-workshop WAU
    AVG(CASE WHEN ts.snapshot_date BETWEEN DATE_ADD(w.workshop_date, INTERVAL 55 DAY) AND DATE_ADD(w.workshop_date, INTERVAL 65 DAY)
             THEN ts.wau END) AS day60_wau,
    -- Day 90 post-workshop WAU
    AVG(CASE WHEN ts.snapshot_date BETWEEN DATE_ADD(w.workshop_date, INTERVAL 85 DAY) AND DATE_ADD(w.workshop_date, INTERVAL 95 DAY)
             THEN ts.wau END) AS day90_wau,
    MAX(CASE WHEN ts.snapshot_date >= w.workshop_date THEN ts.plugins_installed_count END) AS post_plugins_installed
  FROM `${BQ_PROJECT}.${BQ_DATASET}.raw_workshop_events` w
  LEFT JOIN `${BQ_PROJECT}.${BQ_DATASET}.raw_seat_wau_timeseries` ts
    ON w.account_id = ts.account_id
  GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
)
SELECT
  b.*,
  a.account_name,
  a.vertical,
  a.contracted_seats,
  a.renewal_arr_usd,
  ROUND(SAFE_DIVIDE(b.day30_wau - b.baseline_wau, NULLIF(b.baseline_wau, 0)) * 100.0, 1) AS day30_wau_lift_pct,
  ROUND(SAFE_DIVIDE(b.day90_wau - b.baseline_wau, NULLIF(b.baseline_wau, 0)) * 100.0, 1) AS day90_wau_lift_pct,
  CASE
    WHEN SAFE_DIVIDE(b.day30_wau - b.baseline_wau, NULLIF(b.baseline_wau, 0)) >= 0.20 THEN 'HIT_20PCT_LIFT_TARGET'
    WHEN b.day30_wau IS NULL THEN 'MEASURING_IN_PROGRESS'
    ELSE 'NEEDS_SECONDARY_WORKFLOW_PLAY'
  END AS activation_health_status
FROM baseline_and_post b
LEFT JOIN `${BQ_PROJECT}.${BQ_DATASET}.raw_accounts` a
  ON b.account_id = a.account_id;
