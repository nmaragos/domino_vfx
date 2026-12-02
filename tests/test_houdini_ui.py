import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event, current_thread
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from integrations.houdini import domino_upd_houdini as core
from integrations.houdini import domino_upd_houdini_ui as ui


try:
    from PySide6 import QtTest, QtWidgets
except ImportError:
    QtWidgets = None


PRODUCT = "/Render/Products/Beauty"
MATTE = "/Render/Products/Matte"
RUN_ID = "d" * 32
SAVED_RUN = {
    "id": RUN_ID,
    "contract_path": "receiver.json",
    "delivery_path": "delivery",
    "report": {
        "contract_id": "synthetic",
        "status": "pass",
        "artifacts": [],
        "sequences": [{
            "pattern": "beauty.{frame}.exr",
            "status": "pass",
            "frames": [
                {
                    "frame": frame, "path": f"beauty.{frame}.exr", "status": "pass", "code": "match",
                    "expected": {"width": 1920, "height": 1080},
                    "observed": {"width": 1920, "height": 1080},
                }
                for frame in (1001, 1002)
            ],
        }],
    },
}


@unittest.skipIf(QtWidgets is None, "PySide6 is optional outside Houdini")
class HoudiniPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(os.environ, {"QT_QPA_PLATFORM": "offscreen"}):
            cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        workspace = Path(self.enterContext(TemporaryDirectory()))
        self.receiver = str(workspace / "receiver.json")
        self.output = str(workspace / "beauty.$F4.exr")
        self.stage_path = str(workspace / "render.usda")
        self.enterContext(patch.dict(os.environ, {
            "DOMINO_UPD_WORKSPACE": str(workspace), "DOMINO_UPD_PORT": "8765",
            "DOMINO_UPD_PROJECT": "SYNTH", "DOMINO_UPD_SHOT": "TEST_010", "DOMINO_UPD_TASK": "Lighting",
            "DOMINO_UPD_REQUIREMENTS": self.receiver, "DOMINO_UPD_USD_FILE": "", "DOMINO_UPD_USD_PRODUCT": "",
        }))
        self.enterContext(patch.dict(sys.modules, {"hou": SimpleNamespace(
            qt=SimpleNamespace(mainWindow=lambda: None), selectedNodes=lambda: [], frame=lambda: 1001,
        )}))

    def panel(self):
        panel = ui.create_panel()
        self.addCleanup(panel.deleteLater)
        return panel

    def wait_for(self, condition):
        deadline = monotonic() + 3
        while not condition() and monotonic() < deadline:
            self.app.processEvents()
            QtTest.QTest.qWait(5)
        self.assertTrue(condition())

    def test_explicit_demo_stage_and_product_preload_without_cooking(self):
        with patch.dict(os.environ, {
            "DOMINO_UPD_USD_FILE": self.stage_path, "DOMINO_UPD_USD_PRODUCT": PRODUCT,
        }), patch.object(core, "usd_source") as usd_source:
            panel = self.panel()
            panel.sync_selection()

        usd_source.assert_not_called()
        self.assertEqual(panel.mode.currentIndex(), ui.STAGE_FILE)
        self.assertEqual(panel.source_path.text(), self.stage_path)
        self.assertEqual(panel.product_path(), PRODUCT)
        self.assertEqual(panel.requirements.text(), self.receiver)

    def test_discovered_products_require_explicit_choice_and_keep_receiver_overrides(self):
        panel = self.panel()
        panel.mode.setCurrentIndex(ui.STAGE_FILE)
        panel.source_path.setText(self.stage_path)
        panel.source_binding_changed()
        stage = object()
        with patch.object(core, "usd_source", return_value=SimpleNamespace(stage_at_frame=lambda frame: stage)), \
                patch.object(core, "source_selection", return_value=("/Render/Settings", "")), \
                patch.object(core.usd, "product_membership", return_value=(
                    "/Render/Settings", [(PRODUCT, "raster"), (MATTE, "raster")],
                )), patch.object(panel.delivery, "set_products", wraps=panel.delivery.set_products) as show_products:
            panel.read_products()

        self.assertIsNone(panel.product_path())
        show_products.assert_called_once_with(
            [("Choose a render product…", ""), (PRODUCT, PRODUCT), (MATTE, MATTE)], "",
        )
        with patch.object(core, "iter_prepare") as prepare:
            panel.start_check()
            prepare.assert_not_called()

        matte_receiver = self.receiver.replace("receiver.json", "matte.json")
        panel.delivery.product_selected.emit(MATTE)
        with patch.object(QtWidgets.QFileDialog, "getOpenFileName", return_value=(matte_receiver, "")):
            panel.delivery.requirements_requested.emit()
        panel.delivery.product_selected.emit(PRODUCT)
        self.assertEqual(panel.requirements.text(), self.receiver)
        panel.delivery.product_selected.emit(MATTE)
        self.assertEqual(panel.requirements.text(), matte_receiver)
        panel.delivery.defaults_requested.emit()
        self.assertEqual(panel.requirements.text(), self.receiver)

    def test_binds_http_to_prepared_run_and_rejects_an_outdated_frame_response(self):
        panel = self.panel()
        panel.output.setText(self.output)
        main_thread = current_thread()
        first_preview_started = Event()
        release_first_preview = Event()
        self.addCleanup(release_first_preview.set)
        prepared_on = []
        submitted_on = []

        def prepare(context, **options):
            prepared_on.append((current_thread(), options["explicit_pattern"]))
            yield "progress", {"frame": 1001, "index": 1, "total": 2}
            yield "ready", {"context": context, "payload": {"output_pattern": "beauty.{frame}.exr"}}

        def submit(port, payload):
            submitted_on.append((current_thread(), port, payload["output_pattern"]))
            return SAVED_RUN

        def preview(port, run_id, frame):
            if frame == 1001:
                first_preview_started.set()
                if not release_first_preview.wait(3):
                    raise ValueError("Synthetic preview timed out.")
            return {"frame": frame, "run_id": run_id, "observation": "current_file"}

        with patch.object(core, "iter_prepare", side_effect=prepare), \
                patch.object(core.client, "probe_service") as probe, \
                patch.object(core.client, "submit_check", side_effect=submit), \
                patch.object(core.client, "fetch_frame_preview", side_effect=preview) as fetch, \
                patch.object(panel.delivery, "set_frame_evidence", wraps=panel.delivery.set_frame_evidence) as show_frame, \
                patch.object(ui.webbrowser, "open") as open_url:
            panel.delivery.check_requested.emit()
            self.wait_for(first_preview_started.is_set)
            panel.delivery.frame_selected.emit(1002)
            release_first_preview.set()
            self.wait_for(lambda: panel.preview_active is None)
            panel.delivery.report_requested.emit()

        self.assertEqual(prepared_on, [(main_thread, self.output)])
        self.assertEqual(len(submitted_on), 1)
        self.assertIsNot(submitted_on[0][0], main_thread)
        self.assertEqual(submitted_on[0][1:], (8765, "beauty.{frame}.exr"))
        probe.assert_called_once_with(8765, os.environ["DOMINO_UPD_WORKSPACE"], capability="usd-product-provenance")
        self.assertEqual([call.args for call in fetch.call_args_list], [(8765, RUN_ID, 1001), (8765, RUN_ID, 1002)])
        displayed = [call.args[0]["frame"] for call in show_frame.call_args_list if not call.args[0].get("loading")]
        self.assertEqual(displayed, [1002])
        open_url.assert_called_once_with(f"http://127.0.0.1:8765/?run={RUN_ID}")

    def test_cancelling_frame_preparation_leaves_service_uncontacted(self):
        panel = self.panel()
        panel.output.setText(self.output)
        progress = iter([("progress", {"frame": 1001, "index": 1, "total": 2})])
        with patch.object(core, "iter_prepare", return_value=progress), patch.object(core.client, "probe_service") as probe:
            panel.delivery.check_requested.emit()
            panel.tick()
            panel.delivery.cancel_requested.emit()

        self.assertIsNone(panel.iterator)
        self.assertIsNone(panel.record)
        self.assertFalse(panel.timer.isActive())
        probe.assert_not_called()
