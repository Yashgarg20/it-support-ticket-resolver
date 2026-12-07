# AI-Powered IT Support Ticket Resolver

An intelligent, full-stack IT support ticket management system that automates ticket classification, priority assignment, SLA calculation, and resolution suggestions using Machine Learning and Retrieval-Augmented Generation (RAG).

The application provides separate portals for regular users and administrators. Users can raise and track IT support tickets, while administrators can monitor the ticket queue, request AI-assisted resolution suggestions, update ticket status, and resolve issues.

The project combines a trained Machine Learning classifier, deterministic business rules, semantic search over previously resolved tickets, and a locally running Large Language Model (LLM).

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [How the Application Works](#how-the-application-works)
- [Machine Learning Ticket Classification](#machine-learning-ticket-classification)
- [Priority and SLA Calculation](#priority-and-sla-calculation)
- [RAG-Based Resolution Suggestions](#rag-based-resolution-suggestions)
- [Database Design](#database-design)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation and Setup](#installation-and-setup)
- [Running the Application](#running-the-application)
- [Application URLs](#application-urls)
- [API Reference](#api-reference)
- [Data Files](#data-files)
- [PDF Ticket Export](#pdf-ticket-export)
- [Configuration](#configuration)
- [Important Implementation Notes](#important-implementation-notes)
- [Limitations and Future Improvements](#limitations-and-future-improvements)
- [Learning Outcomes](#learning-outcomes)

---

## Overview

IT support teams regularly receive tickets related to network connectivity, database access, account problems, hardware failures, and application bugs. Manually categorizing every ticket, deciding its priority, finding similar historical issues, and preparing a resolution can take considerable time.

This project addresses that problem through an automated ticket-processing workflow.

When a user submits a ticket:

1. The application combines and preprocesses the ticket subject and description.
2. A trained TF-IDF and Logistic Regression pipeline predicts the ticket category.
3. A rule-based module determines the priority and calculates the SLA deadline.
4. The ticket and its prediction are stored in an SQLite database.
5. When an administrator requests a suggested fix, the RAG module searches previously resolved tickets in ChromaDB.
6. If a sufficiently similar historical issue is found, Ollama runs a local LLM to draft a step-by-step resolution grounded in the retrieved fixes.
7. Once the administrator resolves the ticket, the new resolution is added to the knowledge base for future retrieval.

The system therefore combines automation with administrator oversight rather than allowing the language model to independently decide every outcome.

## Key Features

### User Portal

- User registration and login.
- Submit IT support tickets with a subject and description.
- Automatic ticket category prediction.
- Display the predicted category and model confidence.
- View tickets submitted by the logged-in user.
- Track ticket status and resolution details.

### Admin Portal

- Separate administrator login.
- Dashboard showing ticket statistics.
- View the open ticket queue.
- Inspect ticket descriptions and details.
- Generate AI-assisted resolution suggestions.
- Add a final resolution and mark a ticket as completed.
- View registered users.

### Machine Learning

- Automatic classification of incoming tickets.
- Five supported categories:
  - `network`
  - `database`
  - `access`
  - `hardware`
  - `app-bug`
- Text preprocessing before prediction.
- TF-IDF feature extraction.
- Logistic Regression classification.
- Prediction confidence score.

### Priority and SLA Management

- Automatic priority assignment.
- Urgent keyword detection.
- Category-based priority rules.
- SLA deadline calculation using category-specific base hours and priority factors.

### RAG and Local AI

- Semantic search over previously resolved tickets.
- Sentence embeddings using `all-MiniLM-L6-v2`.
- Persistent vector storage with ChromaDB.
- Local LLM inference through Ollama and Llama 3.2.
- Retrieval confidence checks before generating a suggestion.
- Source-grounded resolution drafts.
- Feedback loop that indexes newly resolved tickets.

### Additional Features

- REST API built with FastAPI.
- Interactive web interface built with Streamlit.
- SQLite database with SQLAlchemy ORM.
- Ticket statistics by category and priority.
- PDF export of ticket details and resolution.

---

## Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Frontend | Streamlit | User portal and admin dashboard |
| Backend | FastAPI | REST API and application logic |
| API Server | Uvicorn | Runs the FastAPI application |
| Programming Language | Python | Backend, ML, and RAG implementation |
| Machine Learning | scikit-learn | TF-IDF and Logistic Regression classifier |
| Data Processing | pandas | Reads and processes CSV datasets |
| Text Embeddings | sentence-transformers | Converts ticket text into semantic vectors |
| Embedding Model | all-MiniLM-L6-v2 | Generates 384-dimensional embeddings |
| Vector Database | ChromaDB | Stores and retrieves similar resolved tickets |
| Local LLM Runtime | Ollama | Runs the Llama 3.2 model locally |
| Records Database | SQLite | Stores users, tickets, and predictions |
| ORM | SQLAlchemy | Database models and queries |
| Validation | Pydantic | Validates API request data |
| PDF Generation | ReportLab | Generates downloadable ticket PDFs |
| Configuration | python-dotenv | Loads environment variables |
| Model Persistence | joblib | Saves and loads the trained ML pipeline |

### Why these technologies?

- **Streamlit:** Makes it possible to build an interactive Python web interface without creating a separate JavaScript frontend.
- **FastAPI:** Provides structured REST endpoints, request validation, dependency injection, and automatically generated API documentation.
- **scikit-learn:** Supplies the text vectorization and classification algorithms used to categorize tickets.
- **TF-IDF:** Represents text numerically while giving more importance to words that are informative for a category.
- **Logistic Regression:** Learns relationships between ticket text features and the five ticket categories.
- **Sentence Transformers:** Converts ticket descriptions into embeddings that represent their semantic meaning.
- **ChromaDB:** Stores embeddings and retrieves historically resolved tickets based on semantic similarity.
- **Ollama:** Runs the language model locally, avoiding the need for an external LLM API.
- **SQLite:** Provides lightweight persistent storage for application records.
- **SQLAlchemy:** Allows database operations through Python classes and objects rather than writing every query manually.

---

## System Architecture

The application is divided into three independently running programs:

1. **Streamlit frontend — Port 8501:** Handles user interaction and displays information.
2. **FastAPI backend — Port 8000:** Handles business logic, classification, database operations, and RAG requests.
3. **Ollama — Local service:** Runs the Llama 3.2 model for AI-generated summaries and resolution drafts.

The frontend communicates with the backend through HTTP requests containing JSON data. It does not directly access either database.

```text
                  USER / ADMIN
                       |
                       v
              STREAMLIT FRONTEND
                  Port 8501
                       |
                HTTP / JSON
                       |
                       v
                FASTAPI BACKEND
                  Port 8000
                       |
          +------------+-------------+
          |            |             |
          v            v             v
     ML CLASSIFIER  PRIORITY &    APPLICATION
     TF-IDF +       SLA RULES     DATABASE
     Logistic Reg.                SQLite
          |
          |
          v
      TICKET CATEGORY
      + CONFIDENCE

       ADMIN REQUESTS AI SUGGESTION
                       |
                       v
                 RAG PIPELINE
                       |
                       v
              SENTENCE TRANSFORMER
                       |
                       v
                  CHROMADB
              Similar Resolutions
                       |
                Retrieved Context
                       |
                       v
                  OLLAMA
                 Llama 3.2
                       |
                       v
              SUGGESTED RESOLUTION
                       |
                       v
                 ADMIN REVIEW
                       |
                       v
              FINAL RESOLUTION
                       |
              +--------+--------+
              |                 |
              v                 v
          SQLite DB       ChromaDB Index
          Ticket Record   New Knowledge
```

### Separation of Responsibilities

- The frontend is responsible for presentation and user interaction.
- The backend coordinates the application workflow.
- The ML module predicts the ticket category.
- The priority module applies predictable business rules.
- The RAG module retrieves relevant historical fixes and generates a draft.
- SQLite stores structured application records.
- ChromaDB stores semantic knowledge for similarity search.

This separation makes individual modules easier to maintain, test, and extend.

---

## How the Application Works

The complete workflow is as follows:

### Step 1: User Authentication

A user registers or logs in through the Streamlit interface.

- The frontend sends credentials to `/register` or `/login`.
- FastAPI calls the corresponding CRUD function.
- User details are checked against the `users` table.
- The returned user ID and username are stored in Streamlit session state.

The administrator logs in separately using credentials configured through environment variables.

### Step 2: Ticket Submission

The user enters:

- Ticket subject
- Ticket description

The frontend sends the details to:

```http
POST /tickets
```

### Step 3: Text Preprocessing and Classification

The backend combines the subject and description and cleans the text.

The trained ML pipeline predicts one of the five supported categories and returns a confidence score.

Example:

```json
{
  "category": "network",
  "confidence": 0.91
}
```

The values above are illustrative; actual predictions depend on the trained model and submitted ticket.

### Step 4: Priority and SLA Calculation

The priority module checks urgent keywords and the predicted category.

It then calculates an SLA deadline using the category's base hours and the priority factor.

### Step 5: Ticket Storage

The ticket and its prediction are stored in SQLite.

The ticket record contains the subject, description, status, creation time, and user relationship. The prediction record contains the predicted category, confidence, priority, and SLA deadline.

### Step 6: AI-Assisted Resolution

When an administrator clicks the suggestion option:

1. The ticket text is converted into an embedding.
2. ChromaDB searches for the three most similar historical tickets.
3. The similarity score is checked against the configured threshold.
4. If the match is sufficiently strong, the retrieved resolutions are added to the LLM prompt.
5. Ollama runs Llama 3.2 to draft a resolution using the retrieved context.
6. The suggestion and its retrieved sources are returned to the administrator.

If no suitable historical match is found, the system returns an escalation message instead of generating an unsupported fix.

### Step 7: Ticket Resolution and Feedback

The administrator reviews the suggested fix, enters the final resolution, and resolves the ticket.

The backend:

- Saves the resolution in SQLite.
- Updates the ticket status to `Done`.
- Records the resolution timestamp.
- Adds the resolved ticket and its fix to ChromaDB.

This feedback loop makes the resolution available when future tickets describe similar problems.

---

## Machine Learning Ticket Classification

The project uses a supervised text-classification pipeline built with scikit-learn.

### 1. Training Dataset

The file `data/sample_tickets.csv` contains 60 labelled sample tickets distributed across five categories.

Each row contains:

| Column | Description |
|---|---|
| `id` | Unique sample ticket ID |
| `subject` | Ticket subject |
| `body` | Ticket description |
| `category` | Correct category label |

### 2. Text Preprocessing

The `app/preprocess.py` module prepares ticket text for the classifier.

The `clean_text()` function:

- Converts text to lowercase.
- Removes URLs.
- Removes email addresses.
- Removes punctuation and special characters.
- Collapses repeated whitespace.
- Removes leading and trailing spaces.

The `combine_fields()` function joins the subject and description before cleaning.

For example:

```text
Input:
Subject: Cannot Connect to VPN
Body: VPN connection times out from home!

Processed:
cannot connect to vpn vpn connection times out from home
```

### 3. TF-IDF Vectorization

TF-IDF stands for Term Frequency-Inverse Document Frequency.

It converts text into numerical features that a Machine Learning model can understand.

- **Term Frequency (TF):** Measures how often a word occurs in a document.
- **Inverse Document Frequency (IDF):** Reduces the importance of words that appear in many documents and increases the relative importance of more distinctive words.

The project uses:

```python
TfidfVectorizer(ngram_range=(1, 2))
```

This considers:

- Unigrams: individual words, such as `database`.
- Bigrams: consecutive word pairs, such as `database connection`.

### 4. Logistic Regression

Logistic Regression learns the relationship between the TF-IDF features and the ticket categories.

The model is trained using:

```python
LogisticRegression(max_iter=1000)
```

The dataset is split into:

- 80% training data.
- 20% testing data.

`stratify=y` helps preserve the category distribution in both sets.

The training script prints a classification report and saves the fitted pipeline to:

```text
models/ticket_classifier.joblib
```

### 5. Prediction

The `app/classifier.py` module loads the saved model and predicts the category of a new ticket.

It uses `predict_proba()` to obtain class probabilities and selects the category with the highest probability.

The returned result contains:

- `category`
- `confidence`

The model is cached in memory after its first load to avoid repeatedly loading the file.

**Important:** The confidence score is the model's predicted probability, not a guarantee that the classification is correct.

---

## Priority and SLA Calculation

Priority and SLA are determined through fixed business rules rather than the language model.

This is intentional: operational rules should be predictable and easy to audit.

### Priority Rules

First, the system checks the subject and description for configured urgent keywords.

Examples include:

- `down`
- `outage`
- `production`
- `urgent`
- `critical`
- `data loss`
- `breach`
- `locked out`
- `no power`

If an urgent keyword is found, priority becomes `High`.

Otherwise:

| Predicted Category | Priority |
|---|---|
| `network` | High |
| `database` | High |
| `access` | Medium |
| `app-bug` | Medium |
| `hardware` | Medium |
| Other / fallback | Low |

### SLA Base Hours

| Category | Base SLA |
|---|---:|
| Network | 4 hours |
| Database | 4 hours |
| Access | 8 hours |
| Hardware | 24 hours |
| App bug | 12 hours |

### Priority Factors

| Priority | Factor |
|---|---:|
| High | 0.5 |
| Medium | 1.0 |
| Low | 1.5 |

### SLA Formula

```text
SLA Deadline = Ticket Creation Time
                + (Category Base Hours × Priority Factor)
```

Example:

For a high-priority hardware ticket:

```text
Base SLA = 24 hours
Priority Factor = 0.5

SLA Duration = 24 × 0.5
             = 12 hours
```

The SLA deadline is therefore 12 hours after the ticket creation time.

---

## RAG-Based Resolution Suggestions

RAG stands for Retrieval-Augmented Generation.

It combines information retrieval with language generation. Instead of asking an LLM to answer only from its general training, the application first retrieves relevant historical resolutions and supplies them as context.

The project uses:

- Sentence Transformers for embeddings.
- ChromaDB for vector storage and retrieval.
- Ollama for local LLM inference.
- Llama 3.2 as the language model.

### 1. Knowledge Base

The file `data/resolved_tickets.csv` contains 15 seed tickets with their resolutions.

Each row contains:

| Column | Description |
|---|---|
| `id` | Unique resolved ticket ID |
| `subject` | Original ticket subject |
| `body` | Original issue description |
| `resolution` | Fix that resolved the issue |

### 2. Embeddings

The project uses:

```text
all-MiniLM-L6-v2
```

This Sentence Transformer model converts ticket text into a 384-dimensional numerical vector.

The advantage is that semantically similar tickets can be found even when they use different words.

For example, these descriptions may refer to a similar problem:

- "VPN disconnects repeatedly."
- "My remote connection keeps dropping."

A keyword-only search may not identify their relationship as effectively as semantic search.

### 3. ChromaDB

ChromaDB stores:

- Ticket embeddings.
- Original ticket text.
- Metadata such as subject and resolution.

The vector database is persisted locally in:

```text
chroma_store/
```

When a new ticket is submitted for resolution assistance, its embedding is compared against stored vectors.

The project retrieves the top three results (`k=3`).

### 4. Similarity Threshold

The configured threshold is:

```python
SIM_THRESHOLD = 0.45
```

The system uses the top retrieved result's similarity score.

- If no historical results are available, it returns an escalation message.
- If the highest similarity score is below `0.45`, it does not generate a resolution.
- If the threshold is met, the retrieved resolutions are passed to the LLM.

The code calculates similarity as:

```python
similarity = 1 - distance
```

This conversion is based on the distance values returned by the configured ChromaDB collection. The threshold should be validated against the chosen distance metric and real evaluation data before production use.

### 5. Local LLM with Ollama

The project uses:

```text
Model: llama3.2
Runtime: Ollama
```

Ollama runs the model locally on the machine.

The RAG prompt instructs the LLM to:

- Use only the retrieved historical resolutions.
- Produce a clear, step-by-step fix.
- Cite retrieved context using labels such as `[Source 1]`.
- State when the retrieved information does not apply.

The generated result is a draft for administrator review, not an automatically approved fix.

### 6. Feedback Loop

When a ticket is resolved, the application calls:

```python
add_resolved_to_index(...)
```

The newly resolved ticket is embedded and added to ChromaDB.

This allows future tickets to retrieve fixes from tickets resolved during actual application usage, not just the original seed dataset.

### 7. Ticket Summarization

The project also includes a summarization function.

It sends the ticket subject and description to the local LLM and asks for a summary in two to three sentences.

Unlike resolution suggestions, this function does not perform retrieval from ChromaDB.

---

## Database Design

The project uses two different data stores because structured application records and semantic knowledge have different requirements.

### 1. SQLite — `tickets.db`

SQLite stores application records.

The project defines three SQLAlchemy ORM models.

#### Users Table

Stores registered user information.

| Column | Purpose |
|---|---|
| `id` | Primary key |
| `username` | Unique username |
| `password` | Password value in the current demo implementation |
| `created_at` | Account creation timestamp |

Relationship:

- One user can have multiple tickets.

#### Tickets Table

Stores submitted IT support tickets.

| Column | Purpose |
|---|---|
| `id` | Primary key |
| `subject` | Ticket subject |
| `body` | Ticket description |
| `status` | Current ticket status |
| `created_at` | Ticket creation timestamp |
| `resolution` | Final resolution, if available |
| `resolved_at` | Resolution timestamp |
| `user_id` | Foreign key referencing `users.id` |

Relationship:

- Each ticket can belong to a user.
- Each ticket has one associated prediction in the intended application model.

#### Predictions Table

Stores the ML prediction and SLA information.

| Column | Purpose |
|---|---|
| `id` | Primary key |
| `ticket_id` | Foreign key referencing `tickets.id` |
| `category` | Predicted ticket category |
| `confidence` | Prediction confidence score |
| `priority` | Assigned priority |
| `sla_due_at` | Calculated SLA deadline |
| `created_at` | Prediction creation timestamp |

### Database Relationships

```text
USERS
  |
  | One-to-Many
  |
  v
TICKETS
  |
  | One-to-One (application relationship)
  |
  v
PREDICTIONS
```

### 2. ChromaDB — `chroma_store/`

ChromaDB is the semantic knowledge store.

It contains vector embeddings of resolved tickets along with metadata required to retrieve their resolutions.

### Why Two Databases?

| SQLite | ChromaDB |
|---|---|
| Stores structured records | Stores vector embeddings |
| Stores users and tickets | Stores historical resolution knowledge |
| Uses IDs and SQL queries | Uses semantic similarity search |
| Supports CRUD operations | Supports nearest-neighbour retrieval |

SQLite answers questions such as "Which tickets belong to this user?"

ChromaDB answers questions such as "Which previously resolved tickets describe a problem similar to this one?"

---

## Project Structure

```text
it-support-ticket-resolver/
│
├── data/
│   ├── sample_tickets.csv
│   └── resolved_tickets.csv
│
├── ml/
│   └── train.py
│
├── models/
│   └── ticket_classifier.joblib
│
├── app/
│   ├── __init__.py
│   ├── preprocess.py
│   ├── classifier.py
│   ├── priority.py
│   ├── rag.py
│   ├── database.py
│   ├── models.py
│   ├── crud.py
│   ├── pdf_export.py
│   └── main.py
│
├── frontend/
│   └── streamlit_app.py
│
├── chroma_store/
│
├── init_db.py
├── requirements.txt
├── .env
├── tickets.db
└── README.md
```

### Important Files

| File | Responsibility |
|---|---|
| `ml/train.py` | Trains and saves the ML classifier |
| `app/preprocess.py` | Cleans and combines ticket text |
| `app/classifier.py` | Loads the trained model and predicts categories |
| `app/priority.py` | Determines priority and SLA deadline |
| `app/rag.py` | Builds embeddings, searches ChromaDB, generates suggestions, and updates the knowledge base |
| `app/database.py` | Creates the SQLite engine and database sessions |
| `app/models.py` | Defines User, Ticket, and Prediction tables |
| `app/crud.py` | Handles database reads and writes |
| `app/pdf_export.py` | Generates ticket PDFs |
| `app/main.py` | Defines FastAPI endpoints and connects application modules |
| `frontend/streamlit_app.py` | Implements the user interface and admin dashboard |
| `init_db.py` | Creates the database tables |

Generated directories and files such as `models/ticket_classifier.joblib`, `chroma_store/`, and `tickets.db` are created during setup or application execution.

---

## Prerequisites

Install the following before running the project:

- Python 3.11
- pip
- Git
- Ollama
- Llama 3.2 model downloaded through Ollama

Check Python:

```bash
python --version
```

Check pip:

```bash
pip --version
```

Install Ollama from:

https://ollama.com/

Pull the required model:

```bash
ollama pull llama3.2
```

Confirm that Ollama is available:

```bash
ollama list
```

---

## Installation and Setup

### Step 1: Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd it-support-ticket-resolver
```

Replace the repository URL with your actual GitHub repository URL.

### Step 2: Create a Virtual Environment

**Windows:**

```bash
py -3.11 -m venv venv
venv\Scripts\activate
```

**macOS / Linux:**

```bash
python3.11 -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create a `.env` file in the project root:

```env
ADMIN_USER=admin
ADMIN_PASS=change_this_password
```

Use your own administrator credentials. Do not commit real credentials to GitHub.

### Step 5: Initialize the Database

Run:

```bash
python init_db.py
```

This creates the SQLite database and the following tables:

- `users`
- `tickets`
- `predictions`

### Step 6: Train the ML Model

Run:

```bash
python ml/train.py
```

This command:

1. Reads `data/sample_tickets.csv`.
2. Combines and preprocesses the ticket subject and body.
3. Splits the dataset into training and testing sets.
4. Trains the TF-IDF and Logistic Regression pipeline.
5. Prints the classification report.
6. Saves the trained model as `models/ticket_classifier.joblib`.

### Step 7: Build the RAG Knowledge Base

Run from the project root:

```bash
python -c "from app.rag import build_index; build_index()"
```

This command:

1. Reads `data/resolved_tickets.csv`.
2. Loads the Sentence Transformer model.
3. Converts each resolved ticket into an embedding.
4. Stores the vectors and resolution metadata in ChromaDB.
5. Persists the vector database in `chroma_store/`.

### Step 8: Start Ollama

Make sure the Llama 3.2 model is available:

```bash
ollama pull llama3.2
```

Start the model:

```bash
ollama run llama3.2
```

Keep the Ollama service/model available while using AI features.

---

## Running the Application

The project requires three running services. Open three separate terminals from the project root and activate the virtual environment in each terminal.

### Terminal 1 — Ollama

```bash
ollama run llama3.2
```

### Terminal 2 — FastAPI Backend

```bash
# Activate the virtual environment first
uvicorn app.main:app --reload --port 8000
```

### Terminal 3 — Streamlit Frontend

```bash
# Activate the virtual environment first
streamlit run frontend/streamlit_app.py
```

Once all three services are running, open the frontend in your browser.

---

## Application URLs

| Service | URL |
|---|---|
| Streamlit Frontend | http://localhost:8501 |
| FastAPI Backend | http://localhost:8000 |
| FastAPI Swagger Documentation | http://localhost:8000/docs |
| FastAPI ReDoc Documentation | http://localhost:8000/redoc |

The Swagger UI allows you to inspect and manually test the backend endpoints.

---

## API Reference

The backend exposes the following REST endpoints.

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/register` | Register a user |
| `POST` | `/login` | Authenticate a user |
| `POST` | `/tickets` | Create a ticket and run ML classification |
| `GET` | `/my-tickets` | Retrieve tickets for a user |
| `GET` | `/queue` | Retrieve tickets not marked as Done |
| `GET` | `/stats` | Retrieve ticket statistics |
| `GET` | `/users` | Retrieve registered users |
| `PATCH` | `/tickets/{tid}/status` | Update ticket status |
| `POST` | `/tickets/{tid}/resolve` | Resolve a ticket and add it to the RAG knowledge base |
| `POST` | `/suggest` | Generate a RAG-based resolution suggestion |
| `POST` | `/summarize` | Summarize a ticket using the local LLM |
| `GET` | `/tickets/{tid}/pdf` | Download a ticket PDF |

### Example: Create a Ticket

Request:

```http
POST /tickets
Content-Type: application/json
```

```json
{
  "subject": "Cannot connect to VPN",
  "body": "The VPN connection keeps timing out while working from home.",
  "user_id": 1
}
```

Illustrative response:

```json
{
  "id": 1,
  "category": "network",
  "confidence": 0.91
}
```

The returned confidence is illustrative and will vary according to the trained model.

### Example: Request a Resolution Suggestion

Request:

```http
POST /suggest
Content-Type: application/json
```

```json
{
  "subject": "VPN keeps disconnecting",
  "body": "The remote VPN connection drops frequently."
}
```

The response contains:

- `draft`: Generated resolution, if a sufficiently similar ticket is found.
- `sources`: Retrieved historical tickets and their similarity scores.
- `reason`: Explanation when a suggestion cannot be generated.

### Example: Resolve a Ticket

Request:

```http
POST /tickets/1/resolve
Content-Type: application/json
```

```json
{
  "resolution": "Updated the VPN client and changed the connection protocol to TCP."
}
```

The backend updates the ticket and indexes the resolution in ChromaDB.

---

## Data Files

### `data/sample_tickets.csv`

Contains labelled examples used to train the ticket classification model.

The current reference dataset contains 60 sample tickets across five categories.

### `data/resolved_tickets.csv`

Contains 15 seed resolved tickets and their fixes.

These records form the initial RAG knowledge base.

The ML training dataset and the RAG knowledge dataset serve different purposes:

- `sample_tickets.csv` teaches the classifier how to categorize incoming tickets.
- `resolved_tickets.csv` provides historical fixes that can be retrieved for new tickets.

---

## PDF Ticket Export

The project includes a PDF export module implemented with ReportLab.

The endpoint:

```http
GET /tickets/{tid}/pdf
```

generates a PDF containing:

- Ticket ID
- Subject
- Status
- Description
- Resolution, if available

The PDF is generated in memory using `BytesIO` and returned as a downloadable response. It does not need to be saved as a permanent file on the server.

---

## Configuration

Important configuration values are defined in the project modules.

| Setting | Current Value | Location |
|---|---|---|
| SQLite database | `sqlite:///tickets.db` | `app/database.py` |
| Classifier model | `models/ticket_classifier.joblib` | `ml/train.py`, `app/classifier.py` |
| Embedding model | `all-MiniLM-L6-v2` | `app/rag.py` |
| ChromaDB directory | `chroma_store` | `app/rag.py` |
| ChromaDB collection | `resolutions` | `app/rag.py` |
| Retrieval count | `3` | `app/rag.py` |
| Similarity threshold | `0.45` | `app/rag.py` |
| Local LLM | `llama3.2` | `app/rag.py` |
| Backend port | `8000` | Run command |
| Frontend port | `8501` | Streamlit |

---

## Important Implementation Notes

This repository represents a learning/demo implementation. Some production concerns should be addressed before exposing it to real users.

1. **Password storage:** The current reference implementation stores passwords as plain text. A real deployment must use a password hashing algorithm such as Argon2 or bcrypt.
2. **Authentication:** The current login flow returns a user ID and username but does not implement JWT or another secure session-token mechanism.
3. **Authorization:** Production APIs must enforce user ownership and administrator permissions on the backend. Hiding a page in the frontend is not sufficient access control.
4. **Admin credentials:** Keep administrator credentials in environment variables and never commit the `.env` file.
5. **Training data size:** The current classifier uses a small sample dataset of 60 labelled tickets. Real-world performance requires a larger, representative dataset and proper evaluation.
6. **RAG quality:** Similarity thresholds and retrieval results should be evaluated with real examples. A similarity score alone does not guarantee that a retrieved resolution is correct.
7. **LLM output:** AI-generated resolutions should be reviewed by an administrator before being treated as final instructions.
8. **Vector indexing:** The initial seed-indexing function uses fixed CSV IDs. Re-running it against an already populated collection may cause duplicate-ID errors; handle existing IDs or rebuild the collection when refreshing the seed index.
9. **Local model requirements:** Running Llama 3.2 locally requires sufficient system memory and compute resources.

---

## Limitations and Future Improvements

Possible improvements for a production-oriented version include:

- Replace plain-text passwords with bcrypt or Argon2 hashing.
- Add JWT-based authentication and role-based authorization.
- Enforce ticket ownership checks on all user-specific endpoints.
- Add input validation, structured error handling, and API logging.
- Expand the labelled dataset and evaluate classification using precision, recall, F1-score, and a confusion matrix.
- Add an admin interface for editing categories, urgent keywords, and SLA rules.
- Evaluate and tune the RAG similarity threshold using a representative test set.
- Add duplicate-safe vector indexing and a knowledge-base management workflow.
- Track SLA breaches and send notifications for approaching deadlines.
- Add pagination, search, and filtering for large ticket queues.
- Add automated tests for API endpoints, classification, priority rules, and RAG retrieval.
- Deploy the frontend, backend, database, and model runtime using an appropriate production infrastructure.

---

## Learning Outcomes

This project demonstrates practical implementation of:

- Python application development and modular architecture.
- REST API development using FastAPI.
- Interactive application development using Streamlit.
- Supervised Machine Learning for text classification.
- Text preprocessing and TF-IDF feature extraction.
- Logistic Regression and model persistence with joblib.
- Semantic embeddings using Sentence Transformers.
- Vector databases and similarity search using ChromaDB.
- Retrieval-Augmented Generation using a local LLM.
- Local model inference with Ollama.
- Relational database design using SQLite and SQLAlchemy.
- CRUD operations and ORM relationships.
- Business-rule implementation for priority and SLA management.
- PDF generation using ReportLab.
- Integration of ML, RAG, backend APIs, databases, and frontend components into one application.

---

## License

Add a license before distributing or reusing this project publicly. No specific license is assumed by this README.

---

**Built as an AI-powered IT support automation project using Python, Machine Learning, RAG, FastAPI, Streamlit, SQLite, ChromaDB, and Ollama.**
