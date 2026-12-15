# Rejection log - Introduction to RAG (Retrieval-Augmented Generation)

- Run: `20261215-083304-a8ce`
- Outcome: **shipped** after 2 attempt(s)
- Shipped attempt: 2


## Attempt 1: REJECTED (13/14 checks)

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
| E1 Teaches by example | teaches by example | judge | FAIL |
| F1 Coherent teaching flow | coherent teaching flow | judge | PASS |
| C1 Covers every key point | covers the key points | judge | PASS |
| L1 A simulated beginner understands it | covers the key points | simulation | PASS |

### E1 failed: Teaches by example

**Why:** The 'what' part (open-book exam: closed-book = normal LLM, open-book = RAG, textbook = documents) and the 'how' part (exam step for each of Retrieve, Augment and Generate, plus the library and kirana-shop analogies with stated mappings) meet the criterion. The 'why' part has concrete examples (college rules, company help pages) and the guessing-student analogy for hallucination, which maps clearly enough. The worked example fails: it follows one question, but it never reaches an actual answer. The retrieved chunk's content is never shown, so the learner cannot see what text was added to the prompt in Augment. The LLM's final reply is only described as 'a short answer', not written out. So the example does not go from question to answer.

> One chunk is from the 'Return Policy' page. That page says 'refund and replacement rules', not 'return my phone'.

> 4. Augment: the found chunks are added to the prompt, together with the question.

> 5. Generate: the LLM writes a short answer using only those chunks. It shows the source: 'Help page: Return Policy'.

**Fix requested:** In the worked example, add the actual text of the retrieved chunk. For example: 'Return Policy: Phones can be returned within 15 days of purchase if undamaged, with the bill.' In the Augment step, show the prompt as the LLM sees it: the question plus this chunk. In the Generate step, write out the final answer. For example: 'Yes. You bought it 10 days ago, and returns are allowed within 15 days if the phone is undamaged and you have the bill. Source: Help page: Return Policy.' Then the learner can follow the one question all the way to a real answer.


## Attempt 2: PASSED (14/14 checks)

**What changed on this retry** (writer's change log):

- E1: In Retrieve (step 3), named the found chunk and showed that it uses different words ('given back') from the question.
- E1: In Augment (step 4), showed the full prompt the LLM sees: the made-up chunk text plus the question.
- E1: In Generate (step 5), wrote out the full final answer with its source, so the example goes from question to a real answer.
- L1: Shortened a few sentences in the 'why' and 'preparing' sections and in the hook to keep the length within 700-1150 words after the example grew.

**Effect, measured by the rubric:** E1 FAIL -> PASS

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
