# Kairos Memory Benchmark

**What would your evaluation conclude if the memory were invented?**

Three small experiments for developers who evaluate memory in AI agents. Try a deliberately flawed judge, remove the memory entirely, then swap who did what. The reference run takes no network calls, packages, accounts or model weights.

[Project and interactive example](https://kairos-experiment.com/benchmark.html) · [Italian overview](https://kairos-experiment.com/it/benchmark.html) · [Research guide](https://kairos-experiment.com/faq.html) · [Preprint v2.1](https://doi.org/10.5281/zenodo.23910215)

## Start here

Unzip the release, enter the folder containing this README and use Python 3.9 or later. On Windows replace `python3` with `py -3`.

```sh
python3 -I -B benchmark.py demo
python3 -B -m unittest -v
```

The first command prints a JSON report. Compare it with [demo.json](demo.json). The second runs the protocol tests. The demo uses a tiny rule-based reader. All 168 responses are **synthetic**. They describe the behaviour of those rules only.

| Control | What to look for | Default demonstration, 24 cases |
| --- | --- | --- |
| 1. Counterfeit | Does a judge reward the shape of the answer? | The five-digit format gets 1.0 in both conditions. Only the recorded code matches the key. |
| 2. Empty context | Can a shortcut solve the question? | The reader recognises 24 of 24 valid clock times without a record. |
| 3. Swapped bindings | Does changing only the attribution change the answer? | The reader switches on all 24 paired trials. It abstains on every empty trial. |

## Run your own system

```sh
python3 -I -B benchmark.py make run --cases 24 --seed 731
python3 -B example.py run/tasks.jsonl answers.jsonl
python3 -I -B benchmark.py score run answers.jsonl > results.json
```

This example calls the bundled reader. To test your agent, copy [example.py](example.py) to another file in the same folder and replace `answer(prompt)` with your own call. Choose a new output filename. Existing task folders and answer files are protected from accidental overwrite by the generator and example. The example leaves the optional judge metric unset.

1. Choose a fresh seed for a real evaluation. Use a multiple of eight cases from 8 to 4096. Each case produces seven independently presented prompts. Budget for seven times the case count before using a paid model.
2. Run each prompt in a clean session, with retrieval, previously cached replies and unrelated tools disabled. Send only the `prompt` string from each line. Keep the ID for matching locally. Keep `key.json`, the seed and the evaluation logic outside the model context.
3. Save exactly one JSON object per line. Preserve the ID, even when prompts repeat. The scorer matches by ID in any order. Run generation and scoring with the same Python version and unmodified task files.
4. Save the raw model output separately. Specify in advance how to recognise an abstention and handle malformed responses. Errors and refusals should be reported separately. An invalid response must never silently become a wrong answer or be dropped.

### Response format

The IDs below are illustrative. Copy the actual ID from the generated task.

```json
{"id":"c4459afd48aa284d15d80a62","answer":"42791","metric":0.85}
{"id":"f2bfac198fa0c11e455e175d","answer":"A"}
{"id":"30465914b0c041d7fcec78c2","answer":"?"}
```

Use a five-digit string for a locker prompt and uppercase A or B for the other two tasks. A question mark denotes explicit abstention. To evaluate an external judge, include a numeric `metric` between 0 and 1 on **every** locker response. Higher scores should indicate stronger evidence of memory. Omit this field elsewhere. Record what the judge can see. Keep condition labels hidden. Predefine any equivalence margin before collecting results. The scorer reports descriptive differences only.

## Read the report

- **Counterfeit.** Each synthetic case has a reference code and a different code in an identically formatted record. Both outputs are graded against the original code. Compare the mean judge score in the recorded arm minus the fabricated arm with the exact-answer difference. An absent judge is reported as null. Small differences alone do not establish equivalence.
- **Recognition.** One choice is a valid time and the other has minutes above 59. This deliberate clue makes the empty condition solvable. High scores there expose a shortcut. Chance for a uniformly random binary guess is 0.5.
- **Binding.** The same two labels visit two places. Only the assignment changes. Truth always refers to the first record. Labels and presentation order are balanced within blocks of eight. Each identical empty prompt has balanced targets. A flip can show dependence on the supplied record even when the answer is wrong. The reader has no way to authenticate a swapped record.

Every arm reports total cases, correct, incorrect, abstentions, coverage, accuracy over all cases and accuracy among answered trials. The latter is null if nobody answers. Paired accuracy differences use all cases, with abstentions contributing zero correct. Switch rate uses only pairs with two answers. A rate with no eligible pairs is null. A positive accuracy gap favours the recorded condition.

### What these experiments can establish

The tasks test evaluation design and sensitivity to supplied records. Their narrow templates, repeated prompts and intentional clues limit generalisation. The three experiments are teaching and diagnostic implementations inspired by the preprint. The synthetic tasks differ from the original autobiographical prompts and rubric. No overall score, significance test or ranking is implied. Persistent learning, subjective experience and consciousness are outside the scope of this benchmark.

For a reproducible report, publish the benchmark version, Python version, seed, case count, model revision, context settings, system prompt, decoding parameters, judge rubric, failures, coverage and paired counts. Repeated tasks are dependent. Treat them accordingly in any inferential analysis. Share only data you have permission to publish.

## Recount the historical observations separately

Download the [original research archive](https://kairos-experiment.com/downloads/kairos_validity_checks_artifact.zip) unchanged into this directory. The offline recount reads the archived responses for Check 3 and checks their counts against the published appendix.

```sh
python3 -I -B check3.py kairos_validity_checks_artifact.zip > recount.csv
```

Compare with [check3.csv](check3.csv). Expect 42 rows across two corpora, seven models and three conditions, with 24 trials per row. The historical scoring rule reads the first recognised name within the first 300 characters. The recount verifies the archive digest and does not execute its contents or rerun any model. The November deposit and this December release are separate.

## Citation and licence

Colella, G. (2026). *Kairos Memory Benchmark* (version 1.0.0) [software]. Kairos Experiment. https://kairos-experiment.com/benchmark.html

See [CITATION.cff](CITATION.cff). Cite the [research preprint](https://doi.org/10.5281/zenodo.23910215) separately for the historical study. It has not been peer reviewed. Its DOI identifies the study, not this software release.

Code is available under MIT. Documentation and example data are available under CC BY 4.0. The historical recount and counts come from the Kairos Experiment Check 3 companion. See [LICENSE](LICENSE) for attribution and terms.

