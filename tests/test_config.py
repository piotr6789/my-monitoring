"""The monitoring stack as code: every file must be valid and consistent with the others."""

import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
DASHBOARDS = sorted((ROOT / "grafana" / "dashboards").rglob("*.json"))
RULE_FILES = sorted((ROOT / "prometheus" / "rules").glob("*.yml"))
TARGET_FILES = sorted((ROOT / "prometheus" / "targets").glob("*.yml"))
DATASOURCE_UIDS = {"prometheus", "loki"}


def load(path: Path):
    return yaml.safe_load(path.read_text("utf-8"))


def test_every_yaml_file_parses():
    files = [p for p in ROOT.rglob("*.yml") if ".git" not in p.parts and ".venv" not in p.parts]
    assert files
    for path in files:
        load(path)


# --- compose -----------------------------------------------------------------------------

def test_compose_images_are_pinned_and_ports_are_local_only():
    compose = load(ROOT / "docker-compose.yml")
    for name, service in compose["services"].items():
        image = service["image"]
        assert ":" in image and not image.endswith(":latest"), f"{name} image must be pinned"
        for port in service.get("ports", []):
            assert str(port).startswith("127.0.0.1:"), f"{name} publishes {port} beyond localhost"


def test_shared_network_has_a_fixed_name():
    compose = load(ROOT / "docker-compose.yml")
    assert compose["networks"]["monitoring"]["name"] == "monitoring"
    assert all("monitoring" in s["networks"] for s in compose["services"].values())


def test_grafana_password_is_required_not_defaulted():
    compose = load(ROOT / "docker-compose.yml")
    password = compose["services"]["grafana"]["environment"]["GF_SECURITY_ADMIN_PASSWORD"]
    assert password.startswith("${GRAFANA_ADMIN_PASSWORD:?")


def test_prometheus_config_matches_the_mounted_directories():
    compose = load(ROOT / "docker-compose.yml")
    mounts = " ".join(compose["services"]["prometheus"]["volumes"])
    config = load(ROOT / "prometheus" / "prometheus.yml")
    for pattern in config["rule_files"]:
        assert str(Path(pattern).parent).replace("\\", "/") in mounts
    for job in config["scrape_configs"]:
        for sd in job["file_sd_configs"]:
            for pattern in sd["files"]:
                assert str(Path(pattern).parent).replace("\\", "/") in mounts


def test_launcher_managed_targets_come_from_the_production_folder_and_are_read_only():
    compose = load(ROOT / "docker-compose.yml")
    mounts = compose["services"]["prometheus"]["volumes"]
    managed = [m for m in mounts if m.endswith(":/etc/prometheus/managed-targets:ro")]
    assert len(managed) == 1
    assert managed[0].startswith("${MONITORING_HOME:-"), "must come from the production folder"
    config = load(ROOT / "prometheus" / "prometheus.yml")
    files = [
        f for job in config["scrape_configs"] for sd in job["file_sd_configs"] for f in sd["files"]
    ]
    assert "/etc/prometheus/managed-targets/*.yml" in files


def test_apps_are_not_committed_as_static_targets():
    # Apps are registered by the launcher while they are monitored; a committed target would
    # be scraped (and reported as down) even when the app is switched off on purpose.
    assert [p.name for p in TARGET_FILES] == ["monitoring-stack.yml"]


# --- scrape targets (one file per app) ---------------------------------------------------

@pytest.mark.parametrize("path", TARGET_FILES, ids=lambda p: p.name)
def test_target_files_have_job_and_app_labels(path):
    groups = load(path)
    assert groups
    for group in groups:
        assert group["targets"], "a target group needs at least one target"
        for target in group["targets"]:
            assert re.fullmatch(r"[a-z0-9.-]+:\d+", target), target
        assert group["labels"]["job"] and group["labels"]["app"]


def test_job_names_are_unique_per_file_set():
    jobs = [g["labels"]["job"] for p in TARGET_FILES for g in load(p)]
    assert len(jobs) == len(set(jobs))


# --- alert rules ---------------------------------------------------------------------------

def test_alert_rules_have_expression_severity_and_summary():
    names = []
    for path in RULE_FILES:
        for group in load(path)["groups"]:
            for rule in group["rules"]:
                names.append(rule["alert"])
                assert rule["expr"].strip()
                assert rule["labels"]["severity"] in {"critical", "warning", "info"}
                assert rule["annotations"]["summary"]
    assert len(names) == len(set(names)), "alert names must be unique"


# --- dashboards ----------------------------------------------------------------------------

def test_dashboards_exist_for_the_hub_and_each_app():
    folders = {p.parent.name for p in DASHBOARDS}
    assert {"Platform", "MyInvoices", "Offers Agent", "MyPortfolio"} <= folders


@pytest.mark.parametrize("path", DASHBOARDS, ids=lambda p: p.name)
def test_dashboard_is_valid(path):
    data = json.loads(path.read_text("utf-8"))
    ids = [p["id"] for p in data["panels"]]
    assert len(ids) == len(set(ids)), "panel ids must be unique"
    assert data["uid"] and data["title"]
    for panel in data["panels"]:
        if "targets" not in panel:
            continue
        assert panel["datasource"]["uid"] in DATASOURCE_UIDS
        for target in panel["targets"]:
            assert target["expr"].strip()
            assert target["datasource"]["uid"] == panel["datasource"]["uid"]


def test_dashboard_uids_are_unique():
    uids = [json.loads(p.read_text("utf-8"))["uid"] for p in DASHBOARDS]
    assert len(uids) == len(set(uids))


def test_provisioned_datasource_uids_match_the_dashboards():
    sources = load(ROOT / "grafana" / "provisioning" / "datasources" / "datasources.yml")
    assert {s["uid"] for s in sources["datasources"]} == DATASOURCE_UIDS
