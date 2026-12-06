"""Person 1 integration point: decomposition, verification and citation-worthiness.
The offline engine is intentionally conservative and NOT an LLM or a scientific result.
"""
from __future__ import annotations
import re
from typing import Literal
from pydantic import Field
from ..models import StrictModel,Evidence,Verdict,Quote
from .parsing import strip_citations
from .retrieval import tokens
from .llm import JSONClient,prompt,LLMError

class OutputQuote(StrictModel):
    evidence_id: str
    text: str
class VerifyOutput(StrictModel):
    label: Literal["supported","partial","contradicted","insufficient"]
    reason: str
    quotes: list[OutputQuote] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)

def normalize_verify_payload(raw: dict) -> dict:
    """Map quote.id -> evidence_id when models use the wrong key (common with Claude)."""
    quotes=[]
    for q in raw.get("quotes") or []:
        if not isinstance(q,dict): quotes.append(q); continue
        item=dict(q)
        if "evidence_id" not in item and "id" in item: item["evidence_id"]=item.pop("id")
        else: item.pop("id",None)
        quotes.append(item)
    return {**raw,"quotes":quotes}
class DecomposeOutput(StrictModel):
    atoms: list[str] = Field(min_length=1,max_length=32)
class WorthOutput(StrictModel):
    needed: bool
    reason: str
class RepairOutput(StrictModel):
    replacement: str
    rationale: str


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9%]+"," ",text.lower()).strip()


def aggregate(verdicts: list[Verdict]) -> str:
    labels=[v.label for v in verdicts]
    if not labels or all(x=="not_assessed" for x in labels): return "not_assessed"
    if "error" in labels: return "error"
    if "not_assessed" in labels: return "not_assessed"
    if all(x=="supported" for x in labels): return "supported"
    if "partial" in labels or ("supported" in labels and len(set(labels))>1): return "partial"
    if all(x=="contradicted" for x in labels): return "contradicted"
    if "contradicted" in labels: return "contradicted"
    return "insufficient"


def validate_quotes(raw: VerifyOutput,evidence: list[Evidence]) -> tuple[list[Quote],list[str]]:
    allowed={e.id:e for e in evidence}; quotes=[]; warnings=[]
    for q in raw.quotes:
        e=allowed.get(q.evidence_id)
        if e is None or len(q.text.strip())<5 or q.text not in e.text:
            warnings.append("Rejected a fabricated, non-contiguous or untraceable evidence quotation.")
            continue
        at=e.text.index(q.text)
        quotes.append(Quote(evidence_id=e.id,source_id=e.source_id,text=q.text,start=e.start+at,end=e.start+at+len(q.text)))
    return quotes,warnings

class HeuristicEngine:
    VERSION="literal-screen-v1"
    def decompose(self,text: str,context: str="",max_atoms: int=8) -> list[str]:
        clean=strip_citations(text)
        # Limited finite-verb conjunctions only; do not split noun lists such as "X and Y".
        parts=re.split(r"\s+and\s+(?=(?:reduces?|increases?|improves?|achieves?|requires?|outperforms?|uses?|decreases?|is|are|does|can|has|provides?|supports?)\b)",clean,flags=re.I)
        if len(parts)>max_atoms: return [clean]
        if len(parts)==1: return [clean]
        first=parts[0]
        subject=re.split(r"\b(?:reduces?|increases?|improves?|achieves?|requires?|outperforms?|uses?|decreases?|is|are|does|can|has|provides?|supports?)\b",first,maxsplit=1,flags=re.I)[0].strip()
        if not subject: return [clean]
        return [first]+[subject+" "+x for x in parts[1:]]

    def citation_needed(self,text: str,section: str) -> tuple[bool,str]:
        if re.match(r"\s*(?:we\b|our\b|in this (?:paper|work|study)\b|this (?:paper|work|study)\b)",text,re.I):
            return False,"May describe the authors' own contribution; external citation not presumed necessary."
        if len(tokens(text))<3: return False,"Too little factual context for baseline citation-needed screening."
        cues=r"\b(?:research|studies|previous|prior|shown|reported|improv\w*|reduc\w*|increas\w*|achiev\w*|outperform\w*|caus\w*|correlat\w*|requires?|often|typically|generally|models?|learning|networks?|calibrat\w*)\b|\d+\s*%"
        needed=bool(re.search(cues,text,re.I))
        return needed,"Heuristic suggestion: external factual assertion may need a citation." if needed else "No citation-needed cue found by the simple baseline; this is not a completeness guarantee."

    def verify(self,claim: str,evidence: list[Evidence],direct: bool=False,review: bool=False) -> Verdict:
        claim=strip_citations(claim)
        if not evidence:
            return Verdict(claim=claim,label="not_assessed",reason="No source text was available.",engine="heuristic")
        if direct:
            parts=self.decompose(claim)
            if len(parts)>1:
                vv=[self.verify(p,evidence) for p in parts]
                return Verdict(claim=claim,label=aggregate(vv),reason="Literal baseline checked conjunctions; not a direct LLM baseline.",quotes=[q for v in vv for q in v.quotes],engine="heuristic",limitations=["Offline rule-based screening, not semantic verification."])
        target=norm(claim)
        for e in evidence:
            # Match against full sentences, not arbitrary substrings in a negated or attributed sentence.
            for m in re.finditer(r"[^.!?\n]+[.!?]?",e.text):
                raw=m.group(0); quote=raw.strip(); candidate=norm(quote)
                at=m.start()+len(raw)-len(raw.lstrip())
                label=None
                if candidate==target: label="supported"
                elif re.sub(r"\d+(?:\.\d+)?", "#",candidate)==re.sub(r"\d+(?:\.\d+)?", "#",target) and candidate!=target:
                    label="contradicted"
                else:
                    for left,right in [("increases","decreases"),("improves","worsens"),("reduces","increases")]:
                        if re.sub(rf"\b{left}\b",right,target)==candidate or re.sub(rf"\b{right}\b",left,target)==candidate:
                            if target!=candidate: label="contradicted"
                if label:
                    q=Quote(evidence_id=e.id,source_id=e.source_id,text=quote,start=e.start+at,end=e.start+at+len(quote))
                    return Verdict(claim=claim,label=label,reason="Exact sentence match in supplied evidence." if label=="supported" else "A tightly matched sentence differs in quantity or direction; human confirmation required.",quotes=[q],engine="heuristic",limitations=["Literal rule-based screening; no semantic reliability claim."]+(["Only an abstract/excerpt was inspected."] if e.scope!="full_text" else []))
        return Verdict(claim=claim,label="insufficient",reason="No exact supporting sentence found by the offline baseline. Semantic support may still exist.",engine="heuristic",limitations=["A lexical miss is not proof of an unsupported citation."])

    def repair_text(self,claim: str,verdicts: list[Verdict]) -> str:
        good=[v.claim.rstrip(".") for v in verdicts if v.label=="supported"]
        return ". ".join(good)+"." if good else ""

