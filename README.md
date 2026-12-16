# Docker on EC2: Troubleshooting Four Container Failures

[![Docker on EC2: Troubleshooting Four Container Failures](docs/diagrams/architecture.png)](docs/diagrams/architecture.svg)

[View SVG](docs/diagrams/architecture.svg) · [Download PNG](docs/diagrams/architecture.png) · [Edit in draw.io](docs/diagrams/architecture.drawio)

## The Business Problem

A green container health check or an empty Grafana graph can hide several different failures. Operators need to locate the failing boundary before restarting the stack.

## What Was Built

EC2 and Compose → HTTP and write probes → Prometheus and Grafana → Docker runtime. The diagram follows the implementation and verification sequence.

## Tools Used and What They Do

| Component | Responsibility |
| --- | --- |
| EC2 and Compose | Run the isolated test stack. |
| HTTP and write probes | Check the user and storage paths. |
| Prometheus and Grafana | Inspect the configured scrape target. |
| Docker runtime | Read exit state and verify recovery. |

## Prerequisites

The [Compose fixture](stack/compose.yaml) includes the application, monitoring configuration and [fault overrides](stack/faults). Use a dedicated Linux Docker host with Compose, ports 8080, 9090 and 3000 available on loopback, and a locally generated Grafana password at `stack/secrets/grafana_admin_password` readable by the Grafana container user. Keep the secret directory restricted to the operator. Run `docker compose config --quiet` and `docker compose up -d --build` from `stack/` before taking a baseline.

## Step by Step

### Step 1 — Prepare the test

Run the application, Prometheus and Grafana on a disposable Docker Compose host. Record independent baselines for the host-published request, synthetic write, container-local health and Prometheus target.

### Step 2 — Implement the control

Introduce one controlled fault at a time on the disposable stack, collecting the observations in the incident table below. Restore the base configuration and check all paths before starting another case.

### Step 3 — Verify the outcome

For a memory incident, inspect the stopped container before recreating it. Repeat the host-published HTTP request, synthetic write and scrape after recovery; the original EC2 run verified all three.

## Four incidents and their distinguishing evidence

| Symptom | Decisive observation | Fix and readback |
| --- | --- | --- |
| Published app and scrape failed | The container-local probe still returned 200. Gunicorn listened only on the container loopback. | Restore the listener on the container interface while keeping host publication on loopback. Retest through the host. The receipt recorded zero when no HTTP response arrived; zero was a probe sentinel. |
| Home page returned 200 but writes returned 507 | The write hit ENOSPC on the synthetic 8 MiB tmpfs. | Remove the synthetic filler and retry the write. |
| App returned 200 but the target was down | Prometheus was configured with the wrong Compose service name. | Restore the target and verify its URL and scrape status. |
| App exited with 137 | On the corrected EC2 rerun Docker also reported OOMKilled=true. | Restore the base configuration and repeat the HTTP, write and scrape checks. |

## Verification Command

Run on the disposable Docker host from the Compose project directory. Set APP_CONTAINER to the stopped test container ID before recreating it; a replacement container cannot show the previous kill state.

```bash
docker compose ps -a
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' "$APP_CONTAINER"
```

### Verify the recovered baseline

After restoring the base Compose configuration, run these on the guest. Both application calls should succeed, and the Prometheus query should return one sample with value 1 for the application job. An empty result means there is no sample.

```bash
curl -fsS http://127.0.0.1:8080/healthz
curl -fsS -X POST http://127.0.0.1:8080/write-test
curl -fsSG http://127.0.0.1:9090/api/v1/query --data-urlencode 'query=up{job="lab-app"}'
```

## Proof It Works

A Docker Desktop rehearsal reproduced four faults. A separate EC2 run verified listener binding, bounded storage exhaustion, a wrong Prometheus target and memory exhaustion; both HTTP checks returned 200 and the scrape recovered at closeout.

## Troubleshooting Lessons

Exit code 137 alone did not establish an out-of-memory kill in the first EC2 attempt. After the fixture touched its allocated pages and ran Python as PID 1, the rerun recorded exit 137 and OOMKilled=true.

## Scaling and Tradeoffs

One Compose host makes failure boundaries easy to inspect, but the application and monitoring share its failure domain. Add an independent probe when an entire host outage must be visible.

Measure memory, write volume and scrape load under concurrent requests. Test multiple instances only after deciding where persistent writes belong and how requests move away from an unhealthy host.

## Before Production

Repeat the HTTP, write and scrape checks from the intended user and monitoring paths. Rehearse host loss and recovery using synthetic data; the recorded container faults did not establish host-level availability.

## Cost and Cleanup

The later teardown destroyed all 13 managed Docker project resources. Keep faults inside a disposable stack and synthetic storage inside its bounded tmpfs.
