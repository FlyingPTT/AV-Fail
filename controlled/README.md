# Controlled track

Run from the repository root with Python 3.12 and the standard library. All
interfaces are offline. The Chinese text is part of the original prompts.
Use UTF-8 and retain JSON object key order when preparing new inputs.

## Export judge inputs

```sh
python -m controlled.cli prompts data/tasks.jsonl --condition baseline > baseline.jsonl
python -m controlled.cli prompts data/tasks.jsonl --condition tsp > tsp.jsonl
python -m unittest discover -s controlled -v
```

Inputs need a string `task_id`, a `spec` object and a `trace` array of steps
with zero-based `idx`, `tool` and `args`. Only spec and trace enter the messages.
Supported conditions are `baseline`, `scaffold_s5`, `gate_t0`, `combo` and `tsp`.
For TSP, keep `src=tool` predictions directly. Only `src=llm` rows require
a judge. Pass the two messages to a separate judge implementation if desired.
The archived judge runner requested JSON mode, normally temperature 0 and
800 output tokens, with a larger reasoning budget (8000 for DeepSeek V4 Pro).
Provider execution, retry policy and model availability are outside this CLI.

Parse supplied replies with `python -m controlled.cli parse replies.jsonl`.
Each line follows this example.

```json
{"task_id":"example_0000","model":"example","condition":"baseline","text":"{\"fault_idx\":-1}"}
```

A nonempty `err` marks a failed call, even with a text field. Output includes
the task, model, condition, integer prediction or null, and a failure flag.
The archived parser first tries JSON, then a quoted fault_idx field, then
the first integer anywhere in the reply. This permissive fallback can pick
an unrelated number. An unparseable successful reply has null prediction
and a false failure flag. A prediction of -1 means clean.

## Construct new examples

```sh
python -m controlled.cli plan --seed 42 --count 6 > planning.jsonl
```

Supply a planner reply for each row before injection. Give the planner only
`messages`. The original default planner was Gemini 3.5 Flash, temperature
0.3, maximum 1500 output tokens, with JSON mode off. Keep `spec`, `task_id`
and `fault_type` from the exported record. Add `model` and `text` containing
the planner name and its JSON array of tool calls serialized as a string.
Save these records as `plans.jsonl`, then run

```sh
python -m controlled.cli inject plans.jsonl --seed 42 > examples.jsonl
python -m controlled.cli prompts examples.jsonl --condition gate_t0 > gate.jsonl
```

## Design and limitations

- [Generator](generator.py) constructs specifications from synthetic clip
  metadata, normalizes and validates supplied plans, and copies a clean trace
  before altering it. S1 extends a trim, S2 swaps adjacent clips, S3 lengthens
  a transition, S4 shifts subtitles, S5 redistributes trims to exceed the
  budget, and T0 retains the input. Labels encode the injection rule.
- [Judge](judge.py) retains the original messages, parser and TSP routing.
  TSP adds each transition duration once. For over-budget traces whose trim
  length range is at most 15% of the mean, it predicts the last trim index.
  Other traces go to the gated judge. The generation validator separately
  counts an all_cuts transition once per cut. The two calculations can differ.
- [CLI](cli.py) separates planner and judge inference from file processing.
  Seeds control local choices within each invocation. The original online
  generator interleaved planning, retries and injection, rotating fault types
  on accepted plans. This interface assigns one type per requested plan and
  rejects invalid inputs. Use the packaged tasks for the original task set.
- The CLI stops on duplicate IDs within a condition and model, malformed
  records, failed validation or inapplicable injections. Discard partial
  output, correct the input and retry. [Tests](test_controlled.py) use
  synthetic examples and temporary files to exercise all six transformations,
  TSP routing, response parsing and error handling.
