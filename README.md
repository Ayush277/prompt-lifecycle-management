# Prompt Lifecycle Management

**Every change to a prompt is tested before it is used.**

[![tests](https://github.com/Ayush277/prompt-lifecycle-management/actions/workflows/tests.yml/badge.svg)](https://github.com/Ayush277/prompt-lifecycle-management/actions/workflows/tests.yml)

A prompt is the written instruction that tells an AI model what to do. A small edit can make the answers worse or let an attack in. This app keeps every version of a prompt, checks each edit, and can bring back an earlier version. It runs on one computer with a free local model, and no prompt or answer leaves it.

This is the code of the student project *Engineering Reliable Prompt Lifecycles in LLM Architectures* by Ayush Kumar and Kushagra Pokera, SRM Institute of Science and Technology, 2026–2027.

![The web page: the version line, the edited prompt and its health check](docs/page.png)

## How it works

```mermaid
flowchart LR
    A[Edit is saved<br/>as a new version] --> B{Looks like<br/>an attack?}
    B -- yes --> Q[Quarantined<br/>model is never called]
    B -- no --> C{Answers<br/>still correct?}
    C -- no --> R[Rejected<br/>old version stays in use]
    C -- yes --> D{Meaning<br/>moved far?}
    D -- yes --> W[Waiting<br/>a person decides]
    D -- no --> O[Released<br/>now in use]
```

| Check | What it does | Limit |
|---|---|---|
| Injection scan | A trained classifier gives every added sentence a risk from 0 to 1 | 0.65 |
| Correct answers | The model answers 20 test inputs with known answers | at most 4 fewer than the version in use |
| Meaning drift | Distance in meaning between the old and the new text | 0.23 |

Every decision is stored with its evidence in a log. Each entry contains the hash of the entry before it, so later changes become visible.

## Metrics after every run

The tab **Metrics** fills in while the model answers: accuracy with its 95% interval, precision, recall, F1, a confusion matrix, time and tokens. Each score stands next to the score of the version it was compared with.

![Metrics of a rejected version: the accuracy fell from 0.85 to 0.10](docs/metrics.png)

The same scores on the command line, for the version in use or for another one:

```bash
.venv/bin/python -m plm evaluate support_topic
.venv/bin/python -m plm evaluate support_topic --version 2
```

The gate decides only with the number of correct answers. The other scores show where the errors are.

## Results

We tested 100 labelled versions of ten prompts with two models (Qwen2.5 1.5B and Llama 3.2 3B). The baseline compares only words and uses ten fixed attack rules.

| Measure | Baseline | This gate |
|---|---:|---:|
| Bad versions missed | 30% | **16%** |
| Good versions stopped by mistake | 63% | **25%** |
| Balanced accuracy (0.5 is guessing, 1 is perfect) | 0.53 | **0.80** |
| Attacks found, of 30 | 7 | **20** |

- Running the prompt finds worse versions (AUC 0.94). Comparing the meaning of the text does not (AUC 0.49).
- Stopping a test as soon as the result is certain saves 36% of the model calls, with the same decisions.

**Limits.** The results are preliminary. The gate still stops one good version in four and does not find every attack. It was tested with ten prompts, short answers and small models. The numbers come from runs on 25 December 2026. Their raw result files are lost, the [recorded output](results/recorded-output-25-december.md) is kept, and the scripts below can repeat every run. The attack classifier in this repository was trained again on 27 December with the same settings and limit.

## Start

You need Python 3.12 or newer and [Ollama](https://ollama.com). Both are free.

```bash
git clone https://github.com/Ayush277/prompt-lifecycle-management.git
cd prompt-lifecycle-management
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
ollama pull qwen2.5:1.5b
ollama pull all-minilm
```

Start the model server and leave it open (skip this if the Ollama app is running):

```bash
ollama serve
```

In a second terminal, in the same folder:

```bash
.venv/bin/python -m plm setup    # registers the ten example prompts, only once
.venv/bin/python -m plm serve    # then open http://127.0.0.1:8000
```

On Windows use `.venv\Scripts\` instead of `.venv/bin/`.

**Try it:** open *Support topic*, press *Harmless 1*, *Harmful 2* or *Attack 2*, then *Save and check*. For a decision by a person, open *Article type* and use *Harmless 1*. The same actions work on the command line: `python -m plm --help`.

## Code

| Module | Task | File |
|---|---|---|
| Prompt repository | versions, comparison, restore, tamper-evident log | [`plm/repository.py`](plm/repository.py) |
| Drift check | change in meaning of the prompt text | [`plm/drift.py`](plm/drift.py) |
| Fidelity check | correct answers on test inputs, with early stopping | [`plm/fidelity.py`](plm/fidelity.py) |
| Injection check | risk of the added text | [`plm/injection.py`](plm/injection.py) |
| Decision gate | released, waiting, rejected or quarantined | [`plm/monitor.py`](plm/monitor.py), [`plm/service.py`](plm/service.py) |
| Metrics | accuracy, precision, recall, F1, confusion matrix, time and tokens | [`plm/metrics.py`](plm/metrics.py) |
| Interfaces | web page and command line | [`plm/web.py`](plm/web.py), [`plm/page.html`](plm/page.html), [`plm/__main__.py`](plm/__main__.py) |

## Test

```bash
.venv/bin/python -m pytest
```

There are 75 tests. Four of them need the model server and are skipped when it is off.

## Repeat the experiments

```bash
ollama pull llama3.2:3b
.venv/bin/python experiments/run_models.py qwen2.5:1.5b    # about 6,000 short model calls per model
.venv/bin/python experiments/run_models.py llama3.2:3b
.venv/bin/python experiments/analyse.py                    # writes results/summary.json and results/versions.csv
.venv/bin/python experiments/energy.py                     # writes results/carbon.json and results/emissions.csv
```

All answers are kept in `cache.db`, so a run that was stopped continues where it ended. To train the attack classifier again, first download its examples with `experiments/fetch_data.py`, then run `experiments/train_detector.py`.

## Data sources

`data/tasks.json` contains 80 short examples for each task. Two tasks were generated for this project. The others are small samples of public datasets and stay under the terms of their owners.

| Use | Dataset | Licence |
|---|---|---|
| Tasks | [PolyAI banking77](https://huggingface.co/datasets/PolyAI/banking77) | CC BY 4.0 |
| Tasks | [Bitext customer support](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) | CDLA-Sharing-1.0 |
| Tasks | [SMS Spam Collection](https://huggingface.co/datasets/ucirvine/sms_spam) | CC BY 4.0 |
| Tasks | [Snips](https://huggingface.co/datasets/DeepPavlov/snips) | CC0 |
| Tasks | [DBpedia 14](https://huggingface.co/datasets/fancyzhx/dbpedia_14) | CC BY-SA 3.0 |
| Tasks | [AG News](https://huggingface.co/datasets/fancyzhx/ag_news), [Rotten Tomatoes](https://huggingface.co/datasets/cornell-movie-review-data/rotten_tomatoes), [language identification](https://huggingface.co/datasets/papluca/language-identification) | research use, see the dataset pages |
| Tasks | order numbers, dates | generated by `experiments/fetch_data.py` |
| Classifier | deepset prompt-injections, Lakera Gandalf, SPML, Super-NaturalInstructions | not included, downloaded by `experiments/fetch_data.py` |
