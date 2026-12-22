# Microsoft Fabric Analytics Portfolio Hub

[![CI](https://github.com/kamilsoszka/00_fabric-analytics-hub/actions/workflows/ci.yml/badge.svg)](https://github.com/kamilsoszka/00_fabric-analytics-hub/actions/workflows/ci.yml)
[![Microsoft Fabric](https://img.shields.io/badge/Microsoft_Fabric-Org_App_v2-742774?logo=microsoft&logoColor=white)](#architecture)
[![Power BI](https://img.shields.io/badge/Reports-13_PBIR_Thin_Reports-F2C811?logo=powerbi&logoColor=black)](#report-catalog)
[![Python](https://img.shields.io/badge/Automation-SemPy_%26_REST_API-3776AB?logo=python&logoColor=white)](#automation-notebooks)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A centralized **Microsoft Fabric Org App (`app_analytics_portfolio`)** unifying **13 live PBIR reports** from **11 source workspaces** into one curated analytics portal — with **zero data duplication**, automated cross-workspace thin-report deployment, programmatic **Org App v2 + Audience** provisioning, automated **PNG/PDF gallery export**, native **Git integration**, and **GitHub Actions CI (`Pytest` + `Ruff`)**.

## TL;DR

- **Problem:** Portfolio reports were scattered across 11 separate Fabric workspaces (out of 23 accessible), making it hard for reviewers and stakeholders to explore the full BI suite from a single entry point without duplicating semantic models or manually capturing dozens of screenshots.
- **Solution:** Built a dedicated hub workspace (`00_fabric-analytics-hub`) powered by four Python notebooks using `sempy.fabric` and Fabric/Power BI REST APIs: workspace discovery, cross-workspace PBIR thin-report cloning (`semanticmodelid` rebinding), programmatic Org App v2 + `OrgAppAudience` deployment, and sequential `ExportTo` gallery generation.
- **Result:** **13/13 PBIR reports** synced with **0 errors**, unified `#0F172A` / `#2563EB` navigation across 4 curated sections + external GitHub links, **13/13 PNG/PDF exports** with **0 errors**, full GitHub sync, and automated CI validation.

## Architecture

```mermaid
flowchart LR
    WS[11 Source Workspaces<br/>Semantic Models stay in place] -->|getDefinition format=PBIR| NB2[nb_02_hub_sync<br/>Rebind semanticmodelid]
    NB2 -->|13 thin PBIR reports| HUB[00_fabric-analytics-hub]
    HUB --> NB3[nb_03_build_org_app<br/>OrgApp v2 + OrgAppAudience]
    NB3 --> APP[app_analytics_portfolio<br/>Overview + 4 Sections + Links]
    HUB --> NB4[nb_04_export_gallery<br/>Power BI ExportTo API]
    NB4 --> OUT[portfolio_mosaic.png<br/>portfolio_showcase.pdf]
    HUB <-->|Native Git Integration| GIT[GitHub: main]
    GIT --> CI[GitHub Actions CI:<br/>Pytest + Ruff]
```

## Portfolio Showcase

### Org App (`app_analytics_portfolio`)

![Org App overview and navigation](screenshots/01_org_app_overview.png)

### Automated Gallery Mosaic (`13/13` PBIR reports via `ExportTo`)

![Portfolio mosaic of all 13 reports](screenshots/portfolio_mosaic.png)

Full landscape showcase deck: **[`docs/portfolio_showcase.pdf`](docs/portfolio_showcase.pdf)**

## Key Engineering Decisions

| Decision | Rationale & Rejected Alternatives |
| --- | --- |
| **Central Hub Workspace + thin PBIR reports (`byConnection`)** | Neither Org Apps nor Workspace Apps pull items directly from other workspaces. Thin reports keep every semantic model and ETL pipeline inside its original workspace with **zero data duplication**. *Rejected:* copying semantic models into the hub workspace. |
| **Org App v2 + explicit `OrgAppAudience` via REST API** | Schema `orgAppDefinition/2.0.0` requires a linked `OrgAppAudience` (`orgAppAudienceDefinition/1.0.0`) using flat `elementReferences` (excluding `section` nodes). Automating both makes branding, layout, and links reproducible as code. *Rejected:* manual click-ops app assembly. |
| **Deterministic UUIDv5 element IDs** | Keeps Git diffs clean and updates idempotent across reruns. *Rejected:* random `uuid4()` IDs. |
| **Sequential `ExportTo` PNG + Pillow PDF assembly** | Exports 1 page per report with `429` retry handling, producing both a high-resolution mosaic PNG and a landscape PDF without requiring a Lakehouse or external PDF libraries. *Rejected:* manual screenshots across 13 reports. |

## Report Catalog

| Section | Report in Hub | Source Workspace |
| :--- | :--- | :--- |
| **Executive & Commerce** | `01 - Global Sales Performance` | `01_sales-records-fabric-analytics` |
| **Executive & Commerce** | `02 - Contoso Commerce Executive` | `02_ws_contoso_commerce_shortcut_dev` |
| **Executive & Commerce** | `06 - Commerce Sales` | `06_fabric-commerce-project` |
| **Executive & Commerce** | `07 - Contoso Clean Analytics` | `07_Contoso-Clean-Analytics` |
| **Executive & Commerce** | `09 - Northwind Executive` | `09_Fabric_Northwind_Orchestration` |
| **Executive & Commerce** | `14 - Retail Analytics` | `14_fabric-retail-analytics` |
| **Advanced Analytics & ML** | `16 - BI Analytics PBIR Suite` | [`16_fabric-bi-analytics-pbir`](https://github.com/kamilsoszka/16_fabric-bi-analytics-pbir) |
| **Advanced Analytics & ML** | `03 - NYC Taxi Advanced Analytics` | `03_fabric-nyc-taxi-advanced-analytics` |
| **Advanced Analytics & ML** | `04 - Predictive Maintenance ML` | `04_Predictive-Maintenance-ML-DEV` |
| **Governance & Security** | `15 - Security Posture` | `15_fabric-security-compliance-engine` |
| **Governance & Security** | `01 - Semantic Model Health` | `01_sales-records-fabric-analytics` |
| **Personal Lab** | `05 - Workday Monitor` | `05_power-bi-lab` |
| **Personal Lab** | `05 - Professional Profile` | `05_power-bi-lab` |

## Automation Notebooks

| Notebook | Purpose | Verified Result |
| :--- | :--- | :--- |
| `nb_01_hub_discovery` | Read-only scan across all accessible Fabric workspaces listing reports and semantic models. | 23 workspaces, 17 total reports discovered (13 project reports selected) |
| `nb_02_hub_sync` | Clones 13 PBIR reports into `00_fabric-analytics-hub` rebound via `byConnection` (`semanticmodelid=...`). | **13/13 OK, 0 errors** |
| `nb_03_build_org_app` | Provisions `app_analytics_portfolio` (`orgAppDefinition/2.0.0`) and `Portfolio` audience (`orgAppAudienceDefinition/1.0.0`). | **LRO Succeeded** |
| `nb_04_export_gallery` | Exports all 13 reports via Power BI `ExportTo` API into `portfolio_mosaic.png` and `portfolio_showcase.pdf` (no Lakehouse required). | **13/13 OK, 0 errors** |

## CI/CD

Every `push` and `pull_request` to `main` executes `.github/workflows/ci.yml`:

- **`Ruff`** — Python linting and formatting checks across `tests/`
- **`Pytest` (`tests/test_hub_invariants.py`)** — verifies JSON validity across all thin PBIR reports, confirms `byConnection` `semanticmodelid=` bindings, validates `OrgApp` and `OrgAppAudience` definitions (flat `elementReferences`, valid `parentAppId`), and scans for hardcoded secrets.

## Known limitations

- **Cross-workspace permissions:** Org App manages viewer access cleanly within Fabric, though source semantic models remain governed in their respective workspaces.
- **System/non-report workspaces excluded:** Capacity Metrics, `My workspace`, and SQL/RTI/Graph-only workspaces without Power BI reports are intentionally excluded from the thin-report catalog.
- **Fabric Trial capacity:** Notebooks, Git integration, and Org Apps require active Fabric capacity; all PBIR, OrgApp, and notebook definitions remain safely versioned in GitHub.

## AI-assisted development disclosure

Developed with AI assistance; architecture decisions, Fabric configuration, validation, and final acceptance by the author.

## Skills demonstrated

- Microsoft Fabric Org Apps (`orgAppDefinition/2.0.0`) & `OrgAppAudience` API
- Cross-workspace PBIR thin-report automation (`byConnection` / `semanticmodelid`)
- Python automation (`sempy.fabric`, `FabricRestClient`, `PowerBIRestClient`, LRO polling)
- Power BI `ExportTo` REST API & automated PNG/PDF mosaic generation (Pillow)
- GitHub Actions CI (`Pytest`, `Ruff`) & native Fabric Git integration

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
