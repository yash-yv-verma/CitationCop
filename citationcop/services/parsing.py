"""Person 2 integration point: safe file extraction, numeric citation mapping and offsets.
This baseline does not promise publisher-independent PDF parsing or author-year resolution.
Offsets always refer to the displayed canonical text, never PDF byte offsets.
"""
from __future__ import annotations
import io
import re
import zipfile
from pathlib import Path
from pypdf import PdfReader
from docx import Document
from ..models import ParsedDocument, Reference, Sentence

CITE_RE = re.compile(r"\[\s*(\d+(?:\s*[-,;]\s*\d+)*)\s*\]")
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s<>\"{}]+", re.I)
HEADINGS = {"abstract", "introduction", "background", "related work", "methods", "method", "methodology", "experiments", "results", "discussion", "conclusion", "conclusions", "limitations", "approach"}


def normalize_doi(value: str) -> str:
    match = DOI_RE.search(value)
    return match.group(0).rstrip(".,;)]").lower() if match else ""


def citation_ids(text: str) -> list[str]:
    ids = []
    for match in CITE_RE.finditer(text):
        for item in re.split(r"[,;]", match.group(1)):
            if "-" in item:
                a,b = [int(n.strip()) for n in item.split("-")]
                if b >= a and b-a <= 50:
                    ids.extend(str(i) for i in range(a,b+1))
            else:
                ids.append(str(int(item.strip())))
    return list(dict.fromkeys(ids))


def strip_citations(text: str) -> str:
    return re.sub(r"\s+", " ", CITE_RE.sub("",text)).strip().rstrip(".").strip()


