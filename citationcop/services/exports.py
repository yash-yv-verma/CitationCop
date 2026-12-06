"""Portable audit, repair and manuscript exports; original layout is not rewritten."""
from __future__ import annotations
import io
import json
import re
import zipfile
from pathlib import Path
import os
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from html import escape
from docx import Document
from docx.shared import Inches,Pt
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,KeepTogether
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from ..models import Source
from .repairs import apply_accepted


def bibtex(audit: dict) -> str:
    selected={s for r in audit.get("repairs",[]) if r["status"]=="accepted" for s in r["evidence_source_ids"]}
    selected.update(s for c in audit.get("claims",[]) for s in c["source_ids"])
    def clean(v): return str(v).replace("\\"," ").replace("{", "(").replace("}", ")").replace("\n"," ")
    entries=[]
    for sid in sorted(selected):
        raw=audit["sources"].get(sid)
        if not raw: continue
        s=Source.model_validate(raw)
        fields={"title":s.title,"author":" and ".join(s.authors),"year":s.year,"doi":s.doi,"url":s.url}
        if s.synthetic: fields["note"]="SYNTHETIC DEMO FIXTURE - NOT A REAL PUBLICATION"
        elif not s.metadata_verified: fields["note"]="User-supplied metadata; verify before submission"
        entries.append("@misc{"+re.sub(r"[^a-zA-Z0-9_]","_",sid)+",\n"+",\n".join(f"  {k} = {{{clean(v)}}}" for k,v in fields.items() if v)+"\n}")
    return "\n\n".join(entries)+"\n"


def report_markdown(audit: dict) -> str:
    lines=["# CitationCop audit report", "",audit["document"]["title"],"",f"Run: `{audit['id']}` | Engine: **{audit['options']['engine']}** | Method: **{audit['options']['method']}**", "", "Support is relative to inspected evidence. This report is not a misconduct verdict or a guarantee of scientific truth.", ""]
    if audit.get("is_demo"): lines += ["**SYNTHETIC DEMONSTRATION: not research findings.**",""]
    lines += ["## Coverage", ""]+[f"- {k.replace('_',' ')}: {v}" for k,v in audit["summary"].items()]
    lines += ["", "## Limits and warnings", ""]+["- "+x for x in audit["warnings"]]
    for c in audit["claims"]:
        if not c["citation_needed"]: continue
        lines += ["",f"## {c['sentence_id']}: {c['label'].replace('_',' ')}","",c["sentence"],""]
        for a in c["atoms"]:
            lines += [f"**{a['label']}** - {a['claim']}","",a["reason"],""]
            for q in a["quotes"]:
                source=audit["sources"].get(q["source_id"],{})
                lines += ["> "+q["text"],"",f"Source: {source.get('title',q['source_id'])}; character offsets {q['start']}:{q['end']}.",""]
    lines += ["## Issues",""]
    for issue in audit["issues"]: lines += [f"**{issue['code']} - {issue['title']}** ({issue['sentence_id'] or 'document'})",issue["detail"],""]
    lines += ["## Author decisions",""]
    for r in audit["repairs"]:
        lines += [f"**{r['status'].upper()}**: {r['description']}",""]
        for p in r["patches"]: lines += ["Before: "+p["before"],"","After: "+p["after"],""]
    return "\n".join(lines)


