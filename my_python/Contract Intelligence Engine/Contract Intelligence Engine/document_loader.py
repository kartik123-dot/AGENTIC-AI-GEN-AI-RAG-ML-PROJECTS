"""STEP 6 - Read PDF / DOCX / TXT into a list of (page_no, text)."""
import hashlib
from pathlib import Path
from config import ALLOWED_EXTENSIONS, MAX_UPLOAD_MB


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _paginate(text: str, size: int = 3000):
    """DOCX/TXT have no real pages, so we create approximate ones for citation."""
    pages, buf, n = [], [], 0
    for line in text.splitlines():
        buf.append(line)
        n += len(line) + 1
        if n >= size:
            pages.append("\n".join(buf))
            buf, n = [], 0
    if buf:
        pages.append("\n".join(buf))
    return [(i + 1, t) for i, t in enumerate(pages)]


def _read_pdf(path):
    from pypdf import PdfReader
    reader = PdfReader(path)
    return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]


def _read_docx(path):
    import docx
    document = docx.Document(path)
    text = "\n".join(p.text for p in document.paragraphs)
    return _paginate(text)


def _read_txt(path):
    return _paginate(Path(path).read_text(encoding="utf-8", errors="replace"))


def load_document(path: str):
    p = Path(path)
    ext = p.suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}")
    if p.stat().st_size > MAX_UPLOAD_MB * 1024 * 1024:
        raise ValueError(f"File is larger than {MAX_UPLOAD_MB} MB.")

    pages = {".pdf": _read_pdf, ".docx": _read_docx, ".txt": _read_txt}[ext](str(p))
    if not any(t.strip() for _, t in pages):
        raise ValueError("No extractable text found (scanned PDF? it needs OCR first).")
    return pages
