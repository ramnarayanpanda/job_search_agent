# System Plan for Job Search Assistant

## Overview

Build a multi-agent assistant focused on:

- job search
- resume building
- interview preparation
- technical questions related to coding, languages, and frameworks

For now, only the **main orchestrator agent**, using the **LangGraph orchestrator-worker pattern**, will be fully implemented. All other agents will be skeletons that return default dictionary-style responses. Later, those agents can be connected to LLM calls and proper structured outputs.

---

## 1. Configuration Layer

Create a configuration system that supports multiple levels of settings.

### 1.1 Project-level config

Store values such as:

- paths to the vector database
- paths to the document database
- SQLite database path
- storage location for raw chat history
- any global application settings

### 1.2 Agent-level config

Store settings that can differ by agent, such as:

- LLM model to use for each agent
- temperature
- max tokens
- tool availability per agent
- summary threshold for conversation history

### 1.3 Other config sections to consider

These may also be useful, only add if you think these are needed

- user/session config
- retrieval config for embeddings and vector search

---

## 2. LLM Call Setup

Set up LLM calling through either, and in the config we can mention which one to use

- LangGraph-based nodes that call OpenAI
- Chomsky-based integration, if that is the intended library

This layer should be abstracted so the rest of the app does not care which LLM backend is being used.

---

## 3. Resume Parsing

For now, support only:

- PDF files
- Word files

Use LangGraph's unstructured document parsing for this first version.

---

## 4. Graph, Node, and State Setup

Build the orchestration flow using the **LangGraph orchestrator-worker pattern** as a state machine with the following sequence.

### 4.1 Login node

For already existing users:

- accept email and password
- do not enforce any format validation for now
- use this step to identify the user and load their user-level context
- store chat history on a per-user basis

Once login succeeds, respond with something like:

> Welcome, how can I help you?

### 4.2 Question router node

This node should classify incoming questions into one of the supported categories:

- interview prep
- resume builder
- job search
- technical questions related to coding, languages, or frameworks

If the question is outside scope, the model should respond that it only handles:

- job search
- resume building
- interview preparation
- related technical questions

### 4.3 Agent routing

Based on the question type:

#### Interview prep
- route to the interview prep agent
- this can be a simple single-node flow for now
- after completion, return to the main orchestrator node

#### Resume builder
- route to the resume builder agent
- this should be a separate agent with its own state, graph, and node
- after completion, return to the main orchestrator node

#### Job search
- route to the job search agent
- this should also be a separate agent with its own state, graph, and node
- after completion, return to the main orchestrator node

### 4.4 Separate agent graphs

Each of the following should have its own independent setup:

- orchestrator agent
- interview helper agent
- job finder agent
- resume builder agent

Each agent should have:

- its own state
- its own node(s)
- its own graph

---

## 5. LLM Integration After the Flow Works

Once the routing flow is stable:

1. keep the responses dummy at first
2. verify the graph and transitions
3. replace dummy responses with real LLM calls

---

## 6. Conversation History and Summarization

Track the state and conversation history for each agent separately.

### 6.1 Token threshold handling

When conversation history reaches around 5000 tokens for a given agent (this max token can be configured, and. we can use asimple formula like counting no of words and then multiplying it with 3/2 to get the no of tokens)

- invoke a separate summarization node
- summarize:
  - the previous summary
  - the current chat history
- produce a compact summary of around 300 tokens
- focus on the most important facts only

### 6.2 Preserve raw history

Do not delete the old conversation history.

Instead:

- store the full history in SQLite for now
- keep it available for exact fact retrieval later

### 6.3 Future retrieval approach

Later, this can be improved by:

- storing embeddings instead of raw text where appropriate
- using BM25 or vector retrieval
- retrieving exact facts from earlier chat history when the LLM needs them

---

## 7. Vector Database Design

The vector database should store not only chats, but also other relevant data, such as:

- we can use pinecone for now, if it works fine in local setup
- conversation metadata
- user-shared documents like PDFs and Word files
- a short summary of what the conversation was about, ideally around 20 tokens
- other structured metadata that can help filtering, like data and time, user id, etc 

