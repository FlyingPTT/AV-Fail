# Replaying AV-Fail

The [reference revision](https://github.com/FlyingPTT/AV-Fail/tree/7ed5977c7b3df7fbac5d3419e9233d77a3cfeca3) contains the controlled tasks, archived decisions and code used by this guide. Use a clean copy of that revision and run all commands from its repository root. The examples use a POSIX shell and Python 3.12 with the standard library.

## Verify the archive

```sh
python3 --version
python3 -B verify.py
python3 -B -m unittest discover -s controlled -v
```

Check that each command exits successfully. The verifier should print this line before the score tables.

```text
300 inputs matched. All 80 tool decisions on 40 tasks match.
```

Those 80 decisions correspond to 40 tasks evaluated for two judges. The 5,700 rows in [predictions.csv](replay/predictions.csv) span multiple judges and methods. They represent 300 unique tasks.

For the two-judge comparison, look for Base 464/599 and TSP 523/600. Blank predictions indicate unavailable responses. A prediction of `-1` is a valid clean-trace decision. Accuracy requires an exact match to the first faulty step or the clean label.

To score only the archived panel, run `python3 -B replay/score.py`. Use the full verifier above to also check the task join and budget routing. See the [scoring notes](replay/README.md) for statistical assumptions.

## Export prompts

This optional step prepares inputs without calling a model. Use a fresh output directory to keep the frozen files intact.

```sh
mkdir outputs && python3 -B -m controlled.cli prompts data/tasks.jsonl --condition tsp > outputs/tsp.jsonl
```

If `outputs` already exists, choose a new directory name in both places. For the reference inputs, expect 40 rows with `src=tool` and 260 with `src=llm`. Keep the tool decisions directly. Only the latter group needs a judge for a new evaluation. Preserve the two messages and their order. Never supply the archived CSV to the judge.

See [controlled track instructions](controlled/README.md) for reply parsing and historical settings. Exporting prompts alone does not reproduce hosted inference.

## Diagnose a mismatch

| Symptom | Check |
| --- | --- |
| Missing files or modules | Confirm the working directory contains `verify.py`, `controlled/`, `data/` and `replay/`. |
| Digest or task mismatch | Compare a clean copy at the reference revision. Check for reserialized JSON, changed line endings or mixed revisions. Keep the original checks intact. |
| Different denominator | Select the original two-judge table. Use only shared valid pairs for the paired comparison. |
| Different predictions from a new judge | Keep them separate from the replay and record the model, version and settings. |
