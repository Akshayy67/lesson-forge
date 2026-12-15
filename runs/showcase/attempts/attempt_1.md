# Introduction to RAG: Look It Up First, Then Answer

You may have used ChatGPT. Sometimes it does not know about recent events. Sometimes it gives an answer that sounds right but is wrong. This lesson teaches a method that helps with this problem. It is called RAG.

## What is RAG?

**RAG** stands for **Retrieval-Augmented Generation**. It is a way to build AI systems that answer questions. The AI first looks up useful information in outside documents. Then it answers using that information.

The AI that writes the answer is called an **LLM**. LLM means **large language model**. ChatGPT is built on an LLM.

It is like an open-book exam. A normal LLM (the AI that writes the answer) is like a student in a closed-book exam. The student answers only from memory. With RAG, the student first opens the textbook to the right page. Then the student writes. Here, the textbook stands for the collection of documents.

Our example in this lesson is a college help assistant. It answers students using the college's own notices.

In short: RAG means "look it up first, then answer."

## Why does RAG matter?

An LLM (the AI that writes the answer) learns from a fixed set of text. This learning is called **training**. After training, the LLM does not know about new events. This limit is called the **knowledge cutoff**. The LLM has also never seen private documents, like your college's fee notices.

When an LLM does not know, it may still write a smooth, confident answer. But the answer can be wrong or made up. This is called **hallucination**. It is like a student who forgot the answer but writes something anyway.

RAG gives the LLM real text from documents, so it guesses less. RAG reduces hallucination. But it does not remove it completely.

In short: RAG helps the LLM use new and private information, with fewer made-up answers.

## Before any question: preparing the documents

Some work happens before any question is asked. First, the documents are cut into small pieces. Each piece is called a **chunk**. For example, one chunk may be one paragraph of a fee notice.

It is like a school library. The librarian cuts a big book into small topic cards. Then nobody reads the whole book for one fact. Each card stands for a chunk. The librarian prepares the catalogue before students come. This preparation is called **indexing**. Indexing means storing the chunks so they can be searched quickly.

Next, each chunk is turned into an **embedding**. An embedding is a list of numbers that stands for the meaning of the text. Similar meanings get similar numbers. So the system can search by meaning, not only by exact words.

It is like a kirana shop. You ask for "something for a headache". The shopkeeper gives you a pain-relief tablet. You never said its name, but he understood your meaning. Here, the shopkeeper stands for search by meaning.

The embeddings are stored in a **vector database**, also called a vector store. It quickly finds the embeddings closest to the question's embedding. Some systems also use **keyword search**, which matches exact words. It can be used alone or together with search by meaning.

In short: before questions come, documents become chunks, chunks become embeddings, and embeddings go into a vector database.

## How RAG answers a question: three steps

When a question comes, RAG follows three steps.

- **Retrieve** means "find and bring back". The system searches the documents. It finds the chunks most related to the question.
- **Augment** means "add more". The system adds those chunks to the **prompt**. A prompt is the text we give to the LLM. Now the prompt has the question and the chunks together.
- **Generate** means "create". The LLM writes the answer using the added chunks.

Think of the open-book exam again. Finding the right pages is Retrieve. Keeping the pages open next to the question is Augment. Writing the answer is Generate.

The LLM itself does not change. Only the prompt gets extra information.

In short: Retrieve, then Augment, then Generate.

## Benefits of RAG

First, updating is easy. To add new knowledge, you add or change documents. You do not need **retraining**. Retraining means training the LLM again. You also do not need **fine-tuning**. Fine-tuning means extra training for a special job. So RAG is cheaper and faster to keep up to date. It is like adding a new book to the library shelf.

Second, RAG can show its **sources**. Sources are the documents the answer came from. So a person can check the answer.

RAG is used in customer-support chatbots, assistants for company documents, and study helpers that answer from a textbook.

In short: RAG is easy to update and can show where its answer came from.

## Limits of RAG

RAG is only as good as what it retrieves. If the search brings the wrong chunks, the answer can be wrong. If the right information is not in the documents, the answer can be wrong or incomplete.

