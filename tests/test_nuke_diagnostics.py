import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from domino_upd.local_app import LocalHandler, LocalServer
from domino_upd.run_workspace import RunWorkspace
from integrations.nuke17.domino_upd_diagnostics import check_context, diagnose


class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.root = Path(folder)
        self.contract = self.root / "receiver.json"
        self.contract.write_text(json.dumps({"contract_version": "0.2", "sequences": [
            {"padding": 4, "pattern": "images/shot.{frame}.exr"}]}), encoding="utf-8")
        self.context = {"workspace": str(self.root), "port": 8765,
                        "requirements": str(self.contract), "requirements_source": "environment"}
        self.enterContext(patch.object(LocalHandler, "log_message"))

    def test_offline_checks_never_connect_or_create_history(self):
        with patch("integrations.nuke17.domino_upd_diagnostics.HTTPConnection") as connection:
            result = check_context(self.context)
        self.assertTrue(result["ready"])
        connection.assert_not_called()
        self.assertFalse((self.root / ".domino-upd").exists())

    def test_missing_or_outside_contract_is_actionable(self):
        for contract in (None, str(self.root.parent / "outside.json")):
            with self.subTest(contract=contract):
                result = check_context({**self.context, "requirements": contract})
                self.assertFalse(result["ready"])
                self.assertEqual(result["checks"][-1]["name"], "requirements")

    def test_invalid_json_is_not_a_successful_setup(self):
        self.contract.write_text("{", encoding="utf-8")
        self.assertFalse(check_context(self.context)["ready"])

    def test_environment_configuration_errors_do_not_connect(self):
        with patch("integrations.nuke17.domino_upd_diagnostics.HTTPConnection") as connection:
            result = diagnose({}, probe=True)
        connection.assert_not_called()
        self.assertFalse(result["ready"])
        self.assertIn("DOMINO_UPD_WORKSPACE", result["checks"][0]["message"])

    def test_explicit_diagnostic_contract_takes_precedence_over_the_registry(self):
        config = self.root / "studio.json"
        config.write_text(json.dumps({"version": 1, "requirements": [{
            "project": "SHOW", "shot": "SH010", "task": "Comp", "contract": "missing-registry-contract.json"}]}), encoding="utf-8")
        environment = {"DOMINO_UPD_WORKSPACE": str(self.root), "DOMINO_UPD_STUDIO_CONFIG": str(config),
                       "DOMINO_UPD_PROJECT": "SHOW", "DOMINO_UPD_SHOT": "SH010", "DOMINO_UPD_TASK": "Comp"}
        self.assertFalse(diagnose(environment)["ready"])
        result = diagnose(environment, requirements_override=str(self.contract))
        self.assertTrue(result["ready"])
        self.assertIn("node_override", result["checks"][-1]["message"])

    def test_malformed_health_protocol_types_are_rejected(self):
        from domino_upd.service_health import health
        for changes in ({"api_version": True}, {"capabilities": "nuke-output-binding"}):
            with self.subTest(changes=changes):
                with patch("integrations.nuke17.domino_upd_diagnostics.HTTPConnection") as connection:
                    response = connection.return_value.getresponse.return_value
                    response.status = 200
                    response.read.return_value = json.dumps({**health(self.root), **changes}).encode()
                    self.assertFalse(check_context(self.context, probe=True)["ready"])

    def test_probe_checks_identity_without_a_saved_run(self):
        with LocalServer(RunWorkspace(self.root), 0) as server:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .01})
            thread.start()
            try:
                context = {**self.context, "port": server.server_port}
                self.assertTrue(check_context(context, probe=True)["ready"])
                other = self.root / "other"
                other.mkdir()
                other_contract = other / "receiver.json"
                other_contract.write_bytes(self.contract.read_bytes())
                result = check_context({**context, "workspace": str(other), "requirements": str(other_contract)}, probe=True)
                self.assertFalse(result["ready"])
                self.assertIn("different workspaces", result["checks"][-1]["message"])
                self.assertEqual(server.workspace.list_runs(), [])
            finally:
                server.shutdown()
                thread.join()
