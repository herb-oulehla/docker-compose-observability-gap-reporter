#!/usr/bin/env python3
"""
Docker Compose observability gap reporter v0.2
Read-only local analyzer. No Docker daemon, no network, no container start.

Usage:
  python3 docker-compose-observability-gap-reporter-v0.2.py /path/to/repo /path/to/report.md
  python3 docker-compose-observability-gap-reporter-v0.2.py /path/to/repo /path/to/report.json --format json
  python3 docker-compose-observability-gap-reporter-v0.2.py /path/to/repo /path/to/summary.md --format step-summary
  python3 docker-compose-observability-gap-reporter-v0.2.py /path/to/repo /path/to/ha-report.md --profile home-assistant
"""
from __future__ import annotations

import argparse
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

SEVERITY_ORDER = {"low": 1, "medium": 2, "high": 3}
COMPOSE_NAMES = {
    "compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml",
    "compose.override.yaml", "compose.override.yml", "docker-compose.override.yaml", "docker-compose.override.yml",
}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".idea", ".vs", "bin", "obj"}
SECRET_KEY_RE = re.compile(r"(password|passwd|pwd|secret|token|apikey|api_key|access_key|connectionstring|connection_string|private_key)", re.IGNORECASE)
SENSITIVE_MOUNTS = ["/var/run/docker.sock", "/etc", "/root", "/home", "/var/lib/docker", "/proc", "/sys"]
OBSERVABILITY_LABEL_RE = re.compile(r"(^|[^A-Za-z0-9])(prometheus|metrics?|grafana|traefik|scrape|logging|otel|opentelemetry)([^A-Za-z0-9]|$)", re.IGNORECASE)
PORT_SPEC_RE = re.compile(r"^(?:\d{1,5}|(?:\d{1,3}\.){3}\d{1,3}:\d{1,5}|\[[0-9A-Fa-f:.]+\]:\d{1,5}):\d{1,5}(?:/(?:tcp|udp))?$")
LIST_ITEM_MAPPING_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*:\s*")
WINDOWS_DRIVE_PATH_RE = re.compile(r"^[A-Za-z]:[\\\\/]")
HA_PROFILE = "home-assistant"
GENERIC_PROFILE = "generic"
SUPPORTED_PROFILES = {GENERIC_PROFILE, HA_PROFILE}
HA_SERVICE_PATTERNS = {
    "home_assistant": ("Home Assistant", re.compile(r"(^|[/:_])(homeassistant|home-assistant)([/:_-]|$)", re.IGNORECASE)),
    "mqtt": ("Mosquitto/MQTT", re.compile(r"(^|[/:_-])(mosquitto|mqtt)([/:_-]|$)", re.IGNORECASE)),
    "zigbee2mqtt": ("Zigbee2MQTT", re.compile(r"(^|[/:_-])zigbee2mqtt([/:_-]|$)", re.IGNORECASE)),
    "esphome": ("ESPHome", re.compile(r"(^|[/:_-])esphome([/:_-]|$)", re.IGNORECASE)),
    "matter": ("Matter server", re.compile(r"(^|[/:_-])(matter-server|python-matter-server|matter_server)([/:_-]|$)", re.IGNORECASE)),
    "node_red": ("Node-RED", re.compile(r"(^|[/:_-])(node-red|nodered|node_red)([/:_-]|$)", re.IGNORECASE)),
}


def find_compose_files(root: Path):
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        base = Path(dirpath)
        for filename in filenames:
            if filename in COMPOSE_NAMES:
                out.append(base / filename)
    return sorted(out)


def read_text(path: Path, limit=500_000):
    try:
        raw = path.read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        return "", f"read error: {exc}", False
    truncated = len(raw) > limit
    return raw[:limit], None, truncated


