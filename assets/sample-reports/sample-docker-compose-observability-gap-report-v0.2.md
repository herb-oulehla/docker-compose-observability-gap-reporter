# Docker Compose observability gap report

Generated: `2026-06-09T19:59:16.063043+00:00`
Repo: `tools/docker-compose-observability-gap-reporter/sample-home-assistant-compose-repo`
Profile: `home-assistant`

## Summary

- Compose files: 1
- Services: 6
- Findings: 53
- Suppressed findings: 0
- High / medium / low: 4 / 18 / 31

## Compose files

- `compose.yaml` — parser: `pyyaml`, services: esphome, homeassistant, matter-server, mosquitto, nodered, zigbee2mqtt

## Service summary

| Compose file | Service | Image | Healthcheck | Restart | Published ports |
|---|---|---|---:|---:|---|
| `compose.yaml` | `homeassistant` | `ghcr.io/home-assistant/home-assistant:stable` | false | false |  |
| `compose.yaml` | `mosquitto` | `eclipse-mosquitto:2` | false | true |  |
| `compose.yaml` | `zigbee2mqtt` | `koenkk/zigbee2mqtt:latest` | false | false |  |
| `compose.yaml` | `esphome` | `ghcr.io/esphome/esphome:2025.1` | false | false |  |
| `compose.yaml` | `matter-server` | `ghcr.io/home-assistant-libs/python-matter-server:stable` | false | false |  |
| `compose.yaml` | `nodered` | `nodered/node-red:latest` | false | false | 1880:1880 |

## Findings

