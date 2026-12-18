# Ray Jobs for Maskyard web builds

Implementation plan for the sibling Maskyard checkout and the Si220 reference deployment. No runtime changes are part of this document.

## Decision

Use the Jobs API for uncached top-level builds in the Si220 viewer. Keep ordinary Python calls, Ray Client applications and the existing PCell and VirtualPCell decorators working as they do today. A job owns one build. Its driver calls the existing remote PCell, and hierarchical components continue to submit Ray tasks.

In five local trials with a cached straight, a fresh driver returned a cell in 1.78–2.11 seconds and Ray reported completion in 2.89–3.22 seconds. The sub-millisecond repeat timings measured reuse inside one driver. We still need to measure the web-to-PostgreSQL lookup. Use these numbers as a baseline, not a service guarantee.

## Request flow

1. Validate the selected registry key and form values. Bind the PCell signature and apply defaults.
2. Look up the current variant in PostgreSQL. On a hit, record a successful cached build, return its cell ID and open the layout. This path must work even when Ray is unavailable.
3. On a miss, reuse a matching active build or persist a queued request. Return the Maskyard build ID immediately. The browser can poll the existing endpoint.
4. A bounded dispatcher claims the request, checks the cache again and submits one job with a stable submission ID. Keep network calls outside database transactions and off the FastAPI event loop.
5. The driver reads the request, submits the top-level PCell and waits for its saved ID. Workers retain the existing generation lock and database recheck. The web process never holds a generation lock while waiting for a job.
6. The driver records the candidate result. The monitor verifies Ray success and the committed cell identity before reporting success. The browser opens the same cell page and exports as today.

For example, the first request for a new ring variant gets one job. A concurrent identical request follows that build. A later request with equivalent defaults opens the same saved ring without a new Ray job. History distinguishes all three outcomes.

## 1. Establish a safe baseline in Maskyard

Work in `../maskyard/src/maskyard`. Preserve unrelated changes, package and schema versions. Do not add migrations. Use the project test environment and disposable databases.

- Add a reproducer for equivalent defaults, changed helper sources, simultaneous misses and restart with existing saved layouts.
- Inspect `models/pdk.py`, `pcell_cache.py` and `models/dependency.py` together. The current persistent key is the registered PCell ID plus serialized hashkey. The remote PCell wrapper currently keeps an in-process Ray reference cache. The RemoteVirtualPCell wrapper already retains its VirtualPCell ID.
- Check `engine.py` before defining any table. Its compatibility check can purge the layout cache when a newly expected table is missing. Test initialization against a populated copy first.

**Exit check** — A test fixture can capture cell IDs, hierarchy, ports and geometry before startup and compare them after startup.

## 2. Add a public cache lookup

Propose `RemotePCell.get_cached_cell(*args, **kwargs) -> Cell | None`. Retain the registered PCell ID on the wrapper. Share the same signature binding, default application, dropped parameters, serializers, numeric normalization and hashkey encoding with the generation path. Avoid a second key based on request JSON, display names or Python's process-local hash.

- Look up the unique pair `Cell.pcell_id` and `Cell.hashkey` in the caller's session. Validate saved virtual placements consistently with normal reuse. Return only the ID across session boundaries.
- Respect registration and source invalidation. Verify changed PCell files, configured helpers and affected parent cells. Fail closed on a stale source revision. A database error must surface as a lookup failure instead of triggering speculative work.
- Keep lookup free of geometry generation, Ray initialization, task submission and generation locks. Preserve the worker's locked lookup for races with other drivers and ordinary Python callers.
- Cover defaults versus explicit values, integers versus equivalent floats, tuples, structured settings, aliases, distinct PCells, missing cells and changed sources. Assert that a cache hit works in a new process with Ray submission disabled.

**Exit check** — Lookup and normal generation agree on identity for representative optical, electrical and hierarchical cells. Cache hits create zero Ray jobs.

## 3. Persist requests and results safely

Use a small build store in PostgreSQL for the Jobs backend. Prefer separate SQLAlchemy metadata and an explicitly initialized, dedicated schema for build history. Keep it outside the layout compatibility check. Verify initialization under the deployment role and concurrent startup. Store cell IDs as checked references so layout eviction cannot leave a misleading success link.

| Record | Fields |
|---|---|
| Request | Build UUID, registry key, PDK, PCell ID, validated JSON parameters, variant digest and source revision |
| Execution | Backend, state, submission ID, Ray job ID when known, attempt, timestamps and cancellation request |
| Outcome | Cell ID, cache outcome, sanitized error and optional reference to a reused build |

Use a unique active claim per variant and revision to merge simultaneous requests. Synchronize short state changes in PostgreSQL. Keep claims separate from the worker's geometry lock. Preserve individual request history. When several requests share a build, label cancellation as affecting the shared execution and require explicit confirmation.

Persist the submission ID before contacting Ray. On a timeout, query that ID before retrying. Never blindly create another submission. Each explicit retry creates a fresh attempt linked to the original and checks the cache again.

