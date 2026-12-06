"""Parse -> Check -> Suggest: the three coupled agents behind every audit.
Each agent consumes the previous agent's report. Every semantic judgment goes through the one engine
returned by components.make_engine, so the app, the offline baseline and evaluation share a verifier.
"""
from __future__ import annotations
from dataclasses import dataclass,field
from typing import Callable
from pydantic import ValidationError
from ..models import AuditOptions,ParsedDocument,Source,Reference,Sentence,Verdict,ClaimResult,Issue,Repair,CitationRecord
from ..storage import uid
from .verification import aggregate
from .parsing import strip_citations,normalize_doi
from .llm import LLMError
from .repairs import add_marker,replace_marker,marker_for,render_reference

ASSERTION_SCORE={"supported":1.0,"partial":0.5,"contradicted":0.0,"insufficient":0.0}
SCORE_DEFINITION="Support score = share of checked assertions marked supported (partial counts as 0.5). It summarizes the checker labels; it is not a calibrated probability."
ACCESS_ORDER=["full_text","abstract","excerpt","metadata_only"]
# Issue codes grouped by the three author-facing services; CIT009 (no source text) is an access limit, not a finding.
SERVICES={"invalid_citations":["CIT002","CIT003","CIT004","CIT005","CIT006","CIT007","CIT010"],"missing_citations":["CIT001","CIT008"],"unnecessary_citations":["CIT011"]}


def support_score(verdicts: list[Verdict]) -> float | None:
    if aggregate(verdicts) in {"not_assessed","error"}: return None
    return round(sum(ASSERTION_SCORE[v.label] for v in verdicts)/len(verdicts),3)


def patch(s: Sentence,after: str) -> dict:
    return {"start":s.start,"end":s.end,"before":s.text,"after":after}


@dataclass
class ParseReport:
    document: ParsedDocument
    sources: list[Source]
    sentences: list[Sentence]
    refs: dict[str,Reference]
    byref: dict[str,list[Source]]
    citations: dict[str,CitationRecord]
    warnings: list[str] = field(default_factory=list)

@dataclass
class CheckReport:
    claims: list[ClaimResult]
    processed: dict[str,ClaimResult | None]
    citations: dict[str,CitationRecord]
    halted: bool = False
    warnings: list[str] = field(default_factory=list)

@dataclass
class SuggestReport:
    issues: list[dict]
    repairs: list[dict]
    placement_evidence: dict
    halted: bool = False
    warnings: list[str] = field(default_factory=list)


class ParseAgent:
    """Manuscript + attached sources -> sentences in scope and a detailed citation inventory."""
    def run(self,project: dict,options: AuditOptions,max_sentences: int) -> ParseReport:
        document=ParsedDocument.model_validate(project["document"])
        sources=[Source.model_validate(s) for s in project["sources"]]
        byref={}
        for source in sources:
            for ref in source.ref_ids: byref.setdefault(ref,[]).append(source)
        refs={r.id:r for r in document.references}
        warnings=[]
        if len(document.sentences)>options.max_sentences:
            warnings.append(f"Partial run: {len(document.sentences)-options.max_sentences} sentences fall outside the requested limit and were not assessed.")
        markers=list(dict.fromkeys([r.id for r in document.references]+[c for s in document.sentences for c in s.citation_ids]))
        citations={}
        for marker in markers:
            ref=refs.get(marker); attached=byref.get(marker,[])
            scopes=[x.scope for x in attached if x.text.strip()]
            access=next((a for a in ACCESS_ORDER if a in scopes),"metadata_only" if attached else "unmapped")
            citations[marker]=CitationRecord(marker=marker,in_bibliography=ref is not None,reference=ref.raw.strip() if ref else "",title=ref.title if ref else "",doi=ref.doi if ref else "",year=ref.year if ref else None,sentence_ids=[s.id for s in document.sentences if marker in s.citation_ids],source_ids=[x.id for x in attached],access=access)
        return ParseReport(document,sources,document.sentences[:min(options.max_sentences,max_sentences)],refs,byref,citations,warnings)


