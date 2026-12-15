# Design: a lesson generator that decides for itself whether its work can ship

## 1. The problem, restated

The brief asks for more than "a prompt that writes a lesson". It asks for a system that does a
content engineer's job end to end: write a lesson, judge it against a bar, fix it, and decide
**alone** whether it is good enough before any human sees it. That framing drove every choice:

- The output that matters is the **decision**: shipped, or "needs a human", with reasons.
- The bar has to be **explicit and binary**, or "good enough" just means whatever the model
  happens to say.
- The loop has to **terminate by construction**, not because the model usually improves.
- A reviewer has to be able to **audit** every rejection: what failed, the exact evidence, and
  what changed on the retry.

The learner shapes the bar. They are a 12th-grade graduate from a regional-language-medium
school, with limited English and no technical background, who wants an AI career. So the lesson
must use simple English **and** teach the real technical words (they will meet them at work),
each one explained where it first appears.

## 2. Architecture

```
            +-------+    +------+    +----------+    +----------+  all pass   +------+
 topic ---> | load  |--->| plan |--->| generate |--->| evaluate |------------>| ship |--+
            +-------+    +------+    +----------+    +----------+             +------+  |
              |  ^                        ^            |      | fail, out of            |
  reference   |  | memory                 |  revise <--+      | attempts   +----------+ |
  sheet + ----+  |                        +---(feedback)      +----------->| escalate | |
  memory         |                                                         +----------+ |
                 |                         +---------+                          |       |
                 +-------------------------| reflect |<-------------------------+-------+
                       learned rules,      +---------+
                       judge notes            |
                                              v
                                runs/<id>/ lesson.md, rejection_log.md, trace.json
```

Implemented as a LangGraph `StateGraph` (`lessonforge/graph.py`). Each box is a node with one
job:

| Node | Uses | Job |
|---|---|---|
| load | - | Load the topic's reference sheet and the persistent memory |
| plan | writer LLM | Decide *how* to teach: analogies, order, worked-example question |
| generate | writer LLM | Write the lesson as structured JSON; on a retry, return a change log |
| evaluate | code + judge LLM | Run all 14 checkpoints (6 in code, 8 by LLM) |
| route | code | pass -> ship; fail and attempts left -> revise; else -> escalate |
| revise | code | Turn the failed verdicts into feedback **with no LLM in between** |
| ship / escalate | code | Mark the outcome; escalate picks the best draft and flags it |
| reflect | writer LLM | Score the learned rules, and learn new ones from repeated failures |

**Why LangGraph rather than a `while` loop?** The loop is small, and a `while` loop would
work. What the graph adds is an explicit, inspectable control flow. The routing function is the
**only** place a decision is made, every transition is declared, and termination can be read
straight off the edges. It also leaves room to grow: checkpointing, human-in-the-loop interrupts
at `escalate`, and parallel judge branches all fit without a rewrite. The trade-off is a small
dependency for one loop. I judged that worth it for readability.

**Why structured output?** The generator returns JSON (`models.Lesson`). Sections carry a role
(`what`/`why`/`how`/...), and the glossary, worked example, recap and quiz are separate fields.
Rendering to markdown happens in code (`render.py`), and the judges see exactly the rendered text
that ships. Structure turns several quality questions into **code**: "Is there a 'why' section
before 'how'?", "Is every jargon word in the glossary?", "Is each quiz answer one of the
options?". Those checks are free, instant and give the same answer every time.

**Why a reference sheet?** "Accurate & grounded" needs something to be grounded *in*.
`knowledge/rag.json` holds 12 vetted facts (with IDs), 7 key points, a jargon list, and a
**held-out** comprehension quiz. The generator writes from the facts; the accuracy judges check
against them. For a topic with no sheet, the system **refuses** rather than writing an ungrounded
lesson (tested). Making a new sheet is a one-file, human-reviewed step. In production that is
where a retrieval step would go: the generator would get RAG for its own grounding.

**Writer and judge can be different models** (`LF_GEN_MODEL`, `LF_JUDGE_MODEL`). A model grading
its own prose is lenient towards it. Using a different (ideally stronger) judge is the cheapest
fix for that.

## 3. The rubric: 14 binary checkpoints

No partial credit: each check passes or fails, and the lesson ships only if **all** pass.
Graded scores (e.g. "7/10 for clarity") look precise but are noisy. A model's 7 and 8 are not
reliably different, and averaging them hides the one defect that loses the learner. A binary
check with a stated criterion is easier for a judge to apply consistently, and easier for a
human to audit.

