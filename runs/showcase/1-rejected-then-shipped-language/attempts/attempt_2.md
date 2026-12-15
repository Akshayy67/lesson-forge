# Introduction to RAG (Retrieval-Augmented Generation)

You type a question into ChatGPT. It writes an answer in a few seconds. Now ask it about your college's new exam timetable. It may not know, or it may give a wrong answer that sounds correct.

## What is RAG?

ChatGPT uses a kind of AI called an **LLM**, which means **Large Language Model**. An LLM is a computer program that learned from a huge amount of text. It writes answers in words.

**RAG** stands for **Retrieval-Augmented Generation**. It is a way to build AI answer systems. In RAG, the LLM first gets useful information from outside documents. Then it answers your question.

The three words have simple meanings:
- **Retrieval** means finding and bringing back. Example: bringing back the right page from a book.
- **Augmented** means added to, made bigger. Example: adding that page to your question.
- **Generation** means making or writing. Example: the LLM writes the answer.

It is like an open-book exam. A normal LLM is like a student in a closed-book exam, who answers only from memory. With RAG, the student opens the textbook first. The textbook stands for the outside documents.

In short: with RAG, the LLM looks up information first, then answers.

## Why do we need RAG?

An LLM learns during **training**. Training is the time when the model reads a lot of text and learns from it. This text is fixed, so the LLM does not know what happened after training. The point where its knowledge stops is called its **knowledge cutoff**. Example: a new rule announced after training is unknown to it.

The LLM has also never seen private documents. Example: your company's leave policy, or your own class notes.

Without outside information, an LLM can write answers that sound good but are wrong or made up. This is called **hallucination**. It is like a closed-book student who does not know the answer but writes something with confidence. RAG gives the model real text to use, so it reduces hallucination. But it does not remove the risk completely.

In short: LLMs miss recent and private information, and they can hallucinate. RAG helps with both.

## How RAG works: three steps

First, one new word. A **prompt** is the text given to the LLM. Usually it is your question.

When you ask a question, RAG does three steps:
1. **Retrieve**: the system searches the document collection. It finds the pieces most related to your question.
2. **Augment**: it adds those pieces to the prompt, together with your question.
3. **Generate**: the LLM writes the answer using those added pieces.

In the open-book exam, the student finds the right pages (Retrieve). The student keeps those pages open next to the question paper (Augment). Then the student writes the answer from those pages (Generate).

In short: Retrieve, Augment, Generate.

## Getting ready before questions: chunks, embeddings, vector database

Some work happens before any question is asked. The documents are split into small pieces called **chunks**. Example: a long textbook is cut into paragraphs. Each chunk is stored so it can be searched quickly. This preparation is called **indexing**.

It is like a school librarian. She cuts big books into small topic cards and arranges them on labelled shelves. The cards stand for chunks. Arranging them stands for indexing.

A common way to search is by meaning, not by exact words. Each chunk is turned into an **embedding**. An embedding is a list of numbers that describes the meaning of the text. Texts with similar meaning get similar numbers. Example: "how to make tea" and "steps to prepare chai" use different words. But both ask the same thing. So their numbers are close.

Embeddings are usually stored in a **vector database**, also called a vector store. It quickly finds the stored embeddings closest to the question's embedding. **Keyword search**, which looks for the exact words, can also be used. It can work alone or together with meaning search.

In short: before questions, documents become chunks, chunks become embeddings, and embeddings go into a vector database.

## Benefits of RAG

To update a RAG system, you add or change documents. You do not need to **retrain** the LLM. Retrain means to train the model again. This makes RAG cheaper and faster to keep up to date.

It is like a railway enquiry counter. The clerk does not memorise every train change. Each morning, a new timetable sheet is placed on the desk. The clerk stands for the LLM. The sheet stands for the document collection. A new sheet brings new information, but the clerk is not trained again.

RAG can also show its **sources**. A source is the place an answer came from. Example: the clerk points to the line on the sheet, and you can check it.

RAG is used in customer-support chatbots, office assistants for internal documents, and study helpers that answer from a textbook.

In short: update by changing documents, and check answers through sources.

## Limits of RAG

