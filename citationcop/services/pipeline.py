"""Integrated citation audit. All feature paths call the same evidence verifier."""
from __future__ import annotations
from typing import Callable
from pydantic import ValidationError
from ..config import Settings
from ..storage import Store,uid,now,digest
from ..models import AuditOptions,ParsedDocument,Source,Verdict,ClaimResult,Issue,Repair,Sentence
from ..components import make_engine,make_retriever
from .verification import aggregate
from .parsing import strip_citations,normalize_doi
from .llm import LLMError
from .repairs import add_marker,replace_marker,marker_for,render_reference


def patch(s: Sentence,after: str) -> dict:
    return {"start":s.start,"end":s.end,"before":s.text,"after":after}


def audit_project(project: dict,options: AuditOptions,settings: Settings,store: Store,run_id: str,progress: Callable=lambda *x:None) -> dict:
    document=ParsedDocument.model_validate(project["document"])
    sources=[Source.model_validate(s) for s in project["sources"]]
    engine=make_engine(options,settings,store,run_id); retrieval=make_retriever()
    source_map={s.id:s for s in sources}; byref={}
    for source in sources:
        for ref in source.ref_ids: byref.setdefault(ref,[]).append(source)
    refs={r.id:r for r in document.references}
    audit={"id":run_id,"project_id":project["id"],"created":now(),"schema_version":"1.0","status":"completed","options":options.model_dump(),"document_hash":digest(document.text),"source_hash":digest(project["sources"]),"document":document.model_dump(),"sources":{s.id:s.model_dump() for s in sources},"claims":[],"issues":[],"repairs":[],"warnings":list(document.warnings),"is_demo":project.get("is_demo",False),"model":settings.llm_model if options.engine=="live" else "literal-screen-v1","versions":{"pipeline":"1.0","engine":engine.VERSION,"retrieval":retrieval.VERSION}}
    if options.engine=="heuristic": audit["warnings"].append("OFFLINE HEURISTIC SCREENING: exact-match rules, not LLM semantic verification. No academic accuracy claim is supported by demo outcomes.")
    if audit["is_demo"]: audit["warnings"].append("SYNTHETIC DEMONSTRATION: all AtlasNet/BeaconNet sources are invented fixtures, not scholarly publications.")
    if len(document.sentences)>options.max_sentences:
        audit["warnings"].append(f"Partial run: {len(document.sentences)-options.max_sentences} sentences fall outside the requested limit and were not assessed.")
    sentences=document.sentences[:min(options.max_sentences,settings.max_sentences)]
    processed={}; halted=False
    def issue(code,title,detail,s=None,source_ids=None,ref_ids=None,severity="review"):
        item=Issue(id=uid("issue"),code=code,title=title,detail=detail,sentence_id=s.id if s else "",source_ids=source_ids or [],ref_ids=ref_ids or [],severity=severity)
        audit["issues"].append(item.model_dump()); return item
    def add_repair(item,kind,description,patches,source_ids=None,additions=None):
        r=Repair(id=uid("repair"),issue_id=item.id,sentence_id=item.sentence_id,kind=kind,description=description,patches=patches,evidence_source_ids=source_ids or [],additions=additions or [])
        audit["repairs"].append(r.model_dump())
        next(x for x in audit["issues"] if x["id"]==item.id)["repair_ids"].append(r.id)
    progress(0,len(sentences),"Checking references and source access")
    for ref in document.references:
        attached=byref.get(ref.id,[])
        for source in attached:
            if ref.doi and source.doi and normalize_doi(ref.doi)!=normalize_doi(source.doi):
                item=issue("CIT007","Reference metadata mismatch",f"Marker [{ref.id}] has a different DOI from the attached source. This may be an attachment mistake; inspect both records.",source_ids=[source.id],ref_ids=[ref.id])
                # A DOI mismatch may mean the wrong document was attached; no automatic replacement.
            elif source.metadata_verified and ref.doi and normalize_doi(ref.doi)==normalize_doi(source.doi):
                title_match = source.title.casefold() in ref.raw.casefold()
                year_match = ref.year is None or source.year is None or ref.year==source.year
                if not title_match or not year_match:
                    item=issue("CIT007","Bibliography differs from the DOI record",f"Canonical metadata for [{ref.id}] differs in title or year. A DOI match establishes the compared record, not evidence support. Check preprint/journal version differences before editing.",source_ids=[source.id],ref_ids=[ref.id])
                    before=document.text[ref.start:ref.end]
                    prefix="\n" if before.startswith("\n") else ""
                    replacement=prefix+render_reference(source,ref.id)+"\n"
                    add_repair(item,"metadata",f"Update [{ref.id}] from the resolved DOI record. Review version, authors and publication details.",[{"start":ref.start,"end":ref.end,"before":before,"after":replacement}],[source.id])
    for i,s in enumerate(sentences):
        progress(i,len(sentences),f"Assessing sentence {i+1} of {len(sentences)}")
        needed=bool(s.citation_ids); reason="Existing citation marker."
        if not s.citation_ids:
            if not options.check_uncited:
                processed[s.id]=None; continue
            try: needed,reason=engine.citation_needed(s.text,s.section) if not halted else (False,"Model budget exhausted; citation-needed screening not completed.")
            except (LLMError,ValidationError) as exc:
                needed=False; reason=str(exc); halted=True
                audit["warnings"].append("Citation-needed screening interrupted: "+str(exc))
            if not needed:
                audit["claims"].append(ClaimResult(sentence_id=s.id,sentence=s.text,citation_ids=[],citation_needed=False,citation_reason=reason,label="not_assessed",atoms=[],limitations=["Not classified as requiring external support; this is a screening decision, not a verification."]).model_dump())
                processed[s.id]=None; continue
        attached=list({source.id:source for ref in s.citation_ids for source in byref.get(ref,[])}.values())
        accessible=[x for x in attached if x.text.strip()]
        missing=[ref for ref in s.citation_ids if not any(x.text.strip() for x in byref.get(ref,[]))]
        for ref in s.citation_ids:
            if ref not in refs:
                issue("CIT010","Citation marker has no bibliography entry",f"[{ref}] is present in the text but no corresponding numeric reference was parsed.",s,ref_ids=[ref])
        if missing:
            issue("CIT009","Source text unavailable",f"No inspectable source text for citation(s) {', '.join('['+x+']' for x in missing)}. Upload or map the reference document; this is not an unsupported-citation verdict.",s,ref_ids=missing,severity="info")
        evidence=retrieval.retrieve(strip_citations(s.text),accessible,options.top_k)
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
            audit["warnings"].append("Live assessment interrupted: "+str(exc))
        label=aggregate(vv)
        if missing: limits.append("Some citation markers lack source text; the citation group was only partially inspectable.")
        result=ClaimResult(sentence_id=s.id,sentence=s.text,citation_ids=s.citation_ids,citation_needed=needed,citation_reason=reason,label=label,atoms=vv,evidence=evidence,source_ids=[x.id for x in accessible],unassessed_citation_ids=missing,limitations=limits)
        audit["claims"].append(result.model_dump()); processed[s.id]=result
        if not s.citation_ids:
            issue("CIT001","Citation may be needed",reason,s)
        elif label=="partial":
            item=issue("CIT003","Citation supports only part of the statement","Review the atomic assertions and evidence. Unverified clauses may need qualification or another source.",s,source_ids=result.source_ids)
            supported=[v for v in vv if v.label=="supported"]
            # Deterministic repair keeps supported atomic statements; live-generated rewrites are on-demand.
            if supported and len(supported)<len(vv):
                revised=". ".join(v.claim.rstrip(".") for v in supported)+"."
                revised=add_marker(revised,", ".join(s.citation_ids))
                add_repair(item,"replace_text","Keep only the supported assertions; review meaning before accepting.",[patch(s,revised)],result.source_ids)
        elif label=="contradicted":
            issue("CIT004","Evidence may contradict the statement","Inspect the exact evidence, entities and conditions. No factual correction is automatically applied.",s,source_ids=result.source_ids,severity="high")
        elif label=="insufficient":
            issue("CIT002","Support not established in inspected evidence","The retrieved evidence did not establish this statement. This can reflect retrieval failure, source access limits, or a real support gap.",s,source_ids=result.source_ids)
    # Local placement study: only already-cited references in the same paragraph.
    alternatives={}
    if options.detect_placement and not halted:
        progress(len(sentences),len(sentences),"Checking local citation placement")
        for s in sentences:
            result=processed.get(s.id)
            if not result or not s.citation_ids or result.label in {"supported","error"}: continue
            nearby={ref for other in sentences if other.paragraph==s.paragraph for ref in other.citation_ids}-set(s.citation_ids)
            for ref in sorted(nearby)[:3]:
                candidates=[x for x in byref.get(ref,[]) if x.text.strip()]
                if not candidates: continue
                ev=retrieval.retrieve(strip_citations(s.text),candidates,options.top_k)
                try: verdict=engine.verify(strip_citations(s.text),ev,direct=True)
                except (LLMError,ValidationError) as exc:
                    audit["warnings"].append("Placement checks incomplete: "+str(exc)); halted=True; break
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
    audit["placement_evidence"]=alternatives
    assessable=[r for r in audit["claims"] if r["citation_ids"]]
    audit["summary"]={"parsed_sentences":len(document.sentences),"screened_sentences":len(sentences),"not_processed_sentences":max(0,len(document.sentences)-len(sentences)),"citation_occurrences":sum(len(s.citation_ids) for s in document.sentences),"parsed_references":len(document.references),"cited_statements_assessed":sum(r["label"] not in {"not_assessed","error"} for r in assessable),"supported":sum(r["label"]=="supported" for r in assessable),"partial":sum(r["label"]=="partial" for r in assessable),"contradicted":sum(r["label"]=="contradicted" for r in assessable),"insufficient":sum(r["label"]=="insufficient" for r in assessable),"not_assessed":sum(r["label"] in {"not_assessed","error"} for r in assessable),"missing_citation_suggestions":sum(x["code"]=="CIT001" for x in audit["issues"]),"issues":len(audit["issues"])}
    audit["usage"]=store.usage(run_id)
    audit["status"]="partial" if halted or audit["summary"]["not_processed_sentences"] else "completed"
    audit["completed"]=now()
    return audit


