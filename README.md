# Docker Compose Observability Gap Reporter

Local read-only checker for self-hosted Docker Compose stack readiness.

It scans Compose files and reports operational review prompts around health checks,
restart policy, published ports, image tags, resource limits, logging, observability
labels, risky mounts, host networking, privileged containers, and Home Assistant-specific
container-stack gaps.

## Safety boundary

- Runs locally against a directory you choose.
- Does not contact the Docker daemon.
- Does not start containers.
- Does not upload files.
- The reporter itself does not call the network.
- Does not read `.env` values.
- Does not print environment variable values into findings.
- Findings are review prompts, not certification, pentest results, or proof of production readiness.

Do not open GitHub issues with secrets, `.env` values, real domains, IP topology,
private logs, credentials, tokens, customer data, or personal data. Use synthetic or
redacted examples only.

## Quick start

```bash
python3 tools/docker-compose-observability-gap-reporter/docker-compose-observability-gap-reporter-v0.2.py /path/to/compose/repo report.md
```

JSON output:

```bash
python3 tools/docker-compose-observability-gap-reporter/docker-compose-observability-gap-reporter-v0.2.py /path/to/compose/repo report.json --format json
```

Home Assistant profile:

```bash
python3 tools/docker-compose-observability-gap-reporter/docker-compose-observability-gap-reporter-v0.2.py /path/to/compose/repo ha-report.md --profile home-assistant
```

## More docs

- Czech tool README: [`tools/docker-compose-observability-gap-reporter/README.md`](tools/docker-compose-observability-gap-reporter/README.md)
- English tool README: [`tools/docker-compose-observability-gap-reporter/README.en.md`](tools/docker-compose-observability-gap-reporter/README.en.md)
- Sample reports: [`assets/sample-reports/`](assets/sample-reports/)

## Tests

```bash
python3 tools/docker-compose-observability-gap-reporter/test_docker_compose_observability_gap_reporter_v02.py -v
```

The public validation helper fetches a small curated set of public Compose examples,
then runs the local reporter against the downloaded files:

```bash
python3 tools/docker-compose-observability-gap-reporter/validate_public_compose_examples.py
```

## License

Apache-2.0. See [`LICENSE`](LICENSE).
