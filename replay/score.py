"""Offline replay of archived controlled video-editing judgments (Python 3.10+)."""

import csv
import hashlib
import math
from pathlib import Path

DATA = Path(__file__).with_name("predictions.csv")
SHA256 = "26381de9ef90e16fedb121d3ed225d130f1dc0e87a60d7570ff2c7ce4f56de6c"
FAULTS = ("S1", "S2", "S3", "S4", "S5", "T0")
PAIR = {"claude-opus-4-8", "gemini-3.5-flash"}
# Correct counts in fault order, then discordant wins and losses against Base.
REFERENCE = {
    "baseline": ((69, 100, 99, 91, 31, 74), (0, 0)),
    "scaffold_s5": ((75, 100, 100, 94, 82, 58), (73, 29)),
    "gate_t0": ((67, 100, 100, 75, 27, 91), (35, 40)),
    "combo": ((67, 100, 100, 74, 66, 81), (51, 28)),
    "tsp": ((68, 100, 100, 75, 89, 91), (82, 24)),
    "selfconsistency": ((68, 100, 100, 98, 26, 83), (30, 20)),
    "selfrefine": ((60, 100, 97, 77, 17, 94), (33, 53)),
    "stepwise": ((58, 81, 82, 56, 24, 98), (43, 109)),
}
BASE = ((177, 239), (250, 250), (248, 249), (239, 249), (45, 230), (158, 243))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def wilson(k, n):
    z = 1.959963984540054
    center = (k + z**2 / 2) / (n + z**2)
    radius = z * math.sqrt(k * (1 - k / n) + z**2 / 4) / (n + z**2)
    return center - radius, center + radius


def compare(base, candidate):
    check(base.keys() <= candidate.keys(), "incomplete pairing")
    wins = sum(not base[k] and candidate[k] for k in base)
    losses = sum(base[k] and not candidate[k] for k in base)
    # Continuity-corrected McNemar test, one degree of freedom.
    diff = max(abs(wins - losses) - 1, 0)
    p = math.erfc(diff / math.sqrt(2 * (wins + losses))) if wins + losses else 1.0
    return wins, losses, p


def load():
    # Normalize line endings to support automatic CRLF conversion in checkouts.
    digest = hashlib.sha256(DATA.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    check(digest == SHA256, "unexpected predictions.csv checksum")
    scores = {method: {} for method in REFERENCE}
    pooled = {f: [] for f in FAULTS}
    labels = {}
    missing = []
    seen = set()
    with DATA.open(encoding="ascii", newline="") as stream:
        for row in csv.DictReader(stream):
            task, judge, method = row["task_id"], row["judge"], row["method"]
            fault, n, gold = row["fault"], int(row["n_steps"]), int(row["gold"])
            key = (task, judge)
            check((key, method) not in seen, "duplicate judgment")
            seen.add((key, method))
            label = (fault, n, gold)
            check(labels.setdefault(task, label) == label, "inconsistent task")
            check(-1 <= gold < n and (gold == -1) == (fault == "T0"), "bad gold")
            if row["pred"]:
                pred = int(row["pred"])
                check(-1 <= pred < n, "invalid prediction")
                correct = pred == gold
            else:
                missing.append(method)
                if method == "baseline":
                    continue
                check(method == "selfrefine", "unexpected missing prediction")
                correct = False
            if method == "baseline":
                pooled[fault].append(correct)
            if judge in PAIR:
                scores[method][key] = correct
    check(len(seen) == 5700 and len(labels) == 300, "wrong panel size")
    check(sorted(missing) == ["baseline"] * 40 + ["selfrefine"] * 9, "missingness")
    return scores, pooled, labels


def main():
    scores, pooled, labels = load()
    print("Five-judge baseline   Exact match   Wilson 95% CI")
    for fault, expected in zip(FAULTS, BASE, strict=True):
        k, n = sum(pooled[fault]), len(pooled[fault])
        check((k, n) == expected, fault)
        low, high = wilson(k, n)
        print(f"{fault}   {k:3}/{n}   {k/n:.3f}   [{low:.2f}, {high:.2f}]")

    print("\nClaude and Gemini   S1 S2 S3 S4 S5 T0   Overall   Wins/Losses   p")
    base = scores["baseline"]
    for method, panel in scores.items():
        cells = []
        for fault in FAULTS:
            values = [v for k, v in panel.items() if labels[k[0]][0] == fault]
            n = 99 if method == "baseline" and fault == "S3" else 100
            check(len(values) == n, f"{method} {fault} denominator")
            cells.append(sum(values))
        wins, losses, p = compare(base, panel)
        check((tuple(cells), (wins, losses)) == REFERENCE[method], method)
        rates = " ".join(f"{k / (99 if method == 'baseline' and i == 2 else 100):.2f}"
                         for i, k in enumerate(cells))
        hits, n = sum(panel.values()), len(panel)
        stats = "-" if method == "baseline" else f"{wins}/{losses}   {p:.3g}"
        print(f"{method:16} {rates}   {hits}/{n} {hits/n:.3f}   {stats}")
    s5 = {k: v for k, v in base.items() if labels[k[0]][0] == "S5"}
    check(compare(s5, scores["tsp"])[:2] == (58, 0), "S5 pairing")
    print("Validated 5,700 records. TSP vs Base on S5: 58 wins, 0 losses.")


if __name__ == "__main__":
    main()