def latex_to_text(text: str) -> tuple[str,list[str]]:
    keys: dict[str,str] = {}
    bibs = re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}\s*(.*?)(?=\\bibitem|\\end\{thebibliography\}|\Z)",text,re.S)
    for key,_ in bibs:
        keys[key] = str(len(keys)+1)
    def cite(m):
        out=[]
        for key in m.group(1).split(","):
            key=key.strip()
            if key not in keys: keys[key]=str(len(keys)+1)
            out.append(keys[key])
        return "["+", ".join(out)+"]"
    main = re.sub(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", "",text,flags=re.S)
    main = re.sub(r"(?m)(?<!\\)%.*$", "",main)
    main = re.sub(r"\\cite\w*\*?(?:\[[^\]]*\])*\{([^}]+)\}",cite,main)
    main = re.sub(r"\\(?:sub)*section\*?\{([^}]+)\}",r"\n\n\1\n\n",main)
    main = re.sub(r"\\(?:title|textbf|textit|emph)\{([^}]+)\}",r"\1",main)
    main = re.sub(r"\\(?:documentclass|usepackage)(?:\[[^\]]*\])?\{[^}]+\}","",main)
    main = re.sub(r"\\(?:begin|end)\{[^}]+\}","",main)
    main = main.replace("\\maketitle", "").replace("\\%", "%")
    if bibs:
        clean_bibs = [(key, re.sub(r"\s+", " ", raw).strip()) for key, raw in bibs]
        main += "\n\nReferences\n" + "\n".join(f"[{keys[key]}] {raw}" for key,raw in clean_bibs)
    warnings=["LaTeX was converted to canonical plain text; math, macros and external .bib files are not expanded. Repairs export canonical text, not a round-tripped .tex file."]
    return main.strip(),warnings


def extract_file(filename: str, data: bytes, max_chars: int = 180000, max_pages: int = 80) -> tuple[str,list[dict],list[str]]:
    suffix=Path(filename).suffix.lower()
    warnings=[]; pages=[]
    if suffix == ".pdf":
        try:
            pdf=PdfReader(io.BytesIO(data))
            if pdf.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported. Upload an unlocked, text-extractable copy.")
            if len(pdf.pages)>max_pages:
                raise ValueError(f"PDF exceeds the {max_pages}-page limit. Upload a relevant text extract.")
            blocks=[]; pos=0
            for number,page in enumerate(pdf.pages,1):
                part=(page.extract_text() or "").strip()
                pages.append({"page":number,"start":pos,"end":pos+len(part)})
                blocks.append(part); pos+=len(part)+2
                if pos>max_chars: raise ValueError("Extracted text exceeds the configured size limit.")
            text="\n\n".join(blocks)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("This PDF could not be parsed. Try a text export instead.") from exc
        if len(text.strip())<40:
            raise ValueError("No usable text found. Scanned/image PDFs require OCR outside this app.")
        empty=[str(p['page']) for p in pages if p['end']-p['start']<20]
        if empty: warnings.append("Little or no text on PDF pages: " + ", ".join(empty) + ". These pages were not assessed reliably.")
        warnings.append("PDF reading order and citation extraction need visual review, especially for columns, tables, equations and footnotes.")
    elif suffix == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if len(archive.infolist())>2000 or sum(i.file_size for i in archive.infolist())>50_000_000:
                    raise ValueError("DOCX expanded size exceeds the safe limit.")
            doc=Document(io.BytesIO(data))
            text="\n\n".join(p.text for p in doc.paragraphs if p.text.strip())
            if doc.tables: warnings.append("DOCX tables were not extracted. Review table citations separately.")
        except ValueError: raise
        except Exception as exc: raise ValueError("Invalid DOCX file.") from exc
        warnings.append("DOCX formatting, comments, reference-manager fields and footnotes are not preserved in canonical exports.")
    elif suffix in {".txt", ".md", ".tex"}:
        try: text=data.decode("utf-8-sig")
        except UnicodeDecodeError as exc: raise ValueError("Text files must use UTF-8 encoding.") from exc
        if suffix==".tex": text,warnings=latex_to_text(text)
    else:
        raise ValueError("Supported file types: .pdf, .txt, .md, .docx, .tex")
    text=text.replace("\r\n","\n").replace("\r","\n").replace("\x00", "")
    if len(text)>max_chars: raise ValueError(f"Text exceeds the {max_chars:,}-character limit; nothing was silently truncated.")
    if len(text.strip())<10: raise ValueError("The document has too little text to audit.")
    return text,pages,warnings


class NumericParser:
    VERSION="numeric-parser-v1"
    def parse(self,text: str,title: str="",format: str="text") -> ParsedDocument:
        warnings=[]
        bib=re.search(r"(?im)^\s*#{0,3}\s*(References|Bibliography)\s*$",text)
        bib_start=bib.start() if bib else None
        body=text[:bib_start] if bib else text
        references=[]
        if bib:
            rest=text[bib.end():]; base=bib.end()
            matches=list(re.finditer(r"(?m)^\s*(?:\[(\d+)\]|(\d+)\.)\s+",rest))
            for i,m in enumerate(matches):
                end=matches[i+1].start() if i+1<len(matches) else len(rest)
                raw=rest[m.end():end].strip()
                id=m.group(1) or m.group(2)
                years=re.findall(r"\b(?:19|20)\d{2}\b",raw)
                references.append(Reference(id=str(int(id)),raw=raw,title=raw,doi=normalize_doi(raw),year=int(years[-1]) if years else None,start=base+m.start(),end=base+end))
            if not matches: warnings.append("Bibliography heading found, but numeric reference entries could not be mapped.")
        elif CITE_RE.search(body):
            warnings.append("Numeric citations found but no References/Bibliography heading. Add the reference list or manually attach source text by marker.")
        duplicates=sorted({r.id for r in references if sum(x.id==r.id for x in references)>1})
        if duplicates: warnings.append("Duplicate bibliography markers: "+", ".join(duplicates))
        if re.search(r"\([A-Z][a-z]+(?: et al\.)?,? (?:19|20)\d{2}\)",body):
            warnings.append("Author-year citations detected. This parser maps numeric markers only; convert or supply a Person 2 parser before treating coverage as complete.")
        sentences=[]; section="Body"; paragraph=0
        for block in re.finditer(r"\S(?:.*?\S)?(?=\n\s*\n|\s*\Z)",body,re.S):
            raw=block.group(0); at=block.start()
            # Recognize headings even when PDF extraction leaves no blank line afterward.
            lines=raw.splitlines(keepends=True)
            while lines:
                head=re.sub(r"^\s*\d+(?:\.\d+)*[. ]*", "", lines[0].strip().lstrip("# ")).lower()
                if head in HEADINGS:
                    section=lines[0].strip().lstrip("# "); at+=len(lines.pop(0)); raw="".join(lines)
                else: break
            if not raw.strip(): continue
            if len(raw)<110 and (raw.strip().startswith("#") or (not sentences and title and raw.strip()==title.strip())):
                continue
            paragraph+=1
            boundaries=[0]+[m.end() for m in re.finditer(r"(?<=[.!?])\s+(?=[A-Z\"(])",raw)]+[len(raw)]
            for a,b in zip(boundaries,boundaries[1:]):
                seg=raw[a:b]; leading=len(seg)-len(seg.lstrip()); seg=seg.strip()
                if len(seg)<8: continue
                start=at+a+leading
                sentences.append(Sentence(id=f"s{len(sentences)+1}",text=seg,start=start,end=start+len(seg),section=section,paragraph=paragraph,citation_ids=citation_ids(seg)))
        if not CITE_RE.search(body): warnings.append("No supported numeric citation markers found; citation-needed screening can still run.")
        return ParsedDocument(text=text,title=title or "Untitled manuscript",sentences=sentences,references=references,warnings=warnings,bibliography_start=bib_start,format=format)