| Id | Checkpoint | Brief dimension | Decided by | Pass criterion |
|---|---|---|---|---|
| S1 | Structure complete | coherent flow | code | hook; what -> why -> how in order; example >= 3 steps; 3-6 recap bullets; >= 3 quiz Qs |
| S2 | Right length | covers key points | code | 500-1300 words of teaching text |
| R1 | Short sentences | beginner language | code | average <= 16 words; at most 2 sentences over 25 |
| R2 | Easy words | beginner language | code | Flesch reading ease >= 60 |
| G1 | Jargon is in "Words to know" | no unexplained jargon | code | every reference jargon term used in the body is in the glossary |
| Q1 | Quiz well formed | teaches by example | code | each answer is one of the options; 3-4 options; explanation given |
| A1 | No factual errors | accurate & grounded | LLM judge | nothing contradicts the reference facts |
| A2 | No invented specifics | accurate & grounded | LLM judge | no numbers/names/dates/history beyond the reference |
| B1 | Language this learner can read | beginner language | LLM judge | no idioms, unexplained uncommon words, or Western-only references |
| J1 | Jargon explained where first used | no unexplained jargon | LLM judge | each term explained in plain words at or before first use |
| E1 | Teaches by example | teaches by example | LLM judge | what/why/how each have an everyday example; analogies say what maps to what; worked example follows one question end to end |
| F1 | Coherent teaching flow | coherent flow | LLM judge | ideas explained before use; logical order; no contradictions; recap/quiz only cover what was taught |
| C1 | Covers every key point | covers key points | LLM judge | each of the 7 key points is *taught*, backed by an exact quote |
| L1 | A simulated beginner understands it | (outcome) | LLM learner + code | a "learner" who knows only the lesson gets >= 5/6 held-out questions right |

Every dimension in the brief has at least one check. Where possible it is paired: a **code**
check for the measurable part, and a **judge** for the meaning (G1 + J1 for jargon; R1/R2 + B1
for language).

### Keeping the LLM judges honest

LLM judges have well-known failure modes: halo effect, nitpicking, fabricated evidence, and
self-preference. The defences, each in `checks_judge.py`:

1. **One criterion per call.** A single call grading six things drifts toward one overall
   impression. Separate calls keep each verdict about its own criterion. They run in parallel,
   so this costs tokens, not wall-clock time.
2. **Evidence must be real.** For checks that fail on something *present* (an error, an idiom,
   an unexplained term), the judge must quote the lesson **exactly**. Quotes that do not appear
   in the lesson are discarded. A fail with no surviving evidence is **overturned**, and the
   overturn is written in the log, never hidden. Checks that fail on an *absence* (no example,
   broken flow) are exempt, because you cannot quote what is missing.
3. **Coverage claims must be quoted too.** A key point counts as covered only if the judge
   quotes lesson text that teaches it. "Covered", unbacked, counts as missing.
4. **"Fail only for real problems"** is written into every criterion, to fight nitpicking that
   would keep the loop from ever passing.
5. **Temperature 0** for all judging.

### The learner simulation (L1)

This is the check I trust most, because it measures the outcome the brief actually names:
"someone with no background should finish it and get it." A separate call plays the learner
and is told it knows nothing except the lesson. It answers 6 questions the **writer never saw**
(they live only in the reference sheet), and is allowed to say "I don't know". **Code** grades
the answers against a key. The writer cannot teach to this test, and the judge cannot be
lenient, because there is no judge: the answers are right or wrong. The limit is that a model
playing a beginner still "knows" things, which is why it is told to answer "X" when the lesson
did not teach the point. A failed question's reasoning tells the writer exactly which idea did
not land.

## 4. The loop

- **Max 3 attempts** (1 + 2 retries), enforced in `run()` and by the router. Tests run a writer
  that *never* improves, and assert the loop stops at exactly 1, 2 or 3 attempts and does not ship.
- **Feedback is assembled by code**, not by an LLM summarising the judges: failed check,
  reason, verbatim evidence, fix hint, **plus the list of checks that passed**, so the rewrite
  is told not to break them. A summariser would be one more place for a judge's point to be
  softened or lost.
- **The writer must return a change log** ("A1: removed the claim that ..."). The rejection log
  puts it beside the **measured** effect (`A1 FAIL -> PASS`). The rubric, not the writer's claim,
  is the source of truth. The offline demo shows a case where the writer claims an R1 fix that
  the rubric records as no change.
- **The retry temperature drops** (0.7 -> 0.4): the first draft explores, the retries edit.
- **When attempts run out, nothing ships.** The best draft is saved as
  `best_draft_NEEDS_REVIEW.md`. "Best" never trades accuracy for polish: drafts with factual
  failures (A1, then A2) rank worst, then by fewest failures, then the latest.

## 5. Memory and self-evolution

`memory/memory.json` persists across runs. It is written atomically: write a temp file, then
rename it.

| Stored | Read by | Purpose |
|---|---|---|
| `check_stats` | reflect | Per-check counts, including **first-attempt** failures |
| `failures` | reflect | The last 8 judge reasons per check: what learning is based on |
| `guidelines` | planner + generator prompts | Learned writing rules, each with a track record |
| `judge_notes` | that judge's prompt | Rubric calibration, from human feedback |
| `feedback` | - | Raw human notes and where each was routed |
| `runs` | report | One summary line per run |

**How the prompts improve.** After each run, `reflect`:

1. Scores every active guideline: it was in the prompt, so did its target check pass on the
   **first** attempt? (`helped / uses`)
2. **Retires** a guideline that has been used 3+ times and helped in fewer than 1 in 3 runs.
   A rule that does not work is noise in every future prompt.
