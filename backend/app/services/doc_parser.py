import os
from pathlib import Path
from typing import Dict, Any


def extract_text_from_file(file_path: str) -> str:
    """Extract raw text from PDF, DOCX, or TXT file with fallback mechanisms."""
    path = Path(file_path)
    if not path.exists():
        return ""

    ext = path.suffix.lower()

    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext in [".docx", ".doc"]:
        return extract_text_from_docx(file_path)
    elif ext in [".txt", ".md"]:
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read().strip()
        except Exception:
            return ""
    else:
        return ""


def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from PDF using pypdf with fallback."""
    text_content = []

    # Primary: pypdf
    try:
        from pypdf import PdfReader
        reader = PdfReader(file_path)
        for page in reader.pages:
            t = page.extract_text()
            if t:
                text_content.append(t)
    except Exception as e:
        print(f"[DocParser] pypdf failed for {file_path}: {e}")

    extracted = "\n\n".join(text_content).strip()
    if extracted:
        return extracted

    # Secondary fallback: pdfplumber if installed
    try:
        import pdfplumber
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    text_content.append(t)
    except Exception as e:
        print(f"[DocParser] pdfplumber fallback failed for {file_path}: {e}")

    return "\n\n".join(text_content).strip()


def extract_text_from_docx(file_path: str) -> str:
    """Extract text from Word document using python-docx."""
    try:
        import docx
        doc = docx.Document(file_path)
        full_text = []
        for para in doc.paragraphs:
            if para.text.strip():
                full_text.append(para.text.strip())
        for table in doc.tables:
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_cells:
                    full_text.append(" | ".join(row_cells))
        return "\n".join(full_text).strip()
    except Exception as e:
        print(f"[DocParser] python-docx failed for {file_path}: {e}")
        return ""