def recommend(audit: dict,project: dict,sentence_id: str,source_ids: list[str],max_candidates: int,settings: Settings,store: Store) -> list[dict]:
    sentence=next((Sentence.model_validate(s) for s in audit["document"]["sentences"] if s["id"]==sentence_id),None)
    if not sentence: raise ValueError("Sentence not found in this audit.")
    sources=[Source.model_validate(s) for s in project["sources"]]
    retriever=make_retriever(); options=AuditOptions.model_validate(audit["options"])
    engine=make_engine(options,settings,store,audit["id"])
    if source_ids:
        candidates=[s for s in sources if s.id in source_ids][:max_candidates]
    else:
        candidates=[Source.model_validate(x["source"]) for x in retriever.rank_sources(strip_citations(sentence.text),sources,max_candidates)]
    results=[]
    for source in candidates:
        audit["sources"][source.id]=source.model_dump()
        ev=retriever.retrieve(strip_citations(sentence.text),[source],options.top_k)
        try: verdict=engine.verify(strip_citations(sentence.text),ev,direct=True)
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
    audit["usage"]=store.usage(audit["id"])
    return results


def propose_rewrite(audit: dict,sentence_id: str,settings: Settings,store: Store) -> Repair:
    options=AuditOptions.model_validate(audit["options"]); engine=make_engine(options,settings,store,audit["id"])
    s=Sentence.model_validate(next(x for x in audit["document"]["sentences"] if x["id"]==sentence_id))
    result=ClaimResult.model_validate(next(x for x in audit["claims"] if x["sentence_id"]==sentence_id))
    proposal=engine.repair_text(s.text,result.atoms)
    if not proposal: raise ValueError("No supported content was available for a conservative rewrite. Use a manual revision.")
    # Re-check generated wording. Do not offer an evidence-grounded repair without a supported verdict.
    checked=engine.verify(proposal,result.evidence,direct=True)
    if checked.label!="supported" or not checked.quotes:
        raise ValueError("Proposed wording did not pass the evidence gate. Review or revise manually.")
    if s.citation_ids: proposal=add_marker(proposal,", ".join(s.citation_ids))
    return Repair(id=uid("repair"),issue_id="author_requested",sentence_id=s.id,kind="replace_text",description="Conservative rewrite, re-verified against the same evidence; author review required.",patches=[patch(s,proposal)],evidence_source_ids=result.source_ids)
