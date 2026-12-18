# Si220 with Maskyard

This native KLayout implementation registers [all 79 Si220 PCells](docs/coverage.md) under their short names. It reads the database grid from `maskyard.settings.dbu` in micrometres. The reference layouts use a 1 nm grid. [Technology definitions](src/maskyard_cspdk/tech.py) include the layer map, optical and electrical sections, transitions, connectivity and bend limits. The viewer loads [Si220 layer colors](src/maskyard_cspdk/layers.lyp).

## Start the viewer

Run commands from the repository root with Docker Compose. The image build installs the locked Maskyard release from PyPI. The [.env.example](.env.example) lists resource settings and the dashboard link. Generate local credentials once with OpenSSL. The script appends missing keys to the ignored `.env` and preserves existing values. You can also supply `POSTGRES_PASSWORD` and `RAY_AUTH_TOKEN` through your environment. Keep them private. Container inspection and expanded Compose output can reveal environment variables.

```sh
sh scripts/init-env.sh
docker compose up --build
```

1. Open [the builder](https://localhost:8443/build). The initial certificate is self-signed and covers localhost and 127.0.0.1. To check its fingerprint, run `docker compose exec web openssl x509 -in /certs/cert.pem -noout -fingerprint -sha256`.
2. Search for `ring_single`, set `length_x` to 6.25 µm and select **Build**. Inspect the resulting instances, ports and layers. Download GDS or OASIS from the cell page. Tuple inputs use JSON arrays such as `[26, 2.25]` for `bend_s` size.
3. Open [Build history](https://localhost:8443/builds). Expand a PCell to see its parameters. **Job and logs** opens the [Ray dashboard](http://localhost:8265) for an uncached build. Sign in with `RAY_AUTH_TOKEN` from your environment or `.env`. Expand **Task Table** to see `maskyard_cspdk.ring_single` and its children. Repeat the same build to see **Cached** in history.

For rootless Podman use `podman compose up --build` with a provider supporting health dependencies and named volumes. The web and Ray processes run as UID 10001. PostgreSQL runs as the postgres user. Only loopback ports 8443, 8265, 3000 and 5050 are published. Keep the viewer and administrative dashboard on a trusted host.

### Podman container name conflicts

If the previous project already owns `maskyard_cspdk_ray_1` and `maskyard_cspdk_web_1`, run these commands in the same project directory as the original rootless user. Use the same Compose provider and project name. Check that the containers belong to this deployment first.

```sh
podman ps -a --filter name=maskyard_cspdk
sh scripts/init-env.sh
podman compose down
podman compose up --build
```

If the provider leaves old containers behind, inspect their labels with `podman inspect maskyard_cspdk_ray_1 maskyard_cspdk_web_1`. For confirmed leftovers only, stop and remove those two containers with `podman stop maskyard_cspdk_web_1 maskyard_cspdk_ray_1` and `podman rm maskyard_cspdk_web_1 maskyard_cspdk_ray_1`, then retry. Omit `-v` to retain named volumes. PostgreSQL starts with an empty cache. The previous SQLite volume remains separate and its saved layouts are not migrated.

## Database browser

Open [pgAdmin](http://localhost:5050) to browse the PostgreSQL database. It runs in desktop mode without a login. The preconfigured **Si220** server connects with `POSTGRES_PASSWORD` from `.env`, so anyone who can reach port 5050 has full read and write access to the database. It is meant for local development only. Never expose it publicly. For remote viewing, forward 5050 through SSH.

## Ray metrics

Open [Metrics in Ray](http://localhost:8265/#/metrics) after signing in to Ray. Allow about 30 seconds for the first samples, then refresh if the setup prompt is still visible. The **Core** tab shows resource use and task activity. [Grafana](http://localhost:3000/d/rayDefaultDashboard/default-dashboard) also lets you inspect previous sessions.

Grafana allows anonymous read-only access so Ray can embed panels. Anyone with access to port 3000 can query metrics without the Ray token. Keep it on a trusted machine. For remote viewing, forward both 8265 and 3000 through SSH. If your browser uses a different address, set `GRAFANA_URL` in `.env` to the browser-facing Grafana URL. The internal service URLs stay unchanged.

Prometheus scrapes the single Compose head every five seconds on internal ports 8080, 44217 and 44227. It alone mounts the `metrics` volume. Additional Ray nodes require additional targets in `docker/prometheus.yml`. The Grafana image provisions dashboards from the same Ray version as the worker. Rebuild Grafana when upgrading Ray. Neither monitoring service receives the Ray token or database password.

## Execution and persistence

The web and worker images use Python 3.14 and Ray 2.60.0. The Si220 deployment uses the Ray Jobs API at `http://ray:8265`. Ray Client and the coordination port remain internal. Web can serve saved layouts and cache hits while the Ray dashboard is unavailable.

- **Cached** means the viewer validated the parameters, found a matching PostgreSQL layout and returned its ID without contacting Ray.
- **Shared** means an identical request already has an active build. Both requests follow the same result. Cancelling stops the shared execution for all followers.
- A new variant gets a dedicated Ray submission. Its driver runs `python -m maskyard.web.ray_job --build-id <uuid>`. The viewer opens the layout after checking the job succeeded and the committed cell matches the request.
- **Retry** starts a new attempt and checks the cache again. A cancellation can race with a completed worker. Committed geometry remains reusable.

The viewer keeps requests in the separate PostgreSQL schema `maskyard_jobs`. The database role needs permission to create this schema and its tables. History is paginated and retained until the database administrator removes it. The cluster retains driver logs and dashboard records for its own lifetime. A replaced cluster can no longer serve earlier logs.

Use `WEB_BUILD_SLOTS` in `.env` to set the number of concurrent top-level builds. The default is one, with room for 16 waiting variants. Increase to two or four if memory permits. Each job starts a Python driver and can run multiple worker tasks. See [measured execution times](docs/ray-jobs-results.md).

To use the original persistent Ray Client queue, let active jobs finish and run `podman compose -f compose.yaml -f compose.client.yaml up --build` or the equivalent Docker command. Omit the override to restore Jobs mode. Existing history is preserved. Ordinary Python callers still use `.remote()` and `.get_cell()`.

[PCells](src/maskyard_cspdk/cells/) submit independent children before resolving them. Workers build geometry and return persistent IDs. The caller uses `get_cell` in its own session. The heater via stack demonstrates virtual cell materialization. Maskyard tracks helper sources listed in [config.py](src/maskyard_cspdk/config.py) when computing cache keys.

The worker image contains Maskyard and the locked dependencies. Only the web image includes Si220. At job submission time, Maskyard sets [Ray runtime_env.working_dir](https://docs.ray.io/en/latest/core/handling-dependencies.html) to the web image’s `src/` directory. Workers import the uploaded package from Ray’s unpacked workspace. This keeps the project’s `.env`, virtual environment and reference data out of the upload. Maskyard uses workspace-relative paths for dependency tracking. After changing Si220, rebuild and restart web. To upgrade Maskyard, update the pin in `pyproject.toml` and run `uv lock`. Rebuild both images after dependency changes.

No volume is shared between services. PostgreSQL 17 alone mounts `pgdata`. Web alone mounts `certs` and `cache`. pgAdmin alone mounts `pgadmin`. Ray has no persistent mount. Web, Ray and pgAdmin use `PGPASSWORD` to access the dedicated database on the private network. PostgreSQL advisory locks coordinate concurrent registration and generation. Never point Maskyard at a database containing unrelated data. It can rebuild incompatible cache schemas. Changing `POSTGRES_PASSWORD` after initialization also requires changing the database role password.

For a separate Ray host, install matching dependencies, configure the same reachable database URL and credentials on each host, and secure the network connection. Compose’s private `db` hostname is local to its network. The Ray workspace is a snapshot. It cannot synchronize a live SQLite database. SQLite remains the default for the standalone local example and tests.

Run `docker compose down` and then `docker compose up --build` to replace services while retaining data. Removing the volumes deletes saved layouts, metrics and certificates.

- If startup stalls, check `docker compose ps` and `docker compose logs --tail=100 ray web`. Check the cluster with `docker compose exec -e RAY_AUTH_MODE=token ray ray status --address=127.0.0.1:6379`.
- If Ray spills objects to disk, keep `RAY_SHM` larger than `OBJECT_STORE_BYTES` and check host memory. Adjust `RAY_CPUS` for worker concurrency.
- On web restart the dispatcher looks up active submissions by their saved ID. If Ray is temporarily unreachable it keeps checking. If the head was replaced and reports an accepted job missing, use Retry. Check both services’ token configuration if requests remain pending.

## Python example and tests

Install uv and run the following commands from the repository root. The example and tests disable Ray’s automatic `uv run` working directory upload so local workers use the same source paths as the driver. [The example](examples/circuits.py) starts a local Ray cluster, submits a Mach–Zehnder interferometer and a ring concurrently and exports both formats under `example-output/`.

```sh
uv sync --locked
RAY_ENABLE_UV_RUN_RUNTIME_ENV=0 uv run python examples/circuits.py
```

Full regression also needs the reference checkout at `../cspdk`. The first command below runs gdsfactory and gdsfactoryplus in a separate Python 3.12 environment, generates layouts and port metadata in `.references/` and refreshes the inventory. The application has no gdsfactory or kfactory dependency.

```sh
bash scripts/reference.sh scripts/reference.py
RAY_ENABLE_UV_RUN_RUNTIME_ENV=0 uv run pytest -q
```

With no database or Ray overrides, pytest uses a temporary database and local Ray workers. Missing generated references cause skips. For an existing Ray Client cluster, set `RAY_ADDRESS`, `RAY_AUTH_TOKEN`, `MASKYARD_DATABASE_URL` and `PGPASSWORD`. Configure the same PostgreSQL connection on the worker hosts and use a dedicated test database. The test fixture uploads `src/` on connect.

To exercise the deployment, run `sh scripts/init-env.sh` and free host ports 8443, 8265, 3000 and 5050. The check starts the `si220check` Compose project, checks service users, port bindings and live Ray metrics through Grafana, submits valid and invalid jobs, checks task names and downloads, recreates the services, compares certificates and cell IDs, and exercises Chromium. It stops the project on success and retains volumes. Use a fresh project name via `COMPOSE_PROJECT_NAME` for an empty database.

```sh
uv run --no-project --with playwright playwright install chromium --only-shell
sh scripts/check-compose.sh docker
# For a separate rootless installation
sh scripts/check-compose.sh podman
```

To verify a running deployment, use a dedicated test database. The following checks create saved cells and history entries. The controls test intentionally cancels a shared job. The catalog test submits all defaults and 17 variants, then verifies each cache hit. Set `CERT_DIR` to a directory containing the viewer’s public `cert.pem`.

```sh
uv run python scripts/job_controls.py
uv run python scripts/job_catalog.py
```

Live tests used host processes with PostgreSQL, the Ray Jobs API and a separate worker environment without Si220. The Ray Client fallback was exercised separately. Docker and Podman execution still require verification.

## Regression scope

- KLayout compares recursive geometry per layer, including bounds and XOR. All 79 defaults match current Si220 port names, types, positions, widths and orientations. GDS and OASIS reimports agree. Instance trees can differ where upstream flattens geometry.
- 76 defaults and 16 of 17 [additional variants](tests/regression/variants.json) match exactly. On `spiral_racetrack_heater`, the upstream polygon fracture near y = −7.981 µm leaves a 170 nm² difference on layer 3/0. The test limits both the area and location of that difference.
- `text_rectangular` and `text_rectangular_multi_layer` use KLayout’s built-in font. Uppercase height remains 5 × `size` and line spacing remains 6 × `size`. Glyph shapes and widths differ from Si220, including in DOE labels. Tests compare text layers with Si220 and contours with KLayout.
- Of 76 historical GDS files, 70 match directly. Three upstream exclusions (`add_fiber_single`, `die_with_pads`, `spiral_racetrack_heater`) use current generated references. The historical `coupler_strip` has no current registry entry.
- The API accepts named components and serializable settings. Arbitrary Python callbacks and unrestricted upstream keyword arguments are outside this interface. Fiber wrappers assume horizontal two-port optical devices. Pad placement and DOE grid packing cover a subset of upstream placement options. The suite samples parameter combinations and does not establish foundry compliance.

## License

Maskyard CSPDK is licensed under the [MIT License](LICENSE).

Adapted Si220 code retains the [CSPDK MIT notice](LICENSE-CSPDK).
