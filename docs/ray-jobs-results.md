# Si220 web build measurements

## Scope

These are local observations on one host with PostgreSQL 17, Python 3.14, Ray 2.60.0 and three logical Ray CPUs. The viewer ran under Uvicorn over HTTPS. A separate worker environment received the Si220 workspace from the viewer. No container engine was available.

The fresh database run requested all 79 defaults and 17 additional variants with two build slots. Ray ran 88 jobs. Eight requests reused cells generated as children. All 96 immediate repeats used the viewer cache. Median HTTPS time for those repeated submissions was 7 ms. A subsequent pass after service restarts reused all 96 variants.

## Comparing the backends

Each row shows seconds from submitting a new variant to observing terminal status through the HTTPS API. Two passes used slightly different dimensions on an already populated database. Both backends could reuse previously generated children. The first Client request includes initial worker startup. The polling interval was approximately 60 ms, which limits the resolution of the Client results.

PCell | Jobs first | Jobs second | Client first | Client second
---|---:|---:|---:|---:
straight | 3.08 | 3.22 | 1.33 | 0.06
bend_euler | 3.20 | 3.21 | 0.13 | 0.07
mmi1x2 | 3.21 | 2.82 | 0.07 | 0.06
mzi | 3.89 | 4.27 | 0.95 | 0.07
ring_single | 3.92 | 3.94 | 0.13 | 0.07
spiral_racetrack_heater | 4.31 | 4.23 | 0.94 | 0.63
die_with_pads | 3.89 | 3.98 | 0.13 | 0.07

The Jobs drivers recorded candidate cell IDs 2.22–3.54 seconds after the request. Maskyard also waits for terminal status and verifies the layout. Sampled peak resident memory per Python driver was 236–238 MiB, including shared pages and excluding workers. This comparison preceded the final dashboard reporting delay described below.

The first standalone Jobs trial with workspace upload completed in 3.22 seconds. Four further trials using that workspace completed in 2.89–2.99 seconds. The dashboard SDK reported reusing the existing package. Those end-to-end differences include scheduling variance and cannot isolate the network transfer time.

## Parallel builds and observability

Four different uncached straights took 12.76 seconds with one slot, 7.15 with two, and 4.55 with four. Each configuration was measured once. The default remains one to bound memory on small machines. A separate test submitted four identical MZIs simultaneously, observed one job, cancelled it for all four callers and successfully retried.

Ray sometimes reported a worker exit as a failed task when the successful driver stopped before its last events arrived. The deployment sets a 100 ms event reporting interval and the driver allows two intervals for delivery before shutdown. No additional false failures appeared in the follow-up sample. The dashboard remains a source of diagnostic events. Maskyard verifies the committed cell and Ray job outcome independently.

Chromium exercised a new S-bend, its layout, both exports, the history page and an authenticated deep link to the matching Ray task. Restarting the viewer during an MZI job recovered the same submission and result. The web cache also served a request with Ray stopped.