It is like an open-book exam with an old textbook. Or the student opens the wrong page. The answer is still wrong.

In short: good answers need good search and complete, current documents.

## Worked example: One question at the college help assistant

1. The question: a student asks, "What is the last date to pay the second-semester exam fee?" The date below is only an example notice, not a real fact.
2. Preparation, done earlier: the college's notices were split into chunks. Each chunk became an embedding. The embeddings were stored in a vector database.
3. Retrieve: the question is also turned into an embedding. The vector database finds the closest chunk: "Semester II examination fee must be paid on or before 15 March." The words "last date" and "on or before" are different. But the meaning is similar, so the chunk is found.
4. Augment: the system builds the prompt: "Use these notices to answer: [chunk text]. Question: What is the last date to pay the second-semester exam fee?"
5. Generate: the LLM writes, "The last date is 15 March." It shows the notice as its source. The student can open the notice and check.
6. The limit: suppose the new notice was never added. Or last year's notice is retrieved by mistake. Then the answer will be wrong.

## Words to know

- **RAG (Retrieval-Augmented Generation)**: A way to build AI answer systems. The AI looks up information in documents first, then answers.
- **LLM (large language model)**: The AI that writes the answer. ChatGPT is built on one.
- **Training**: The time when an LLM learns from a large, fixed set of text.
- **Knowledge cutoff**: The point after which the LLM knows nothing new, because its training text stopped there.
- **Hallucination**: When an AI writes a confident answer that is wrong or made up.
- **Chunk**: A small piece of a document, like one paragraph.
- **Indexing**: Preparing and storing chunks before questions come, so they can be searched quickly.
- **Embedding**: A list of numbers that stands for the meaning of a text. Similar meanings get similar numbers.
- **Vector database (vector store)**: A store for embeddings. It quickly finds the embeddings closest to the question's embedding.
- **Keyword search**: Search that matches the exact words.
- **Retrieve**: Find and bring back the chunks most related to the question.
- **Augment**: Add the found chunks to the prompt, together with the question.
- **Generate**: The LLM writes the answer using the added chunks.
- **Prompt**: The text we give to the LLM.
- **Retraining**: Training the LLM again on new text.
- **Fine-tuning**: Extra training of an LLM for a special job.
- **Source**: The document an answer came from.

## Quick recap

- RAG means: look up information in documents first, then answer.
- LLMs have a knowledge cutoff, do not know private documents, and can hallucinate.
- Before questions: documents become chunks, then embeddings, stored in a vector database.
- At question time: Retrieve, Augment, Generate.
- To update, add documents. No retraining is needed. Answers can show sources.
- RAG is only as good as what it retrieves.

## Check yourself

**1. What does RAG do before the LLM writes an answer?**

- A) It retrains the LLM on new text.
- B) It finds related chunks in documents and adds them to the prompt.
- C) It deletes old documents.

<details><summary>Answer</summary>B - RAG retrieves related chunks and adds them to the prompt. The LLM itself does not change.</details>

**2. A student asks about the "last date". The notice says "on or before". How can RAG still find the notice?**

- A) By searching by meaning with embeddings.
- B) By matching only the exact words.
- C) By guessing the answer.

<details><summary>Answer</summary>A - Embeddings stand for meaning. Similar meanings get similar numbers, even when the words are different.</details>

**3. The college puts out a new fee notice. How do we update the RAG assistant?**

- A) Retrain the LLM.
- B) Fine-tune the LLM.
- C) Add the new notice to the documents.

<details><summary>Answer</summary>C - In RAG, you update knowledge by adding or changing documents. No retraining or fine-tuning is needed.</details>

**4. Which sentence about RAG is true?**

- A) RAG removes hallucination completely.
- B) If the wrong chunks are retrieved, the answer can still be wrong.
- C) RAG never needs any documents.

<details><summary>Answer</summary>B - RAG is only as good as what it retrieves. It reduces hallucination but does not remove it.</details>
