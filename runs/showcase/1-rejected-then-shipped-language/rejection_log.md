# Rejection log - Introduction to RAG (Retrieval-Augmented Generation)

- Run: `20261215-083045-5f1f`
- Outcome: **shipped** after 2 attempt(s)
- Shipped attempt: 2


## Attempt 1: REJECTED (12/14 checks)

| Check | Dimension | Kind | Result |
|---|---|---|---|
| S1 Structure complete | coherent teaching flow | deterministic | PASS |
| S2 Right length | covers the key points | deterministic | PASS |
| R1 Short sentences | beginner-friendly language | deterministic | PASS |
| R2 Easy words (Flesch >= 60) | beginner-friendly language | deterministic | PASS |
| G1 Every technical word is in 'Words to know' | clear, no unexplained jargon | deterministic | FAIL |
| Q1 Quiz is well formed | teaches by example | deterministic | PASS |
| A1 No factual errors | accurate & grounded | judge | PASS |
| A2 No invented specifics | accurate & grounded | judge | PASS |
| B1 Language this learner can read | beginner-friendly language | judge | FAIL |
| J1 Jargon explained where it first appears | clear, no unexplained jargon | judge | PASS |
| E1 Teaches by example | teaches by example | judge | PASS |
| F1 Coherent teaching flow | coherent teaching flow | judge | PASS |
| C1 Covers every key point | covers the key points | judge | PASS |
| L1 A simulated beginner understands it | covers the key points | simulation | PASS |

### G1 failed: Every technical word is in 'Words to know'

**Why:** 'retrain' is used but not in 'Words to know'

> 'retrain' is used but not in 'Words to know'

**Fix requested:** Add each listed term to the glossary with a one-line, plain-English meaning, or replace it with an everyday word.


### B1 failed: Language this learner can read

**Why:** Most of the lesson is in plain, short English with Indian examples (railway enquiry counter, open-book exam, Class 12 Biology). One example is a real problem. It uses the uncommon word 'foliage' without explaining it. The example also depends on leaves changing colour in autumn, which is a Western, temperate-climate idea that many Indian learners do not see. The learner cannot tell that the two phrases mean the same thing, so the example fails. The phrase 'only as good as' is also an idiom that a reader at A2-B1 level may not understand.

> Example: "why leaves change colour" and "autumn foliage" use different words.

> RAG is only as good as what it retrieves.

> A RAG answer is only as good as what is retrieved.

**Fix requested:** Replace the autumn foliage example with a familiar Indian pair whose words are different but whose meaning is the same and easy to see, e.g. "how to make tea" and "steps to prepare chai". Replace 'only as good as what it retrieves' with plain words, e.g. 'If RAG finds the wrong text, its answer will also be bad.'


## Attempt 2: PASSED (14/14 checks)

**What changed on this retry** (writer's change log):

- G1: Added 'Retrain' to 'Words to know' and explained it in plain words in the Benefits section ('Retrain means to train the model again').
- B1: Replaced the 'leaves change colour' / 'autumn foliage' example with 'how to make tea' / 'steps to prepare chai', and said plainly that both ask the same thing.
- B1: Replaced the idiom 'only as good as what it retrieves' in the Limits section with 'The answer depends on the text that RAG finds. If RAG finds the wrong chunks, its answer can also be wrong.'
- B1: Rewrote the last recap line without the idiom: 'If RAG finds the wrong text, or the text is missing, the answer can be wrong.'
- B1: Rewrote quiz question 4's explanation without the idiom: 'The answer depends on the chunks that RAG finds.'
- B1: Changed the Limits 'In short' line from 'bad search' to 'wrong search' so the wording is clearer.

**Effect, measured by the rubric:** G1 FAIL -> PASS, B1 FAIL -> PASS

| Check | Dimension | Kind | Result |
|---|---|---|---|
| S1 Structure complete | coherent teaching flow | deterministic | PASS |
| S2 Right length | covers the key points | deterministic | PASS |
| R1 Short sentences | beginner-friendly language | deterministic | PASS |
| R2 Easy words (Flesch >= 60) | beginner-friendly language | deterministic | PASS |
| G1 Every technical word is in 'Words to know' | clear, no unexplained jargon | deterministic | PASS |
| Q1 Quiz is well formed | teaches by example | deterministic | PASS |
| A1 No factual errors | accurate & grounded | judge | PASS |
| A2 No invented specifics | accurate & grounded | judge | PASS |
| B1 Language this learner can read | beginner-friendly language | judge | PASS |
| J1 Jargon explained where it first appears | clear, no unexplained jargon | judge | PASS |
| E1 Teaches by example | teaches by example | judge | PASS |
| F1 Coherent teaching flow | coherent teaching flow | judge | PASS |
| C1 Covers every key point | covers the key points | judge | PASS |
| L1 A simulated beginner understands it | covers the key points | simulation | PASS |