class LLMEngine:
    VERSION="llm-evidence-v3"
    def __init__(self,client: JSONClient): self.client=client

    def decompose(self,text: str,context: str="",max_atoms: int=8) -> list[str]:
        clean=strip_citations(text)
        raw=DecomposeOutput.model_validate(self.client.ask(prompt("decompose"),{"claim":clean,"context":context,"maximum_atoms":max_atoms}))
        atoms=[strip_citations(x) for x in raw.atoms if x.strip()]
        union=" ".join(atoms)
        original_numbers=set(re.findall(r"\d+(?:\.\d+)?",clean))
        coverage=len(set(tokens(clean)) & set(tokens(union)))/max(1,len(set(tokens(clean))))
        if not atoms or len(atoms)>max_atoms or not original_numbers.issubset(set(re.findall(r"\d+(?:\.\d+)?",union))) or coverage<0.55:
            return [clean]
        if re.search(r"\bnot\b",clean,re.I) and not re.search(r"\bnot\b",union,re.I): return [clean]
        return atoms

    def citation_needed(self,text: str,section: str) -> tuple[bool,str]:
        result=WorthOutput.model_validate(self.client.ask(prompt("worthiness"),{"text":text,"section":section}))
        return result.needed,result.reason

    def verify(self,claim: str,evidence: list[Evidence],direct: bool=False,review: bool=False) -> Verdict:
        if not evidence: return Verdict(claim=claim,label="not_assessed",reason="No accessible evidence supplied.",engine="live")
        system=prompt("verify")+("\n"+prompt("direct") if direct else "")
        payload={"claim":strip_citations(claim),"evidence":[e.model_dump(include={"id","source_id","text","scope","page"}) for e in evidence]}
        raw=VerifyOutput.model_validate(normalize_verify_payload(self.client.ask(system,payload)))
        if review:
            payload["previous_judgment"]=raw.model_dump()
            raw=VerifyOutput.model_validate(normalize_verify_payload(self.client.ask(system+"\nIndependently check and correct the previous judgment, especially missed qualifiers and unsupported clauses.",payload)))
        quotes,warnings=validate_quotes(raw,evidence)
        label=raw.label
        if label in {"supported","partial","contradicted"} and not quotes:
            label="insufficient"; warnings.append("Evidence-dependent verdict downgraded because no valid exact quote was returned.")
        limits=list(dict.fromkeys(raw.limitations+warnings+["Retrieved passages are not an exhaustive document-wide search."]+(["At least some inspected evidence is abstract/excerpt only."] if any(e.scope!="full_text" for e in evidence) else [])))
        return Verdict(claim=claim,label=label,reason=raw.reason,quotes=quotes,limitations=limits,engine="live")

    def repair_text(self,claim: str,verdicts: list[Verdict]) -> str:
        raw=RepairOutput.model_validate(self.client.ask(prompt("repair"),{"claim":claim,"verification":[v.model_dump() for v in verdicts]}))
        return raw.replacement.strip()
