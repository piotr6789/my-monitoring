# Roadmap

| Stage | Scope | State |
|---|---|---|
| 1 | Stack as code: Prometheus, Loki, Alloy, Grafana; shared network; tests and CI | ✅ done (2026-12-02) |
| 2 | Deploy on the owner's PC through a self-hosted runner, with the post-deploy query check | ✅ done (2026-12-02) |
| 3 | Register MyInvoices (moved from its own stack) and the offers agent; Command center | 🟡 offers agent ✅; MyInvoices scraped through a manual network attachment until `my-invoices` PR #39 (joins the network permanently) is merged |
| 4 | Notification channel for alerts (Alertmanager to Telegram) | ⏳ when needed |
| 5 | Per-container resource metrics (cAdvisor) | ⏳ optional, needs a privileged container |
| 6 | More apps, as they appear | ongoing |
