# Showcase: three live runs, topic "Introduction to RAG"

| Run | Outcome | What the loop caught |
|---|---|---|
| [1-rejected-then-shipped-language](1-rejected-then-shipped-language/rejection_log.md) | rejected, shipped on attempt 2 | **B1** an autumn-leaves ("foliage") example, a Western reference this learner may not know, and the idiom "only as good as"; **G1** "retrain" missing from Words to know. The retry swapped in tea/chai and plain words: `G1 FAIL -> PASS, B1 FAIL -> PASS` |
| [2-rejected-then-shipped-example](2-rejected-then-shipped-example/rejection_log.md) | rejected, shipped on attempt 2 | **E1** the worked example never reached an actual answer: no retrieved text shown, no final reply written. The retry wrote out the chunk, the full prompt and the answer: `E1 FAIL -> PASS` |
| [3-shipped-first-try](3-shipped-first-try/lesson.md) | shipped on attempt 1 | nothing: all 14 checks passed first time |

Each folder has `lesson.md` (the shipped lesson), `rejection_log.md`, every attempt under
`attempts/`, and `trace.json` (the plan, every verdict, and LLM calls by role).

These runs came after the evaluator fixes described in
[DESIGN.md section 6](../../docs/DESIGN.md). The run before those fixes escalated, because of the
evaluator, not the lesson.
