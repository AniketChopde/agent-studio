import io
from typing import List, Tuple
from pypdf import PdfReader
from docx import Document

def parse_file(content: bytes, filename: str) -> List[Tuple[str, int]]:
    """
    Parses file content and returns a list of (page_or_section_text, page_number).
    Page numbers start at 1.
    """
    lower_name = filename.lower()
    results: List[Tuple[str, int]] = []

    if lower_name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        for page_idx, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            if text.strip():
                results.append((text.strip(), page_idx + 1))
        if not results:
            raise ValueError("Scanned or empty PDF: no extractable text found.")

    elif lower_name.endswith(".docx"):
        doc = Document(io.BytesIO(content))
        full_text = "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
        if not full_text.strip():
            raise ValueError("Empty Word document.")
        results.append((full_text.strip(), 1))

    else:
        # Plain text, markdown, csv, json, etc.
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            text = content.decode("latin-1", errors="ignore")
        if not text.strip():
            raise ValueError("Empty text file.")
        results.append((text.strip(), 1))

    return results
