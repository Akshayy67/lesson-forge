# Demo video plan (about 6 minutes)

| Time | Show | Say |
|---|---|---|
| 0:00-0:40 | README diagram | The task: a system that writes a lesson, judges it, fixes it, and decides by itself whether it ships. The learner: a 12th-grade graduate with limited English. |
| 0:40-1:40 | `docs/DESIGN.md` rubric table | 14 binary checks. Code decides what can be measured; LLM judges decide meaning; a simulated learner answers held-out questions. Judges must quote the lesson exactly, or their fail is overturned. |
| 1:40-2:10 | `knowledge/rag.json` | The grounding: 12 vetted facts and a quiz the writer never sees. No reference sheet, no lesson. |
| 2:10-3:40 | Terminal: `uv run lessonforge run "Introduction to RAG"` | Watch attempt 1's table: which checks failed and why. Then the retry. |
| 3:40-4:40 | `runs/<id>/rejection_log.md` | For each failure: the evidence quote, the fix requested, the writer's change log, and the measured flip (`FAIL -> PASS`). |
| 4:40-5:20 | `runs/<id>/lesson.md` | Scroll the shipped lesson: open-book exam analogy, short sentences, "Words to know", quiz. |
| 5:20-6:00 | `uv run lessonforge memory`, then `lessonforge feedback ...` | What it learned across runs, each rule's helped/used record, and how human feedback becomes a judge note. Guard rail: it can only get stricter. |

Tip: run once with `--provider mock` first if you want a guaranteed reject-then-ship moment on
camera. The live model's first draft may pass outright, which is a good result but a weaker demo
of the loop.
