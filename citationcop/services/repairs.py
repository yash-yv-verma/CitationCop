"""Human-reviewable edits: offset-checked, conflict-checked and never silently applied."""
from __future__ import annotations
import re
from ..models import Repair,Source,ParsedDocument
from .parsing import CITE_RE


def add_marker(sentence: str,marker: str) -> str:
    body=sentence.rstrip()
    if body.endswith((".","!","?")):
        return body[:-1].rstrip()+f" [{marker}]"+body[-1]
    return body+f" [{marker}]"


def replace_marker(sentence: str,old: str,new: str) -> str:
    def sub(match):
        from .parsing import citation_ids
        ids=citation_ids(match.group(0))
        return "["+", ".join(dict.fromkeys(new if x==old else x for x in ids))+"]"
    return CITE_RE.sub(sub,sentence)


def render_reference(source: Source,marker: str) -> str:
    author="; ".join(source.authors)
    parts=[p for p in [author,f"({source.year})" if source.year else "",source.title] if p]
    text=". ".join(parts).rstrip(".")+"."
    if source.doi: text+=" DOI: "+source.doi
    elif source.url: text+=" "+source.url
    if source.synthetic: text+=" [SYNTHETIC DEMO SOURCE - NOT A REAL PUBLICATION]"
    return f"[{marker}] {text}"


def marker_for(source: Source,audit: dict) -> tuple[str,bool]:
    current={r["id"] for r in audit["document"]["references"]}
    for ref in source.ref_ids:
        if ref in current: return ref,False
    for repair in audit.get("repairs",[]):
        for addition in repair.get("additions",[]):
            if addition["source_id"]==source.id: return addition["marker"],True
    used=current|{c for s in audit["document"]["sentences"] for c in s["citation_ids"]}
    used.update(a["marker"] for r in audit.get("repairs",[]) for a in r.get("additions",[]))
    n=max([int(x) for x in used if x.isdigit()]+[0])+1
    return str(n),True


def validate_accept(audit: dict,repair_id: str):
    repair=next((r for r in audit["repairs"] if r["id"]==repair_id),None)
    if repair is None: raise KeyError(repair_id)
    text=audit["document"]["text"]
    accepted=[p for r in audit["repairs"] if r["status"]=="accepted" and r["id"]!=repair_id for p in r["patches"]]
    own=[]
    for p in repair["patches"]:
        if not 0<=p["start"]<p["end"]<=len(text) or text[p["start"]:p["end"]]!=p["before"]:
            raise ValueError("Edit offsets do not match the original document. Rerun the audit.")
        if any(p["start"]<q["end"] and q["start"]<p["end"] for q in accepted+own):
            raise ValueError("This repair overlaps an accepted edit. Undo that decision first or use one combined custom edit.")
        own.append(p)


def apply_accepted(audit: dict) -> tuple[str,list[dict]]:
    text=audit["document"]["text"]
    repairs=[r for r in audit.get("repairs",[]) if r["status"]=="accepted"]
    for r in repairs: validate_accept(audit,r["id"])
    patches=[p for r in repairs for p in r["patches"]]
    for p in sorted(patches,key=lambda p:p["start"],reverse=True):
        text=text[:p["start"]]+p["after"]+text[p["end"]:]
    additions={a["marker"]:a for r in repairs for a in r.get("additions",[])}
    if additions:
        if audit["document"]["bibliography_start"] is None: text=text.rstrip()+"\n\nReferences\n"
        else: text=text.rstrip()+"\n"
        for marker,a in sorted(additions.items(),key=lambda pair:int(pair[0])):
            source=Source.model_validate(audit["sources"][a["source_id"]])
            text+="\n"+render_reference(source,marker)+"\n"
    return text,repairs
