# IFC Portfolio Intelligence

**Agentic AI for investment portfolio monitoring, financial risk analytics and explainable decision support.**

A team-built proof of concept developed at Rotman School of Management for the **Accenture × Databricks Forward Deployed: Agentic Innovation Challenge**. Designed around a case scenario for the IFC CFO Office; not an official IFC product or production deployment.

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
| `assets/` | Original architecture and technical documentation |
| `03_demo/` | Demo availability note |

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
