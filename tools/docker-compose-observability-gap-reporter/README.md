**Česky** | [English](README.en.md)

# Docker Compose Observability Gap Reporter

Lokální read-only analyzátor pro `Docker Compose` repozitáře. Cílem je rychle najít místa, kde stack nemá jasnou provozní pozorovatelnost, restart/readiness chování, log rotation, bezpečnější port exposure nebo základní guardrails.

Aktuální verze: `v0.2`.

## Co kontroluje

Základní `generic` profil zachovává chování v0.1:

- přítomnost Compose souborů,
- parsování `compose.yaml`, `compose.yml`, `docker-compose.yaml`, `docker-compose.yml` a override variant,
- služby bez `healthcheck`,
- služby bez `restart` policy,
- publikované host porty,
- mutable nebo chybějící image tagy,
- `depends_on` bez `condition: service_healthy`,
- chybějící CPU/memory limity nebo reservations,
- chybějící logging policy nebo log rotation,
- chybějící observability/metrics labels,
- secret-like environment klíče bez vypisování hodnot,
- citlivé host mounty jako `/var/run/docker.sock`,
- `privileged`, `network_mode: host`, `pid: host`, `cap_add`,
- implicitní top-level networks/volumes/secrets.

Profil `home-assistant` navíc přidává HA-specific review prompty:

- detekce služeb Home Assistant, Mosquitto/MQTT, Zigbee2MQTT, ESPHome, Matter server a Node-RED podle názvu/image,
- upozornění na `/config` volume mapping a potřebu záloh/restore postupu,
- preferenci stabilních `/dev/serial/by-id/` cest před raw `/dev/tty*` zařízeními,
- zvýraznění `network_mode: host` v HA stacku,
- missing restart/log rotation zůstávají součástí výstupu,
- poznámku, že Home Assistant add-ons nejsou dostupné v plain container installacích a musí být samostatné Compose služby.

## Bezpečnost

Script je read-only:

- nekontaktuje Docker daemon,
- nespouští kontejnery,
- nevolá síť,
- nečte `.env` hodnoty,
- nevypisuje hodnoty environment proměnných do findingů,
- výstup je statická triage, ne důkaz produkční připravenosti.

## Použití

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

Home Assistant profil:

```bash
python3 docker-compose-observability-gap-reporter-v0.2.py /path/to/repo /path/to/ha-report.md --profile home-assistant
```

CI fail threshold:

```bash
python3 docker-compose-observability-gap-reporter-v0.2.py /path/to/repo /path/to/report.json --format json --fail-on medium
```

## Suppressions

Výchozí suppression soubor je `.compose-observability-suppressions.json` v rootu analyzovaného repozitáře. Lze ho přepsat parametrem `--suppressions`.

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

## Ukázka

```bash
python3 docker-compose-observability-gap-reporter-v0.2.py sample-home-assistant-compose-repo ../../assets/sample-reports/sample-docker-compose-observability-gap-report-v0.2.md --profile home-assistant
```

Ověřený výstup:

```json
{"report": "../../assets/sample-reports/sample-docker-compose-observability-gap-report-v0.2.md", "compose_files": 1, "services": 6, "findings": 53, "suppressed": 0, "format": "md", "profile": "home-assistant", "exit_code": 0}
```

Sample výstupy jsou v `../../assets/sample-reports/`.

Repo obsahuje také low-noise self-hosted fixture, která ukazuje očekávaný tvar lépe udržovaného stacku:

```bash
python3 docker-compose-observability-gap-reporter-v0.2.py sample-low-noise-selfhosted-compose-repo ../../assets/sample-reports/sample-docker-compose-observability-gap-low-noise-v0.2.md
```

Ověřený low-noise výstup:

```json
{"report": "../../assets/sample-reports/sample-docker-compose-observability-gap-low-noise-v0.2.md", "compose_files": 1, "services": 4, "findings": 0, "suppressed": 0, "format": "md", "profile": "generic", "exit_code": 0}
```

Public validation corpus:

```bash
python3 validate_public_compose_examples.py
```

Ověřený public-validation výstup:

```json
{"examples_fetched": 4, "compose_files": 4, "services": 12, "findings": 86, "severity_counts": {"high": 10, "medium": 15, "low": 61}}
```

Výstupy:

- `../../assets/sample-reports/docker-compose-public-validation-2026-06-21.md`
- `../../assets/sample-reports/docker-compose-public-validation-2026-06-21.json`

## Testy

```bash
python3 test_docker_compose_observability_gap_reporter_v02.py -v
```

Ověřený výsledek:

```text
Ran 7 tests ... OK
```

## Limity

- Parser používá PyYAML, pokud je dostupné; jinak vlastní konzervativní subset parser pro běžné Compose soubory.
- Nevyhodnocuje výsledné `docker compose config` sloučení přes CLI.
- Neověřuje firewall, reálné health checks, log agregaci ani živý provoz.
- Findingy jsou review prompt, ne bezpečnostní audit.