def report_pdf(audit: dict) -> bytes:
    out=io.BytesIO(); styles=getSampleStyleSheet()
    # Use a locally installed Unicode font when available; no font files are shipped.
    candidates=[Path(os.getenv("WINDIR","C:/Windows"))/"Fonts"/"arial.ttf",Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),Path("/System/Library/Fonts/Supplemental/Arial.ttf")]
    bodyfont="Helvetica"
    for candidate in candidates:
        if candidate.exists():
            if "CitationCopUnicode" not in pdfmetrics.getRegisteredFontNames():pdfmetrics.registerFont(TTFont("CitationCopUnicode",str(candidate)))
            bodyfont="CitationCopUnicode";break
    for style in styles.byName.values():style.fontName=bodyfont
    styles.add(ParagraphStyle(name="AuditBody",fontName=bodyfont,fontSize=10,leading=14,spaceAfter=8))
    styles.add(ParagraphStyle(name="Quote",parent=styles["AuditBody"],leftIndent=14,textColor=colors.HexColor("#34475A")))
    story=[Paragraph("CitationCop",styles["Title"]),Paragraph("Citation audit and author-reviewed repair report",styles["Heading2"]),Paragraph(escape(audit["document"]["title"]),styles["AuditBody"])]
    def p(text,style="AuditBody"): story.append(Paragraph(escape(str(text)).replace("\n","<br/>"),styles[style]))
    p(f"Engine: {audit['options']['engine']} | Method: {audit['options']['method']} | Run: {audit['id']}")
    p("Support is relative to inspected evidence. No misconduct verdict; no guarantee of source truth or complete literature coverage.")
    if audit.get("is_demo"): p("SYNTHETIC DEMONSTRATION. Invented source fixtures, not research findings.")
    p("Coverage and limitations","Heading1")
    for key,value in audit["summary"].items(): p(f"{key.replace('_',' ').capitalize()}: {value}")
    for warning in audit["warnings"]: p(warning)
    p("Claim-level findings","Heading1")
    for claim in audit["claims"]:
        if not claim["citation_needed"]: continue
        p(f"{claim['sentence_id']} / {claim['label'].replace('_',' ')}","Heading2"); p(claim["sentence"])
        for atom in claim["atoms"]:
            p(atom["label"].upper()+": "+atom["claim"]); p(atom["reason"])
            for q in atom["quotes"]:
                p('"'+q["text"]+'"',"Quote")
                source=audit["sources"].get(q["source_id"],{})
                p(f"Source: {source.get('title',q['source_id'])}. Offsets {q['start']}:{q['end']}.","Quote")
    p("Issues and author decisions","Heading1")
    for issue in audit["issues"]:
        p(f"{issue['code']} / {issue['title']}","Heading2"); p(issue["detail"])
    for r in audit["repairs"]:
        p(r["status"].upper()+": "+r["description"],"Heading2")
        for edit in r["patches"]: p("Before: "+edit["before"]); p("After: "+edit["after"])
    def footer(canvas,doc):
        canvas.setFont("Helvetica",8); canvas.drawRightString(558,30,f"CitationCop | {doc.page}")
    SimpleDocTemplate(out,pagesize=(612,792),leftMargin=54,rightMargin=54,topMargin=48,bottomMargin=48).build(story,onFirstPage=footer,onLaterPages=footer)
    return out.getvalue()


def manuscript_docx(text: str) -> bytes:
    doc=Document(); sec=doc.sections[0]; sec.page_width=Inches(8.5); sec.page_height=Inches(11)
    style=doc.styles["Normal"]; style.font.name="Calibri"; style.font.size=Pt(11)
    for block in text.split("\n\n"):
        if block.strip(): doc.add_paragraph(block.strip())
    data=io.BytesIO(); doc.save(data); return data.getvalue()


def export_bundle(audit: dict) -> bytes:
    revised,repairs=apply_accepted(audit); out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("audit.json",json.dumps(audit,indent=2))
        z.writestr("audit_report.md",report_markdown(audit))
        z.writestr("audit_report.pdf",report_pdf(audit))
        z.writestr("original_canonical.txt",audit["document"]["text"])
        z.writestr("reviewed_manuscript.md",revised)
        z.writestr("reviewed_manuscript.docx",manuscript_docx(revised))
        z.writestr("references.bib",bibtex(audit))
        z.writestr("accepted_repairs.json",json.dumps(repairs,indent=2))
        z.writestr("README.txt","Only ACCEPTED repairs are applied. Original PDF/DOCX layout is not retained. Review every edit, reference, source identity and claim before using the manuscript. The original uploaded file is not included; canonical extracted text is preserved. This bundle contains manuscript/source text and must be treated as private.\n")
    return out.getvalue()
