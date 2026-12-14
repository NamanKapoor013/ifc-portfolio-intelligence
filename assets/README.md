# IFC Portfolio Intelligence

**Team:** ANJS Consulting Solution <br>
**Members:** Simon Tolkin, Jason Xi, Arjun Patil, Naman Kapoor<br>
**Challenge:** Accenture × Databricks Forward Deployed: Agentic Innovation Challenge

## 1. What this is

A decision-support solution for the IFC CFO Office. Business users ask portfolio questions in plain language and get answers with the evidence behind them. It addresses three problems named in the brief:

| Problem | How the solution handles it |
|---|---|
| Different teams report different figures for the same measure | Every headline figure and ranking is defined once, in a Unity Catalog function. The dashboard and the agent both call it. |
| Answers can't be traced to their source | Each answer shows the tools called, the SQL or function used, and the data returned. |
| No signal for when a person should check an answer | Code checks every figure against tool output and sets a "Needs human review" flag. |

**Design principle:** every fact a Board member reads comes from a tool, never from the language model. The model plans the steps and writes the answer. SQL does the arithmetic.

## 2. Architecture

See `assets/architecture_diagram_agentic_solution.png`.

| Layer | Component | Responsibility |
|---|---|---|
| Interface | Databricks App (Streamlit) | CFO Dashboard, Client Assessment, Portfolio Explorer and the IFC Intelligence chat |
| Agentic AI | Custom tool-calling agent (GPT OSS 120B on Model Serving) | Chooses tools, combines evidence, writes the answer |
| | Genie agent | Turns ad hoc portfolio questions into SQL, using the agreed definitions |
| | Governed SQL functions | Fixed calculations: KPIs, client evidence, rankings, industry summary |
| | External research tool | Industry-level news search. Only a fixed list of queries can be sent, so no client names or portfolio figures leave the workspace. Results are dated, tiered by source and logged. |
| | Automated checks | Match each figure in an answer to tool output, and set the review flag |
| Governed logic | Unity Catalog functions in `workspace.ifc_agent` | One definition of each figure |
| Data | `ifc_raw` → `ifc_clean` → `ifc_gold` | Raw files, cleaned tables, joined portfolio table |

Two request paths:

- **Dashboard:** App → governed functions → gold table. No AI is involved.
- **Chat:** App → agent → tools → automated checks → answer with evidence.

## 3. Where everything is

```
Shared/ANJS Consulting Solution/
├─ README.md
├─ 00_setup/00_config/            config (names and constants), grant_access
├─ 01_data/01_load_and_prepare/   load_raw, clean_projects, build_integrated
├─ 02_agent/
│   ├─ 02_agent_capabilities/     capabilities (the governed SQL functions)
│   └─ 03_build_agent             the agent as a notebook, with test questions and traces
├─ 03_demo/                       the app source: app.py, dashboard_data.py, agent_backend.py, app.yaml, requirements.txt
├─ 04_answers/ws1, ws2, ws3       answers with the SQL behind each
└─ assets/                        architecture diagram
```

_Update this tree if any item sits elsewhere._

| Data object | Contents |
|---|---|
| `workspace.ifc_raw.raw_files` (volume) | The two source CSV files and the data dictionary, unchanged |
| `workspace.ifc_clean.projects` | 5,000 projects with typed columns, standardised regions and `dq_` flag columns |
| `workspace.ifc_gold.portfolio_integrated` | Projects joined to monitoring data, one row per project |
| `workspace.ifc_agent.*` (functions) | `get_portfolio_kpis`, `client_evidence`, `get_client_profile`, `get_client_projects`, `rank_clients_for_review`, `rank_clients_to_back`, `get_industry_summary` |
| `workspace.ifc_agent.research_log` | Audit trail of every external article retrieved |

## 4. Business definitions

All amounts are USD millions. The reference date is 2026-06-30, the latest As of Date in the data.

| Term | Definition |
|---|---|
| Last 5 years | Board approval date on or after 2021-07-01 |
| Committed | Has a signed date and is not Dropped |
| Board-approved investment | Approved amount on Active and Closed projects with an approval date. Pending amounts are proposals and are excluded. |
| Disbursed capital | Disbursed amount on Active projects |
| Undisbursed capital (proxy) | Approved minus disbursed on Active, signed projects. A proxy, not a legal commitment. Projects whose approved total differs from their product amounts by more than USD 1M are excluded. |
| Capital requiring attention | Disbursed amount on Active projects that are Past Due or on the Watchlist |
| Expected credit loss | 60% of the disbursed amount on Past Due projects, as set in the brief |
| Clients to reduce or review | Ranked by Active Past Due disbursed, then Watchlist disbursed, then highest risk rating |
| Clients to continue with | At least 5 Active projects, none Past Due or on the Watchlist. Ranked by lowest maximum risk rating, then active disbursed. |

