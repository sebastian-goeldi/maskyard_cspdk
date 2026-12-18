"""Provision Grafana with the dashboard UIDs and panels from the worker's Ray wheel."""

from pathlib import Path

from ray.dashboard.modules.metrics import grafana_dashboard_factory as dashboards
from ray.dashboard.modules.metrics.templates import (
    DASHBOARD_PROVISIONING_TEMPLATE,
    GRAFANA_DATASOURCE_TEMPLATE,
)

root = Path("grafana")
for folder in ("panels", "provisioning/dashboards", "provisioning/datasources"):
    (root / folder).mkdir(parents=True, exist_ok=True)

for generate in (
    dashboards.generate_default_grafana_dashboard,
    dashboards.generate_data_grafana_dashboard,
    dashboards.generate_data_llm_grafana_dashboard,
    dashboards.generate_train_grafana_dashboard,
    dashboards.generate_serve_grafana_dashboard,
    dashboards.generate_serve_deployment_grafana_dashboard,
    dashboards.generate_serve_llm_grafana_dashboard,
    dashboards.generate_serve_llm_sglang_grafana_dashboard,
):
    content, uid = generate()
    (root / "panels" / f"{uid}.json").write_text(content)

(root / "provisioning/dashboards/ray.yaml").write_text(
    DASHBOARD_PROVISIONING_TEMPLATE.format(
        dashboard_output_folder="/etc/grafana/panels"
    )
)
(root / "provisioning/datasources/ray.yaml").write_text(
    GRAFANA_DATASOURCE_TEMPLATE(
        "Prometheus", "http://prometheus:9090", {"timeInterval": "5s"}, {}
    )
)