class CheckAgent:
    """Screens uncited sentences and verifies cited ones against retrieved source passages."""
    def __init__(self,engine,retrieval,options: AuditOptions):
        self.engine=engine; self.retrieval=retrieval; self.options=options

    def run(self,parsed: ParseReport,progress: Callable=lambda *x:None) -> CheckReport:
        engine,options,document=self.engine,self.options,parsed.document
        claims=[]; processed={}; warnings=[]; halted=False
        progress(0,len(parsed.sentences),"Checking references and source access")
        for i,s in enumerate(parsed.sentences):
            progress(i,len(parsed.sentences),f"Assessing sentence {i+1} of {len(parsed.sentences)}")
            needed=bool(s.citation_ids); reason="Existing citation marker."
            if not s.citation_ids:
                if not options.check_uncited:
                    processed[s.id]=None; continue
                try: needed,reason=engine.citation_needed(s.text,s.section) if not halted else (False,"Model budget exhausted; citation-needed screening not completed.")
                except (LLMError,ValidationError) as exc:
                    needed=False; reason=str(exc); halted=True
                    warnings.append("Citation-needed screening interrupted: "+str(exc))
                if not needed:
                    claims.append(ClaimResult(sentence_id=s.id,sentence=s.text,citation_ids=[],citation_needed=False,citation_reason=reason,label="not_assessed",atoms=[],limitations=["Not classified as requiring external support; this is a screening decision, not a verification."]))
                    processed[s.id]=None; continue
            necessary,why=None,""
            if s.citation_ids and options.check_cited_necessity and not halted:
                try: necessary,why=engine.citation_needed(strip_citations(s.text),s.section)
                except (LLMError,ValidationError) as exc:
                    why=str(exc); halted=True
                    warnings.append("Citation-necessity screening interrupted: "+str(exc))
            attached=list({source.id:source for ref in s.citation_ids for source in parsed.byref.get(ref,[])}.values())
            accessible=[x for x in attached if x.text.strip()]
            missing=[ref for ref in s.citation_ids if not any(x.text.strip() for x in parsed.byref.get(ref,[]))]
            evidence=self.retrieval.retrieve(strip_citations(s.text),accessible,options.top_k)
            vv=[]; limits=[]
            try:
                if halted:
                    vv=[Verdict(claim=strip_citations(s.text),label="not_assessed",reason="Run interrupted by provider, budget or schema error; no replacement verdict was inferred.",engine=options.engine)]
                elif not s.citation_ids:
                    vv=[Verdict(claim=strip_citations(s.text),label="not_assessed",reason="No citation supplied. Use source recommendations to seek evidence.",engine=options.engine)]
                elif not evidence:
                    vv=[Verdict(claim=strip_citations(s.text),label="not_assessed",reason="No accessible cited evidence.",engine=options.engine)]
                else:
                    context=" ".join(x.text for x in document.sentences if x.paragraph==s.paragraph)
                    atoms=engine.decompose(s.text,context,options.max_atoms) if options.method=="atomic" else [strip_citations(s.text)]
                    for atom in atoms:
                        vv.append(engine.verify(atom,evidence,direct=options.method!="atomic",review=options.method=="direct_review"))
            except (LLMError,ValidationError) as exc:
                vv.append(Verdict(claim=strip_citations(s.text),label="error",reason=str(exc),engine=options.engine)); halted=True
                warnings.append("Live assessment interrupted: "+str(exc))
            if missing: limits.append("Some citation markers lack source text; the citation group was only partially inspectable.")
            result=ClaimResult(sentence_id=s.id,sentence=s.text,citation_ids=s.citation_ids,citation_needed=needed,citation_reason=reason,label=aggregate(vv),atoms=vv,evidence=evidence,source_ids=[x.id for x in accessible],unassessed_citation_ids=missing,limitations=limits,support_score=support_score(vv),citation_necessary=necessary,necessity_reason=why)
            claims.append(result); processed[s.id]=result
        return CheckReport(claims,processed,self.score_citations(parsed,claims),halted,warnings)

    @staticmethod
    def score_citations(parsed: ParseReport,claims: list[ClaimResult]) -> dict[str,CitationRecord]:
        """A citation's score averages the statements citing it; group citations share their statement's score."""
        out={}
        for marker,record in parsed.citations.items():
            scored=[c for c in claims if marker in c.citation_ids and c.support_score is not None]
            quoted=[c for c in scored if any(q.source_id in record.source_ids for v in c.atoms for q in v.quotes)]
            score=round(sum(c.support_score for c in scored)/len(scored),3) if scored else None
            out[marker]=record.model_copy(update={"assessed_statements":len(scored),"quoted_statements":len(quoted),"support_score":score})
        return out


