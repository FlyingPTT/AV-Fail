"""Check controlled task inputs against the frozen panel and replay the scores."""
import csv
import hashlib
import json
from pathlib import Path

from controlled.judge import budget_tool
from replay import score

INPUTS = Path(__file__).parent / "data" / "tasks.jsonl"
DIGEST = "466a60f1f9b883f0adb8dba8e3db9d5dc28ce860cc2ec72cc97a3ed40542c6fb"


def verify():
    if hashlib.sha256(INPUTS.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Task input checksum mismatch")
    tasks = {}
    with INPUTS.open(encoding="utf-8") as stream:
        for task in map(json.loads, stream):
            if set(task) != {"task_id", "spec", "trace"} or task["task_id"] in tasks:
                raise ValueError("Unexpected task fields or duplicate ID")
            tasks[task["task_id"]] = task
    if len(tasks) != 300:
        raise ValueError("Expected 300 controlled tasks")
    fired = set()
    checked = 0
    with score.DATA.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            tid = row["task_id"]
            task = tasks[tid]
            if len(task["trace"]) != int(row["n_steps"]):
                raise ValueError(f"Step count mismatch for {tid}")
            if row["method"] == "tsp":
                hit, index, _ = budget_tool(task)
                if hit:
                    fired.add(tid)
                    checked += 1
                    if str(index) != row["pred"]:
                        raise ValueError(f"Tool prediction mismatch for {tid}")
    if (len(fired), checked) != (40, 80):
        raise ValueError("Unexpected TSP routing counts")
    print("300 inputs matched. All 80 tool decisions on 40 tasks match.")
    score.main()


if __name__ == "__main__":
    verify()
