"""
Document Q&A System (RAG-based)
Python, Flask, sentence-transformers, Groq API

Users upload a document (.txt, .pdf, or .docx), the app splits it into chunks,
embeds each chunk locally with a free sentence-transformers model, and at
query time retrieves the most relevant chunks (cosine similarity) to feed as
context into a chat completion call (Groq's free-tier API), producing a
grounded answer.

Zero-cost by design: embeddings run entirely on your own machine (no API
calls, no usage limits), and Groq's free tier does not require a credit card.
"""

import os
import uuid
import numpy as np
from dotenv import load_dotenv
from flask import Flask, request, jsonify, render_template, session
from groq import Groq
from sentence_transformers import SentenceTransformer
from werkzeug.utils import secure_filename

from utils import extract_text, chunk_text

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-me")

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB

ALLOWED_EXTENSIONS = {"txt", "pdf", "docx"}

# Local, free embedding model -- downloads once (~80MB), then runs offline.
EMBEDDING_MODEL_NAME = "BAAI/bge-base-en-v1.5"
embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)

# Groq's free-tier API for answer generation (no credit card required).
groq_client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
CHAT_MODEL = "llama-3.1-8b-instant"

# In-memory store: {doc_id: {"chunks": [...], "embeddings": np.array}}
DOCUMENT_STORE = {}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def embed_texts(texts):
    """Get embeddings for a list of strings using a local sentence-transformers model."""
    return embedding_model.encode(texts, convert_to_numpy=True)


def cosine_similarity(query_vec, matrix):
    query_norm = query_vec / np.linalg.norm(query_vec)
    matrix_norms = matrix / np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix_norms @ query_norm


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file part in request"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400
    if not allowed_file(file.filename):
        return jsonify({"error": "Unsupported file type. Use .txt, .pdf, or .docx"}), 400

    filename = secure_filename(file.filename)
    doc_id = str(uuid.uuid4())
    save_path = os.path.join(app.config["UPLOAD_FOLDER"], f"{doc_id}_{filename}")
    file.save(save_path)

    try:
        text = extract_text(save_path)
    except Exception as e:
        return jsonify({"error": f"Could not read file: {e}"}), 400
    finally:
        if os.path.exists(save_path):
            os.remove(save_path)

    if not text.strip():
        return jsonify({"error": "No extractable text found in document"}), 400

    chunks = chunk_text(text, chunk_size=400, overlap=100)
    if not chunks:
        return jsonify({"error": "Document produced no chunks"}), 400

    try:
        embeddings = embed_texts(chunks)
    except Exception as e:
        return jsonify({"error": f"Embedding failed: {e}"}), 500

    DOCUMENT_STORE[doc_id] = {
        "filename": filename,
        "chunks": chunks,
        "embeddings": embeddings,
    }

    return jsonify({
        "doc_id": doc_id,
        "filename": filename,
        "num_chunks": len(chunks),
    })


@app.route("/api/ask", methods=["POST"])
def ask():
    data = request.get_json(force=True)
    doc_id = data.get("doc_id")
    question = (data.get("question") or "").strip()

    if not doc_id or doc_id not in DOCUMENT_STORE:
        return jsonify({"error": "Invalid or expired doc_id. Upload a document first."}), 400
    if not question:
        return jsonify({"error": "Question is required"}), 400

    doc = DOCUMENT_STORE[doc_id]

    try:
        query_vec = embed_texts([question])[0]
    except Exception as e:
        return jsonify({"error": f"Embedding failed: {e}"}), 500

    sims = cosine_similarity(query_vec, doc["embeddings"])
    top_k = min(6, len(doc["chunks"]))
    top_indices = np.argsort(sims)[::-1][:top_k]
    context_chunks = [doc["chunks"][i] for i in top_indices]
    context = "\n\n---\n\n".join(context_chunks)
    print("\n" + "=" * 80)
    print("QUESTION:", question)
    print("=" * 80)
    print("Retrieved Context:\n")
    print(context)
    print("=" * 80 + "\n")

    system_prompt = (
    "You are a document assistant. "
    "Answer ONLY from the provided document context. "
    "If the information exists anywhere in the context, answer directly. "
    "Do not ignore synonyms or paraphrased questions. "
    "Only reply 'I don't know based on the document.' if the answer truly is not present."
)
    user_prompt = f"Document context:\n{context}\n\nQuestion: {question}"

    try:
        completion = groq_client.chat.completions.create(
            model=CHAT_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        answer = completion.choices[0].message.content
    except Exception as e:
        return jsonify({"error": f"Chat completion failed: {e}"}), 500

    return jsonify({
        "answer": answer,
        "sources_used": len(context_chunks),
    })


@app.route("/api/documents", methods=["GET"])
def list_documents():
    return jsonify([
        {"doc_id": doc_id, "filename": d["filename"], "num_chunks": len(d["chunks"])}
        for doc_id, d in DOCUMENT_STORE.items()
    ])


if __name__ == "__main__":
    app.run(debug=True, port=5000)
