"""Integrated citation audit: ParseAgent -> CheckAgent -> SuggestAgent over one shared evidence verifier."""
from __future__ import annotations
from typing import Callable
from ..config import Settings
from ..storage import Store,now,digest
from ..models import AuditOptions,Repair
from ..components import make_engine,make_retriever
from .agents import ParseAgent,CheckAgent,SuggestAgent


def audit_project(project: dict,options: AuditOptions,settings: Settings,store: Store,run_id: str,progress: Callable=lambda *x:None) -> dict:
    engine=make_engine(options,settings,store,run_id); retrieval=make_retriever()
    parsed=ParseAgent().run(project,options,settings.max_sentences)
    document=parsed.document
    audit={"id":run_id,"project_id":project["id"],"created":now(),"schema_version":"1.0","status":"completed","options":options.model_dump(),"document_hash":digest(document.text),"source_hash":digest(project["sources"]),"document":document.model_dump(),"sources":{s.id:s.model_dump() for s in parsed.sources},"claims":[],"issues":[],"repairs":[],"warnings":list(document.warnings),"is_demo":project.get("is_demo",False),"model":settings.for_provider(options.provider).llm_model if options.engine=="live" else "literal-screen-v1","versions":{"pipeline":"1.1","engine":engine.VERSION,"retrieval":retrieval.VERSION}}
    if options.engine=="heuristic": audit["warnings"].append("OFFLINE HEURISTIC SCREENING: exact-match rules, not LLM semantic verification. No academic accuracy claim is supported by demo outcomes.")
    if audit["is_demo"]: audit["warnings"].append("SYNTHETIC DEMONSTRATION: all AtlasNet/BeaconNet sources are invented fixtures, not scholarly publications.")
    audit["warnings"]+=parsed.warnings
    checked=CheckAgent(engine,retrieval,options).run(parsed,progress)
    audit["warnings"]+=checked.warnings
    audit["claims"]=[c.model_dump() for c in checked.claims]
    audit["citations"]=[c.model_dump() for c in checked.citations.values()]
    suggested=SuggestAgent(engine,retrieval,options).run(parsed,checked,progress)
    audit["warnings"]+=suggested.warnings
    audit["issues"]=suggested.issues; audit["repairs"]=suggested.repairs
    audit["placement_evidence"]=suggested.placement_evidence
    assessable=[r for r in audit["claims"] if r["citation_ids"]]
    audit["summary"]={"parsed_sentences":len(document.sentences),"screened_sentences":len(parsed.sentences),"not_processed_sentences":max(0,len(document.sentences)-len(parsed.sentences)),"citation_occurrences":sum(len(s.citation_ids) for s in document.sentences),"parsed_references":len(document.references),"cited_statements_assessed":sum(r["label"] not in {"not_assessed","error"} for r in assessable),"supported":sum(r["label"]=="supported" for r in assessable),"partial":sum(r["label"]=="partial" for r in assessable),"contradicted":sum(r["label"]=="contradicted" for r in assessable),"insufficient":sum(r["label"]=="insufficient" for r in assessable),"not_assessed":sum(r["label"] in {"not_assessed","error"} for r in assessable),"missing_citation_suggestions":sum(x["code"]=="CIT001" for x in audit["issues"]),"unnecessary_citation_flags":sum(x["code"]=="CIT011" for x in audit["issues"]),"issues":len(audit["issues"])}
    audit["analysis"]=SuggestAgent.analyze(audit)
    audit["usage"]=store.usage(run_id)
    audit["status"]="partial" if suggested.halted or audit["summary"]["not_processed_sentences"] else "completed"
    audit["completed"]=now()
    return audit


def recommend(audit: dict,project: dict,sentence_id: str,source_ids: list[str],max_candidates: int,settings: Settings,store: Store) -> list[dict]:
    options=AuditOptions.model_validate(audit["options"])
    agent=SuggestAgent(make_engine(options,settings,store,audit["id"]),make_retriever(),options)
    results=agent.recommend(audit,project,sentence_id,source_ids,max_candidates)
    audit["usage"]=store.usage(audit["id"])
    return results


def propose_rewrite(audit: dict,sentence_id: str,settings: Settings,store: Store) -> Repair:
    options=AuditOptions.model_validate(audit["options"])
    return SuggestAgent(make_engine(options,settings,store,audit["id"]),make_retriever(),options).rewrite(audit,sentence_id)
