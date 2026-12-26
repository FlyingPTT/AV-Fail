# AV-Fail

**Where Did the Agent Go Wrong? Localizing—and Fixing—Failure Steps in Multi-Step Video-Editing Agent Traces**  
Bolun Zhang and Canjun Yang · Zhejiang University · ICLR 2027

Given a video-editing task and a sequence of tool calls, identify the first faulty step or return `-1` for a clean trace. This package covers the controlled video-editing benchmark. It runs offline with Python 3.12 and the standard library.

## Verify the published comparison

From the repository root, run

```sh
python3 -B verify.py
python3 -B -m unittest discover -s controlled -v
```

The first command checks file integrity, joins all 300 tasks to 5,700 archived decisions and reruns the deterministic budget check. It then scores the stored predictions. No video, credentials, model downloads or hosted inference are needed.

| Original two-judge comparison | Correct / valid | Accuracy |
| --- | ---: | ---: |
| Base | 464 / 599 | 0.775 |
| Trace-State Prompting (TSP) | 523 / 600 | 0.872 |

One Base response was unavailable. On shared valid pairs, TSP corrects 82 errors and introduces 24. The budget tool fires on 40 tasks across both judges. See [scoring and denominators](replay/README.md) for the five-judge baseline, per-fault scores, alternative methods and paired tests.

## Try a judge

```sh
mkdir -p outputs
python3 -B -m controlled.cli prompts data/tasks.jsonl --condition tsp > outputs/tsp.jsonl
```

Use the returned tool prediction directly for 40 inputs. The other 260 rows contain messages for a separate judge. The [controlled track guide](controlled/README.md) covers the original Chinese prompts, parsing, planning, fault injection and historical implementation details. Fresh model runs can differ from the archive.

## Design and scope

- [Task inputs](data/tasks.jsonl) contain only a synthetic task ID, editing specification and tool trace. Keep the original order of fields for prompt reproduction. Step indices start at zero.
- [Frozen panel](replay/predictions.csv) stores labels and numeric predictions separately. Keep this file out of judge inputs. The same task recurs across judges and methods.
- [Verification](verify.py) exits with an error on input drift, duplicate tasks, inconsistent lengths, changed deterministic routing or score mismatches. Use separate files for new predictions.
- This release excludes original model prose, real execution logs, individual human annotations and media. The real-trace study, paired timestamp evaluation, ETL and later ablations are outside this replay. The archived scores do not establish results for new model versions.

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
