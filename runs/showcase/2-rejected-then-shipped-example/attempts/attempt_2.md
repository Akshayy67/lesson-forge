# Introduction to RAG (Retrieval-Augmented Generation)

You ask ChatGPT about news from last week. It may not know the answer. Or it may give a confident answer that is wrong. This lesson teaches one way to fix this, called RAG.

## What is RAG?

ChatGPT is an **LLM**. LLM means Large Language Model. It is an AI program that reads your question and writes an answer.

**RAG** stands for **Retrieval-Augmented Generation**. In RAG, the LLM first looks up useful information in outside documents. Then it answers. A **document** is any text, like a web page or a help page.

It is like an open-book exam:
- In a closed-book exam, you write only from memory. A normal LLM works like this.
- In an open-book exam, you first find the right page in your textbook. Then you write the answer. A RAG system works like this.
- The textbook stands for the collection of documents.

In short: RAG is an LLM that looks things up before it answers.

## Why do we need RAG?

An LLM learns from a large amount of text. This learning is called **training**. Training uses a fixed copy of text from one point in time.

So an LLM has two gaps:
1. It does not know what happened after training. The point where its knowledge stops is called its **knowledge cutoff**.
2. It has never seen private documents, like your college's rules or a company's help pages.

Still, an LLM may write a smooth answer that is wrong or made up. This is called **hallucination**. It is like a student who does not know the answer. The student still writes something confident to get marks.

RAG gives the LLM real text to base its answer on. This reduces hallucination. But it does not remove the risk completely.

In short: LLMs miss new and private information, and they can hallucinate.

## How RAG answers: three steps

Each word in the name RAG is one step. These steps happen when a question is asked.

Question → Retrieve → Augment → Generate → Answer

1. **Retrieve** means find and bring back. The system searches the documents. It brings back the few pieces most related to the question. (Exam: you find the right page.)
2. **Augment** means add to. The found pieces are added to the **prompt**. The prompt is the full text given to the LLM. Now it holds the question and the pieces. (Exam: you keep the page open next to the question.)
3. **Generate** means create. The LLM writes the answer using those pieces. (Exam: you write the answer in your own words.)

RAG does not change the LLM itself. It only gives the LLM extra text at answer time.

In short: Retrieve, then Augment, then Generate.

## Before any question: preparing the documents

The documents are prepared earlier, before anyone asks a question.

First, each document is split into small pieces. Each small piece is called a **chunk**. Each chunk is then stored so it can be searched quickly. This preparation is called **indexing**.

It is like a school library. Before the school day, the books are divided into small topics. These small topics stand for chunks. A catalogue is made so any topic is found quickly. Making the catalogue stands for indexing. Later, a student asks a question. The librarian finds the right topic without reading every book.

Indexing happens once, earlier. Retrieve, Augment and Generate happen each time a question comes.

In short: before questions, documents are split into chunks and indexed.

## Searching by meaning

People use different words for the same idea. So RAG often searches by meaning, not by exact words.

Each chunk is turned into an **embedding**. An embedding is a list of numbers that shows the meaning of a text. Texts with similar meaning get similar numbers. The question also becomes an embedding.

Embeddings are stored in a **vector database**, also called a vector store. It quickly finds the stored embeddings closest to the question's embedding.

It is like a kirana shop. You ask for "something to clean my teeth". You never said "toothpaste". But the shopkeeper understands your meaning and gives you toothpaste. Toothpaste, toothbrush and mouthwash sit on one shelf. Similar items stand for similar embeddings. The shelves stand for the vector database.

**Keyword search** looks for the exact words, like the name printed on a packet. It can be used alone or with meaning search.

In short: embeddings hold meaning, and a vector database finds the closest chunks.

## Benefits and limits

RAG has two benefits:
1. **Easy updates.** You add or change documents. You do not need **retraining**, which means training the LLM again. You also do not need **fine-tuning**, which means extra training of the LLM on special text. So RAG is cheaper and faster to keep up to date. It is like adding a new book to the library.
2. **Sources.** The system can show its **sources**, meaning where the answer came from. A person can check them. It is like writing the textbook page number next to your answer.

