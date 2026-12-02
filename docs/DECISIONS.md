# Decision log

| # | Date | Decision | Why |
|---|---|---|---|
| 1 | 2026-12-02 | A separate repository for the monitoring stack, not a folder in one app | It spans several apps and must be deployable independently; each app keeps only its own exporter and labels |
| 2 | 2026-12-02 | One Grafana, one folder per app, plus a *Platform* folder with a Command center | A single place to look; per-app folders keep dashboards independent |
| 3 | 2026-12-02 | Apps join a shared Docker network named `monitoring`, declared **not external** in every project | Whoever starts first creates it; no deploy order, no manual step, and an app still starts when the hub is absent (verified with two Compose projects) |
| 4 | 2026-12-02 | Prometheus file service discovery (`prometheus/targets/*.yml`) instead of a growing `prometheus.yml` | Adding an app is one new file, no edit of shared configuration |
| 5 | 2026-12-02 | Logs are opt-in through Docker labels (`monitoring.logs`, `monitoring.app`) | Alloy never needs to change when an app is added, and only chosen containers' logs are collected |
| 6 | 2026-12-02 | Dashboards and rules live in this repository, not in the apps | The hub mounts them at deploy time; keeping them next to the stack avoids cross-repository mounts. Cost: an app's metric rename must be followed by a dashboard change here (caught by the post-deploy smoke test) |
| 7 | 2026-12-02 | Post-deploy smoke test sends every expression to the live Prometheus | The old per-app test needed the app's code; this one needs only the running stack and covers all apps |
| 8 | 2026-12-02 | No Alertmanager yet | The offers agent alerts on Telegram itself and MyInvoices is local-first; alerts are visible in Prometheus and Grafana. Revisit when an app has no channel of its own |
| 9 | 2026-12-02 | Fresh volumes when moving from the MyInvoices-owned stack | Only a few days of metrics existed; reusing differently named volumes would tie the hub to the old project name |
| 11 | 2026-12-02 | App scrape targets are written by the App Launcher while Monitoring is on (folder in the production folder, mounted as `managed-targets`), no longer committed | A committed target is scraped while its app is switched off, so every `AppDown` rule fired for an app the owner stopped on purpose. Keeping the folder outside the repository means redeploys do not lose it; only files with the `launcher-` prefix are managed. Supersedes the "one committed file per app" part of 4 |
| 10 | 2026-12-02 | Grafana password required (no default) and read from the production folder | A default password in a compose file is a standing vulnerability |
| 12 | 2026-12-02 | The self-hosted runner only ever runs merged `main`: `deploy.yml` is limited to `refs/heads/main`, `tests/test_workflow_safety.py` fails the build if a workflow using the runner gets a `pull_request`-like trigger, and `scripts/harden_repo.py` applies the GitHub settings right after the repository goes public | A public repository lets strangers open pull requests; code from them must never run on the owner's PC. Most of these settings are refused while the repository is private on a free plan, hence "right after" |
