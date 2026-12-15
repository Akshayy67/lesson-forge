"""An offline stand-in for a model, so the whole loop runs with no key and no network: in tests,
in CI, and for a dry-run demo. The first draft is deliberately flawed (a factual error, a run-on
paragraph, an unglossed term) so the reject -> feedback -> retry -> ship path is exercised for
real by the same code that runs against a live model. It is a fixture, not a judge of quality."""

from __future__ import annotations

import json
import re

GOOD = {
    "title": "Introduction to RAG: How AI Looks Things Up Before It Answers",
    "hook": "Think about your board exams. In a closed-book exam, you answer only from memory. "
            "In an open-book exam, you can look at the book first. RAG gives an AI an open book.",
    "sections": [
        {"role": "what", "heading": "What is RAG?", "body":
            "RAG stands for Retrieval-Augmented Generation. It is a way to build AI systems "
            "that answer questions.\n\nFirst, a few words. An LLM, or large language model, is "
            "the AI that writes text. ChatGPT is one example. Retrieval means finding and "
            "fetching. So in RAG, the AI first fetches useful pages from a set of documents. "
            "Then it writes its answer using those pages.\n\nIt is like a student in an "
            "open-book exam. The student is the LLM. The book is the set of documents. Looking "
            "up the right page is retrieval."},
        {"role": "why", "heading": "Why do we need RAG?", "body":
            "An LLM learns from a lot of text, but only once, during training. After that, its "
            "learning stops. This stop date is called its knowledge cutoff. So it does not know "
            "about new things. It has also never seen private papers, like your college's "
            "rules.\n\nWhen an LLM does not know something, it may still give an answer. The "
            "answer sounds right, but it is made up. This is called hallucination.\n\nHere is an "
            "example. You ask, \"What is my college's new fee for the bus?\" A plain LLM never "
            "saw that notice. It may guess a number. That is a hallucination. A RAG system first "
            "finds the notice. Then it answers from it.\n\nRAG lowers this risk. It does not "
            "remove the risk fully."},
        {"role": "how", "heading": "How does RAG work?", "body":
            "There is one step before any question. The documents are cut into small pieces. "
            "Each piece is called a chunk. Small chunks are easy to search. This setup is "
            "called indexing.\n\nThe system often searches by meaning, not by exact words. To "
            "do this, it turns each chunk into an embedding. An embedding is a list of numbers "
            "that stands for the meaning of the text. Texts with close meanings get close "
            "numbers. These numbers are kept in a vector database. A vector database is a store "
            "that quickly finds the closest numbers.\n\nThen, when a question comes, RAG works "
            "in three steps:\n\n1. Retrieve: find the chunks closest to the question.\n2. "
            "Augment: add those chunks to the prompt. A prompt is the message we give the "
            "LLM.\n3. Generate: the LLM writes the answer using those chunks.\n\nThink of a "
            "railway enquiry desk. The clerk does not remember every train. The clerk checks "
            "the chart, then answers you. Checking the chart is retrieval."},
        {"role": "limits", "heading": "What RAG is good at, and where it fails", "body":
            "RAG is easy to update. To teach it something new, you add a new document. You do "
            "not need to train the LLM again. That saves time and money.\n\nRAG can also show "
            "its sources. You can check the page the answer came from.\n\nBut RAG is only as "
            "good as what it finds. If it picks the wrong chunk, the answer can be wrong. If "
            "the answer is not in the documents, RAG cannot find it."},
    ],
    "worked_example": {"title": "A college help chatbot", "steps": [
        "A student types: \"When is the last date to pay the exam fee?\"",
        "The fee notice was cut into chunks and indexed earlier.",
        "Retrieve: the system finds the chunk about exam fee dates.",
        "Augment: it adds that chunk to the prompt, with the question.",
        "Generate: the LLM writes, \"The last date is the one given in the fee notice.\"",
        "The chatbot also shows the notice, so the student can check it.",
    ]},
    "glossary": [
        {"term": "RAG (Retrieval-Augmented Generation)",
         "meaning": "An AI that looks up useful text first, then writes its answer from it."},
        {"term": "LLM (large language model)",
         "meaning": "An AI that has read a lot of text and can write text."},
        {"term": "Retrieval", "meaning": "Finding and fetching the right information."},
        {"term": "Knowledge cutoff", "meaning": "The date after which an LLM learned nothing."},
        {"term": "Hallucination", "meaning": "An answer that sounds right but is made up."},
        {"term": "Chunk", "meaning": "A small piece of a document, easy to search."},
        {"term": "Indexing", "meaning": "Getting chunks ready so they can be searched fast."},
        {"term": "Embedding", "meaning": "A list of numbers that stands for the meaning of text."},
        {"term": "Vector database", "meaning": "A store that quickly finds the closest embeddings."},
        {"term": "Prompt", "meaning": "The message we give to an LLM."},
        {"term": "Augment", "meaning": "To add something extra to make it better."},
    ],
    "recap": [
        "RAG lets an AI look things up before it answers.",
        "LLMs do not know new or private facts, and they can hallucinate.",
        "RAG works in three steps: retrieve, augment, generate.",
        "To update RAG, add documents; no new training is needed.",
        "RAG is only as good as the chunks it finds.",
    ],
    "quiz": [
        {"question": "What does the Retrieve step do?",
         "options": {"A": "Trains the LLM again", "B": "Finds chunks related to the question",
                     "C": "Prints the answer"},
         "answer": "B", "explanation": "Retrieve means finding the most useful chunks first."},
        {"question": "What is a hallucination?",
         "options": {"A": "A made-up answer that sounds right", "B": "A type of chunk",
                     "C": "A fast search"},
         "answer": "A", "explanation": "A hallucination sounds correct but is not true."},
        {"question": "How do you teach a RAG system a new rule?",
         "options": {"A": "Train the LLM again", "B": "Buy a new phone",
                     "C": "Add the new document"},
         "answer": "C", "explanation": "RAG reads from documents, so you add the new document."},
    ],
}


