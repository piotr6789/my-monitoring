# Architecture

## Components

| Component | Image | Port (localhost only) | Role |
|---|---|---|---|
| Prometheus | `prom/prometheus` | 9090 | Scrape, store (30 d), evaluate alert rules |
| Grafana | `grafana/grafana` | 3000 | Dashboards and exploration; provisioned and read-only |
| Loki | `grafana/loki` | none (internal) | Log storage, 14-day retention |
| Alloy | `grafana/alloy` | none | Collects container logs from the Docker API and pushes them to Loki |

All four run in one Compose project (`monitoring`) on one Docker network, also named `monitoring`,
which the monitored apps join. Versions are pinned.

## Data flow

**Metrics (pull).** Prometheus reads two folders with file service discovery (refreshed every 30 s):
`prometheus/targets/*.yml` (committed; only the stack itself) and `managed-targets/*.yml`, a bind mount of
`<production folder>/targets` where the App Launcher writes `launcher-<app>.yml` while an app's
Monitoring switch is on. It then scrapes each target's `/metrics` every 15 s. Labels from the target files (`job`,
`app`) are attached to every series; dashboards and rules filter on them, so adding an app never
changes existing queries.

**Logs (push, opt-in).** Alloy lists containers through the Docker socket (mounted read-only) and
keeps only those labelled `monitoring.logs=true`. It tags each stream with `app`
(`monitoring.app`) and `service` (the Compose service name) and pushes it to Loki.

**Visualisation.** Grafana has two provisioned datasources with fixed UIDs (`prometheus`, `loki`)
and a file provider that turns each directory under `grafana/dashboards/` into a folder. The UI
cannot change provisioned dashboards, so git is the source of truth.

**Alerting.** Rules are evaluated by Prometheus and appear on its alert page, in the `ALERTS`
series and in the dashboards ("Firing alerts" tables, the Command center counter). No notification
channel is configured yet: the offers agent already reports its own incidents to Telegram, and
MyInvoices is local-first by design. A channel (Alertmanager to Telegram) is on the roadmap.

## Folders in Grafana

| Folder | Content |
|---|---|
| Platform | *Command center*: every app UP/DOWN, firing alerts, scrape and stack health, logs from all apps |
| MyInvoices | Request rates and latency, KSeF sync, invoices, runtime, Web Vitals |
| Offers Agent | Poller and source health, pipeline, decisions, Claude usage |

## Trust and exposure

- Every published port is bound to `127.0.0.1`; nothing is reachable from the network.
- Alloy needs the Docker socket to discover containers. It is mounted read-only and the container
  only lists containers and reads logs, but a Docker socket is still a powerful handle: the hub is
  meant for a single-user machine, not a shared host.
- Metrics carry counts, states and timestamps; apps are responsible for never exposing content
  (see `ADDING-AN-APP.md`).
- The Grafana admin password comes from the production folder's `.env`, never from the repository.

## Deployment

Merge to `main` triggers `.github/workflows/deploy.yml` on a self-hosted runner: run the tests,
`docker compose up -d --force-recreate --wait` with the production `.env`, then
`scripts/smoke_queries.py`. Containers are recreated because the configuration is bind-mounted and
the components read it at start; the named volumes (metrics, logs, Grafana state) are kept.
