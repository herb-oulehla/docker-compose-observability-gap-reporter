#!/usr/bin/env python3
"""
Fetch a small curated public Docker Compose corpus and run the local read-only
Docker Compose Observability Gap Reporter against it.

This is a validation aid for productization work, not a benchmark. It verifies
that the reporter can parse real public self-hosted Compose examples without
networking from the reporter itself, starting containers, or reading secrets.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import tempfile
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = Path(__file__).with_name("docker-compose-observability-gap-reporter-v0.2.py")
DEFAULT_OUT_MD = ROOT / "assets/sample-reports/docker-compose-public-validation-2026-06-21.md"
DEFAULT_OUT_JSON = ROOT / "assets/sample-reports/docker-compose-public-validation-2026-06-21.json"
MAX_RESPONSE_BYTES = 1_000_000

PUBLIC_EXAMPLES = [
    {
        "name": "docker-awesome-compose-nextcloud-redis-mariadb",
        "source_url": "https://raw.githubusercontent.com/docker/awesome-compose/master/nextcloud-redis-mariadb/compose.yaml",
        "upstream": "docker/awesome-compose",
        "profile": "generic",
        "why": "Official Docker sample for a typical Nextcloud + Redis + MariaDB self-hosted stack.",
    },
    {
        "name": "docker-awesome-compose-prometheus-grafana",
        "source_url": "https://raw.githubusercontent.com/docker/awesome-compose/master/prometheus-grafana/compose.yaml",
        "upstream": "docker/awesome-compose",
        "profile": "generic",
        "why": "Official Docker observability sample; useful low-friction parser check for monitoring stacks.",
    },
    {
        "name": "immich-server-compose",
        "source_url": "https://raw.githubusercontent.com/immich-app/immich/main/docker/docker-compose.yml",
        "upstream": "immich-app/immich",
        "profile": "generic",
        "why": "Popular photo/self-hosted app with a real multi-service Compose file.",
    },
    {
        "name": "n8n-hosting-with-postgres-compose",
        "source_url": "https://raw.githubusercontent.com/n8n-io/n8n-hosting/main/docker-compose/withPostgres/docker-compose.yml",
        "upstream": "n8n-io/n8n-hosting",
        "profile": "generic",
        "why": "Popular automation/self-hosting example with application + Postgres services.",
    },
]


def load_reporter():
    spec = importlib.util.spec_from_file_location("compose_reporter_v02", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def generated_at_iso():
    epoch = __import__("os").environ.get("SOURCE_DATE_EPOCH")
    if epoch is not None:
        try:
            return datetime.fromtimestamp(int(epoch), timezone.utc).isoformat()
        except ValueError:
            pass
    return datetime.now(timezone.utc).isoformat()


def fetch_text(url: str, timeout: int, max_bytes: int = MAX_RESPONSE_BYTES) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Hermes public compose validation"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        status = getattr(response, "status", 200)
        if status and int(status) >= 400:
            raise RuntimeError(f"HTTP {status}")
        raw = response.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise RuntimeError(f"response exceeds {max_bytes} byte limit")
    return raw.decode("utf-8", errors="replace")


def severity_counts(findings):
    counts = Counter(sev for sev, _msg in findings)
    return {"high": counts.get("high", 0), "medium": counts.get("medium", 0), "low": counts.get("low", 0)}


def validate_one(reporter, example, workspace: Path, timeout: int, max_bytes: int = MAX_RESPONSE_BYTES):
    example_root = workspace / example["name"]
    example_root.mkdir(parents=True, exist_ok=True)
    compose_name = "docker-compose.yml" if example["source_url"].endswith(".yml") else "compose.yaml"
    compose_path = example_root / compose_name
    text = fetch_text(example["source_url"], timeout=timeout, max_bytes=max_bytes)
    compose_path.write_text(text, encoding="utf-8")
    data = reporter.scan(example_root, profile=example.get("profile", "generic"))
    findings = data["findings"]
    counts = severity_counts(findings)
    top_findings = [
        {"severity": sev, "message": msg}
        for sev, msg in reporter.sorted_findings(data)[:8]
    ]
    return {
        "name": example["name"],
        "upstream": example["upstream"],
        "source_url": example["source_url"],
        "profile": data["profile"],
        "why": example["why"],
        "compose_files": len(data["compose_files"]),
        "services": data["service_count"],
        "findings": len(findings),
        "severity_counts": counts,
        "parser_modes": sorted({item["parser"] for item in data["compose_summaries"]}),
        "top_findings": top_findings,
    }


def render_markdown(payload):
    lines = [
        "# Docker Compose Observability Gap Reporter — public validation corpus",
        "",
        f"Generated: `{payload['generated_at']}`",
        "",
        "Mode: public raw Compose files only; reporter scan is local/read-only; no Docker daemon, no container start, no customer/private data.",
        "",
        "## Summary",
        "",
        f"- Examples fetched: {payload['examples_fetched']}",
        f"- Failed examples: {len(payload.get('failed_examples', []))}",
        f"- Compose files parsed: {payload['compose_files']}",
        f"- Services scanned: {payload['services']}",
        f"- Findings generated: {payload['findings']}",
        f"- High / medium / low: {payload['severity_counts']['high']} / {payload['severity_counts']['medium']} / {payload['severity_counts']['low']}",
        "",
        "## Public examples",
        "",
        "| Example | Upstream | Services | Findings | High / medium / low | Parser |",
        "|---|---|---:|---:|---:|---|",
    ]
    for item in payload["examples"]:
        sev = item["severity_counts"]
        lines.append(
            f"| `{item['name']}` | `{item['upstream']}` | {item['services']} | {item['findings']} | {sev['high']} / {sev['medium']} / {sev['low']} | {', '.join(item['parser_modes']) or 'n/a'} |"
        )
    if payload.get("failed_examples"):
        lines.extend(["", "## Failed examples", ""])
        for item in payload["failed_examples"]:
            lines.append(f"- `{item['name']}` — {item['error']}")
    lines.extend(["", "## Notes", ""])
    for item in payload["examples"]:
        lines.extend([
            f"### {item['name']}",
            "",
            f"- Source: {item['source_url']}",
            f"- Why included: {item['why']}",
            f"- Result: {item['compose_files']} compose file(s), {item['services']} services, {item['findings']} findings.",
        ])
        if item["top_findings"]:
            lines.append("- Top review prompts:")
            for finding in item["top_findings"][:5]:
                lines.append(f"  - **{finding['severity'].upper()}** — {finding['message']}")
        else:
            lines.append("- Top review prompts: none.")
        lines.append("")
    lines.extend([
        "## Interpretation",
        "",
        "The goal is not to claim these public projects are misconfigured. Findings are static review prompts that show what a buyer-facing self-hosted stack review can surface quickly from Compose files alone.",
        "",
        "Useful next product step: package this as a validation appendix for a Home Server / Self-hosted Stack Review offer, with clear wording that the tool is a local triage scanner, not a managed audit service.",
    ])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate reporter against curated public Compose examples")
    parser.add_argument("--out-md", default=str(DEFAULT_OUT_MD))
    parser.add_argument("--out-json", default=str(DEFAULT_OUT_JSON))
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--max-bytes", type=int, default=MAX_RESPONSE_BYTES)
    args = parser.parse_args(argv)

    reporter = load_reporter()
    with tempfile.TemporaryDirectory(prefix="compose-public-validation-") as temp:
        workspace = Path(temp)
        examples = []
        failed_examples = []
        for example in PUBLIC_EXAMPLES:
            try:
                examples.append(validate_one(reporter, example, workspace, args.timeout, args.max_bytes))
            except Exception as exc:
                failed_examples.append({
                    "name": example["name"],
                    "upstream": example["upstream"],
                    "source_url": example["source_url"],
                    "error": str(exc),
                })

    totals = {
        "high": sum(item["severity_counts"]["high"] for item in examples),
        "medium": sum(item["severity_counts"]["medium"] for item in examples),
        "low": sum(item["severity_counts"]["low"] for item in examples),
    }
    payload = {
        "generated_at": generated_at_iso(),
        "mode": "public raw Compose validation; reporter scan is local/read-only",
        "examples_fetched": len(examples),
        "compose_files": sum(item["compose_files"] for item in examples),
        "services": sum(item["services"] for item in examples),
        "findings": sum(item["findings"] for item in examples),
        "severity_counts": totals,
        "examples": examples,
        "failed_examples": failed_examples,
    }

    out_json = Path(args.out_json).resolve()
    out_md = Path(args.out_md).resolve()
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    out_md.write_text(render_markdown(payload), encoding="utf-8")
    print(json.dumps({
        "out_md": str(out_md),
        "out_json": str(out_json),
        "examples_fetched": payload["examples_fetched"],
        "failed_examples": len(payload.get("failed_examples", [])),
        "compose_files": payload["compose_files"],
        "services": payload["services"],
        "findings": payload["findings"],
        "severity_counts": payload["severity_counts"],
    }, ensure_ascii=False))
    return 0 if payload["examples_fetched"] == len(PUBLIC_EXAMPLES) and all(item["services"] > 0 for item in examples) else 1


if __name__ == "__main__":
    raise SystemExit(main())

