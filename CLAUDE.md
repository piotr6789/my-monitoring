# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project in one paragraph

The central observability hub for the owner's self-hosted apps (`my-invoices`,
`my-offers-agent-ai`, more later): one Prometheus, Loki + Alloy and Grafana, all defined as code.
Apps join the shared Docker network `monitoring`, register a scrape target file and opt in to log
collection by labels; the hub holds their dashboards and alert rules. Runs 24/7 in Docker on the
owner's PC, redeployed on every merge to `main`. Details: `README.md`, `docs/ARCHITECTURE.md`.

## Commands

```powershell
.\.venv\Scripts\python -m pip install -e ".[dev]"      # install (venv in .venv)
.\.venv\Scripts\python -m pytest -q                    # configuration tests
.\.venv\Scripts\python -m ruff check .
docker compose --env-file C:\projekty\my-monitoring-prod\.env up -d --wait   # run by hand
.\.venv\Scripts\python scripts\smoke_queries.py        # every dashboard/rule query vs. live Prometheus
```

## Where to look

| Path | What it holds |
|---|---|
| `docker-compose.yml` | The four services and the shared `monitoring` network |
| `prometheus/targets/<app>.yml` | One scrape target file per app (`job` and `app` labels required) |
| `prometheus/rules/<app>.yml` | Alert rules (every rule: `severity` label, `summary` annotation) |
| `alloy/config.alloy` | Log collection by the labels `monitoring.logs` / `monitoring.app` |
| `grafana/dashboards/<Folder>/` | Dashboards as JSON; one directory is one Grafana folder |
| `docs/ADDING-AN-APP.md` | The checklist for plugging in a new app |
| `docs/DECISIONS.md` | Decision log: check before re-proposing an alternative |

Keep the docs current: when a decision is made or an app is added, update the relevant doc in the
same PR.

## Rules

- **Dashboards and rules are code.** Never edit them in the Grafana UI (it is read-only); change the
  JSON/YAML here. Dashboard UIDs and datasource UIDs (`prometheus`, `loki`) are stable.
- **Metrics carry counts, states and timestamps only**, never content (titles, names, amounts).
- **Secrets** (`GRAFANA_ADMIN_PASSWORD`) live only in the production folder `.env`
  (`C:\projekty\my-monitoring-prod`, repository variable `MONITORING_HOME`). Never commit them,
  never print them, never ask the owner to paste them into chat.
- **Every published port stays on `127.0.0.1`**; images stay pinned (both are tested).
- **Merging to `main` deploys** (recreates the containers, so Grafana is unavailable for a few
  seconds): only merge what passed CI; check the run with `gh run list --workflow Deploy`.
- A change to an app's metric names needs the matching dashboard/rule change here;
  `scripts/smoke_queries.py` after deploy catches what was missed.

## Git workflow

- All work goes through a feature branch + PR, which Claude creates, merges (merge commit, not
  squash) and pushes, once CI is green. Standing authorization of the owner (2026-12-02).
- Branch names: `feat/...`, `fix/...`, `docs/...`, `chore/...`, `refactor/...`.
- Commits: English, imperative title (≤ 72 chars) + body explaining what changes and why.
  PR descriptions: English, summary + how it was verified.
- Git identity in this repo is the GitHub noreply address, never a work e-mail from global config.
  The credential helper is overridden locally to `!gh auth git-credential`.
- Pass multi-line commit messages via a file (`git commit -F <file>`) - PowerShell 5.1 breaks
  here-strings piped to native commands.

## Environment

- Windows 11, PowerShell 5.1, Docker Desktop (WSL2), Python 3.12.
- In Git Bash, `docker run -v` needs `MSYS_NO_PATHCONV=1` and a Windows path (`pwd -W`).

## Communication

- Talk to the owner in **Polish**; code, comments, commits, PRs and docs in **English**.
