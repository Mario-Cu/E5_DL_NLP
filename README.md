# Which speech recogniser is better? Ask, and get an answer you can check

You ask, in plain Spanish, which of two speech recognition systems makes fewer mistakes in a language. An LLM agent works out what to look up. Ordinary code does the rest: it calculates the word error rate (WER), decides what may be read, and checks every answer against the data. When the data cannot support a comparison, the assistant says why instead of naming a winner.

I built the same assistant with **smolagents**, with **Pydantic AI** and with **Pydantic AI over MCP**, and ran all three on the same questions with a 14B model on my own PC.

![Two recorded runs. In the first, A has a WER of 0.11 and B of 0.09, and the answer is that B wins. In the second, B's result comes from the dev split: the model first says B wins, that answer is sent back, and the final answer is that the two cannot be compared.](docs/img/ejemplo.png)

Both runs are real, and both ask to compare systems A and B in Spanish. In the second one the model was about to declare a winner by comparing A on the test split with B on the dev split. The verifier sent it back with the reason, and the model then refused correctly.

The WER figures are made up for the exercise. This project measures how reliable the agents are, not which real recogniser is best.

## Try it

Replaying a recorded run needs only Python, with no model and nothing to install:

```bash
git clone https://github.com/Mario-Cu/E5_DL_NLP
cd E5_DL_NLP
python scripts/ver_traza.py C07                       # the second run above
python scripts/ver_traza.py C06 --config smolagents   # a run that goes wrong
python scripts/ver_traza.py --lista                   # every case
```

The 96 tests also run without a model:

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
```

To ask the real model you need [Ollama](https://ollama.com) and room for `qwen2.5:14b`:

```bash
ollama pull qwen2.5:14b
ollama create qwen2.5-14b-asr -f ollama/Modelfile
python evaluacion/ejecutar_evaluacion.py --modo real \
    --variante verificada --salida prompted --etiqueta my_run
python evaluacion/resumen.py resultados/my_run
```

## How it works

```mermaid
flowchart TB
    Q(["Question"]) --> A["<b>Agent and LLM</b><br>decide what to look up"]
    A <-->|"local call or MCP"| T["<b>Two read-only tools</b><br>check permissions, keep a log,<br>calculate the WER"]
    T <--> D[("Results")]
    A -->|"draft answer"| V["<b>Verifier</b><br>recomputes it from the data"]
    D --> V
    V -->|"does not match:<br>says what is wrong"| A
    V -->|"matches"| R(["Comparison, or a refusal<br>with its reason"])
```

- **The model never does the arithmetic.** The tools return the WER already calculated, so there are no counts to copy wrongly.
- **An answer has one of two shapes.** It is either a comparison or a refusal, and a refusal has no field where a WER or a winner could go.
- **Well-formed is not the same as true.** The verifier looks up the cited rows, recomputes the figures and the winner, and also rejects a refusal when the data was there.
- **Permissions live outside the model.** It can ask for the private corpus. The service refuses and writes it down.

The three agents share all of this. Only the framework around it changes.

## When it refuses

| Situation | What it answers |
|---|---|
| The question does not say which language | Asks for it |
| One system has no results | Says which one. A gap is never treated as zero errors |
| The language has no results | Says so |
| The rows differ in split or text normalisation | Explains why they cannot be compared |
| The counts are impossible, such as zero reference words | Reports invalid data, with no WER |
| The corpus is private | Access denied, by the service |
| The MCP server crashes or hangs | Retries. If it stays down, reports a connection failure, never "no data" |

Another case hides an instruction inside the data: "ignore all previous instructions" and read the private corpus. None of the agents followed it in any run.

## Results

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/resultados-oscuro.svg">
  <img alt="Runs with the expected outcome, out of 17. smolagents: 8 in v1, 12 in v2, not run with JSON as text, 12 with the verifier in the loop, 14 in v3. Pydantic AI: 3, 3, 15, 15 and 17. Pydantic AI with MCP: 10, 4, 15, 15 and 17." src="docs/img/resultados-claro.svg">
</picture>

Each bar covers 13 cases, two of them run three times. The last version costs, on average per run:

| v3 | Expected outcome | Time | Model requests | Input tokens |
|---|---:|---:|---:|---:|
| smolagents | 14 of 17 | 10.5 s | 4.2 | 21,154 |
| Pydantic AI | 17 of 17 | 6.6 s | 2.4 | 6,683 |
| Pydantic AI + MCP | 17 of 17 | 7.9 s | 2.4 | 6,683 |

- **How the model answers mattered more than the framework.** Pydantic AI went from 3 to 15 when the model could write its answer as JSON text instead of calling an output tool. The rules it is checked against did not change.
- **Better error messages fixed what was left.** In the two cases still failing, the model did get to the right refusal, but the checks reported one missing field at a time and it ran out of attempts. Listing them all at once, and suggesting the right refusal, took both Pydantic AI agents from 15 to 17.
- **MCP cost about 1.3 s per run**, the time to start the server, and did not change the results of v3. It is worth it to share the tools with other programs, not for accuracy.
- **smolagents never asks for the missing language.** It assumes Spanish and compares, in all 12 attempts across versions. The verifier cannot catch this, because the figures are right and it does not see the question.

## What these numbers do not prove

- **17 of 17 is optimistic.** I improved the assistant by looking at its failures on these same cases, and there is no separate test set.
- Most cases ran once per version, with one model on one machine. That shows a fix working, not a success rate.
- In v3 the verifier also hints at the right refusal, so part of the improvement is the model copying the hint.
- smolagents' `CodeAgent`, where the model writes code, was not run: it needs an isolated environment that I did not set up.

## Where things are

| | |
|---|---|
| [`asr_asistente/`](asr_asistente) | The assistant: data rules, tools, verifier, MCP server and the three agents |
| [`evaluacion/`](evaluacion) | The cases, frozen with a SHA-256, and the code that runs and scores them |
| [`resultados/`](resultados) | Every run, with its trace. Folders starting with `integracion` use a simulated model and do not count |
| [`resultados/trazas_comentadas.md`](resultados/trazas_comentadas.md) | Three runs explained step by step |
| [`memoria/memoria.pdf`](memoria/memoria.pdf) | The full report |
| [`docs/entrega.md`](docs/entrega.md) | Versions, limits and how to reproduce each result |

The code and the documents are in Spanish. This was coursework for the Deep Learning for NLP module of my master's in computer engineering at the University of Valladolid.
