# Setup on a machine

## Prerequisites

Docker (Compose v2), Python 3.12 (for the tests and the smoke check), `gh` for GitHub.

## 1. Production folder

A folder outside the repository, e.g. `C:\projekty\my-monitoring-prod`, holding only `.env`
(see `.env.example`):

```
GRAFANA_ADMIN_PASSWORD=<your password>
```

Set its path as the repository variable that the deploy workflow reads:
`gh variable set MONITORING_HOME --body "C:/projekty/my-monitoring-prod"`.

## 2. Deploy runner

The workflow runs on a self-hosted GitHub Actions runner on the PC (label `my-monitoring`): it only
connects out to GitHub. Register it with a token from
`gh api -X POST repos/piotr6789/my-monitoring/actions/runners/registration-token`, label
`my-monitoring` (plus the default `self-hosted`, `Windows`, `X64`), and start it at sign-in.

## 3. Manual run

```powershell
docker compose --env-file C:\projekty\my-monitoring-prod\.env up -d --wait
.\.venv\Scripts\python scripts\smoke_queries.py
```

## Moving from an app-owned monitoring stack

Stop the old Prometheus, Grafana, Loki and Alloy containers first: the hub binds the same
localhost ports (3000, 9090). Their data volumes are not reused; history starts fresh in the hub.
Then make the app join the `monitoring` network (`docs/ADDING-AN-APP.md`).

## Publishing the repository

Right after switching the visibility to public run `.\.venv\Scripts\python scripts\harden_repo.py`:
approval for every outside contributor's workflow, read-only default token, secret scanning with
push protection, Dependabot alerts and a `protect-main` ruleset (pull request required, no
force-push). The self-hosted runner must never run pull request code: `tests/test_workflow_safety.py`
fails the build if a workflow using it gets a `pull_request`-like trigger, and `deploy.yml` is
limited to `main`. Keep the runner under a normal (non-admin) Windows account.
