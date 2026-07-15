# Document Q&A System (RAG-based)

A simple document question-answering system. Upload a file (`.txt`, `.pdf`,
or `.docx`), and ask questions about its content — answers are grounded in
the document itself using retrieval-augmented generation (RAG).

Built to run at **zero cost**: embeddings run locally on your own machine
(no API, no usage limits), and answer generation uses Groq's free-tier API
(no credit card required to sign up).

## How it works

1. **Upload** — the file is parsed into raw text (`pypdf` for PDFs,
   `python-docx` for Word files, plain read for `.txt`).
2. **Chunk** — text is split into overlapping ~800-character chunks so
   context isn't lost at chunk boundaries.
3. **Embed** — each chunk is embedded locally using `sentence-transformers`
   (`all-MiniLM-L6-v2`, ~80MB, downloads once then runs offline) and stored
   in memory.
4. **Ask** — your question is embedded the same way, compared against every
   chunk using cosine similarity, and the top 4 most relevant chunks are
   pulled as context.
5. **Answer** — the question + retrieved context is sent to Groq's
   `llama-3.1-8b-instant` model, which is instructed to answer only from
   that context.

## Tech stack

Python · Flask · sentence-transformers (local embeddings) · Groq API (chat
completions) · NumPy

## Setup

```bash
# 1. Create a virtual environment
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Get a free Groq API key (no credit card needed)
#    -> sign up at https://console.groq.com/keys
cp .env.example .env
# then edit .env and paste your Groq key in place of GROQ_API_KEY

# 4. Run the app
python app.py
```

The first run will download the embedding model (~80MB) — this only
happens once and needs an internet connection just for that download.
After that, embeddings run fully offline.

Open `http://localhost:5000` in your browser.

## Project structure

```
doc-qa-rag/
├── app.py              # Flask routes: upload, ask, list documents
├── utils.py             # Text extraction + chunking helpers
├── requirements.txt
├── .env.example
├── templates/
│   └── index.html       # Web interface
├── static/
│   ├── style.css
│   └── app.js
└── uploads/              # Temp storage during upload (files deleted after processing)
```

## API endpoints

| Method | Route            | Description                          |
|--------|-------------------|---------------------------------------|
| POST   | `/api/upload`     | Upload a document, returns `doc_id`   |
| POST   | `/api/ask`        | `{doc_id, question}` → `{answer}`     |
| GET    | `/api/documents`  | List currently indexed documents      |

## Notes

- Document storage is in-memory (a Python dict), so it resets when the
  server restarts. This is intentional for a lightweight assessment-style
  project — swap in a vector DB (e.g. Chroma, FAISS, Pinecone) for
  persistence in a production version.
- Uploaded files are deleted from disk immediately after text extraction —
  only the extracted text/embeddings are kept in memory.
- Costs: $0. Embeddings run locally, and Groq's free tier covers typical
  portfolio/demo usage without needing a credit card. If you outgrow the
  free tier, you can swap `groq_client` back to an OpenAI-style client
  with minimal changes — the calling code is nearly identical.