class SuggestAgent:
    """Turns parse/check findings into issues, reviewable repairs and an author-facing analysis."""
    def __init__(self,engine,retrieval,options: AuditOptions):
        self.engine=engine; self.retrieval=retrieval; self.options=options

    def run(self,parsed: ParseReport,checked: CheckReport,progress: Callable=lambda *x:None) -> SuggestReport:
        engine,retrieval,options,document=self.engine,self.retrieval,self.options,parsed.document
        issues=[]; repairs=[]; warnings=[]; halted=checked.halted; byref=parsed.byref; sentences=parsed.sentences
        def issue(code,title,detail,s=None,source_ids=None,ref_ids=None,severity="review"):
            item=Issue(id=uid("issue"),code=code,title=title,detail=detail,sentence_id=s.id if s else "",source_ids=source_ids or [],ref_ids=ref_ids or [],severity=severity)
            issues.append(item.model_dump()); return item
        def add_repair(item,kind,description,patches,source_ids=None,additions=None):
            r=Repair(id=uid("repair"),issue_id=item.id,sentence_id=item.sentence_id,kind=kind,description=description,patches=patches,evidence_source_ids=source_ids or [],additions=additions or [])
            repairs.append(r.model_dump())
            next(x for x in issues if x["id"]==item.id)["repair_ids"].append(r.id)
        for ref in document.references:
            for source in byref.get(ref.id,[]):
                if ref.doi and source.doi and normalize_doi(ref.doi)!=normalize_doi(source.doi):
                    # A DOI mismatch may mean the wrong document was attached; no automatic replacement.
                    issue("CIT007","Reference metadata mismatch",f"Marker [{ref.id}] has a different DOI from the attached source. This may be an attachment mistake; inspect both records.",source_ids=[source.id],ref_ids=[ref.id])
                elif source.metadata_verified and ref.doi and normalize_doi(ref.doi)==normalize_doi(source.doi):
                    title_match=source.title.casefold() in ref.raw.casefold()
                    year_match=ref.year is None or source.year is None or ref.year==source.year
                    if not title_match or not year_match:
                        item=issue("CIT007","Bibliography differs from the DOI record",f"Canonical metadata for [{ref.id}] differs in title or year. A DOI match establishes the compared record, not evidence support. Check preprint/journal version differences before editing.",source_ids=[source.id],ref_ids=[ref.id])
                        before=document.text[ref.start:ref.end]
                        prefix="\n" if before.startswith("\n") else ""
                        replacement=prefix+render_reference(source,ref.id)+"\n"
                        add_repair(item,"metadata",f"Update [{ref.id}] from the resolved DOI record. Review version, authors and publication details.",[{"start":ref.start,"end":ref.end,"before":before,"after":replacement}],[source.id])
        for s in sentences:
            result=checked.processed.get(s.id)
            if result is None: continue
            for ref in s.citation_ids:
                if ref not in parsed.refs:
                    issue("CIT010","Citation marker has no bibliography entry",f"[{ref}] is present in the text but no corresponding numeric reference was parsed.",s,ref_ids=[ref])
            if result.unassessed_citation_ids:
                issue("CIT009","Source text unavailable",f"No inspectable source text for citation(s) {', '.join('['+x+']' for x in result.unassessed_citation_ids)}. Upload or map the reference document; this is not an unsupported-citation verdict.",s,ref_ids=result.unassessed_citation_ids,severity="info")
            if not s.citation_ids:
                issue("CIT001","Citation may be needed",result.citation_reason,s)
            elif result.label=="partial":
                item=issue("CIT003","Citation supports only part of the statement","Review the atomic assertions and evidence. Unverified clauses may need qualification or another source.",s,source_ids=result.source_ids)
                supported=[v for v in result.atoms if v.label=="supported"]
                # Deterministic repair keeps supported atomic statements; live-generated rewrites are on-demand.
                if supported and len(supported)<len(result.atoms):
                    revised=". ".join(v.claim.rstrip(".") for v in supported)+"."
                    revised=add_marker(revised,", ".join(s.citation_ids))
                    add_repair(item,"replace_text","Keep only the supported assertions; review meaning before accepting.",[patch(s,revised)],result.source_ids)
            elif result.label=="contradicted":
                issue("CIT004","Evidence may contradict the statement","Inspect the exact evidence, entities and conditions. No factual correction is automatically applied.",s,source_ids=result.source_ids,severity="high")
            elif result.label=="insufficient":
                issue("CIT002","Support not established in inspected evidence","The retrieved evidence did not establish this statement. This can reflect retrieval failure, source access limits, or a real support gap.",s,source_ids=result.source_ids)
            if s.citation_ids and result.citation_necessary is False:
                issue("CIT011","Citation may be unnecessary",f"{result.necessity_reason} The authors' own methods, results, internal cross-references and common definitions usually need no external citation. Keep it if it credits prior work or a borrowed method; no change is made automatically.",s,source_ids=result.source_ids,ref_ids=s.citation_ids,severity="info")
        # Local placement study: only already-cited references in the same paragraph.
        alternatives={}
        if options.detect_placement and not halted:
            progress(len(sentences),len(sentences),"Checking local citation placement")
            for s in sentences:
                result=checked.processed.get(s.id)
                if not result or not s.citation_ids or result.label in {"supported","error"}: continue
                nearby={ref for other in sentences if other.paragraph==s.paragraph for ref in other.citation_ids}-set(s.citation_ids)
                for ref in sorted(nearby)[:3]:
                    candidates=[x for x in byref.get(ref,[]) if x.text.strip()]
                    if not candidates: continue
                    ev=retrieval.retrieve(strip_citations(s.text),candidates,options.top_k)
                    try: verdict=engine.verify(strip_citations(s.text),ev,direct=True)
                    except (LLMError,ValidationError) as exc:
                        warnings.append("Placement checks incomplete: "+str(exc)); halted=True; break
                    if verdict.label=="supported" and verdict.quotes:
                        alternatives[s.id]=(ref,[x.id for x in candidates],verdict.model_dump()); break
                if halted: break
            already=set()
            for s in sentences:
                if s.id not in alternatives or s.id in already: continue
                target,ids,verdict=alternatives[s.id]
                reverse=next((other for other in sentences if other.id in alternatives and other.id!=s.id and len(s.citation_ids)==1 and len(other.citation_ids)==1 and other.citation_ids[0]==target and alternatives[other.id][0]==s.citation_ids[0]),None)
                if reverse:
                    item=issue("CIT006","Possible reciprocal citation swap",f"[{target}] supports this sentence; [{s.citation_ids[0]}] supports {reverse.id}. Both alternative assignments have evidence. Confirm authors' intent.",s,ids+alternatives[reverse.id][1],[s.citation_ids[0],target])
                    add_repair(item,"swap_citations","Swap the two citation assignments as one atomic edit.",[patch(s,replace_marker(s.text,s.citation_ids[0],target)),patch(reverse,replace_marker(reverse.text,target,s.citation_ids[0]))],ids+alternatives[reverse.id][1])
                    already.update([s.id,reverse.id])
                elif len(s.citation_ids)==1:
                    item=issue("CIT005","Possible misplaced citation",f"Nearby reference [{target}] has supporting evidence. This is a candidate reassignment, not proof of the intended reference.",s,ids,[s.citation_ids[0],target])
                    add_repair(item,"replace_citation",f"Replace [{s.citation_ids[0]}] with nearby [{target}] after reviewing the source.",[patch(s,replace_marker(s.text,s.citation_ids[0],target))],ids)
        return SuggestReport(issues,repairs,alternatives,halted,warnings)

    @staticmethod
    def analyze(audit: dict) -> dict:
        """Deterministic author-facing summary of a finished audit; no extra model calls."""
        summary=audit["summary"]; citations=audit.get("citations",[])
        cited=[c for c in citations if c["sentence_ids"]]
        scored=sorted([c for c in cited if c["support_score"] is not None],key=lambda c:(c["support_score"],c["marker"]))
        unreadable=[c["marker"] for c in cited if c["access"] in {"unmapped","metadata_only"}]
        pending=[r for r in audit["repairs"] if r["status"]=="pending"]
        overview=(f"{summary['cited_statements_assessed']} cited statement(s) assessed: {summary['supported']} supported, {summary['partial']} partial, "
                  f"{summary['contradicted']} contradicted, {summary['insufficient']} insufficient; {summary['not_assessed']} not assessed. "
                  f"{summary['missing_citation_suggestions']} uncited statement(s) may need a citation.")
        steps=[]
        if summary["contradicted"]: steps.append(f"Read the evidence for the {summary['contradicted']} possibly contradicted statement(s) first.")
        if summary["partial"]: steps.append(f"Narrow or re-source the {summary['partial']} partially supported statement(s); each shows which assertion lacks support.")
        if unreadable:
            shown=", ".join(f"[{m}]" for m in unreadable[:8])
            extra=f" (+{len(unreadable)-8} more)" if len(unreadable)>8 else ""
            steps.append(f"Attach source text for {len(unreadable)} citation marker(s) such as {shown}{extra}. Bibliography entries alone are not enough to check support.")
        if summary["missing_citation_suggestions"]: steps.append("Use Find supporting source on the citation-needed statements; only evidence-backed candidates become proposals.")
        unnecessary=sum(i["code"]=="CIT011" for i in audit["issues"])
        if unnecessary: steps.append(f"Check the {unnecessary} citation(s) flagged as possibly unnecessary; remove them only if they do not credit prior work.")
        if pending: steps.append(f"Review {len(pending)} pending repair(s); nothing changes in the manuscript until you accept one.")
        if not steps: steps.append("No open findings in the inspected evidence. Support remains relative to the sources you attached.")
        services={name:sum(i["code"] in codes for i in audit["issues"]) for name,codes in SERVICES.items()}
        return {"overview":overview,"services":services,"weakest_citations":[{"marker":c["marker"],"support_score":c["support_score"],"assessed_statements":c["assessed_statements"]} for c in scored if c["support_score"]<1][:5],
                "unchecked_citations":unreadable,"next_steps":steps,"score_definition":SCORE_DEFINITION}

    def recommend(self,audit: dict,project: dict,sentence_id: str,source_ids: list[str],max_candidates: int) -> list[dict]:
        sentence=next((Sentence.model_validate(s) for s in audit["document"]["sentences"] if s["id"]==sentence_id),None)
        if not sentence: raise ValueError("Sentence not found in this audit.")
        sources=[Source.model_validate(s) for s in project["sources"]]
        if source_ids:
            candidates=[s for s in sources if s.id in source_ids][:max_candidates]
        else:
            candidates=[Source.model_validate(x["source"]) for x in self.retrieval.rank_sources(strip_citations(sentence.text),sources,max_candidates)]
        results=[]
        for source in candidates:
            audit["sources"][source.id]=source.model_dump()
            ev=self.retrieval.retrieve(strip_citations(sentence.text),[source],self.options.top_k)
            try: verdict=self.engine.verify(strip_citations(sentence.text),ev,direct=True)
            except (LLMError,ValidationError) as exc:
                results.append({"source_id":source.id,"label":"error","reason":str(exc),"eligible":False}); break
            # Local uploads can be suggested, but unverified metadata is always labelled in the UI.
            eligible=verdict.label=="supported" and bool(verdict.quotes) and bool(source.text.strip())
            result={"source_id":source.id,"source_title":source.title,"scope":source.scope,"metadata_verified":source.metadata_verified,"verdict":verdict.model_dump(),"eligible":eligible,"repair_id":None}
            if eligible:
                marker,is_new=marker_for(source,audit)
                if marker not in sentence.citation_ids:
                    existing=next((r for r in audit["repairs"] if r["kind"]=="add_citation" and r["sentence_id"]==sentence_id and source.id in r["evidence_source_ids"]),None)
                    if existing: result["repair_id"]=existing["id"]
                    else:
                        item=Issue(id=uid("issue"),code="CIT008",sentence_id=sentence_id,title="Evidence-backed citation candidate",detail="A candidate source supports the whole statement within the inspected text. Confirm source identity, scope and appropriateness.",source_ids=[source.id])
                        addition=[{"marker":marker,"source_id":source.id}] if is_new else []
                        r=Repair(id=uid("repair"),issue_id=item.id,sentence_id=sentence_id,kind="add_citation",description=f"Add [{marker}] and its reference entry if needed. Existing markers are preserved.",patches=[patch(sentence,add_marker(sentence.text,marker))],additions=addition,evidence_source_ids=[source.id])
                        item.repair_ids=[r.id]; audit["issues"].append(item.model_dump()); audit["repairs"].append(r.model_dump()); result["repair_id"]=r.id
            results.append(result)
        audit.setdefault("recommendations",{})[sentence_id]=results
        return results

    def rewrite(self,audit: dict,sentence_id: str) -> Repair:
        s=Sentence.model_validate(next(x for x in audit["document"]["sentences"] if x["id"]==sentence_id))
        result=ClaimResult.model_validate(next(x for x in audit["claims"] if x["sentence_id"]==sentence_id))
        proposal=self.engine.repair_text(s.text,result.atoms)
        if not proposal: raise ValueError("No supported content was available for a conservative rewrite. Use a manual revision.")
        # Re-check generated wording. Do not offer an evidence-grounded repair without a supported verdict.
        checked=self.engine.verify(proposal,result.evidence,direct=True)
        if checked.label!="supported" or not checked.quotes:
            raise ValueError("Proposed wording did not pass the evidence gate. Review or revise manually.")
        if s.citation_ids: proposal=add_marker(proposal,", ".join(s.citation_ids))
        return Repair(id=uid("repair"),issue_id="author_requested",sentence_id=s.id,kind="replace_text",description="Conservative rewrite, re-verified against the same evidence; author review required.",patches=[patch(s,proposal)],evidence_source_ids=result.source_ids)
