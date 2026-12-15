# IFC Portfolio Intelligence

**Agentic AI for investment portfolio monitoring, financial risk analytics and explainable decision support.**

A team-built proof of concept developed at Rotman School of Management for the **Accenture × Databricks Forward Deployed: Agentic Innovation Challenge**. Designed around a case scenario for the IFC CFO Office; not an official IFC product or production deployment.

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Databricks](https://img.shields.io/badge/Databricks-FF3621?logo=databricks&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-2563EB)
![Agentic AI](https://img.shields.io/badge/Agentic%20AI-GPT--OSS%20120B-16835D)

## Product demo

[![CFO Office Dashboard — click to open the project demo](assets/screenshots/cfo-dashboard.png)](03_demo/project-demo.mp4)

**[Watch or download the full team walkthrough (2:57)](03_demo/project-demo.mp4)**

*All application screenshots and financial figures shown here use the synthetic challenge dataset. The video is a team presentation, not an official IFC product demonstration.*

## Overview

Investment teams need consistent portfolio metrics, traceable evidence and a clear indication of when an AI-generated recommendation requires human review. This project combines a Streamlit application, governed SQL functions and a tool-calling AI agent to address these needs.

### Case dataset findings

| Metric | Finding |
|---|---:|
| Synthetic investment projects | 5,000 |
| Projects with monitoring records | 3,768 |
| Approved-total vs product-amount discrepancies exceeding USD 1M | 146 |
| Records older than the latest reporting date | 607 |

These are findings documented by the team using the synthetic challenge dataset, not real IFC portfolio results or measured production impact.

## Solution

- **CFO Dashboard:** consistent portfolio metrics from governed SQL functions.
- **Client Assessment:** client risk profiles and underlying evidence.
- **Portfolio Explorer:** portfolio analysis and filtering.
- **IFC Intelligence:** natural-language questions using Genie and a custom GPT-OSS 120B tool-calling agent, with supporting SQL evidence and human-review flags.

The core design principle is to use SQL for financial arithmetic and the language model for planning and communicating answers. Automated checks compare numbers with tool outputs; they are heuristic, not a guarantee of correctness.

## Application walkthrough

### CFO Office Dashboard

Executive portfolio metrics, ranked client relationships and industry-level disbursement analysis.

<details>
<summary>View industry performance and additional ranked relationships</summary>

![Industry performance](assets/screenshots/industry-performance.png)

</details>

### Client Assessment

Client-level overview with project counts and performance indicators, backed by governed client evidence functions.

![Client Assessment](assets/screenshots/client-assessment.png)

### Portfolio Explorer

Filter and inspect project records by region, country, industry, status and risk rating. The visible preview is capped at 2,000 rows and is not the total portfolio.

![Portfolio Explorer](assets/screenshots/portfolio-explorer.png)

### IFC Intelligence — AI assistant

Ask contextual portfolio questions using natural language.

![AI assistant interface](assets/screenshots/ai-assistant.png)

Example response: active projects flagged for attention, with disbursement values, risk ratings and performance status. Recommendations require human validation.

![AI response with project-level results](assets/screenshots/ai-response.png)

## Architecture

```mermaid
flowchart TD
    A[Source CSVs] --> B[Cleaned and integrated tables]
    B --> C[Unity Catalog governed SQL functions]
    C --> D[Streamlit dashboard]
    C --> E[Tool-calling agent]
    B --> F[Databricks Genie]
    F --> E
    G[Restricted industry news research] --> E
    E --> H[Evidence checks and human review flag]
    H --> I[Streamlit AI assistant]
```

[Original team architecture diagram](assets/architecture_diagram_agentic_solution.png) · [Original technical documentation](assets/README.md)

## Technology

Databricks Apps, Streamlit, Python, SQL, Spark, Unity Catalog, Genie, Databricks Model Serving, GPT-OSS 120B, LangChain and MLflow.

## Repository layout

| Path | Contents |
|---|---|
| `app/` | Original Streamlit application, backend, diagnostics and deployment configuration |
| `00_setup/` | Workspace setup and permission notebook |
| `01_data/` | Data ingestion, cleaning and integration |
| `02_agent/` | Governed functions and original agent notebook versions |
| `04_answers/` | Analysis for the three challenge workstreams |
| `assets/` | Original architecture, technical documentation and application screenshots |
| `03_demo/` | Team walkthrough video and viewing notes |

## Reproducing the project

This is a Databricks-dependent source-code portfolio, not a standalone locally runnable application. The original CSVs, data dictionary, deployed Genie configuration and warehouse are not included. A live deployment has not been tested from this export.

1. Import the notebook directories into `/Shared/ANJS Consulting Solution` in your authorized Databricks workspace (the original `%run` references use that path).
2. Run `00_setup/00_config/config.py`, supply authorized source CSVs and follow the data preparation order in the original technical documentation.
3. Review and run the governed SQL functions notebook, using your own authorized app principal where required.
4. Create and configure a Genie space and substitute your own Genie ID in both agent notebooks.
5. Deploy the `app/` directory as a Databricks App, with SQL warehouse, Genie and model resources matching `app/app.yaml`.
6. Configure only the minimum permissions needed. Do not run the original broad grant statements without reviewing and adapting them to your environment.

See [publication notes](PUBLICATION_NOTES.md) for the exact redactions and limitations. No algorithm, calculation, UI logic or application source code was rewritten.

## Team — ANJS Consulting Solution

- Simon Tolkin
- Jason Xi
- Arjun Patil
- Naman Kapoor

This is a collaborative project. The original documentation credits all four members. GitHub profile links can be added once confirmed by each teammate.

## Limitations and responsible use

The data and business definitions are case-specific. Numeric checks do not verify every contextual claim, external research is limited, and recommendations need human validation. This project is not investment advice or a production risk system. Public sharing is subject to team consent and challenge material permissions; no third-party rights or open-source license are asserted here.
