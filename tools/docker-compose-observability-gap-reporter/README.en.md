[Česky](README.md) | **English**

# Docker Compose Observability Gap Reporter

Local read-only analyzer for `Docker Compose` repositories. It quickly finds places where a stack lacks clear operational observability, restart/readiness behavior, log rotation, safer port exposure, or basic guardrails.

Current version: `v0.2`.

## What it checks

The default `generic` profile preserves v0.1 behavior:

- presence of Compose files,
- parsing of `compose.yaml`, `compose.yml`, `docker-compose.yaml`, `docker-compose.yml`, and override variants,
- services without `healthcheck`,
- services without a `restart` policy,
- published host ports,
- mutable or missing image tags,
- `depends_on` without `condition: service_healthy`,
- missing CPU/memory limits or reservations,
- missing logging policy or log rotation,
- missing observability/metrics labels,
- secret-like environment keys without printing values,
- sensitive host mounts such as `/var/run/docker.sock`,
- `privileged`, `network_mode: host`, `pid: host`, `cap_add`,
- implicit top-level networks/volumes/secrets.

The `home-assistant` profile adds HA-specific review prompts:

- detection of Home Assistant, Mosquitto/MQTT, Zigbee2MQTT, ESPHome, Matter server, and Node-RED services by service name/image,
- `/config` volume mapping backup/restore prompts,
- preference for stable `/dev/serial/by-id/` paths instead of raw `/dev/tty*` devices,
- explicit `network_mode: host` visibility for HA stacks,
- missing restart/log rotation remain part of the report,
- a note that Home Assistant add-ons are not available in plain container installs and must be represented as separate Compose services.

## Safety

The script is read-only:

- it does not contact the Docker daemon,
- it does not start containers,
- it does not call the network,
- it does not read `.env` values,
- it does not print environment variable values into findings,
- the output is static triage, not proof of production readiness.

## Usage

Markdown report:

```bash
python3 docker-compose-observability-gap-reporter-v0.2.py /path/to/repo /path/to/report.md
```

JSON report:

```bash
python3 docker-compose-observability-gap-reporter-v0.2.py /path/to/repo /path/to/report.json --format json
```

GitHub Step Summary:

```bash
python3 docker-compose-observability-gap-reporter-v0.2.py /path/to/repo /path/to/summary.md --format step-summary
```

Home Assistant profile:

```bash
python3 docker-compose-observability-gap-reporter-v0.2.py /path/to/repo /path/to/ha-report.md --profile home-assistant
```

CI fail threshold:

```bash
python3 docker-compose-observability-gap-reporter-v0.2.py /path/to/repo /path/to/report.json --format json --fail-on medium
```

## Suppressions

The default suppression file is `.compose-observability-suppressions.json` in the analyzed repository root. Override it with `--suppressions`.

```json
{
  "suppressions": [
    {
      "match": "publishes host port",
      "reason": "Service is intentionally exposed only on a private lab host"
    }
  ]
}
```

## Example

```bash
python3 docker-compose-observability-gap-reporter-v0.2.py sample-home-assistant-compose-repo ../../assets/sample-reports/sample-docker-compose-observability-gap-report-v0.2.md --profile home-assistant
```

Verified output:

```json
{"report": "../../assets/sample-reports/sample-docker-compose-observability-gap-report-v0.2.md", "compose_files": 1, "services": 6, "findings": 53, "suppressed": 0, "format": "md", "profile": "home-assistant", "exit_code": 0}
```

Sample outputs are in `../../assets/sample-reports/`.

The repo also includes a low-noise self-hosted fixture that demonstrates the expected shape of a better-maintained stack:

```bash
python3 docker-compose-observability-gap-reporter-v0.2.py sample-low-noise-selfhosted-compose-repo ../../assets/sample-reports/sample-docker-compose-observability-gap-low-noise-v0.2.md
```

Verified low-noise output:

```json
{"report": "../../assets/sample-reports/sample-docker-compose-observability-gap-low-noise-v0.2.md", "compose_files": 1, "services": 4, "findings": 0, "suppressed": 0, "format": "md", "profile": "generic", "exit_code": 0}
```

Public validation corpus:

```bash
python3 validate_public_compose_examples.py
```

Verified public-validation output:

```json
{"examples_fetched": 4, "compose_files": 4, "services": 12, "findings": 86, "severity_counts": {"high": 10, "medium": 15, "low": 61}}
```

Outputs:

- `../../assets/sample-reports/docker-compose-public-validation-2026-06-21.md`
- `../../assets/sample-reports/docker-compose-public-validation-2026-06-21.json`

## Tests

```bash
python3 test_docker_compose_observability_gap_reporter_v02.py -v
```

Verified result:

```text
Ran 7 tests ... OK
```

## Limits

- The parser uses PyYAML when available; otherwise it falls back to a conservative subset parser for common Compose files.
- It does not evaluate merged `docker compose config` output through the CLI.
- It does not verify firewall state, live health checks, log aggregation, or runtime traffic.
- Findings are review prompts, not a security audit.

