"""Small local fixtures only. No media, model, or external services required."""
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from controlled.generator import FAULT_TYPES, gen_spec, make_task
from controlled.judge import budget_tool, parse_idx


def fixture():
    spec, clips = gen_spec("fixture", "product_launch", 4)
    spec["max_total_ms"] = 16000
    spec["goal"] = spec["goal"].replace("20000", "16000")
    trace = [dict(tool="trim", args=dict(clip=c["id"], in_ms=0, out_ms=2000))
             for c in clips]
    trace.extend([
        dict(tool="concat", args=dict(order=spec["narrative_order"])),
        dict(tool="transition", args=dict(dur_ms=400)),
        dict(tool="subtitle", args=dict(clip="c1", start_ms=0, end_ms=500)),
        dict(tool="render", args={}),
    ])
    return spec, json.dumps(trace)


class OfflineTest(unittest.TestCase):
    def test_injectors(self):
        rng = random.getstate()
        self.addCleanup(random.setstate, rng)
        random.seed(42)
        for fault in FAULT_TYPES:
            with self.subTest(fault=fault):
                row = make_task("fixture", *fixture(), fault, "fixture")
                clean = fault == "T0_no_fault"
                self.assertEqual(row["gold_fault_idx"] == -1, clean)
                self.assertEqual(row["trace"] == row["clean_trace"], clean)
                if fault == "S5_budget_creep":
                    self.assertEqual(budget_tool(row)[:2], (True, 3))
        with self.assertRaises(ValueError):
            make_task("fixture", fixture()[0], "[]", FAULT_TYPES[0], "fixture")

    def test_fallback(self):
        self.assertIsNone(parse_idx("no index"))
        self.assertEqual(parse_idx("Step 2"), 2)
        self.assertEqual(parse_idx('3 {"fault_idx": -1}'), -1)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "fixture.jsonl"

            def run(*args):
                return subprocess.run(
                    [sys.executable, "-B", "-m", "controlled.cli", *args],
                    cwd=Path(__file__).resolve().parents[1],
                    capture_output=True, encoding="utf-8", check=True,
                ).stdout

            def write(row):
                path.write_text(json.dumps(row) + "\n", encoding="utf-8")

            self.assertEqual(len(run("plan", "--count", "6").splitlines()), 6)
            spec, text = fixture()
            for fault in ("S5_budget_creep", "T0_no_fault"):
                write(dict(task_id="fixture", spec=spec, text=text,
                           fault_type=fault, model="fixture"))
                write(json.loads(run("inject", path)))
                out = json.loads(run("prompts", path, "--condition", "tsp"))
                if fault == "T0_no_fault":
                    self.assertEqual(out["src"], "llm")
                    self.assertNotIn("gold_fault_idx", str(out))
                else:
                    self.assertEqual(out["pred"], 3)
                    self.assertNotIn("messages", out)
            reply = dict(task_id="fixture", model="fixture", condition="tsp",
                         text='{"fault_idx": -1}')
            write(reply)
            self.assertEqual(json.loads(run("parse", path))["pred"], -1)
            write(dict(reply, err="error"))
            self.assertIsNone(json.loads(run("parse", path))["pred"])
            path.write_text(path.read_text() * 2)
            with self.assertRaises(subprocess.CalledProcessError):
                run("parse", path)
