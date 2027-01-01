import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from verdict import MIB, check


class InputTests(unittest.TestCase):
    def test_mock_must_preserve_all_items_and_append_the_new_input(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, RUN=tmp, BODIES=tmp), \
                patch.object(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path]):
            import rungs
            client = Path(tmp) / "client.json"
            prefix = [{"role": "user", "content": text} for text in ("one", "two")]
            new = prefix[-1:]  # A repeated message must still occupy a separate item.
            expanded = prefix + [{"role": "assistant", "content": "ok"}] + new

            def compare(items, continuation=False):
                client.write_text(json.dumps({"input": new if continuation else prefix}))
                raw = client.read_bytes() if items is None else json.dumps({"input": items, "store": False}).encode()
                (Path(tmp) / "1.body").write_bytes(raw)
                record = {"seq": 1, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                with patch.object(rungs, "REC", tmp):
                    return rungs.compare(client, record, prefix_of=prefix if continuation else None)

            for items in (prefix, prefix[:-1], prefix + new):
                row = {"result": {"status": 200, "completed": True}, "compare": compare(items)}
                self.assertEqual(not check(row, {}, {}), items == prefix)
            ws = {"result": {"rc": 0, "completed_turns": 2}, "compare_turn1": compare(prefix)}
            for items in (expanded, prefix, prefix[:-1], expanded[:-1] + prefix[:1], None):
                with self.subTest(items=items):
                    ws["compare_turn2_prefix"] = compare(items, continuation=True)
                    self.assertEqual(not check(ws, {}, {}), items == expanded)


class WorkingSetTests(unittest.TestCase):
    def row(self, hop, criterion):
        return {
            "result": {"status": 200, "completed": True},
            "compare": {"mock_saw": True, "sha_equal": True},
            "mem": {hop: {"peak_rung": 512 * MIB,
                          "stat_max": {"keeper_criterion": criterion}}},
        }

    def test_keeper_and_aisix_use_working_set_with_unchanged_margin(self):
        for hop in ("keeper", "aisix"):
            with self.subTest(hop=hop):
                self.assertEqual(check(self.row(hop, 480 * MIB), {hop: 512 * MIB}, {}), [])
                failures = check(self.row(hop, 480 * MIB + 1), {hop: 512 * MIB}, {})
                self.assertEqual(len(failures), 1)
                self.assertIn("keeper_criterion", failures[0])

    def test_other_hops_still_use_raw_peak(self):
        for hop in ("bridge", "sub2api", "cpa", "firewall", "apisix-models", "squid"):
            with self.subTest(hop=hop):
                failures = check(self.row(hop, 26 * MIB), {hop: 512 * MIB}, {})
                self.assertEqual(len(failures), 1)
                self.assertIn("memory.peak", failures[0])

    def test_missing_working_set_falls_back_to_raw_peak(self):
        for hop in ("keeper", "aisix"):
            with self.subTest(hop=hop):
                failures = check(self.row(hop, None), {hop: 512 * MIB}, {})
                self.assertEqual(len(failures), 1)
                self.assertIn("memory.peak", failures[0])

    def test_summary_preserves_per_rung_memory_decisions(self):
        limit = 512 * MIB
        first = dict(self.row("keeper", 480 * MIB), rung="first")
        first["mem"].update({"aisix": {"peak_rung": None, "stat_max": {"keeper_criterion": 0}},
                             "bridge": {"peak_rung": 123}, "cpa": {}, "_swap": {}})
        second = dict(self.row("keeper", None), rung="second")
        second["mem"]["aisix"] = {"peak_rung": limit + 1}
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            containers = {h: {"memory.max": str(limit)} for h in ("keeper", "aisix", "cpa")}
            (run / "manifest.json").write_text(json.dumps({"containers": containers}))
            (run / "restarts.json").write_text("{}")
            (run / "results.jsonl").write_text(json.dumps(first) + "\n" + json.dumps(second))
            result = subprocess.run([sys.executable, Path(__file__).with_name("verdict.py"), run, "first", "second"],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            passed, failed = json.loads((run / "summary.json").read_text())["rungs"]
        self.assertTrue(passed["pass"])
        self.assertEqual(passed["peaks_mib"], {"keeper": 512, "aisix": None, "bridge": 0, "cpa": None})
        memory = passed["memory"]
        self.assertNotIn("_swap", memory)
        self.assertEqual(memory["keeper"], {"raw_peak_bytes": limit, "metric": "keeper_criterion",
                                            "selected_bytes": 480 * MIB, "limit_bytes": limit, "margin_bytes": 32 * MIB})
        self.assertEqual(memory["aisix"], {"raw_peak_bytes": None, "metric": "keeper_criterion",
                                           "selected_bytes": 0, "limit_bytes": limit, "margin_bytes": limit})
        self.assertEqual(memory["bridge"], {"raw_peak_bytes": 123, "metric": "memory.peak",
                                            "selected_bytes": 123, "limit_bytes": None, "margin_bytes": None})
        self.assertEqual(memory["cpa"], {"raw_peak_bytes": None, "metric": None,
                                         "selected_bytes": None, "limit_bytes": limit, "margin_bytes": None})
        self.assertFalse(failed["pass"])
        for hop, excess in (("keeper", 0), ("aisix", 1)):
            self.assertEqual(failed["memory"][hop], {"raw_peak_bytes": limit + excess, "metric": "memory.peak",
                                                     "selected_bytes": limit + excess, "limit_bytes": limit,
                                                     "margin_bytes": -excess})


if __name__ == "__main__":
    unittest.main()
