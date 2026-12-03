# my-monitoring

**A central observability hub for my self-hosted apps: one Prometheus, one Loki and one Grafana, defined entirely as code, with a two-file convention for plugging in a new app.**

Every app I run at home (an invoicing tool, a job-offer agent, whatever comes next) exposes its
state the same way and shows up in the same place: metrics, logs, alert rules and a dashboard per
app, plus a "Command center" that answers the first question every time: *is everything alive?*
Nothing leaves the machine and nothing is configured by clicking: the whole stack, including every
dashboard, is reviewed, tested and deployed from this repository.

[![CI](https://github.com/piotr6789/my-monitoring/actions/workflows/ci.yml/badge.svg)](https://github.com/piotr6789/my-monitoring/actions/workflows/ci.yml)
![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-F46800?logo=grafana&logoColor=white)
![Loki](https://img.shields.io/badge/Loki-F5A800)
![Docker](https://img.shields.io/badge/docker-compose-2496ED?logo=docker&logoColor=white)
![Status](https://img.shields.io/badge/status-running-brightgreen)

---

## Why this project exists

My first app shipped with its own little monitoring stack. When the second one arrived the options
were to copy that stack (two Grafanas, two Prometheuses, two places to look) or to pull it out and
share it. This repository is the second option, and the reason it is a separate project rather than
a folder in one of the apps: **monitoring outlives and spans the things it watches.** It can be
redeployed without touching an app, and an app can be rebuilt without losing its history.

Design goals:

1. **One pane of glass.** One Grafana, one folder per app, one overview for everything.
2. **Adding an app is cheap and local.** The app declares what it exposes; the hub needs one small
   file, not a redesign. No app code lives here and no hub code lives in an app.
3. **Observability as code.** Dashboards, datasources, alert rules and scrape targets are files in
   git. CI validates them, deploy ships them, and a post-deploy check runs every dashboard and alert
   query against the live Prometheus, so a typo in a panel fails the pipeline instead of showing
   "No data" a week later.
4. **Private by construction.** Everything is bound to `localhost`, logs and metrics stay on the
   machine, and apps expose counts and states, never content.

## Architecture

```mermaid
flowchart LR
  subgraph apps["Apps (own repositories, own Compose projects)"]
    A["MyInvoices<br/>/metrics (FastAPI)"]
    B["Offers agent<br/>metrics exporter (SQLite)"]
    C["next app ..."]
  end
  subgraph hub["my-monitoring (this repo)"]
    P[Prometheus<br/>scrape + alert rules]
    AL[Alloy<br/>Docker log collector]
    L[Loki]
    G[Grafana<br/>dashboards as code]
  end
  A -- "scraped over the<br/>shared `monitoring` network" --> P
  B --> P
  C -.-> P
  A -. "container logs<br/>(opt-in labels)" .-> AL
  B -.-> AL
  AL --> L
  P --> G
  L --> G
```

| Component | Role |
|---|---|
| **Prometheus** | Scrapes every registered app every 15 s, evaluates alert rules, keeps 30 days |
| **Loki + Alloy** | Alloy reads the logs of containers that opt in with two labels and ships them to Loki |
| **Grafana** | Provisioned datasources and dashboards (one folder per app, plus *Platform*); read-only UI |
| **`monitoring` network** | The only thing apps and hub share. Every project declares it with the same fixed name, so whoever starts first creates it |

### How an app plugs in

Three small conventions, none of them requires editing hub configuration files:

1. **Join the network:** the app's container joins the `monitoring` network under a unique alias.
2. **Register the metrics:** add the app to the App Launcher catalog (`metrics`: alias:port, `job`,
   `app`). The launcher writes the target file while the app's Monitoring switch is on and removes it
   when it is off, so a switched-off app is never reported as down. Prometheus reloads within 30 seconds.
   Without the launcher, drop a `*.yml` file into the production folder's `targets/` by hand.
3. **Opt in to logs:** two Docker labels on the app's containers: `monitoring.logs=true` and
   `monitoring.app=<name>`.

Then add a dashboard JSON under `grafana/dashboards/<App name>/` and, optionally, alert rules under
`prometheus/rules/`. Step by step in [`docs/ADDING-AN-APP.md`](docs/ADDING-AN-APP.md).

## Registered apps

| App | Metrics | Dashboard | Alerts |
|---|---|---|---|
| **MyInvoices**, private invoicing and tax overview for a Polish B2B contractor | FastAPI `/metrics`: HTTP, KSeF sync state, invoices, Web Vitals | request rates and latency, sync health, invoices by state, runtime, browser performance | app down, stale KSeF sync, failing sync, rejected invoice, 5xx rate, slow requests |
| **Offers agent**, 24/7 job-offer pipeline delivering to Telegram | Read-only exporter on its SQLite database: poller, sources, pipeline, decisions, Claude spend | poller and source health, pipeline throughput, owner decisions, Claude calls and cost | exporter down, poller stalled, source failing, cycles failing |
| **MyPortfolio**, private stock-portfolio tracker built from broker statement exports | FastAPI `/metrics`: HTTP, state gauges (price freshness, refresh failures and reasons, provider daily budget, import issues, backups), browser Web Vitals | overview, prices and providers, traffic, Web Vitals per page, runtime, logs | app down, stale prices, failing refresh, provider budget, backup stale or failing, 5xx, slow requests |
| **Monitoring stack** itself | Prometheus, Loki and Grafana self-metrics | *Command center*: every app up or down, firing alerts, scrape health, logs from all apps | component down, rule evaluation failing |

## Engineering practices

- **Everything is a file.** Compose, Prometheus, Loki, Alloy, Grafana provisioning, dashboards,
  rules and targets. The Grafana UI is read-only (`allowUiUpdates: false`), so the repository is
  the single source of truth.
- **Tested configuration.** `pytest` checks that every YAML and dashboard parses, panel ids and
  dashboard UIDs are unique, datasources exist, every target has `job` and `app` labels, alert names
  are unique and carry a severity, images are pinned, and every published port is bound to
  `127.0.0.1`. CI also runs `promtool` and `docker compose config`.
- **Query smoke test after every deploy.** `scripts/smoke_queries.py` sends each dashboard and rule
  expression to the live Prometheus and fails the pipeline when one is rejected (empty results are
  reported, not failed, since many series only appear once something happens).
- **Continuous deployment with a gate.** Merging to `main` runs the tests, recreates the containers
  (data volumes are kept) and runs the smoke test, on a self-hosted runner that only connects out
  to GitHub; no inbound port is opened and the workflow never runs for pull requests.
- **Secrets stay out of git.** The Grafana password lives in a production folder outside the
  repository and is required by Compose (no default).
- **Pinned versions** of every image, so a deploy never changes behaviour by accident.

## Repository layout

```
docker-compose.yml          the stack (Prometheus, Loki, Alloy, Grafana) and the shared network
prometheus/
  prometheus.yml            one file_sd scrape job for all apps
  targets/                  committed targets: only the stack itself (always running)
  (MONITORING_HOME)/targets launcher-managed targets, one file per monitored app (not in git)
  rules/<app>.yml           alert rules
loki/loki.yml               log storage and 14-day retention
alloy/config.alloy          log collection by Docker label
grafana/
  provisioning/             datasources and the dashboard provider
  dashboards/<Folder>/      dashboards as JSON; one Grafana folder per directory
scripts/smoke_queries.py    post-deploy check of every dashboard and rule query
tests/                      configuration tests
docs/                       architecture, adding an app, setup, decisions, roadmap
```

## Running it

Production is started by the deploy workflow. To run it by hand on a machine with Docker:

```powershell
$env:GRAFANA_ADMIN_PASSWORD = "choose-one"
docker compose up -d --wait
# Grafana     http://localhost:3000   (user: admin)
# Prometheus  http://localhost:9090
```

The apps register themselves through the network and the target files, so a hub without apps
simply shows the monitoring stack's own health. Setup on a new machine, including the runner:
[`docs/SETUP.md`](docs/SETUP.md).

## Documentation

| Document | What it holds |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Components, data flow, conventions and their reasons |
| [`docs/ADDING-AN-APP.md`](docs/ADDING-AN-APP.md) | The checklist for plugging in a new app |
| [`docs/SETUP.md`](docs/SETUP.md) | Machine setup, production folder, deploy runner |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | Decision log with reasons |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | What is done and what is next |

## License

[MIT](LICENSE).