**Exit check** — An existing layout database opens without dropping or rebuilding tables. Two simultaneous requests cannot create duplicate active submissions. Restarting web retains history.

## 4. Prove the driver and submission path

Implement a generic entrypoint in Maskyard, provisionally `python -m maskyard.web.ray_job --build-id <uuid>`. Select the registry through trusted deployment configuration. For this project it is `maskyard_cspdk.registry:cells`. Accept only a validated UUID on the command line. Resolve PCell names through the registry and revalidate stored parameters in the driver.

- Use the pinned Ray SDK and authenticated Jobs endpoint at `http://ray:8265`. Assign a readable submission ID containing the PDK, PCell and UUID. Record the actual Ray job ID separately for dashboard navigation.
- Reuse the existing workspace packaging and relative helper paths. Upload only the viewer's `src/` tree. Keep Maskyard and locked dependencies installed on the worker. Check that worker and viewer agree on the workspace revision before generating.
- Initialize Ray inside the driver. Call `pcell.remote(**parameters)` and `pcell.get_cell(ref)` using a driver-owned session. Commit the result before exiting. On failure, record a sanitized error and exit unsuccessfully.
- Keep credentials in service environments. Do not place them in submitted commands, workspace files, runtime metadata, browser responses or application logs. Never execute user-supplied commands or import paths.
- Start with a straight, MZI and heater via stack. Verify nested tasks, virtual materialization, driver logs, failed jobs, cancellation and successful retrieval without Si220 installed in the worker image.

**Exit check** — A submitted build produces one dashboard job and identifiable child tasks. The viewer can retrieve the correct committed cell by build ID without connecting via Ray Client.

## 5. Integrate the queue and recovery

Separate backend selection from the current `web/builds.py` queue and `web/app.py` lifespan. Preserve existing local and Ray Client defaults. Select Jobs explicitly in Si220 Compose. Skip web-side `ray.init()` in Jobs mode.

- Retain bounded admission and begin with one active job, matching today's top-level queue. Benchmark two and four before increasing the deployment default. Individual jobs retain child parallelism.
- Track queued, submitting, pending, running, succeeded, failed and cancelled states. Record cache reuse separately. Map states onto the existing polling contract for older clients. A transient dashboard outage should leave an active job recoverable.
- On web startup, reconcile outstanding records by submission ID. Resume queued requests and monitoring. A confirmed lost job or missing result gets a clear failure and retry action. Test interruption before submission, after submission and after result commit.
- Stop queued jobs locally and running jobs through Ray. Reconcile the final state if completion races with cancellation. Do not delete committed cells on cancellation. Web shutdown should leave submitted work running.

**Exit check** — Restarting web during an MZI build recovers the same submission and result. A failed or cancelled job can be retried. No global Ray Client connection is required by the Jobs backend.

## 6. Viewer and deployment

- Keep the existing builder, validation, automatic navigation and GDS/OASIS downloads. Add persistent history with PCell, parameters, duration, cache outcome, state, cell link and retry or cancellation controls.
- Link submitted builds to the correct dashboard detail page. Verify the route in the pinned dashboard. Provide access to driver logs through the authenticated dashboard. Show cached builds without a fabricated Ray link.
- Keep HTTPS on loopback 8443 and the Ray dashboard on loopback 8265. Keep database and cluster communication private. No shared application volumes. Retain the existing Podman interpolation workaround.
- Exercise Jobs API readiness separately from viewer availability. A Ray outage must not prevent access to saved layouts. Remove the explicit Ray Client startup option only after checking the pinned release's defaults and the compatibility path. Keep port 10001 unpublished.
- Document settings, expected dashboard behavior, history retention, recovery and switching back to Ray Client. Update smoke checks that currently expect a task for every request, including repeated variants.

## 7. Acceptance and rollout

| Test | Required evidence |
|---|---|
| Cache hit | Same cell ID, zero submissions, no driver startup, works with Ray offline |
| Concurrent miss | One active submission per identical variant, one saved geometry result |
| Source change | Changed source or helper invalidates affected variants and parents |
| Execution | Independent named jobs, worker PIDs, nested tasks, logs and a working job link |
| Failure and restart | No duplicate submission after ambiguous timeouts, correct reconciliation and retry |
| Data safety | Existing layouts remain readable after initialization and restart |
| Compatibility | Maskyard local and Ray Client tests pass, ordinary Python example still works |
| Si220 | All 79 defaults and 17 variants meet existing regression criteria, including the documented heater tolerance |
| Deployment | Docker and rootless Podman startup, HTTPS browser flow, private ports, persisted results and credential checks |

Benchmark cold and warm builds, cached hits, concurrent identical requests and distinct builds. Use a straight, bend, MMI, MZI, ring, heated spiral and die. Record submission-to-result and submission-to-terminal times separately, plus driver memory and workspace reuse. Compare against the persistent backend on the same host.

Enable Jobs by default in the Si220 deployment after the functional checks pass. Keep a documented Ray Client fallback and preserve build history when switching. Report parser-only checks separately from actual container runs. Record any unavailable runtime as an outstanding acceptance item.
