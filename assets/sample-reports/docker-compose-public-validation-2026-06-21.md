# Docker Compose Observability Gap Reporter — public validation corpus

Generated: `2026-06-21T16:21:19.521046+00:00`

Mode: public raw Compose files only; reporter scan is local/read-only; no Docker daemon, no container start, no customer/private data.

## Summary

- Examples fetched: 4
- Failed examples: 0
- Compose files parsed: 4
- Services scanned: 12
- Findings generated: 86
- High / medium / low: 10 / 15 / 61

## Public examples

| Example | Upstream | Services | Findings | High / medium / low | Parser |
|---|---|---:|---:|---:|---|
| `docker-awesome-compose-nextcloud-redis-mariadb` | `docker/awesome-compose` | 3 | 20 | 3 / 4 / 13 | pyyaml |
| `docker-awesome-compose-prometheus-grafana` | `docker/awesome-compose` | 2 | 17 | 1 / 6 / 10 | pyyaml |
| `immich-server-compose` | `immich-app/immich` | 4 | 26 | 1 / 2 / 23 | pyyaml |
| `n8n-hosting-with-postgres-compose` | `n8n-io/n8n-hosting` | 3 | 23 | 5 / 3 / 15 | pyyaml |

## Notes

### docker-awesome-compose-nextcloud-redis-mariadb

- Source: https://raw.githubusercontent.com/docker/awesome-compose/master/nextcloud-redis-mariadb/compose.yaml
- Why included: Official Docker sample for a typical Nextcloud + Redis + MariaDB self-hosted stack.
- Result: 1 compose file(s), 3 services, 20 findings.
- Top review prompts:
  - **HIGH** — Compose file `compose.yaml` service `nc` environment key `MYSQL_PASSWORD` looks secret-like; use Docker secrets or external secret injection.
  - **HIGH** — Compose file `compose.yaml` service `db` environment key `MYSQL_ROOT_PASSWORD` looks secret-like; use Docker secrets or external secret injection.
  - **HIGH** — Compose file `compose.yaml` service `db` environment key `MYSQL_PASSWORD` looks secret-like; use Docker secrets or external secret injection.
  - **MEDIUM** — Compose file `compose.yaml` service `nc` has no healthcheck; readiness and restart diagnosis are weaker.
  - **MEDIUM** — Compose file `compose.yaml` service `nc` publishes host port `80:80`; verify exposure, firewall, and reverse-proxy intent.

### docker-awesome-compose-prometheus-grafana

- Source: https://raw.githubusercontent.com/docker/awesome-compose/master/prometheus-grafana/compose.yaml
- Why included: Official Docker observability sample; useful low-friction parser check for monitoring stacks.
- Result: 1 compose file(s), 2 services, 17 findings.
- Top review prompts:
  - **HIGH** — Compose file `compose.yaml` service `grafana` environment key `GF_SECURITY_ADMIN_PASSWORD` looks secret-like; use Docker secrets or external secret injection.
  - **MEDIUM** — Compose file `compose.yaml` service `prometheus` image has no explicit tag or digest.
  - **MEDIUM** — Compose file `compose.yaml` service `prometheus` has no healthcheck; readiness and restart diagnosis are weaker.
  - **MEDIUM** — Compose file `compose.yaml` service `prometheus` publishes host port `9090:9090`; verify exposure, firewall, and reverse-proxy intent.
  - **MEDIUM** — Compose file `compose.yaml` service `grafana` image has no explicit tag or digest.

### immich-server-compose

- Source: https://raw.githubusercontent.com/immich-app/immich/main/docker/docker-compose.yml
- Why included: Popular photo/self-hosted app with a real multi-service Compose file.
- Result: 1 compose file(s), 4 services, 26 findings.
- Top review prompts:
  - **HIGH** — Compose file `docker-compose.yml` service `database` environment key `POSTGRES_PASSWORD` looks secret-like; use Docker secrets or external secret injection.
  - **MEDIUM** — Compose file `docker-compose.yml` service `immich-server` publishes host port `2283:2283`; verify exposure, firewall, and reverse-proxy intent.
  - **MEDIUM** — Compose file `docker-compose.yml` service `immich-server` mounts sensitive host path `/etc/localtime`.
  - **LOW** — Compose file `docker-compose.yml` defines services but no explicit top-level networks; default network policy may be implicit.
  - **LOW** — Compose file `docker-compose.yml` defines no top-level secrets; verify secret injection approach.

### n8n-hosting-with-postgres-compose

- Source: https://raw.githubusercontent.com/n8n-io/n8n-hosting/main/docker-compose/withPostgres/docker-compose.yml
- Why included: Popular automation/self-hosting example with application + Postgres services.
- Result: 1 compose file(s), 3 services, 23 findings.
- Top review prompts:
  - **HIGH** — Compose file `docker-compose.yml` service `postgres` environment key `POSTGRES_PASSWORD` looks secret-like; use Docker secrets or external secret injection.
  - **HIGH** — Compose file `docker-compose.yml` service `postgres` environment key `POSTGRES_NON_ROOT_PASSWORD` looks secret-like; use Docker secrets or external secret injection.
  - **HIGH** — Compose file `docker-compose.yml` service `n8n` environment key `DB_POSTGRESDB_PASSWORD` looks secret-like; use Docker secrets or external secret injection.
  - **HIGH** — Compose file `docker-compose.yml` service `n8n` environment key `N8N_RUNNERS_AUTH_TOKEN` looks secret-like; use Docker secrets or external secret injection.
  - **HIGH** — Compose file `docker-compose.yml` service `n8n-runner` environment key `N8N_RUNNERS_AUTH_TOKEN` looks secret-like; use Docker secrets or external secret injection.

## Interpretation

The goal is not to claim these public projects are misconfigured. Findings are static review prompts that show what a buyer-facing self-hosted stack review can surface quickly from Compose files alone.

Useful next product step: package this as a validation appendix for a Home Server / Self-hosted Stack Review offer, with clear wording that the tool is a local triage scanner, not a managed audit service.
