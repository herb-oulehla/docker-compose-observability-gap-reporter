import importlib.util
import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("docker-compose-observability-gap-reporter-v0.2.py")


def load_module():
    spec = importlib.util.spec_from_file_location("compose_reporter_v02", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DockerComposeObservabilityGapReporterV02Tests(unittest.TestCase):
    def make_ha_repo(self):
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        (root / "compose.yaml").write_text(textwrap.dedent("""
        services:
          homeassistant:
            image: ghcr.io/home-assistant/home-assistant:stable
            network_mode: host
            environment:
              HA_TOKEN: "must-not-leak"
            volumes:
              - ./ha:/config
              - /dev/ttyUSB0:/dev/ttyUSB0
          mosquitto:
            image: eclipse-mosquitto:2
            restart: unless-stopped
            volumes:
              - ./mosquitto:/mosquitto/config
          zigbee2mqtt:
            image: koenkk/zigbee2mqtt:latest
            devices:
              - /dev/ttyACM0:/dev/ttyACM0
            depends_on:
              - mosquitto
          esphome:
            image: ghcr.io/esphome/esphome:2025.1
            network_mode: host
            volumes:
              - ./esphome:/config
          matter-server:
            image: ghcr.io/home-assistant-libs/python-matter-server:stable
            network_mode: host
          nodered:
            image: nodered/node-red:latest
            ports:
              - "1880:1880"
        """).strip(), encoding="utf-8")
        return temp, root

    def test_home_assistant_profile_detects_ha_stack_gaps_without_leaking_secret_values(self):
        temp, root = self.make_ha_repo()
        self.addCleanup(temp.cleanup)
        reporter = load_module()
        data = reporter.scan(root, profile="home-assistant")
        messages = "\n".join(msg for _sev, msg in data["findings"])
        self.assertEqual("home-assistant", data["profile"])
        self.assertIn("Home Assistant service", messages)
        self.assertIn("Mosquitto/MQTT service", messages)
        self.assertIn("Zigbee2MQTT service", messages)
        self.assertIn("ESPHome service", messages)
        self.assertIn("Matter server service", messages)
        self.assertIn("Node-RED service", messages)
        self.assertIn("maps a host path to `/config`", messages)
        self.assertIn("prefer `/dev/serial/by-id/`", messages)
        self.assertIn("uses `network_mode: host`", messages)
        self.assertIn("has no restart policy", messages)
        self.assertIn("has no explicit logging policy", messages)
        self.assertIn("Home Assistant add-ons are not available in plain container installs", messages)
        self.assertIn("HA_TOKEN", messages)
        self.assertNotIn("must-not-leak", messages)

    def test_generic_profile_preserves_v01_behavior_and_does_not_emit_ha_specific_notes(self):
        temp, root = self.make_ha_repo()
        self.addCleanup(temp.cleanup)
        reporter = load_module()
        data = reporter.scan(root)
        messages = "\n".join(msg for _sev, msg in data["findings"])
        self.assertEqual("generic", data["profile"])
        self.assertIn("network_mode: host", messages)
        self.assertNotIn("Home Assistant add-ons are not available in plain container installs", messages)
        self.assertNotIn("prefer `/dev/serial/by-id/`", messages)

    def test_cli_accepts_profile_and_json_markdown_include_profile_metadata(self):
        temp, root = self.make_ha_repo()
        self.addCleanup(temp.cleanup)
        json_out = root / "report.json"
        result = subprocess.run([
            sys.executable, str(SCRIPT), str(root), str(json_out),
            "--format", "json", "--profile", "home-assistant"
        ], text=True, capture_output=True, check=False)
        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        stdout = json.loads(result.stdout)
        self.assertEqual("home-assistant", stdout["profile"])
        payload = json.loads(json_out.read_text(encoding="utf-8"))
        self.assertEqual("home-assistant", payload["profile"])
        self.assertIn("Home Assistant add-ons", json.dumps(payload))

        md_out = root / "report.md"
        result = subprocess.run([
            sys.executable, str(SCRIPT), str(root), str(md_out),
            "--profile", "home-assistant"
        ], text=True, capture_output=True, check=False)
        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        md = md_out.read_text(encoding="utf-8")
        self.assertIn("Profile: `home-assistant`", md)
        self.assertIn("Home Assistant add-ons are not available in plain container installs", md)

    def test_low_noise_selfhosted_fixture_has_zero_findings(self):
        root = Path(__file__).with_name("sample-low-noise-selfhosted-compose-repo")
        reporter = load_module()
        data = reporter.scan(root)
        self.assertEqual("generic", data["profile"])
        self.assertEqual(1, len(data["compose_files"]))
        self.assertEqual(4, data["service_count"])
        self.assertEqual([], data["findings"])

    def test_regression_shared_parser_matching_and_windows_paths(self):
        reporter = load_module()
        parsed = reporter.parse_simple_yaml(textwrap.dedent("""
        services:
          web:
            image: nginx:1.27
            ports:
              - target: 80
                published: 8080
                protocol: tcp
            volumes:
              - type: bind
                source: ./data
                target: /data
            restart: unless-stopped
          worker:
            image: busybox:1.36
        """).strip())
        self.assertEqual({"web", "worker"}, set(parsed["services"]))
        self.assertIsInstance(parsed["services"]["web"]["ports"][0], dict)
        self.assertFalse(reporter.is_host_port("target: 80"))
        self.assertTrue(reporter.is_host_port("8080:80"))
        self.assertFalse(reporter.labels_have_observability({"blog.title": "x", "app.login": "true", "catalog": "x"}))
        self.assertTrue(reporter.labels_have_observability({"otel.enabled": "true"}))
        self.assertEqual(r"C:\Users\me\ha", reporter.volume_source(r"C:\Users\me\ha:/config"))
        self.assertEqual("/config", reporter.volume_target(r"C:\Users\me\ha:/config"))

    def test_regression_ha_detection_boundaries_and_windows_config_mount(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        compose = """
        services:
          esphomelab:
            image: example/esphomelab:1
          anode-redis:
            image: redis:7
          not-home-assistant:
            image: example/not-home-assistant:1
          zigbee2mqtt:
            image: koenkk/zigbee2mqtt:1.40
            volumes:
              - C:\\Users\\me\\ha:/config
        """
        (root / "compose.yaml").write_text(textwrap.dedent(compose).strip(), encoding="utf-8")
        reporter = load_module()
        data = reporter.scan(root, profile="home-assistant")
        summaries = {svc["name"]: svc["ha_service_kinds"] for svc in data["service_summaries"]}
        self.assertEqual([], summaries["esphomelab"])
        self.assertEqual([], summaries["anode-redis"])
        self.assertEqual([], summaries["not-home-assistant"])
        self.assertEqual(["zigbee2mqtt"], summaries["zigbee2mqtt"])
        messages = "\n".join(msg for _sev, msg in data["findings"])
        self.assertIn("maps a host path to `/config`", messages)

    def test_regression_secret_key_without_value_tab_error_and_suppressed_privacy(self):
        reporter = load_module()
        with self.assertRaises(ValueError):
            reporter.parse_simple_yaml("services:\n\tweb:\n\t\timage: nginx:1.27\n")
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "compose.yaml").write_text(textwrap.dedent("""
        services:
          db:
            image: mysql:8
            environment:
              - MYSQL_PASSWORD
            ports:
              - "8080:80"
        """).strip(), encoding="utf-8")
        (root / ".compose-observability-suppressions.json").write_text(json.dumps({"suppressions":[{"match":"publishes host port","reason":"test"}]}), encoding="utf-8")
        data = reporter.scan(root)
        messages = "\n".join(msg for _sev, msg in data["findings"])
        self.assertIn("MYSQL_PASSWORD", messages)
        md = reporter.markdown(data)
        self.assertIn("Suppressed findings", md)
        self.assertNotIn("publishes host port `8080:80`", md)


if __name__ == "__main__":
    unittest.main()