3. For any check that has failed on the first attempt in **2+ runs** and has no working
   guideline, asks a reflector LLM for **one topic-independent, checkable rule** (<= 35 words).
   The reflector sees the recent failure reasons **and the rules already tried and retired**,
   so it does not suggest them again. The new rule goes into every later planner and generator
   prompt.

The success metric is **first-attempt pass rate**, not the final pass rate. A retry fixing a
problem is the loop doing its job; the problem not happening at all is the system *learning*.

**How the rubric improves.** `lessonforge feedback <run_id> "<note>"` records a human's
review of a shipped lesson. A router LLM sends it to one of three places: a **generator rule**,
a **judge calibration note** (e.g. "B1: fail the word 'leverage'"), appended to that judge's
prompt from then on, or **ignore** (praise, nothing actionable). This is how a miss the rubric
let through becomes a check that catches it next time.

**Guard rails, because a self-modifying evaluator is dangerous.** A system that can edit its own
bar will eventually learn to pass by lowering it. So:

- Numeric thresholds live in **code** (`checks_code.py`) and memory cannot change them.
- Reflector and router prompts may only make the system **stricter**.
- Learning needs **repeated** evidence (2+ runs), not a single bad draft.
- Active guidelines are capped at 10, and the least helpful are dropped first.
- Everything learned is visible: `lessonforge memory` prints each rule, where it came from, and
  its helped/used record.

## 6. What the first live run caught (in the system, not the lesson)

The first live run **escalated**: 3 attempts, nothing shipped. The rejection log is what made
the cause findable in minutes. Two failures were the system's, not the writer's:

- **C1 was a false negative.** The coverage judge marked every key point as covered, and its
  reasons said so ("Each of the three steps is defined and explained..."). But its quotes ran
  across numbered list items, so they failed an exact-string check and were counted as
  missing. Fix: a quote now verifies if 85% of its words appear **in order** in the lesson,
  counting only runs of 3+ words. That tolerates a dropped word or a list break, and still
  rejects a made-up sentence on the same topic, which shares single words with the lesson but
  not runs. Tests cover both directions. The log also now says "judge said covered, but its
  quote is not in the lesson" instead of repeating the judge's praise as a failure reason.
- **S2 could never pass.** The code check enforced 500-1300 words, but the generator prompt
  never stated a budget, so the writer produced 1,800 words and the feedback was chasing a
  target the writer had never been given. Fix: the budget is now in the generator prompt.

That run's memory was set aside, not kept: learning a "write shorter" or "cover key points"
rule from failures the system itself caused would have taught the writer the wrong lesson.
The next three live runs all shipped: one on the first attempt, two after one retry each ([`runs/showcase/`](../runs/showcase/)).

The general point: **a strict evaluator needs its own false-negative audit.** A judge that
fails good work costs as much as one that passes bad work. It just shows up as
"won't converge" instead of "shipped something wrong".

## 7. Trade-offs and what I would do next

| Choice | Bought | Cost | Next step |
|---|---|---|---|
| Binary checks, all must pass | Auditable, consistent decisions | A strict judge can block a good lesson | Measure how often judges agree with humans on a labelled set; tune criteria wording, not thresholds |
| One judge call per check | Independent, focused verdicts | ~8 calls per evaluation | Cache verdicts for unchanged sections; use a cheaper model for the easy checks |
| Single sample per judge | Speed, cost | Judge randomness at temperature 0 is small but not zero | 3-sample majority vote for A1/A2 only (the checks where a wrong pass is costly) |
| Hand-curated reference sheet | Real grounding | One file per topic | Build sheets by retrieval from vetted sources, reviewed by a human |
| Flesch for readability | Objective and free | Built for native readers; blind to rare short words | Add a word-frequency list check (e.g. words outside the top 3,000) |
| English-only lesson | Matches the brief | The learner thinks in Telugu/Hindi | An optional mother-tongue gloss for each "Words to know" entry |
| Learned rules as prompt text | Simple, inspectable | Prompts grow | Periodically merge rules; check that each still earns its place |

**Cost and latency per run:** 1 plan + 1-3 generations + 8 evaluation calls per attempt
(running in parallel) + 0-2 reflections. That is 11 calls when the first draft passes and at most
about 30 when all three attempts are used. Counts by role are written to each run's
`trace.json`.

## 8. Map of the code

```
lessonforge/
  graph.py         the loop (LangGraph): nodes, routing, termination
  models.py        Lesson / CheckResult / Evaluation schemas
  prompts.py       every prompt the system uses, in one file
  checks_code.py   6 deterministic checkpoints + thresholds
  checks_judge.py  8 LLM checkpoints + the evidence and overturn guards + learner simulation
  memory.py        persistent memory, guideline scoring/retirement, judge notes
  runlog.py        lesson.md, rejection_log.md, trace.json per run
  llm.py           Gemini / Anthropic / OpenAI-compatible adapters, JSON validation + repair, retries
  mock.py          offline model for tests, CI and dry runs
  cli.py           run | feedback | memory
knowledge/rag.json reference facts, key points, jargon list, held-out quiz
tests/             25 tests: checks, judge guards, loop termination, memory learning
```
