# AV-Fail

**Where Did the Agent Go Wrong? Localizing—and Fixing—Failure Steps in Multi-Step Video-Editing Agent Traces**  
Bolun Zhang and Canjun Yang · Zhejiang University · ICLR 2027

[Paper](https://openreview.net/forum?id=tymz0c9DV6) · [Replay guide](REPRODUCE.md) · [Task inputs](data/tasks.jsonl) · [Archived decisions](replay/predictions.csv) · [Citation](#citation)

Given a video-editing specification and a sequence of tool calls, **find the first faulty step**. Return its zero-based index or `-1` if the trace is clean. The controlled benchmark covers trim, swap, transition, subtitle and budget faults, plus clean traces.

## Replay the archived comparison

Use Python 3.12 from the repository root. The replay runs offline with the standard library. No media, credentials or model downloads are required.

```sh
python3 -B verify.py
python3 -B -m unittest discover -s controlled -v
```

The verifier joins 300 tasks to 5,700 archived decisions, checks deterministic routing and scores stored predictions. The table below shows the original **two-judge** comparison for Claude and Gemini.

| Method | Correct / valid | Accuracy |
| --- | ---: | ---: |
| Base | 464 / 599 | 0.775 |
| Trace-State Prompting (TSP) | 523 / 600 | 0.872 |

One Base response was unavailable. Across the 599 shared valid task–judge pairs, TSP corrected 82 errors and introduced 24. The deterministic budget tool handled 40 tasks for each of the two judges.

See [scoring and denominators](replay/README.md) for the separate five-judge baseline, alternative methods, per-fault scores and paired tests.

## Work with the benchmark

- **Inspect a task.** Read [tasks.jsonl](data/tasks.jsonl). Each row contains a synthetic task ID, editing specification and trace. Preserve UTF-8 and JSON field order for prompt reproduction.
- **Prepare judge inputs.** Follow the [prompt export walkthrough](REPRODUCE.md#export-prompts). Keep labels and stored predictions out of judge inputs. Save new outputs separately.
- **Construct examples.** The [controlled track guide](controlled/README.md) documents planning, fault injection, the original Chinese prompts, parsing and implementation details.

## Scope

This package covers the controlled benchmark. It excludes raw model responses, real execution logs, individual human annotations and media. The real-trace study, paired timestamp evaluation, ETL and later ablations fall outside this replay. New model runs can differ from the archive.

## Licensing and attribution

The code and documentation are distributed under the [MIT License](LICENSE).
The two datasets, [task inputs](data/tasks.jsonl) and [archived decisions](replay/predictions.csv), are distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ([legal text](LICENSE-DATA.txt)).
When reusing the data, credit the authors, link to the source and license, and indicate any changes. Suggested attribution follows.

> AV-Fail controlled benchmark by Bolun Zhang and Canjun Yang, https://github.com/FlyingPTT/AV-Fail, licensed under CC BY 4.0.

## Citation

If you find AV-Fail useful in your research, please consider citing our paper.

```bibtex
@inproceedings{zhang2027avfail,
  title     = {{Where Did the Agent Go Wrong? Localizing---and Fixing---Failure Steps in Multi-Step Video-Editing Agent Traces}},
  author    = {Zhang, Bolun and Yang, Canjun},
  booktitle = {International Conference on Learning Representations},
  year      = {2027},
  url       = {https://openreview.net/forum?id=tymz0c9DV6}
}
```

Citation metadata is also available in [CITATION.cff](CITATION.cff).
