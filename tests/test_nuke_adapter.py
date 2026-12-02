import unittest

from integrations.nuke17.domino_upd_nuke import build_request, infer_delivery, result_summary


class NukeAdapterTests(unittest.TestCase):
    def test_delivery_root_comes_from_the_entire_receiver_pattern(self):
        contract = {"contract_version": "0.2", "sequences": [
            {"pattern": "renders/final/shot.{frame}.exr", "padding": 4}]}
        for delivery in ("delivery", "redelivery"):
            path = f"D:/Workspace/{delivery}/renders/final/shot.%04d.exr"
            self.assertEqual(str(infer_delivery(path, contract)), f"D:\\Workspace\\{delivery}")

    def test_inference_rejects_unrelated_or_ambiguous_contracts(self):
        for contract in (
            [], {},
            {"contract_version": "0.1", "sequences": []},
            {"contract_version": "0.2", "sequences": [
                {"pattern": "other/shot.{frame}.exr", "padding": 4}]},
            {"contract_version": "0.2", "sequences": [
                {"pattern": "../images/shot.{frame}.exr", "padding": 4}]},
            {"contract_version": "0.2", "sequences": [
                {"pattern": "D:/images/shot.{frame}.exr", "padding": 4}]},
            {"contract_version": "0.2", "sequences": [
                {"pattern": "images/shot.{frame}.exr", "padding": 5}]},
            {"contract_version": "0.2", "sequences": [{"padding": 4}, {"padding": 4}]},
        ):
            with self.subTest(contract=contract), self.assertRaises(ValueError):
                infer_delivery("D:/Workspace/delivery/images/shot.####.exr", contract)

    def test_result_shows_missing_frames_and_artifact_failures(self):
        report = {"sequences": [{"frames": [
            {"frame": 1017, "status": "pass", "code": "match"},
            {"frame": 1018, "status": "fail", "code": "missing"},
        ]}], "artifacts": [{"path": "metadata/color.json", "status": "fail", "code": "sha256_mismatch"}]}
        summary = result_summary(report)
        self.assertIn("1 of 2 frames passed", summary)
        self.assertIn("Missing frame 1018", summary)
        self.assertIn("metadata/color.json: sha256 mismatch", summary)

    def test_many_findings_are_bounded_and_link_to_the_full_report(self):
        frames = [{"frame": frame, "status": "fail", "code": "missing"} for frame in range(1001, 1101)]
        summary = result_summary({"sequences": [{"frames": frames}]})
        self.assertIn("80 more findings", summary)
        self.assertNotIn("Missing frame 1021", summary)

    def test_preserves_delivery_relative_sequence_for_both_nuke_tokens(self):
        for token in ("####", "%04d"):
            with self.subTest(token=token):
                inputs = build_request(
                    "D:/Workspace", "d:/workspace/delivery", "D:/Workspace/contract.json",
                    f"D:/Workspace/delivery/images/shot.{token}.exr",
                )
                self.assertEqual(inputs["delivery_path"], "delivery")
                self.assertEqual(inputs["contract_path"], "contract.json")
                self.assertEqual(inputs["output_pattern"], "images/shot.{frame}.exr")

    def test_rejects_unbound_or_unsupported_write_paths(self):
        for path in (
            "D:/Workspace/redelivery/shot.####.exr",
            "D:/Workspace/delivery/../redelivery/shot.####.exr",
            "D:/Workspace/delivery/[value root.name]/shot.####.exr",
            "D:/Workspace/delivery/shot.%V.####.exr",
            "D:/Workspace/delivery/shot.#####.exr",
            "D:/Workspace/delivery/shot.1001.exr",
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                build_request("D:/Workspace", "D:/Workspace/delivery", "D:/Workspace/contract.json", path)