def _bad_draft() -> dict:
    bad = json.loads(json.dumps(GOOD))
    how = bad["sections"][2]
    how["body"] = how["body"].replace(
        "There is one step before any question.",
        "There is one preparation step that happens before any question is ever asked by any "
        "user of the system, in which the documents that the organisation wants the assistant to "
        "know about are processed and transformed into a searchable representation.")
    bad["sections"][3]["body"] = bad["sections"][3]["body"].replace(
        "You do not need to train the LLM again.",
        "RAG retrains the model every night with the new document.")
    bad["glossary"] = [g for g in bad["glossary"] if g["term"] != "Embedding"]
    return bad


CHANGE_LOG = [
    "A1: removed the false claim that RAG retrains the model; it only adds documents.",
    "R1: split the 45-word sentence about preparation into short sentences.",
    "G1: added 'Embedding' to Words to know.",
]


def _lesson_from(user: str) -> str:
    m = re.search(r"LESSON:\n<<<\n(.*?)\n>>>", user, re.DOTALL)
    return m.group(1) if m else ""


class MockLLM:
    name = "mock/offline"

    def complete(self, system: str, user: str, *, json_mode: bool, temperature: float) -> str:
        role = re.match(r"ROLE:\s*(\S+)", system).group(1)  # type: ignore[union-attr]
        lesson = _lesson_from(user)
        if role == "planner":
            return json.dumps({
                "learner_notes": "Reads English slowly; explain each term where it appears.",
                "analogies": ["open-book exam = RAG; the book = documents",
                              "railway enquiry clerk checking the chart = retrieval"],
                "section_order": ["What is RAG?", "Why do we need RAG?", "How does RAG work?",
                                  "Where it fails"],
                "worked_example_question": "When is the last date to pay the exam fee?",
                "pitfalls_to_avoid": ["using 'embedding' before explaining it"],
            })
        if role == "generator":
            if "PREVIOUS DRAFT WAS REJECTED" in user:
                return json.dumps({"lesson": GOOD, "change_log": CHANGE_LOG})
            return json.dumps({"lesson": _bad_draft(), "change_log": []})
        if role == "judge:A1":
            bad = "RAG retrains the model every night with the new document."
            if bad in lesson:
                return json.dumps({"passed": False, "reason": "Contradicts F8: RAG is updated "
                                   "by adding documents, not by retraining.",
                                   "evidence": [bad], "fix_hint": "Say no retraining is needed."})
            return json.dumps({"passed": True, "reason": "No contradictions with the facts.",
                               "evidence": [], "fix_hint": ""})
        if role.startswith("judge:") and role != "judge:C1":
            return json.dumps({"passed": True, "reason": "Meets the criterion.",
                               "evidence": [], "fix_hint": ""})
        if role == "judge:C1":
            quote = "RAG stands for Retrieval-Augmented Generation."
            return json.dumps({"points": [{"id": f"K{i}", "covered": True, "quote": quote,
                                           "why": ""} for i in range(1, 8)]})
        if role == "learner":
            return json.dumps({"answers": [{"index": i, "choice": c, "why": "from the lesson"}
                                           for i, c in enumerate("BCABAB")]})
        if role == "reflector":
            return json.dumps({"guideline": "Keep every sentence under 20 words; split any "
                               "sentence that joins two ideas with 'which' or 'in which'.",
                               "rationale": "R1 failed on long preparation sentences."})
        if role == "feedback_router":
            return json.dumps({"target": "generator", "check_id": "",
                               "text": "Use one example from Indian college life per section."})
        raise ValueError(f"mock has no reply for role {role}")
