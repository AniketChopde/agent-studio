from typing import List, Dict, Any
from langchain_text_splitters import RecursiveCharacterTextSplitter

def chunk_text(pages: List[tuple], chunk_size: int = 1000, chunk_overlap: int = 150) -> List[Dict[str, Any]]:
    """
    Splits page-annotated text into chunks with source page preservation.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks: List[Dict[str, Any]] = []
    ordinal = 0

    for text, page_num in pages:
        sub_chunks = splitter.split_text(text)
        for sc in sub_chunks:
            if sc.strip():
                ordinal += 1
                chunks.append({
                    "ordinal": ordinal,
                    "text": sc.strip(),
                    "meta": {"page": page_num},
                })

    return chunks
