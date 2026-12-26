# Controlled video-editing results

Run `python3 replay/score.py` at the repository root with Python 3.10 or newer.
The standard library suffices. The command runs all validation checks and
prints the five-judge accuracy table, the original two-judge comparison and
the general-reasoning baselines. For example, Base scores 464/599 and TSP
scores 523/600. See [design and scope](#design-and-scope).

## Data

[predictions.csv](predictions.csv) contains 5,700 rows from the archived
controlled experiment. Each row identifies one synthetic task, judge and
method. Join `task_id` to [tasks.jsonl](../data/tasks.jsonl) for the actual
specification and trace. Keep gold labels out of judge prompts.

| Field | Meaning |
| --- | --- |
| task_id | Synthetic benchmark identifier |
| judge | Model identifier as recorded |
| method | Evaluation condition |
| fault | S1 trim, S2 swap, S3 transition, S4 subtitle, S5 budget or T0 clean |
| n_steps | Number of trace steps |
| gold | Zero-based first fault index, or -1 for a clean task |
| pred | Parsed index using the same convention, empty if unavailable |

The baseline panel contains five judges on 300 tasks each. Only Claude and
Gemini contribute to the seven other methods here. Those methods are
`scaffold_s5` (B3), `gate_t0` (B2), `combo` (single prompt), `tsp` (routed),
`selfconsistency` (B4), `selfrefine` (B5) and `stepwise` (B6).
The CSV omits raw completions, errors, intermediate samples and real runs.

## Design and scope

[score.py](score.py) checks the file digest, panel structure and label
consistency, then scores exact index matches. Forty unavailable baseline
predictions are excluded. Nine unparsed B5 responses count as incorrect.
Wilson intervals treat each scored judgment as an observation. The paired
continuity-corrected McNemar test uses the same 599 task–judge pairs as
Base for every comparison. Wins and losses refer to changes from Base.
Pairing does not account for correlation between judges on a shared task.

Checks against frozen counts and denominators fail with a nonzero exit.
A checksum mismatch indicates an altered file. Restore the distributed
CSV before retrying. This replay checks published aggregates from archived
predictions without inference. It excludes the separate explicit-state
analysis, other domains and real-trace experiments.