def safe_relative(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def generated_at_iso(explicit=None):
    if explicit:
        return explicit
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch is not None:
        try:
            return datetime.fromtimestamp(int(epoch), timezone.utc).isoformat()
        except ValueError:
            pass
    return datetime.now(timezone.utc).isoformat()


def parse_scalar(value):
    value = value.strip()
    if value == "":
        return ""
    if value in {"{}", "[]"}:
        return {} if value == "{}" else []
    if value.lower() in {"true", "false"}:
        return value.lower() == "true"
    if value.lower() in {"null", "~"}:
        return None
    if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
        return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        try:
            return json.loads(value.replace("'", '"'))
        except Exception:
            inner = value[1:-1].strip()
            return [parse_scalar(p.strip()) for p in inner.split(",") if p.strip()]
    if value.startswith("{") and value.endswith("}"):
        try:
            return json.loads(value.replace("'", '"'))
        except Exception:
            return value
    try:
        if re.fullmatch(r"-?\d+", value):
            return int(value)
    except Exception:
        pass
    return value


def strip_comment(line):
    in_single = False
    in_double = False
    escaped = False
    for i, ch in enumerate(line):
        if in_double and escaped:
            escaped = False
            continue
        if in_double and ch == "\\":
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double and (i == 0 or line[i - 1].isspace()):
            return line[:i]
    return line


def prepare_yaml_lines(text):
    lines = []
    for raw in text.splitlines():
        raw = strip_comment(raw.rstrip("\n\r"))
        if not raw.strip():
            continue
        leading = raw[:len(raw) - len(raw.lstrip())]
        if "\t" in leading:
            raise ValueError("tab indentation is not supported in Compose YAML; use spaces")
        indent = len(raw) - len(raw.lstrip(" "))
        lines.append((indent, raw.strip()))
    return lines


def is_list_item_mapping_token(item_token):
    if item_token.startswith(('"', "'")):
        return False
    if WINDOWS_DRIVE_PATH_RE.match(item_token):
        return False
    return bool(LIST_ITEM_MAPPING_RE.match(item_token))


def parse_simple_yaml(text):
    """Small YAML subset parser for common Compose files when PyYAML is unavailable."""
    lines = prepare_yaml_lines(text)

    def parse_block(index, indent):
        container = None
        while index < len(lines):
            cur_indent, token = lines[index]
            if cur_indent < indent:
                break
            if cur_indent > indent:
                break
            if token.startswith("- "):
                if container is None:
                    container = []
                item_token = token[2:].strip()
                if item_token == "":
                    child, index = parse_block(index + 1, cur_indent + 2)
                    container.append(child)
                    continue
                if is_list_item_mapping_token(item_token):
                    key, val = item_token.split(":", 1)
                    item = {key.strip(): parse_scalar(val.strip()) if val.strip() else {}}
                    index += 1
                    if val.strip() == "" and index < len(lines) and lines[index][0] > cur_indent:
                        child, index = parse_block(index, lines[index][0])
                        item[key.strip()] = child
                    if index < len(lines) and lines[index][0] > cur_indent:
                        extra, index = parse_block(index, lines[index][0])
                        if isinstance(extra, dict):
                            item.update(extra)
                    container.append(item)
                    continue
                container.append(parse_scalar(item_token))
                index += 1
                continue
            if container is None:
                container = {}
            if ":" not in token:
                index += 1
                continue
            key, val = token.split(":", 1)
            key = key.strip()
            val = val.strip()
            index += 1
            if val == "":
                if index < len(lines) and lines[index][0] > cur_indent:
                    child, index = parse_block(index, lines[index][0])
                    container[key] = child
                else:
                    container[key] = {}
            else:
                container[key] = parse_scalar(val)
        return container if container is not None else {}, index

    parsed, _ = parse_block(0, 0)
    return parsed


def load_compose(path: Path):
    text, read_error, truncated = read_text(path)
    if read_error:
        raise ValueError(read_error)
    if truncated:
        raise ValueError("compose file exceeds 500000 byte read limit; refusing partial parse")
    if not text.strip():
        return {}, "empty"
    try:
        import yaml  # type: ignore
    except ImportError:
        return parse_simple_yaml(text), "simple-yaml"
    loaded = yaml.safe_load(text) or {}
    return loaded, "pyyaml"


def as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return list(value.values())
    return [value]


def mapping_items(value):
    if isinstance(value, dict):
        return value.items()
    if isinstance(value, list):
        items = []
        for item in value:
            if isinstance(item, str):
                if "=" in item:
                    k, v = item.split("=", 1)
                    items.append((k, v))
                elif item.strip():
                    items.append((item.strip(), None))
            elif isinstance(item, dict):
                items.extend(item.items())
        return items
    return []


def is_host_port(port):
    if isinstance(port, dict):
        return bool(port.get("published") or port.get("mode") == "host")
    if not isinstance(port, str):
        return False
    # 80 means expose-only in compose; 8080:80, 127.0.0.1:8080:80 and [::1]:8080:80 publish host ports.
    return bool(PORT_SPEC_RE.match(port.strip()))


def image_has_mutable_or_missing_tag(image):
    if not isinstance(image, str) or not image.strip():
        return None
    image = image.strip()
    # digest pin is acceptable even with a tag.
    if "@sha256:" in image:
        return None
    last = image.rsplit("/", 1)[-1]
    if ":" not in last:
        return "missing"
    tag = last.rsplit(":", 1)[-1]
    if tag.lower() in {"latest", "edge", "stable", "main", "master", "dev"}:
        return tag
    return None


def depends_on_without_health_condition(depends_on):
    if not depends_on:
        return False
    if isinstance(depends_on, list):
        return True
    if isinstance(depends_on, dict):
        for cfg in depends_on.values():
            if not isinstance(cfg, dict) or cfg.get("condition") != "service_healthy":
                return True
    return False


def has_resource_limits(service):
    if not isinstance(service, dict):
        return False
    if service.get("mem_limit") or service.get("cpus") or service.get("cpu_shares"):
        return True
    deploy = service.get("deploy")
    if isinstance(deploy, dict):
        resources = deploy.get("resources")
        if isinstance(resources, dict) and (resources.get("limits") or resources.get("reservations")):
            return True
    return False


def labels_have_observability(labels):
    if isinstance(labels, dict):
        text = "\n".join(f"{k}={v}" for k, v in labels.items())
    elif isinstance(labels, list):
        text = "\n".join(str(x) for x in labels)
    else:
        text = ""
    return bool(OBSERVABILITY_LABEL_RE.search(text))


def split_volume_spec(value: str):
    # Compose short syntax is source:target[:mode]. Split from the right so Windows
    # drive-letter host paths such as C:\Users\me\ha:/config keep their source.
    if re.match(r"^[A-Za-z]:[\\/]", value):
        sep = value.find(":", 2)
        if sep != -1:
            source = value[:sep]
            rest = value[sep + 1:]
            target = rest.split(":", 1)[0]
            return source, target
    parts = value.split(":", 2)
    if len(parts) >= 2:
        return parts[0], parts[1]
    return value, ""


def volume_source(volume):
    if isinstance(volume, dict):
        return str(volume.get("source") or "")
    if isinstance(volume, str):
        return split_volume_spec(volume)[0]
    return ""


def volume_target(volume):
    if isinstance(volume, dict):
        return str(volume.get("target") or "")
    if isinstance(volume, str):
        return split_volume_spec(volume)[1]
    return ""


def service_identity_text(name, service):
    if not isinstance(service, dict):
        return str(name)
    bits = [str(name), str(service.get("image") or ""), str(service.get("container_name") or "")]
    return " ".join(bits)


def detect_ha_service_kinds(name, service):
    text = service_identity_text(name, service)
    kinds = [kind for kind, (_label, pattern) in HA_SERVICE_PATTERNS.items() if pattern.search(text)]
    if "zigbee2mqtt" in kinds and "mqtt" in kinds:
        kinds.remove("mqtt")
    return kinds


def format_device_mapping(device):
    if isinstance(device, dict):
        return str(device.get("source") or device.get("path_on_host") or device.get("cgroup_permissions") or "")
    return str(device)


def raw_serial_paths(service):
    paths = []
    if not isinstance(service, dict):
        return paths
    for vol in as_list(service.get("volumes")):
        src = volume_source(vol)
        if src.startswith("/dev/tty"):
            paths.append(src)
    for dev in as_list(service.get("devices")):
        src = format_device_mapping(dev).split(":", 1)[0]
        if src.startswith("/dev/tty"):
            paths.append(src)
    return paths


def analyze_home_assistant_service(compose_path, name, service):
    findings = []
    kinds = detect_ha_service_kinds(name, service)
    if not kinds:
        return findings

    labels = [HA_SERVICE_PATTERNS[kind][0] for kind in kinds]
    findings.append(("low", f"Compose file `{compose_path}` service `{name}` appears to be a {'/'.join(labels)} service; apply Home Assistant container-stack review checks."))

    if isinstance(service, dict):
        for vol in as_list(service.get("volumes")):
            if volume_target(vol) == "/config":
                src = volume_source(vol) or "<anonymous>"
                findings.append(("low", f"Compose file `{compose_path}` service `{name}` maps a host path to `/config` (`{src}`); verify backups, ownership, and restore procedure."))

        for serial in raw_serial_paths(service):
            findings.append(("medium", f"Compose file `{compose_path}` service `{name}` uses raw serial device `{serial}`; prefer `/dev/serial/by-id/` for stable Zigbee/Z-Wave/Thread adapter mapping."))

    return findings


def analyze_service(compose_path, name, service, all_service_names):
    findings = []
    if not isinstance(service, dict):
        findings.append(("high", f"Compose file `{compose_path}` service `{name}` is not a mapping; unable to analyze safely."))
        return findings

    image = service.get("image")
    build = service.get("build")
    if not image and not build:
        findings.append(("medium", f"Compose file `{compose_path}` service `{name}` has neither `image` nor `build`; deployment source is unclear."))
    tag_issue = image_has_mutable_or_missing_tag(image)
    if tag_issue:
        if tag_issue == "missing":
            findings.append(("medium", f"Compose file `{compose_path}` service `{name}` image has no explicit tag or digest."))
        else:
            findings.append(("medium", f"Compose file `{compose_path}` service `{name}` uses mutable image tag `{tag_issue}`."))

    if not service.get("healthcheck"):
        findings.append(("medium", f"Compose file `{compose_path}` service `{name}` has no healthcheck; readiness and restart diagnosis are weaker."))
    else:
        health = service.get("healthcheck")
        if isinstance(health, dict) and health.get("disable") is True:
            findings.append(("medium", f"Compose file `{compose_path}` service `{name}` disables healthcheck."))

    if not service.get("restart"):
        findings.append(("medium", f"Compose file `{compose_path}` service `{name}` has no restart policy."))
    elif str(service.get("restart")).lower() == "always":
        findings.append(("low", f"Compose file `{compose_path}` service `{name}` uses `restart: always`; verify this is intended for maintenance windows."))

    ports = as_list(service.get("ports"))
    for port in ports:
        if is_host_port(port):
            findings.append(("medium", f"Compose file `{compose_path}` service `{name}` publishes host port `{port}`; verify exposure, firewall, and reverse-proxy intent."))

    if depends_on_without_health_condition(service.get("depends_on")):
        findings.append(("low", f"Compose file `{compose_path}` service `{name}` uses `depends_on` without `condition: service_healthy`; startup ordering may not mean readiness."))

    if not has_resource_limits(service):
        findings.append(("low", f"Compose file `{compose_path}` service `{name}` has no obvious CPU/memory limits or reservations."))

    logging = service.get("logging")
    if not logging:
        findings.append(("low", f"Compose file `{compose_path}` service `{name}` has no explicit logging policy; log rotation may depend on daemon defaults."))
    elif isinstance(logging, dict) and logging.get("driver") == "json-file":
        options = logging.get("options") if isinstance(logging.get("options"), dict) else {}
        if not (options.get("max-size") and options.get("max-file")):
            findings.append(("medium", f"Compose file `{compose_path}` service `{name}` uses json-file logging without max-size/max-file rotation."))

    if not labels_have_observability(service.get("labels")):
        findings.append(("low", f"Compose file `{compose_path}` service `{name}` has no obvious observability/metrics labels."))

    if service.get("privileged") is True:
        findings.append(("high", f"Compose file `{compose_path}` service `{name}` runs with `privileged: true`."))
    if service.get("network_mode") == "host":
        findings.append(("high", f"Compose file `{compose_path}` service `{name}` uses `network_mode: host`; verify isolation and port exposure."))
    if service.get("pid") == "host":
        findings.append(("medium", f"Compose file `{compose_path}` service `{name}` uses `pid: host`; verify isolation requirement."))
    if service.get("container_name"):
        findings.append(("low", f"Compose file `{compose_path}` service `{name}` sets `container_name`; this can reduce scaling/portability."))

    caps = as_list(service.get("cap_add"))
    if caps:
        findings.append(("medium", f"Compose file `{compose_path}` service `{name}` adds Linux capabilities `{', '.join(map(str, caps))}`; verify least privilege."))

    for vol in as_list(service.get("volumes")):
        src = volume_source(vol)
        if any(src == sensitive or src.startswith(sensitive + "/") for sensitive in SENSITIVE_MOUNTS):
            sev = "high" if src == "/var/run/docker.sock" else "medium"
            findings.append((sev, f"Compose file `{compose_path}` service `{name}` mounts sensitive host path `{src}`."))

    for key, _value in mapping_items(service.get("environment")):
        if SECRET_KEY_RE.search(str(key)):
            findings.append(("high", f"Compose file `{compose_path}` service `{name}` environment key `{key}` looks secret-like; use Docker secrets or external secret injection."))

    return findings


def load_suppressions(suppression_path: Path | None):
    if not suppression_path:
        return [], []
    if not suppression_path.exists():
        return [], [("low", f"Suppression config `{suppression_path}` was requested but does not exist.")]
    try:
        payload = json.loads(suppression_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [], [("medium", f"Suppression config `{suppression_path}` could not be parsed: {exc}")]
    suppressions = payload.get("suppressions", [])
    if not isinstance(suppressions, list):
        return [], [("medium", f"Suppression config `{suppression_path}` must contain a `suppressions` list.")]
    return suppressions, []


def suppression_matches(suppression, severity, message):
    if not isinstance(suppression, dict):
        return False
    wanted_sev = str(suppression.get("severity", "")).lower().strip()
    if wanted_sev and wanted_sev != severity:
        return False
    match = str(suppression.get("match", "")).strip()
    if match and match.lower() in message.lower():
        return True
    regex = str(suppression.get("regex", "")).strip()
    if regex:
        try:
            return re.search(regex, message, re.IGNORECASE) is not None
        except re.error:
            return False
    return False


def apply_suppressions(findings, suppressions):
    kept = []
    suppressed = []
    for severity, message in findings:
        hit = next((s for s in suppressions if suppression_matches(s, severity, message)), None)
        if hit:
            suppressed.append({
                "severity": severity,
                "match": hit.get("match") or hit.get("regex") or "",
                "reason": hit.get("reason", ""),
            })
        else:
            kept.append((severity, message))
    return kept, suppressed


def scan(root: Path, suppression_path: Path | None = None, profile: str = GENERIC_PROFILE):
    if profile not in SUPPORTED_PROFILES:
        raise ValueError(f"Unsupported profile `{profile}`. Expected one of: {', '.join(sorted(SUPPORTED_PROFILES))}.")
    root = Path(root).resolve()
    compose_files = find_compose_files(root)
    findings = []
    compose_summaries = []
    service_summaries = []
    all_service_names = set()
    parsed_files = []
    ha_services_found = set()

    if not compose_files:
        findings.append(("low", "No Docker Compose files found."))

    for path in compose_files:
        rel = safe_relative(path, root)
        try:
            compose, parser = load_compose(path)
        except Exception as exc:
            findings.append(("high", f"Compose file `{rel}` could not be parsed: {exc}"))
            continue
        services = compose.get("services") if isinstance(compose, dict) else None
        if not isinstance(services, dict):
            findings.append(("high", f"Compose file `{rel}` has no top-level `services` mapping."))
            services = {}
        all_service_names.update(services.keys())
        parsed_files.append((rel, compose, services, parser))
        compose_summaries.append({"path": rel, "parser": parser, "services": sorted(services.keys())})

    for rel, compose, services, parser in parsed_files:
        networks = compose.get("networks") if isinstance(compose, dict) else {}
        volumes = compose.get("volumes") if isinstance(compose, dict) else {}
        secrets = compose.get("secrets") if isinstance(compose, dict) else {}
        if services and not networks:
            findings.append(("low", f"Compose file `{rel}` defines services but no explicit top-level networks; default network policy may be implicit."))
        if services and not volumes:
            findings.append(("low", f"Compose file `{rel}` defines services but no named volumes; verify persistence/backups for stateful services."))
        if services and not secrets:
            findings.append(("low", f"Compose file `{rel}` defines no top-level secrets; verify secret injection approach."))
        for name, service in services.items():
            ha_kinds = detect_ha_service_kinds(name, service) if profile == HA_PROFILE else []
            ha_services_found.update(ha_kinds)
            service_summaries.append({
                "compose_file": rel,
                "name": name,
                "image": service.get("image") if isinstance(service, dict) else None,
                "has_healthcheck": isinstance(service, dict) and bool(service.get("healthcheck")),
                "has_restart": isinstance(service, dict) and bool(service.get("restart")),
                "published_ports": [str(p) for p in as_list(service.get("ports") if isinstance(service, dict) else []) if is_host_port(p)],
                "ha_service_kinds": ha_kinds,
            })
            findings.extend(analyze_service(rel, name, service, all_service_names))
            if profile == HA_PROFILE:
                findings.extend(analyze_home_assistant_service(rel, name, service))

    if profile == HA_PROFILE and ha_services_found:
        findings.append(("low", "Home Assistant add-ons are not available in plain container installs; use separate Compose services for Mosquitto/MQTT, Zigbee2MQTT, ESPHome, Matter server, Node-RED, backups, and observability integrations."))

    if suppression_path is None:
        default_suppression = root / ".compose-observability-suppressions.json"
        suppression_path = default_suppression if default_suppression.exists() else None
    suppressions, suppression_config_findings = load_suppressions(suppression_path)
    findings.extend(suppression_config_findings)
    findings, suppressed = apply_suppressions(findings, suppressions)

    return {
        "root": ".",
        "profile": profile,
        "generated_at": generated_at_iso(),
        "compose_files": [safe_relative(p, root) for p in compose_files],
        "compose_summaries": compose_summaries,
        "service_count": len(service_summaries),
        "service_summaries": service_summaries,
        "findings": findings,
        "suppression_config": str(suppression_path) if suppression_path else None,
        "suppressed_findings": suppressed,
        "suppressed_findings_count": len(suppressed),
    }


def sorted_findings(data):
    return sorted(data["findings"], key=lambda item: -SEVERITY_ORDER.get(item[0], 0))


def severity_counts(findings):
    counts = Counter(sev for sev, _msg in findings)
    return {"high": counts.get("high", 0), "medium": counts.get("medium", 0), "low": counts.get("low", 0)}


def json_ready(data):
    out = dict(data)
    out["findings"] = [{"severity": sev, "message": msg} for sev, msg in data["findings"]]
    return out


def markdown(data):
    findings = sorted_findings(data)
    counts = severity_counts(findings)
    lines = ["# Docker Compose observability gap report", ""]
    lines.append(f"Generated: `{data['generated_at']}`")
    lines.append(f"Repo: `{data['root']}`")
    lines.append(f"Profile: `{data.get('profile', GENERIC_PROFILE)}`")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- Compose files: {len(data['compose_files'])}")
    lines.append(f"- Services: {data['service_count']}")
    lines.append(f"- Findings: {len(findings)}")
    lines.append(f"- Suppressed findings: {data.get('suppressed_findings_count', 0)}")
    lines.append(f"- High / medium / low: {counts['high']} / {counts['medium']} / {counts['low']}")
    lines.append("")
    lines.append("## Compose files")
    lines.append("")
    if not data["compose_summaries"]:
        lines.append("No Compose files found.")
    for item in data["compose_summaries"]:
        lines.append(f"- `{item['path']}` — parser: `{item['parser']}`, services: {', '.join(item['services']) or 'none'}")
    lines.append("")
    lines.append("## Service summary")
    lines.append("")
    if not data["service_summaries"]:
        lines.append("No services found.")
    else:
        lines.append("| Compose file | Service | Image | Healthcheck | Restart | Published ports |")
        lines.append("|---|---|---|---:|---:|---|")
        for svc in data["service_summaries"]:
            lines.append(f"| `{svc['compose_file']}` | `{svc['name']}` | `{svc.get('image') or ''}` | {str(svc['has_healthcheck']).lower()} | {str(svc['has_restart']).lower()} | {', '.join(svc['published_ports']) or ''} |")
    lines.append("")
    lines.append("## Findings")
    lines.append("")
    if not findings:
        lines.append("No obvious Compose observability gaps from static read-only scan.")
    else:
        for sev, message in findings:
            lines.append(f"- **{sev.upper()}** — {message}")
    if data.get("suppressed_findings"):
        lines.append("")
        lines.append("## Suppressed findings")
        lines.append("")
        for item in data["suppressed_findings"]:
            reason = f" Reason: {item['reason']}" if item.get("reason") else ""
            match = f" Match: `{item['match']}`" if item.get("match") else ""
            lines.append(f"- **{item['severity'].upper()}** — suppressed finding details hidden by default.{match}{reason}")
    lines.append("")
    lines.append("## Limits")
    lines.append("")
    lines.append("This is a read-only static triage scan. It does not start containers, contact the Docker daemon, validate live health, inspect firewall state, or prove production readiness. Treat findings as review prompts.")
    return "\n".join(lines) + "\n"


def step_summary(data):
    findings = sorted_findings(data)
    counts = severity_counts(findings)
    lines = ["## Docker Compose observability summary", ""]
    lines.append(f"- Profile: **{data.get('profile', GENERIC_PROFILE)}**")
    lines.append(f"- Compose files: **{len(data['compose_files'])}**")
    lines.append(f"- Services: **{data['service_count']}**")
    lines.append(f"- Findings: **{len(findings)}**")
    lines.append(f"- Suppressed findings: **{data.get('suppressed_findings_count', 0)}**")
    lines.append("")
    lines.append("| Severity | Count |")
    lines.append("|---|---:|")
    lines.append(f"| High | {counts['high']} |")
    lines.append(f"| Medium | {counts['medium']} |")
    lines.append(f"| Low | {counts['low']} |")
    lines.append("")
    if findings:
        lines.append("### Findings")
        lines.append("")
        for sev, message in findings[:20]:
            lines.append(f"- **{sev.upper()}** — {message}")
    else:
        lines.append("No obvious Compose observability gaps from static read-only scan.")
    return "\n".join(lines) + "\n"


def fail_on_exit_code(data, fail_on):
    if not fail_on:
        return 0
    threshold = SEVERITY_ORDER[fail_on]
    for sev, _msg in data["findings"]:
        if SEVERITY_ORDER.get(sev, 0) >= threshold:
            return 1
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only Docker Compose observability gap reporter")
    parser.add_argument("root", nargs="?", help="Repository/directory root to scan")
    parser.add_argument("out", nargs="?", help="Output report path")
    parser.add_argument("--format", choices=["md", "json", "step-summary"], default="md")
    parser.add_argument("--suppressions", help="Optional JSON suppression config path. Defaults to .compose-observability-suppressions.json if present in scan root.")
    parser.add_argument("--fail-on", choices=["low", "medium", "high"], help="Return exit code 1 when findings at this severity or higher remain after suppressions.")
    parser.add_argument("--generated-at", help="Override generated_at timestamp for reproducible reports.")
    parser.add_argument("--profile", choices=sorted(SUPPORTED_PROFILES), default=GENERIC_PROFILE, help="Analysis profile. `generic` preserves v0.1 behavior; `home-assistant` adds HA container-stack checks.")
    args = parser.parse_args(argv)
    if not args.root:
        print(__doc__.strip())
        return 2
    root = Path(args.root).resolve()
    suffix = "json" if args.format == "json" else "md"
    out = Path(args.out).resolve() if args.out else root / f"docker-compose-observability-gap-report.{suffix}"
    suppression_path = Path(args.suppressions).resolve() if args.suppressions else None
    data = scan(root, suppression_path=suppression_path, profile=args.profile)
    if args.generated_at:
        data["generated_at"] = args.generated_at
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.format == "json":
        out.write_text(json.dumps(json_ready(data), ensure_ascii=False, indent=2), encoding="utf-8")
    elif args.format == "step-summary":
        out.write_text(step_summary(data), encoding="utf-8")
    else:
        out.write_text(markdown(data), encoding="utf-8")
    exit_code = fail_on_exit_code(data, args.fail_on)
    print(json.dumps({"report": str(out), "compose_files": len(data["compose_files"]), "services": data["service_count"], "findings": len(data["findings"]), "suppressed": data.get("suppressed_findings_count", 0), "format": args.format, "profile": data.get("profile", GENERIC_PROFILE), "exit_code": exit_code}, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

