FROM ghcr.io/astral-sh/uv:0.13.17 AS uv
FROM python:3.14-slim AS worker
COPY --from=uv /uv /usr/local/bin/
RUN apt-get update && apt-get install -y --no-install-recommends openssl libstdc++6 libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/* \
 && useradd -m -u 10001 layout && mkdir -p /certs /cache /work/maskyard_cspdk \
 && chown -R layout:layout /certs /cache /work
WORKDIR /work/maskyard_cspdk
COPY --chown=layout:layout pyproject.toml uv.lock LICENSE LICENSE-CSPDK ./
COPY --chown=layout:layout docker docker
USER layout
ENV PATH=/work/maskyard_cspdk/.venv/bin:$PATH UV_PYTHON_DOWNLOADS=never
RUN uv sync --frozen --no-dev --no-install-project

FROM worker AS dashboards
RUN python docker/grafana.py

FROM docker.io/grafana/grafana:13.4.0 AS grafana
COPY --from=dashboards /work/maskyard_cspdk/grafana/ /etc/grafana/

FROM docker.io/prom/prometheus:v3.17.0 AS prometheus
COPY docker/prometheus.yml /etc/prometheus/prometheus.yml
RUN promtool check config /etc/prometheus/prometheus.yml

FROM docker.io/dpage/pgadmin4:9.20.0 AS pgadmin
COPY docker/pgadmin-servers.json /pgadmin4/servers.json
COPY --chmod=755 docker/entrypoint-pgadmin.sh /entrypoint-pgadmin.sh
ENTRYPOINT ["/entrypoint-pgadmin.sh"]

FROM worker AS viewer
COPY --chown=layout:layout src src
RUN uv sync --frozen --no-dev
