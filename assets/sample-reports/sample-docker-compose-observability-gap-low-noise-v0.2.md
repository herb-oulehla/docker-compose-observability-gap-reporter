# Docker Compose observability gap report

Generated: `2026-06-21T06:03:05.485850+00:00`
Repo: `tools/docker-compose-observability-gap-reporter/sample-low-noise-selfhosted-compose-repo`
Profile: `generic`

## Summary

- Compose files: 1
- Services: 4
- Findings: 0
- Suppressed findings: 0
- High / medium / low: 0 / 0 / 0

## Compose files

- `compose.yaml` — parser: `simple-yaml`, services: app, postgres, redis, reverse-proxy

## Service summary

| Compose file | Service | Image | Healthcheck | Restart | Published ports |
|---|---|---|---:|---:|---|
| `compose.yaml` | `reverse-proxy` | `caddy:2.8` | true | true |  |
| `compose.yaml` | `app` | `ghcr.io/example/selfhosted-app:1.4.2` | true | true |  |
| `compose.yaml` | `postgres` | `postgres:16.3` | true | true |  |
| `compose.yaml` | `redis` | `redis:7.2` | true | true |  |

## Findings

No obvious Compose observability gaps from static read-only scan.

## Limits

This is a read-only static triage scan. It does not start containers, contact the Docker daemon, validate live health, inspect firewall state, or prove production readiness. Treat findings as review prompts.