The main limit: a RAG answer is only as good as what is retrieved. Search may bring the wrong chunks. Or the right information may be missing. Then the answer can still be wrong or incomplete.

RAG is used in support chatbots, office document helpers and textbook study helpers. The name came from a 2020 research paper by Patrick Lewis and colleagues at Facebook AI Research (now Meta AI).

In short: easy updates and sources, but bad search gives bad answers.

## Worked example: One question, step by step (made-up example)

1. A mobile-phone company has a support chatbot. It answers from the company's help pages. A customer types: 'Can I return my phone if I bought it 10 days ago?'
2. Earlier (indexing): the help pages were split into chunks. Each chunk became an embedding. The embeddings were stored in a vector database.
3. Retrieve: the question becomes an embedding. The vector database finds the closest chunk. It comes from the 'Return Policy' page. This chunk says 'given back', not 'return my phone'. Search by meaning still finds it.
4. Augment: the chunk is added to the prompt, together with the question. The LLM sees this prompt:
Chunk: 'Refund and replacement rules: A phone can be given back within 15 days of purchase, if it is undamaged and you have the bill.'
Question: 'Can I return my phone if I bought it 10 days ago?'
5. Generate: the LLM writes the answer using this chunk: 'Yes. You bought it 10 days ago, and returns are allowed within 15 days. The phone must be undamaged, and you must have the bill. Source: Help page: Return Policy.'
6. Limit case: suppose the Return Policy page was never added, or a wrong chunk was retrieved. Then the answer can be wrong or incomplete.

## Words to know

- **LLM (Large Language Model)**: An AI program, like ChatGPT, that reads text and writes answers.
- **RAG (Retrieval-Augmented Generation)**: A way where an LLM looks up outside documents before answering.
- **Document**: Any text, like a web page or a help page.
- **Training**: How an LLM learns from a fixed copy of text.
- **Knowledge cutoff**: The point in time where the LLM's knowledge stops.
- **Hallucination**: A smooth answer that is wrong or made up.
- **Prompt**: The full text given to the LLM.
- **Retrieve**: Find and bring back the most related chunks.
- **Augment**: Add the found chunks to the prompt.
- **Generate**: The LLM writes the answer.
- **Chunk**: A small piece of a document.
- **Indexing**: Preparing chunks before questions so search is fast.
- **Embedding**: A list of numbers that shows the meaning of a text.
- **Vector database (vector store)**: A store that quickly finds embeddings closest to the question's embedding.
- **Keyword search**: Search that looks for the exact words.
- **Retraining**: Training the LLM again.
- **Fine-tuning**: Extra training of the LLM on special text.
- **Source**: The place an answer came from, which a person can check.

## Quick recap

- RAG means Retrieval-Augmented Generation: an LLM looks up documents before answering.
- LLMs miss recent and private information, and they can hallucinate.
- At question time, RAG does three steps: Retrieve, Augment, Generate.
- Before any question, documents are split into chunks and indexed.
- Embeddings in a vector database let the system search by meaning.
- Update by adding documents and show sources; but bad retrieval gives bad answers.

## Check yourself

**1. What does a RAG system do before the LLM answers?**

- A) It retrains the LLM.
- B) It looks up related chunks from outside documents.
- C) It deletes old documents.

<details><summary>Answer</summary>B - RAG retrieves related chunks and adds them to the prompt. It does not retrain the LLM.</details>

**2. When does indexing happen?**

- A) Before any question is asked.
- B) After the answer is written.
- C) Only when the LLM hallucinates.

<details><summary>Answer</summary>A - Documents are split into chunks and indexed earlier. Retrieve, Augment and Generate happen at question time.</details>

**3. Why can RAG find the 'Return Policy' chunk when the customer says 'return my phone'?**

- A) Because it searches only for exact words.
- B) Because the LLM read every page during training.
- C) Because embeddings let it search by meaning.

<details><summary>Answer</summary>C - Texts with similar meaning get similar embeddings, so the vector database finds them even when the words differ.</details>

**4. What happens if the right information is not in the documents?**

- A) The answer is always correct.
- B) The answer can still be wrong or incomplete.
- C) The LLM retrains itself.

<details><summary>Answer</summary>B - A RAG answer is only as good as what is retrieved.</details>