- **HIGH** — Compose file `compose.yaml` service `homeassistant` uses `network_mode: host`; verify isolation and port exposure.
- **HIGH** — Compose file `compose.yaml` service `homeassistant` environment key `HA_TOKEN` looks secret-like; use Docker secrets or external secret injection.
- **HIGH** — Compose file `compose.yaml` service `esphome` uses `network_mode: host`; verify isolation and port exposure.
- **HIGH** — Compose file `compose.yaml` service `matter-server` uses `network_mode: host`; verify isolation and port exposure.
- **MEDIUM** — Compose file `compose.yaml` service `homeassistant` uses mutable image tag `stable`.
- **MEDIUM** — Compose file `compose.yaml` service `homeassistant` has no healthcheck; readiness and restart diagnosis are weaker.
- **MEDIUM** — Compose file `compose.yaml` service `homeassistant` has no restart policy.
- **MEDIUM** — Compose file `compose.yaml` service `homeassistant` uses raw serial device `/dev/ttyUSB0`; prefer `/dev/serial/by-id/` for stable Zigbee/Z-Wave/Thread adapter mapping.
- **MEDIUM** — Compose file `compose.yaml` service `mosquitto` has no healthcheck; readiness and restart diagnosis are weaker.
- **MEDIUM** — Compose file `compose.yaml` service `zigbee2mqtt` uses mutable image tag `latest`.
- **MEDIUM** — Compose file `compose.yaml` service `zigbee2mqtt` has no healthcheck; readiness and restart diagnosis are weaker.
- **MEDIUM** — Compose file `compose.yaml` service `zigbee2mqtt` has no restart policy.
- **MEDIUM** — Compose file `compose.yaml` service `zigbee2mqtt` uses raw serial device `/dev/ttyACM0`; prefer `/dev/serial/by-id/` for stable Zigbee/Z-Wave/Thread adapter mapping.
- **MEDIUM** — Compose file `compose.yaml` service `esphome` has no healthcheck; readiness and restart diagnosis are weaker.
- **MEDIUM** — Compose file `compose.yaml` service `esphome` has no restart policy.
- **MEDIUM** — Compose file `compose.yaml` service `matter-server` uses mutable image tag `stable`.
- **MEDIUM** — Compose file `compose.yaml` service `matter-server` has no healthcheck; readiness and restart diagnosis are weaker.
- **MEDIUM** — Compose file `compose.yaml` service `matter-server` has no restart policy.
- **MEDIUM** — Compose file `compose.yaml` service `nodered` uses mutable image tag `latest`.
- **MEDIUM** — Compose file `compose.yaml` service `nodered` has no healthcheck; readiness and restart diagnosis are weaker.
- **MEDIUM** — Compose file `compose.yaml` service `nodered` has no restart policy.
- **MEDIUM** — Compose file `compose.yaml` service `nodered` publishes host port `1880:1880`; verify exposure, firewall, and reverse-proxy intent.
- **LOW** — Compose file `compose.yaml` defines services but no explicit top-level networks; default network policy may be implicit.
- **LOW** — Compose file `compose.yaml` defines services but no named volumes; verify persistence/backups for stateful services.
- **LOW** — Compose file `compose.yaml` defines no top-level secrets; verify secret injection approach.
- **LOW** — Compose file `compose.yaml` service `homeassistant` has no obvious CPU/memory limits or reservations.
- **LOW** — Compose file `compose.yaml` service `homeassistant` has no explicit logging policy; log rotation may depend on daemon defaults.
- **LOW** — Compose file `compose.yaml` service `homeassistant` has no obvious observability/metrics labels.
- **LOW** — Compose file `compose.yaml` service `homeassistant` appears to be a Home Assistant service; apply Home Assistant container-stack review checks.
- **LOW** — Compose file `compose.yaml` service `homeassistant` maps a host path to `/config` (`./homeassistant`); verify backups, ownership, and restore procedure.
- **LOW** — Compose file `compose.yaml` service `mosquitto` has no obvious CPU/memory limits or reservations.
- **LOW** — Compose file `compose.yaml` service `mosquitto` has no explicit logging policy; log rotation may depend on daemon defaults.
- **LOW** — Compose file `compose.yaml` service `mosquitto` has no obvious observability/metrics labels.
- **LOW** — Compose file `compose.yaml` service `mosquitto` appears to be a Mosquitto/MQTT service; apply Home Assistant container-stack review checks.
- **LOW** — Compose file `compose.yaml` service `zigbee2mqtt` uses `depends_on` without `condition: service_healthy`; startup ordering may not mean readiness.
- **LOW** — Compose file `compose.yaml` service `zigbee2mqtt` has no obvious CPU/memory limits or reservations.
- **LOW** — Compose file `compose.yaml` service `zigbee2mqtt` has no explicit logging policy; log rotation may depend on daemon defaults.
- **LOW** — Compose file `compose.yaml` service `zigbee2mqtt` has no obvious observability/metrics labels.
- **LOW** — Compose file `compose.yaml` service `zigbee2mqtt` appears to be a Mosquitto/MQTT/Zigbee2MQTT service; apply Home Assistant container-stack review checks.
- **LOW** — Compose file `compose.yaml` service `esphome` has no obvious CPU/memory limits or reservations.
- **LOW** — Compose file `compose.yaml` service `esphome` has no explicit logging policy; log rotation may depend on daemon defaults.
- **LOW** — Compose file `compose.yaml` service `esphome` has no obvious observability/metrics labels.
- **LOW** — Compose file `compose.yaml` service `esphome` appears to be a ESPHome service; apply Home Assistant container-stack review checks.
- **LOW** — Compose file `compose.yaml` service `esphome` maps a host path to `/config` (`./esphome`); verify backups, ownership, and restore procedure.
- **LOW** — Compose file `compose.yaml` service `matter-server` has no obvious CPU/memory limits or reservations.
- **LOW** — Compose file `compose.yaml` service `matter-server` has no explicit logging policy; log rotation may depend on daemon defaults.
- **LOW** — Compose file `compose.yaml` service `matter-server` has no obvious observability/metrics labels.
- **LOW** — Compose file `compose.yaml` service `matter-server` appears to be a Home Assistant/Matter server service; apply Home Assistant container-stack review checks.
- **LOW** — Compose file `compose.yaml` service `nodered` has no obvious CPU/memory limits or reservations.
- **LOW** — Compose file `compose.yaml` service `nodered` has no explicit logging policy; log rotation may depend on daemon defaults.
- **LOW** — Compose file `compose.yaml` service `nodered` has no obvious observability/metrics labels.
- **LOW** — Compose file `compose.yaml` service `nodered` appears to be a Node-RED service; apply Home Assistant container-stack review checks.
- **LOW** — Home Assistant add-ons are not available in plain container installs; use separate Compose services for Mosquitto/MQTT, Zigbee2MQTT, ESPHome, Matter server, Node-RED, backups, and observability integrations.

## Limits

This is a read-only static triage scan. It does not start containers, contact the Docker daemon, validate live health, inspect firewall state, or prove production readiness. Treat findings as review prompts.
