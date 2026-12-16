# Lesson Forge

An agentic system that writes a beginner lesson, **judges it against 14 pass/fail checkpoints**,
and rewrites it until it clears the bar, or hands it to a human with reasons. It remembers its
failures across runs and turns them into rules for its own prompts.

**Topic:** Introduction to RAG (Retrieval-Augmented Generation)
**Learner:** a 12th-grade graduate in India, from a regional-language-medium school, with limited
English and no tech background, starting an AI career.

- Design and reasoning: [`docs/DESIGN.md`](docs/DESIGN.md)
- Live runs (lessons + rejection logs): [`runs/showcase/`](runs/showcase/), best first: [a rejected-then-fixed lesson](runs/showcase/1-rejected-then-shipped-language/rejection_log.md)

```
topic -> plan -> generate -> evaluate --all pass--> ship ---------> reflect (memory) -> done
                    ^           |-- fail, retries left -> revise --^ (back to generate)
                    |           '-- fail, no retries ---> escalate -> reflect -> done
                    '----------------- revise (failed checks + evidence + fix hints)
```

## Quick start

```bash
uv sync
cp .env.example .env          # add GEMINI_API_KEY (or OPENAI_API_KEY with LF_PROVIDER=openai)
uv run lessonforge run "Introduction to RAG"
```

No key? Run the whole loop offline. A scripted model writes a flawed first draft, so you can
watch the rejection and the retry:

```bash
uv run lessonforge --provider mock run "Introduction to RAG"
```

### Web UI

```bash
uv run streamlit run lessonforge/ui.py      # http://localhost:8501
```

Watch the loop run live: each step of the pipeline lights up, every attempt shows its 14 checks
as pass/fail tiles with the judge's quoted evidence, the feedback sent back to the writer, and
the measured effect of each retry. Other tabs: past runs (including the showcase), the rubric,
and memory, where you can leave feedback on a shipped lesson and see where it was filed.
Choosing `mock` in the sidebar runs offline with its own separate memory.

Other commands:

```bash
uv run lessonforge memory                                  # what the system has learned
uv run lessonforge feedback <run_id> "Too many long words in the 'how' section"
uv run pytest -q                                           # 25 tests, offline, ~2s
```

Each run writes `runs/<run_id>/`:

| File | Contents |
|---|---|
| `lesson.md` | The lesson that passed every check (only if it shipped) |
| `best_draft_NEEDS_REVIEW.md` | The best draft, when all attempts failed (nothing ships) |
| `rejection_log.md` | Per attempt: every check's verdict, the evidence for each failure, the fix asked for, the writer's change log, and the measured effect (`A1 FAIL -> PASS`) |
| `attempts/attempt_N.md` | Every draft |
| `trace.json` | Plan, every lesson as JSON, every verdict, LLM calls by role |

## The rubric

No partial credit: every check passes or fails, and the lesson ships only if **all 14** pass.

| | Checkpoint | Decided by |
|---|---|---|
| S1 | Structure complete: hook, what -> why -> how, worked example, recap, quiz | code |
| S2 | Right length (500-1300 words) | code |
| R1 | Short sentences (average <= 16 words) | code |
| R2 | Easy words (Flesch >= 60) | code |
| G1 | Every technical word is in "Words to know" | code |
| Q1 | Quiz is well formed | code |
| A1 | No factual errors against the reference sheet | LLM judge |
| A2 | No invented specifics (numbers, names, dates) | LLM judge |
| B1 | Language this learner can read (no idioms, no rare words) | LLM judge |
| J1 | Jargon explained where it first appears | LLM judge |
| E1 | Teaches by example (everyday Indian analogies, one worked example end to end) | LLM judge |
| F1 | Coherent teaching flow | LLM judge |
| C1 | Covers every key point (each backed by a quote) | LLM judge |
| L1 | A simulated beginner answers >= 5/6 **held-out** questions from the lesson alone | LLM + code |

Judges must quote the lesson **exactly** to fail it. A fail with invented quotes is overturned,
and the overturn is logged.

## How it learns

- **Prompts:** when a check fails on the first attempt in 2+ runs, a reflector writes one
  general rule, which goes into all future planner and generator prompts. Each rule is scored
  ("did its check pass first time while it was in the prompt?"); rules that don't help are
  retired and re-learned.
- **Rubric:** a human's feedback on a shipped lesson is routed to a writer rule, a calibration
  note for one judge, or nothing.
- **Guard rails:** memory can only make the system stricter. Numeric thresholds stay in code.

## Stack

Python 3.12 · LangGraph · Gemini (default), Anthropic, or any OpenAI-compatible API · pydantic · pytest.
Writer and judge models are configured separately (`LF_GEN_MODEL`, `LF_JUDGE_MODEL`).
