# Adding an app to the hub

An app needs no hub code and the hub needs no app code. There are four steps; the first two live in
the app's repository, the last two here.

## 1. Expose metrics (in the app)

Serve Prometheus text format on an HTTP port inside the Docker network. Two shapes exist so far:

- **The app is a web service:** add `/metrics` (MyInvoices uses `prometheus-client` with FastAPI).
- **The app has no HTTP server:** run a tiny exporter container that reads the app's state at scrape
  time (the offers agent does this against its SQLite database, read-only, in a separate process, so
  it needs no hooks in the app and survives its restarts).

Expose **counts, states and timestamps only**. Never titles, names, amounts or identifiers: they
would end up in a time-series database with a 30-day retention.

## 2. Join the network and opt in to logs (in the app's `docker-compose.yml`)

```yaml
services:
  app:
    labels:
      monitoring.logs: "true"        # ship this container's logs to Loki
      monitoring.app: my-app         # value of the `app` label in Grafana
    networks:
      default:
      monitoring:
        aliases: [my-app]            # unique name Prometheus uses to reach it

networks:
  monitoring:
    name: monitoring                 # same fixed name in every project
```

Declaring the network with a fixed `name` (not `external`) is deliberate: whichever project starts
first creates it and the others attach, so no deploy order or manual `docker network create` is
needed, and an app keeps starting when the hub is not installed.

## 3. Register the target (in the App Launcher catalog)

Targets are not committed here: an app that is switched off on purpose would be scraped and reported
as down. The App Launcher registers the target only while the app's Monitoring switch is on. In its
catalog (`catalog/apps.default.json`) give the app:

```json
"metrics": { "address": "my-app:8000", "job": "my-app", "app": "my-app" }
```

The launcher then writes `<production folder>/targets/launcher-my-app.yml`:

```yaml
- targets: ["my-app:8000"]
  labels:
    job: my-app
    app: my-app
```

Prometheus picks the file up within 30 seconds. Without the launcher you can write such a file
by hand into the same folder (any name not starting with `launcher-`; the launcher never touches
those). A non-default metrics path needs the label `__metrics_path__: /custom`, which the launcher
does not write yet, so give such an app a `/metrics` route. `job` and `app` are required (checked by the tests); every dashboard
and alert rule filters on them.

## 4. Add a dashboard and, if useful, alert rules (here)

- Dashboard: `grafana/dashboards/<App name>/<file>.json`. Each directory becomes a Grafana folder.
  Use the datasource UIDs `prometheus` and `loki`, give the dashboard a unique `uid`, and keep
  `editable: false`; edit the JSON (or export from a scratch Grafana) rather than the live UI.
- Alerts: `prometheus/rules/my-app.yml`. Every rule needs a `severity` label
  (`critical` / `warning` / `info`) and a `summary` annotation. Name rules uniquely.

Open a pull request. CI validates the files; after the merge the deploy recreates the stack and
`scripts/smoke_queries.py` runs every new query against the live Prometheus.

## Checklist

- [ ] Metrics reachable from the `monitoring` network, counts and states only
- [ ] Compose: network + alias, `monitoring.*` labels
- [ ] `metrics` entry (address, `job`, `app`) in the App Launcher catalog
- [ ] Dashboard in its own folder, rules with severity and summary
- [ ] After deploy: *Command center* shows the app as UP and the smoke test passes