Recommended retrieval flow:

1. filter by metadata first
2. run vector similarity search on the filtered set
3. send the retrieved context to the LLM for fact extraction or summarization

### 7.1 User-based storage

All vector database storage must be user-specific, not global.

That means:

- each user should have isolated data
- login should identify the user
- all retrieval and storage should happen in the user’s context

---

## 8. Current Build Scope

For now:

- build the main orchestrator agent fully
- keep the other agents as skeletons
- return a default dictionary-like response from the non-orchestrator agents
- later replace those defaults with real LLM-backed outputs

Also:

- do not build the web scraper yet
- that part can come later

---

## Proposed Project Structure

```text
project-root/
├── docs/
│   ├── planning docs
│   └── readme files
├── src/
│   ├── utils/
│   │   ├── user_login_helpers.py
│   │   ├── sqlite_db_utils.py
│   │   └── vector_db_utils.py
│   ├── web_scraping/
│   │   ├── linkedin_scraper.py
│   │   ├── naukri_scraper.py
│   │   └── indeed_scraper.py
│   ├── parsing/
│   │   └── document_parser.py
│   ├── orchestrator_agent/
│   │   ├── state.py
│   │   ├── node.py
│   │   └── graph.py
│   ├── interview_helper_agent/
│   │   ├── state.py
│   │   ├── node.py
│   │   └── graph.py
│   ├── job_finder_agent/
│   │   ├── state.py
│   │   ├── node.py
│   │   └── graph.py
│   ├── resume_builder_agent/
│   │   ├── state.py
│   │   ├── node.py
│   │   └── graph.py
│   └── main.py
```

### Additional files that may help later

- prompt templates
- config loader
- logger setup
- schema definitions for agent outputs
- shared state models
- constants file
- tests directory

---


Okay in the databses you are making it complicated, we can have this simple setup actually. 

SQLite Database: 
only one users table for now with all these details: it is not that big hence we do not have to use a lot of tables.
1. userid, sessionid, summaryid, agentname, password, password_hash, created_at, path to the file shared by the user, path to the artifacts generated by llm,
2. messages table: for each sessionid, summaryid, all the messages related to this summarization (here for simplicity we can directly store the messages in json format may be, like {'role': content, 'role': content}, but make sure it the same order as they are in the state variable). 

Now one important thing here is deciding when to save the results. 
For eg: I feel like we should store once any one there has been atleast one summary happens that way we can refrain from putting a lot of things in the database in single shell, 
also doing this will helpo in another way, lets say the user is chatting continuously, some times he might have refered some fact and if the chat goes very long, the llm might not be able to capture that, as it could do for 5000 tokens, so that is why i feel like storing after each summarization is the way, what do you think ??? think of all the possible real world cases. 

for vector databases: we need to store these only: 
I am having confusion whther we should store the embeddings related to the doc shared by user or the llm artifacts or not. 
if not stores then we do not have the things present inside those docs at all and if the user want to may be refer to those then it will hard for us to find it out, but storing this will increase the vecto db size, and we might have to store with a lot of metadata to make the retrieval easier and correct. 
meta data could include: pkid, sessionid, summaryid, userid, agentname, createdat (datetime both should be stored),  20 tokens summary heading, role, raw_message embeddings in multiple rows as needed

### for documents and artifacts both we can store in one tables, called doc_vector_db. the 2 ids sessionid, summaryid can form the unique id right ?? 
pkid, sessionid, summaryid, doctype (either user shared or llm generated only two values can be possible), 20 tokens summary heading of the doc, embeddings of the doc in multuple rows as needed, here as we do we can also save the raw text as well from the docs (I think this is necessay right to store the raw texts and in a kind of rag we do this??)

let me know if this appraoach works or am I missing anthing here. 
storage folder setup: 
sqlite: 
user_uploads/userid/docs (from name we can reference directly from here no need to crate subfolders for resume ,coverletter etc)
vectorrdb: lets use chroma db whichever one is easier to setup. 







