import hashlib
import unittest

from domino_upd.shot_lists import inspect_shot_list, parse_shot_list


class ShotListTests(unittest.TestCase):
    def test_utf8_bom_column_order_and_excel_line_endings(self):
        raw = b'\xef\xbb\xbflast_frame,shot,first_frame\r\n1003,"shot_010",1001\r\n\r\n1011,shot_020,1010\r\n'
        parsed = parse_shot_list("show shots.csv", raw)
        self.assertEqual(parsed["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(parsed["shots"], [
            {"shot": "shot_010", "first_frame": 1001, "last_frame": 1003},
            {"shot": "shot_020", "first_frame": 1010, "last_frame": 1011},
        ])

    def test_rejects_duplicate_shots_and_invalid_ranges(self):
        header = b"shot,first_frame,last_frame\n"
        for rows in (
            b"shot,1001,1003\nSHOT,1010,1012\n",
            b"shot,1001.5,1003\n",
            b"shot,1003,1001\n",
            b"shot,0,10000\n",
        ):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "CSV line"):
                parse_shot_list("shots.csv", header + rows)

    def test_rejects_empty_wrong_headers_and_malformed_csv(self):
        for raw in (
            b"",
            b"shot,start,end\nshot,1001,1003\n",
            b"shot,first_frame,last_frame\n",
            b'shot,first_frame,last_frame\n"shot,1001,1003\n',
            b"\xff",
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_shot_list("shots.csv", raw)

    def test_preview_and_column_mapping_keep_the_selected_range_definition(self):
        raw = b'Shot Name,Cut In,Cut Out,Delivery In,Delivery Out,Note\nshot,1002,1002,1001,1003,"Light, test"\n'
        preview = inspect_shot_list("export.csv", raw)
        self.assertIsNone(preview["default_mapping"])
        self.assertEqual(preview["sample_rows"][0][-1], "Light, test")
        columns = {"shot": "Shot Name", "first_frame": "Delivery In", "last_frame": "Delivery Out"}
        result = parse_shot_list("export.csv", raw, columns)
        self.assertEqual(result["columns"], columns)
        self.assertEqual(result["shots"], [{"shot": "shot", "first_frame": 1001, "last_frame": 1003}])
        self.assertEqual(result["sha256"], hashlib.sha256(raw).hexdigest())
        repeated = {**columns, "last_frame": "Delivery In"}
        with self.assertRaises(ValueError):
            parse_shot_list("export.csv", raw, repeated)

    def test_standard_columns_allow_other_unused_fields_and_duplicate_headings_fail(self):
        standard = b"shot,first_frame,last_frame,extra\nshot,1,2,this column is ignored\n"
        self.assertEqual(inspect_shot_list("shots.csv", standard)["default_mapping"], {
            "shot": "shot", "first_frame": "first_frame", "last_frame": "last_frame",
        })
        self.assertEqual(parse_shot_list("shots.csv", standard)["shots"][0]["last_frame"], 2)
        with self.assertRaisesRegex(ValueError, "unique"):
            inspect_shot_list("shots.csv", b"shot,start,end,start\nshot,1,2,3\n")
