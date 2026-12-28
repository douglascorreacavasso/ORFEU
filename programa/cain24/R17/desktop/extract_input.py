"""Bounded local document text extraction. No file paths, macros or execution."""
from io import BytesIO
from zipfile import ZipFile
import xml.etree.ElementTree as ET
from pypdf import PdfReader

LIMIT = 6000
MAX_XML = 4 * 1024 * 1024

def extract_document(data, kind):
    if not data or len(data) > 20 * 1024 * 1024:
        raise ValueError("Limite de arquivo")
    if kind == "pdf":
        reader = PdfReader(BytesIO(data), strict=False)
        if reader.is_encrypted:
            return {"text": "", "detail": "PDF protegido; somente metadados."}
        chunks = []
        for page in reader.pages[:20]:
            chunks.append((page.extract_text() or "")[:LIMIT])
            if sum(map(len, chunks)) >= LIMIT:
                break
        text = "\n".join(chunks)[:LIMIT]
        return {"text": text, "detail": "PDF sem texto extraível; OCR não disponível."}
    with ZipFile(BytesIO(data)) as z:
        names = z.namelist()
        if kind == "docx":
            parts = [n for n in names if n == "word/document.xml"]
        elif kind == "pptx":
            parts = sorted(n for n in names if n.startswith("ppt/slides/slide") and n.endswith(".xml") and "/" not in n[len("ppt/slides/"):])
        elif kind == "xlsx":
            parts = [n for n in names if n == "xl/sharedStrings.xml"] + sorted(n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml") and "/" not in n[len("xl/worksheets/"):])
        else:
            raise ValueError("Formato não suportado")
        chunks, total = [], 0
        for name in parts[:64]:
            info = z.getinfo(name)
            if info.file_size > MAX_XML or total + info.file_size > 12 * 1024 * 1024:
                break
            total += info.file_size
            raw = z.read(info)
            if b"<!DOCTYPE" in raw.replace(b"\x00", b"").upper() or b"<!ENTITY" in raw.replace(b"\x00", b"").upper():
                raise ValueError("XML com entidades não permitido")
            root = ET.fromstring(raw)
            for node in root.iter():
                tag = node.tag.rsplit("}", 1)[-1]
                if tag in ("t", "v") and node.text:
                    chunks.append(node.text[:LIMIT])
                    if sum(map(len, chunks)) >= LIMIT:
                        break
            if sum(map(len, chunks)) >= LIMIT:
                break
        return {"text": "\n".join(chunks)[:LIMIT], "detail": "Documento sem texto extraível."}