The answer depends on the text that RAG finds. If RAG finds the wrong chunks, its answer can also be wrong. If the right information is not in the documents, the answer can be wrong or incomplete. Example: if the clerk's sheet is old, his answer is wrong too.

Side note: the term RAG came from a 2020 research paper by Patrick Lewis and colleagues at Facebook AI Research (now Meta AI).

In short: wrong search or missing documents give bad answers.

## Worked example: A Biology question, step by step

1. Before questions (indexing): a study-helper chatbot uses RAG on the Class 12 Biology textbook. The textbook is split into chunks, one paragraph each. Each chunk becomes an embedding and is stored in a vector database.
2. A student asks: "What is the function of the ribosome?"
3. Retrieve: the question is also turned into an embedding. The vector database finds chunks with the closest meaning. It finds a paragraph that says ribosomes are where proteins are made. That paragraph says "protein synthesis" (making proteins), not "function". Meaning search still finds it.
4. Augment: the chunks are added to the prompt with the question: "Use this text to answer: [chunks]. Question: What is the function of the ribosome?"
5. Generate: the LLM writes a simple answer from the chunks. It shows the source, for example "Chapter 5, page 82". The student can open the book and check.
6. The limit: if the search had brought a chunk about mitochondria instead, the answer could be wrong.

## Words to know

- **LLM (Large Language Model)**: A computer program that learned from a huge amount of text and writes answers in words. ChatGPT uses one.
- **RAG (Retrieval-Augmented Generation)**: A way to build AI answer systems where the LLM looks up outside documents before answering.
- **Training**: The time when a model reads a lot of text and learns from it.
- **Retrain**: To train the model again. RAG does not need this to learn new information.
- **Knowledge cutoff**: The point where the LLM's knowledge stops. It does not know later events.
- **Hallucination**: When an LLM writes an answer that sounds good but is wrong or made up.
- **Prompt**: The text given to the LLM, usually your question.
- **Retrieve**: Step 1: find and bring back the document pieces most related to the question.
- **Augment**: Step 2: add those pieces to the prompt with the question.
- **Generate**: Step 3: the LLM writes the answer using the added pieces.
- **Chunk**: A small piece of a document, such as one paragraph.
- **Indexing**: Preparing chunks before questions so they can be searched quickly.
- **Embedding**: A list of numbers that describes the meaning of a text. Similar meanings get similar numbers.
- **Vector database (vector store)**: A store for embeddings that quickly finds the ones closest to the question's embedding.
- **Keyword search**: Search that looks for the exact words in the question.
- **Source**: The place an answer came from, so a person can check it.

## Quick recap

- RAG means the LLM looks up outside documents before it answers.
- LLMs do not know recent or private information, and they can hallucinate.
- At question time, RAG does three steps: Retrieve, Augment, Generate.
- Before questions, documents are split into chunks, turned into embeddings, and stored in a vector database.
- You update RAG by changing documents, not by retraining, and it can show sources.
- If RAG finds the wrong text, or the text is missing, the answer can be wrong.

## Check yourself

**1. What are the three steps of RAG, in order?**

- A) Generate, Retrieve, Augment
- B) Retrieve, Augment, Generate
- C) Augment, Generate, Retrieve

<details><summary>Answer</summary>B - First the system finds related pieces (Retrieve). Then it adds them to the prompt (Augment). Then the LLM writes the answer (Generate).</details>

**2. A company adds new help pages to its RAG chatbot. What must it do so the chatbot can use them?**

- A) Retrain the LLM from the start
- B) Nothing; the LLM already knows them
- C) Add the new pages to the document collection

<details><summary>Answer</summary>C - In RAG, you update knowledge by adding or changing documents. The LLM is not retrained.</details>

**3. What is an embedding?**

- A) A list of numbers that describes the meaning of a text
- B) A small piece of a document
- C) A wrong answer that sounds correct

<details><summary>Answer</summary>A - An embedding turns text into numbers for its meaning. A small piece of a document is a chunk. A wrong answer that sounds correct is a hallucination.</details>

**4. The search brings back the wrong chunks. What can happen?**

- A) The answer is always correct anyway
- B) The answer can be wrong or incomplete
- C) The LLM retrains itself

<details><summary>Answer</summary>B - The answer depends on the chunks that RAG finds. Wrong chunks can lead to a wrong answer.</details>
