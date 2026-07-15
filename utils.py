"""Helper functions for text extraction and chunking."""

import os


def extract_text(filepath):
    """Extract raw text from .txt, .pdf, or .docx files."""
    ext = filepath.rsplit(".", 1)[1].lower()

    if ext == "txt":
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    if ext == "pdf":
        from pypdf import PdfReader
        reader = PdfReader(filepath)
        text_parts = []
        for page in reader.pages:
            page_text = page.extract_text() or ""
            text_parts.append(page_text)
        return "\n".join(text_parts)

    if ext == "docx":
        import docx
        document = docx.Document(filepath)
        return "\n".join(p.text for p in document.paragraphs)

    raise ValueError(f"Unsupported extension: {ext}")


def chunk_text(text, chunk_size=800, overlap=150):
    """
    Split text into overlapping chunks by character count.
    Basic sliding-window chunking — simple and dependency-free.
    """
    text = " ".join(text.split())  # normalize whitespace
    if not text:
        return []

    chunks = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        chunk = text[start:end]
        if chunk.strip():
            chunks.append(chunk.strip())
        if end == text_len:
            break
        start = end - overlap  # slide window with overlap

    return chunks
