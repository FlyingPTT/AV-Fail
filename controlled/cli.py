"""Offline UTF-8 JSON Lines interface."""
import argparse
import json
import random
from pathlib import Path

from .generator import DOMAINS, FAULT_TYPES, gen_spec, make_task, plan_messages
from .judge import CONDITIONS, build_msgs, build_msgs_gate, budget_tool, parse_idx


def convert(row, args):
    tid = row["task_id"]
    if not isinstance(tid, str) or not tid:
        raise ValueError("Expected nonempty task_id")
    if args.command == "prompts":
        out = {"task_id": tid, "condition": args.condition}
        if args.condition == "tsp":
            fired, idx, info = budget_tool(row)
            if fired:
                return dict(out, src="tool", pred=idx, budget=info)
            return dict(out, src="llm", messages=build_msgs_gate(row))
        return dict(out, src="llm", messages=build_msgs(row, args.condition))
    if not isinstance(row["model"], str) or not row["model"]:
        raise ValueError("Expected nonempty model")
    if args.command == "inject":
        return make_task(tid, row["spec"], row["text"], row["fault_type"], row["model"])
    if row["condition"] not in CONDITIONS:
        raise ValueError("Unknown condition")
    failed = bool(row.get("err"))
    if not failed and not isinstance(row["text"], str):
        raise ValueError("Expected text")
    return {
        "task_id": tid, "model": row["model"], "condition": row["condition"],
        "pred": None if failed else parse_idx(row["text"]), "failed": failed,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan")
    plan.add_argument("--count", type=int, default=1)
    inject = commands.add_parser("inject")
    prompts = commands.add_parser("prompts")
    prompts.add_argument("--condition", choices=CONDITIONS, default="baseline")
    for sub in (prompts, inject, commands.add_parser("parse")):
        sub.add_argument("input", type=Path)
    for sub in (plan, inject):
        sub.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if hasattr(args, "seed"):
        random.seed(args.seed)
    if args.command == "plan":
        if args.count < 1:
            parser.error("Expected positive count")
        for i in range(args.count):
            domain = random.choice(list(DOMAINS))
            tid = f"example_{i:04d}"
            spec, _ = gen_spec(tid, domain, random.choice([4, 5, 6]))
            out = dict(task_id=tid, spec=spec, fault_type=FAULT_TYPES[i % 6],
                       messages=plan_messages(spec))
            print(json.dumps(out, ensure_ascii=False))
        return
    seen = set()
    with args.input.open(encoding="utf-8") as src:
        for line_no, line in enumerate(src, 1):
            try:
                out = convert(json.loads(line), args)
                key = (out["task_id"], out.get("model"), out.get("condition"))
                if key in seen:
                    raise ValueError("Duplicate record")
                seen.add(key)
            except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as error:
                parser.error(f"line {line_no}: {error}")
            print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
