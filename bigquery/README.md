# BigQuery Golden View & Telemetry Layer

Parameterized BigQuery Standard SQL templates powering the **Gemini Agent Factory Swarm** (Pod 0 Control Plane, Pod 1 Partner Intelligence, Pod 3 Readiness Eval, and Pod 4 Activation Engine).

## Tables & Views

| Script | Purpose | Key Consumers |
| :--- | :--- | :--- |
| `01_raw_tables.sql` | Staging tables for accounts, WAU/seat time-series, technographics (HG Insights/P2B), EAP readiness (IdP/VPC-SC), SOW conflict registry, partner catalog/TOS, 12-dim eval scores, competitor intel, and workshop attendance | Hub sync & ingestion jobs |
| `02_golden_account_view.sql` | **Unified Account × Stack × Renewal × Readiness × Conflict Golden View** — auto-classifies every account into Activation Motions (EAP / Classic / At-Risk Renewal / NNL), enforces zero OCE/SI/GCC SOW overlap, and computes a 0–100 Workshop Priority Score | Agents `4.1`, `4.2`, `4.3`, `0.1` |
| `03_partner_gap_view.sql` | **Partner Readiness × Competitor Gap × Demand-Weighted Priority View** — ranks every partner by blocked seats/customer demand, 12-dim readiness band, TOS/credential blockers, and competitor parity gap | Agents `1.3`, `2.2`, `4.6`, `0.3` |
| `04_cohort_attribution_view.sql` | **30/60/90-Day Post-Workshop WAU Lift & Token Economics View** — links workshop cohorts to downstream plugin installs, seat activation delta, and A2UI vs. plain-MCP token economics | Agents `4.7`, `1.2`, `0.1` |

## Parameterized Deployment

Replace `${BQ_PROJECT}` and `${BQ_DATASET}` using `envsubst` (keep real project/dataset bindings inside `.gitignore`d `local_private/bq_internal_bindings.yaml`):

```bash
export BQ_PROJECT="your-gcp-project-id"
export BQ_DATASET="gf_swarm_golden"
for f in bigquery/0*.sql; do
  envsubst < "$f" | bq query --use_legacy_sql=false
done
```