These are the team's case-specific choices. Each is implemented in one function and can be changed there.

## 5. Data-quality findings

| Finding | Effect | Handling |
|---|---|---|
| Project numbers repeat (1,441 duplicates in the project file) | Joining on project number gives 6,477 rows instead of 3,768 and inflates totals | Tables are joined on project URL, which is unique |
| Monitoring covers 3,768 projects | These are all projects except the 1,232 Dropped ones | Left join, with a `has_monitoring_record` column |
| Two regions appear under two names each | Regional totals would be split | "Latin America" and "Middle East" merged into the full region names. The original value is kept in `region_original`. |
| 5 projects in Canada, tagged North America | Unexpected for an emerging-markets investor | Kept and flagged (`dq_unexpected_region`) |
| 37 projects signed before their approval date | Timeline averages would be distorted | Flagged and excluded from duration averages |
| 146 projects where the approved total differs from the product amounts by more than USD 1M | Product-mix and undisbursed figures are affected | Flagged (`dq_total_mismatch`) and excluded from the undisbursed proxy |
| Country code "NA" (Namibia, 21 projects) | Some tools read "NA" as a blank | Kept as a valid code |
| 607 records have an As of Date before 2026-06-30 | Those records were not refreshed at the latest reporting date | Included in totals and reported as a data-freshness note |

Nothing is deleted. Problem rows carry flag columns, and answers mention them.

## 6. How to deploy

Run in this order. Each step is one notebook.

1. `00_setup/00_config/config`: sets names and creates the schemas.
2. Upload the two CSV files and the data dictionary to the `workspace.ifc_raw.raw_files` volume.
3. `01_data/01_load_and_prepare/load_raw`: expect 5,000 and 3,768 rows.
4. `clean_projects`, then `build_integrated`: expect 5,000 rows, 3,768 with monitoring data.
5. `02_agent/02_agent_capabilities/capabilities`: creates the governed functions.
6. Create the Genie agent on `ifc_clean.projects` and `ifc_gold.portfolio_integrated`, and paste in the business definitions from section 4.
7. Deploy the app from `03_demo/`. Its resources are the SQL Warehouse, the Genie agent and the model serving endpoint.
8. Grant the app access to the `workspace.ifc_agent` and `workspace.ifc_gold` schemas (see `00_setup/00_config/grant_access`).

## 7. How to operate and maintain

| Task | What to do |
|---|---|
| Change a business definition or ranking rule | Edit the function in `capabilities` and rerun the cell. The dashboard and the agent pick it up. Re-apply the grants afterwards, because replacing a function resets its permissions. |
| Load new data | Replace the files in the volume and rerun the three `01_data` notebooks |
| Change the agent's rules | Edit `SYSTEM` in `agent_backend.py` and redeploy the app |
| Change the trusted source list for research | Edit `TRUSTED` in `agent_backend.py` |
| Investigate an answer | Open "Supporting evidence and SQL" under the answer in the app, or run the same question in `03_build_agent` and open its MLflow trace |
| The dashboard shows "Unavailable" | Open "Definitions, data quality and evidence" on the dashboard for the query error. It is usually a missing permission. |

## 8. Limitations

- **The number check is a heuristic.** It catches figures that appear in no tool output. It does not catch a real figure attached to the wrong client, or whole numbers under 100. It reduces the risk of invented figures and does not replace human review.
- **The language model can still misread or misword evidence.** That is why all client recommendations are flagged for human review.
- **External research is thin.** A free news search returns limited sector-level material. When nothing relevant is found, the agent says so.
- **Genie answers ad hoc questions with freshly written SQL.** Scope can vary between phrasings. Figures the Board sees repeatedly are therefore served by fixed functions, not Genie.
- **The data is synthetic** and the definitions are case-specific. They would need sign-off from the CFO Office before real use.
- **Databricks Free Edition** limits app running time and compute.

## 9. From pilot to scale

| Step | Change |
|---|---|
| Definitions | Have the CFO Office approve each definition in section 4, then manage changes through version control |
| Data | Replace the file upload with scheduled ingestion, and run the data-quality checks as pipeline expectations |
| Evaluation | Use the 30 Workstream 1 questions as a regression test set, and run it after every change |
| Research | Replace the public news search with licensed research sources |
| Access | Add user-level permissions, so each user sees only the clients they are entitled to |
| Monitoring | Turn on MLflow tracing for the deployed app, and review flagged answers regularly |
