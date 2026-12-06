"""Single-user local web app. Run through python -m citationcop; not public hosting."""
from __future__ import annotations
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse
from fastapi import FastAPI,HTTPException,UploadFile,File,Form,Request
from fastapi.responses import FileResponse,JSONResponse,Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel,Field,ValidationError
from .config import Settings
from .models import CreateProject,SourceInput,Source,AuditOptions,SearchRequest,RecommendRequest,DecisionRequest,CustomRepairRequest,Repair
from .storage import Store,uid,now,digest
from .components import make_parser,make_retriever
from .services.parsing import extract_file,normalize_doi
from .services.pipeline import audit_project,recommend,propose_rewrite
from .services.repairs import validate_accept,apply_accepted
from .services.exports import export_bundle,report_pdf,report_markdown,bibtex,manuscript_docx
from .services.scholarly import ScholarClient,ScholarError
from .services.llm import LLMError
from .demo import demo_project

STATIC=Path(__file__).parent/"static"

class ImportRequest(BaseModel): candidate_id: str
class RefMapRequest(BaseModel): ref_ids: list[str] = Field(default_factory=list,max_length=30)
class RewriteRequest(BaseModel): sentence_id: str
class DOIRequest(BaseModel): doi: str = Field(min_length=5,max_length=300)


def create_app(settings: Settings | None=None) -> FastAPI:
    cfg=settings or Settings(); store=Store(cfg.data_dir); executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix="citationcop")
    active=set(); active_lock=threading.Lock()
    @asynccontextmanager
    async def lifespan(app):
        for job in store.list("job"):
            if job["status"] in {"queued","running"}:
                job.update(status="interrupted",error="Server restarted before this run completed. Rerun the audit."); store.put(job["id"],"job",job,job["project_id"])
        yield
        executor.shutdown(wait=True,cancel_futures=True)
    app=FastAPI(title="CitationCop API",version="1.0.0",lifespan=lifespan)
    app.state.store=store; app.state.settings=cfg
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=cfg.allowed_hosts)

    @app.middleware("http")
    async def local_safety(request: Request,call_next):
        if request.method in {"POST","PUT","PATCH","DELETE"} and request.url.path.startswith("/api/"):
            if request.headers.get("X-CitationCop")!="1":
                return JSONResponse({"detail":"Local API requests require X-CitationCop: 1."},status_code=403)
            origin=request.headers.get("origin")
            if origin and origin != str(request.base_url).rstrip("/"):
                return JSONResponse({"detail":"Cross-origin write requests are disabled."},status_code=403)
        response=await call_next(request)
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Referrer-Policy"]="no-referrer"
        response.headers["X-Frame-Options"]="DENY"
        if request.url.path=="/" or request.url.path.startswith("/static"):
            response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        if request.url.path.startswith("/api/"): response.headers["Cache-Control"]="no-store"
        return response

    def project(id):
        try: return store.get(id,"project")
        except KeyError: raise HTTPException(404,"Project not found")
    def audit(id):
        try: return store.get(id,"audit")
        except KeyError: raise HTTPException(404,"Audit not found or still running")
    def writable(id):
        with active_lock:
            if id in active: raise HTTPException(409,"An audit is using this project. Wait for it to finish before changing inputs.")
        return project(id)
    def save_project(p):
        p["revision"]=p.get("revision",0)+1; store.put(p["id"],"project",p)
    async def read_file(file: UploadFile,max_chars: int):
        data=await file.read(cfg.max_upload_mb*1024*1024+1)
        if len(data)>cfg.max_upload_mb*1024*1024: raise HTTPException(413,f"Upload exceeds {cfg.max_upload_mb} MB")
        try: return extract_file(file.filename or "file.txt",data,max_chars,cfg.max_pdf_pages)
        except ValueError as exc: raise HTTPException(422,str(exc)) from exc

    @app.exception_handler(ValueError)
    async def bad_value(request,exc): return JSONResponse({"detail":str(exc)},status_code=422)
    @app.exception_handler(ScholarError)
    async def bad_scholar(request,exc): return JSONResponse({"detail":str(exc)},status_code=502)
    @app.exception_handler(LLMError)
    async def bad_llm(request,exc): return JSONResponse({"detail":str(exc)},status_code=502)

    @app.get("/api/health")
    def health(): return {"ok":True,"version":"1.0.0"}
    @app.get("/api/config")
    def config(): return cfg.public()
    @app.get("/api/usage")
    def usage():
        records=store.usage()
        return {"calls":len(records),"cost_usd":sum(r["cost"] for r in records),"reserved_or_uncertain_usd":sum(r["reserved"] for r in records),"records":records[:100]}
    @app.get("/api/projects")
    def projects():
        return [{"id":p["id"],"title":p["title"],"created":p["created"],"sources":len(p["sources"]),"is_demo":p.get("is_demo",False),"latest_audit_id":p.get("latest_audit_id")} for p in store.list("project")]
    @app.post("/api/projects",status_code=201)
    def create(payload: CreateProject):
        doc=make_parser().parse(payload.text,payload.title)
        p={"id":uid("project"),"title":payload.title,"created":now(),"document":doc.model_dump(),"sources":[],"is_demo":False,"latest_audit_id":None,"revision":1}
        store.put(p["id"],"project",p); return p
    @app.post("/api/projects/upload",status_code=201)
    async def upload_project(file: UploadFile=File(...),title: str=Form("")):
        text,pages,warnings=await read_file(file,cfg.max_text_chars)
        doc=make_parser().parse(text,title or Path(file.filename or "Manuscript").stem,Path(file.filename or "").suffix)
        doc.warnings+=warnings
        p={"id":uid("project"),"title":doc.title,"created":now(),"document":doc.model_dump(),"sources":[],"is_demo":False,"latest_audit_id":None,"revision":1,"manuscript_pages":pages}
        store.put(p["id"],"project",p); return p
    @app.post("/api/demo",status_code=201)
    def demo():
        p=demo_project(); store.put(p["id"],"project",p); return p
    @app.get("/api/projects/{pid}")
    def get_project(pid: str): return project(pid)
    @app.delete("/api/projects/{pid}")
    def delete_project(pid: str):
        writable(pid); store.delete_project(pid); return {"deleted":True}
    @app.put("/api/projects/{pid}/manuscript")
    def replace_manuscript(pid: str,payload: CreateProject):
        p=writable(pid); doc=make_parser().parse(payload.text,payload.title)
        p.update(title=payload.title,document=doc.model_dump(),latest_audit_id=None); save_project(p); return p

    @app.post("/api/projects/{pid}/sources",status_code=201)
    def add_source(pid: str,payload: SourceInput):
        p=writable(pid)
        if len(p["sources"])>=cfg.max_sources: raise HTTPException(422,"Source limit reached")
        values=payload.model_dump(); values["doi"]=normalize_doi(values["doi"])
        if not values["text"].strip(): values["scope"]="metadata_only"
        s=Source(id=uid("src"),**values); p["sources"].append(s.model_dump()); save_project(p); return s
    @app.post("/api/projects/{pid}/sources/upload",status_code=201)
    async def upload_source(pid: str,file: UploadFile=File(...),title: str=Form(""),ref_ids: str=Form(""),doi: str=Form(""),authors: str=Form(""),year: str=Form("")):
        p=writable(pid)
        if len(p["sources"])>=cfg.max_sources: raise HTTPException(422,"Source limit reached")
        text,pages,warnings=await read_file(file,cfg.max_source_chars)
        try:
            parsed_year=int(year) if year.strip() else None
        except ValueError:
            raise HTTPException(422,"Year must be a whole number")
        if parsed_year is not None and not 1400<=parsed_year<=2200:
            raise HTTPException(422,"Year must be between 1400 and 2200")
        s=Source(id=uid("src"),title=title or Path(file.filename or "Source").stem,text=text,pages=pages,ref_ids=[x.strip().strip("[]") for x in ref_ids.split(",") if x.strip()],doi=normalize_doi(doi),authors=[a.strip() for a in authors.split(";") if a.strip()],year=parsed_year,scope="full_text",origin="uploaded")
        p["sources"].append(s.model_dump()); save_project(p); return {"source":s.model_dump(),"warnings":warnings}
    @app.put("/api/projects/{pid}/sources/{sid}")
    def edit_source(pid: str,sid: str,payload: SourceInput):
        p=writable(pid); existing=next((s for s in p["sources"] if s["id"]==sid),None)
        if not existing: raise HTTPException(404,"Source not found")
        values=payload.model_dump(); values["doi"]=normalize_doi(values["doi"])
        identity_changed=any(values[k]!=existing.get(k) for k in ("title","doi","year","authors"))
        updated=Source.model_validate({**existing,**values,"pages":existing["pages"] if values["text"]==existing["text"] else [],"metadata_verified":existing["metadata_verified"] and not identity_changed})
        p["sources"]=[updated.model_dump() if s["id"]==sid else s for s in p["sources"]]; save_project(p); return updated
    @app.put("/api/projects/{pid}/sources/{sid}/mapping")
    def map_source(pid: str,sid: str,payload: RefMapRequest):
        p=writable(pid); s=next((s for s in p["sources"] if s["id"]==sid),None)
        if not s: raise HTTPException(404,"Source not found")
        s["ref_ids"]=list(dict.fromkeys(x.strip().strip("[]") for x in payload.ref_ids if x.strip())); save_project(p); return s
    @app.delete("/api/projects/{pid}/sources/{sid}")
    def delete_source(pid: str,sid: str):
        p=writable(pid); p["sources"]=[s for s in p["sources"] if s["id"]!=sid]; save_project(p); return {"deleted":True}

    @app.post("/api/projects/{pid}/search")
    def search(pid: str,payload: SearchRequest):
        p=project(pid)
        if payload.provider=="local":
            sources=[Source.model_validate(s) for s in p["sources"] if not payload.year_to or (s.get("year") and s["year"]<=payload.year_to)]
            return {"results":make_retriever().rank_sources(payload.query,sources,payload.limit),"warning":"Retrieval scores are not probabilities of support."}
        if p.get("is_demo"): raise HTTPException(422,"External search is disabled for synthetic demo projects. Create a real project first.")
        found=ScholarClient(cfg,store).search(payload.query,payload.provider,payload.limit,payload.year_to)
        out=[]
        for s in found:
            candidate={"id":uid("candidate"),"project_id":pid,"source":s.model_dump()}; store.put(candidate["id"],"candidate",candidate,pid)
            out.append({"candidate_id":candidate["id"],"source":s.model_dump()})
        return {"results":out,"warning":"Canonical metadata is not claim support. Metadata-only records need uploaded evidence before verification."}
    @app.post("/api/projects/{pid}/resolve-doi")
    def resolve(pid: str,payload: DOIRequest):
        p=project(pid)
        if p.get("is_demo"): raise HTTPException(422,"Demo records cannot be resolved as real publications.")
        s=ScholarClient(cfg,store).resolve_doi(payload.doi)
        candidate={"id":uid("candidate"),"project_id":pid,"source":s.model_dump()}; store.put(candidate["id"],"candidate",candidate,pid)
        return candidate
    @app.post("/api/projects/{pid}/sources/import")
    def import_source(pid: str,payload: ImportRequest):
        p=writable(pid)
        try: candidate=store.get(payload.candidate_id,"candidate")
        except KeyError: raise HTTPException(404,"Discovery candidate not found")
        if candidate["project_id"]!=pid: raise HTTPException(404,"Candidate does not belong to this project")
        s=candidate["source"]
        if not any(x["id"]==s["id"] for x in p["sources"]):
            if len(p["sources"])>=cfg.max_sources: raise HTTPException(422,"Source limit reached")
            p["sources"].append(s); save_project(p)
        return s

    def work(p,options,job):
        def progress(done,total,message):
            job.update(status="running",done=done,total=total,message=message); store.put(job["id"],"job",job,p["id"])
        try:
            result=audit_project(p,options,cfg,store,job["audit_id"],progress)
            store.put(result["id"],"audit",result,p["id"])
            current=project(p["id"]); current["latest_audit_id"]=result["id"]; store.put(current["id"],"project",current)
            job.update(status="completed",message="Audit complete. Review coverage, evidence and limitations.")
        except Exception as exc:
            job.update(status="failed",error=f"{type(exc).__name__}: {str(exc)[:400]}",message="Audit did not complete; no final result was fabricated.")
        finally:
            store.put(job["id"],"job",job,p["id"])
            with active_lock: active.discard(p["id"])
    @app.post("/api/projects/{pid}/audits",status_code=202)
    def launch(pid: str,payload: AuditOptions):
        p=project(pid)
        if payload.engine=="live" and (not payload.consent_live or payload.provider not in {p["id"] for p in cfg.public()["providers"]}):
            raise HTTPException(422,"Configure the live provider and prices, then explicitly consent to sending data.")
        if not p["document"]["sentences"]: raise HTTPException(422,"No sentences were parsed. Inspect extraction first.")
        with active_lock:
            if pid in active: raise HTTPException(409,"This project already has an active audit")
            active.add(pid)
        job={"id":uid("job"),"audit_id":uid("audit"),"project_id":pid,"created":now(),"status":"queued","done":0,"total":0,"message":"Queued on local worker"}
        store.put(job["id"],"job",job,pid); executor.submit(work,p,payload,job)
        return job
    @app.get("/api/jobs/{jid}")
    def job_status(jid: str):
        try: return store.get(jid,"job")
        except KeyError: raise HTTPException(404,"Job not found")
    @app.get("/api/projects/{pid}/audits")
    def list_audits(pid: str):
        project(pid)
        return [{"id":a["id"],"created":a["created"],"options":a["options"],"status":a["status"],"summary":a["summary"]} for a in store.list("audit",pid)]
    @app.get("/api/audits/{aid}")
    def get_audit(aid: str):
        a=audit(aid); p=project(a["project_id"])
        return {**a,"document_stale":a["document_hash"]!=digest(p["document"]["text"]),"sources_changed":a["source_hash"]!=digest(p["sources"])}
    def valid_edit_audit(aid):
        a=audit(aid); p=project(a["project_id"])
        if digest(p["document"]["text"])!=a["document_hash"]: raise HTTPException(409,"Manuscript changed since this run. Create a new audit before editing.")
        return a,p
    @app.post("/api/audits/{aid}/recommendations")
    def recommendations(aid: str,payload: RecommendRequest):
        with store.lock:
            a,p=valid_edit_audit(aid)
            results=recommend(a,p,payload.sentence_id,payload.source_ids,payload.max_candidates,cfg,store)
            store.put(aid,"audit",a,p["id"])
        return {"results":results}
    @app.post("/api/audits/{aid}/rewrites")
    def rewrite(aid: str,payload: RewriteRequest):
        with store.lock:
            a,p=valid_edit_audit(aid)
            try: r=propose_rewrite(a,payload.sentence_id,cfg,store)
            except StopIteration: raise HTTPException(404,"Sentence or claim not found")
            a["repairs"].append(r.model_dump()); a["usage"]=store.usage(aid); store.put(aid,"audit",a,p["id"])
        return r
    @app.post("/api/audits/{aid}/custom-repairs")
    def custom_repair(aid: str,payload: CustomRepairRequest):
        with store.lock:
            a,p=valid_edit_audit(aid); s=next((s for s in a["document"]["sentences"] if s["id"]==payload.sentence_id),None)
            if not s: raise HTTPException(404,"Sentence not found")
            r=Repair(id=uid("repair"),issue_id="manual",sentence_id=s["id"],kind="replace_text",description="Author-written revision. Not automatically verified; rerun verification before submission.",patches=[{"start":s["start"],"end":s["end"],"before":s["text"],"after":payload.replacement}],warning="Manual edit: evidence support has not been reassessed.")
            a["repairs"].append(r.model_dump()); store.put(aid,"audit",a,p["id"])
        return r
    @app.put("/api/audits/{aid}/repairs/{rid}")
    def decide(aid: str,rid: str,payload: DecisionRequest):
        with store.lock:
            a,p=valid_edit_audit(aid); r=next((r for r in a["repairs"] if r["id"]==rid),None)
            if not r: raise HTTPException(404,"Repair not found")
            if payload.status=="accepted":
                try: validate_accept(a,rid)
                except ValueError as exc: raise HTTPException(409,str(exc))
            r["status"]=payload.status; r["decided_at"]=now(); store.put(aid,"audit",a,p["id"])
        return r
    @app.get("/api/audits/{aid}/preview")
    def preview(aid: str):
        a=audit(aid); revised,accepted=apply_accepted(a)
        return {"text":revised,"accepted_repairs":len(accepted),"original":a["document"]["text"]}
    @app.post("/api/audits/{aid}/fork-reviewed",status_code=201)
    def fork_reviewed(aid: str):
        a,p=valid_edit_audit(aid); revised,_=apply_accepted(a)
        doc=make_parser().parse(revised,p["title"]+" - reviewed")
        sources={s["id"]:s for s in p["sources"]}
        for r in a["repairs"]:
            if r["status"]!="accepted": continue
            for addition in r["additions"]:
                s=json.loads(json.dumps(a["sources"][addition["source_id"]])); s["ref_ids"]=list(dict.fromkeys(s["ref_ids"]+[addition["marker"]])); sources[s["id"]]=s
        new={"id":uid("project"),"title":doc.title,"created":now(),"document":doc.model_dump(),"sources":list(sources.values()),"is_demo":p.get("is_demo",False),"latest_audit_id":None,"revision":1,"parent_audit_id":aid}
        store.put(new["id"],"project",new); return new
    @app.get("/api/audits/{aid}/export/{format}")
    def export(aid: str,format: str):
        a=audit(aid)
        if format=="zip": data=export_bundle(a); media="application/zip"; name="CitationCop_review_bundle.zip"
        elif format=="pdf": data=report_pdf(a); media="application/pdf"; name="CitationCop_audit.pdf"
        elif format=="json": data=json.dumps(a,indent=2).encode(); media="application/json"; name="CitationCop_audit.json"
        elif format=="bib": data=bibtex(a).encode(); media="application/x-bibtex"; name="references.bib"
        elif format=="md": data=apply_accepted(a)[0].encode(); media="text/markdown"; name="reviewed_manuscript.md"
        elif format=="docx": data=manuscript_docx(apply_accepted(a)[0]); media="application/vnd.openxmlformats-officedocument.wordprocessingml.document"; name="reviewed_manuscript.docx"
        else: raise HTTPException(404,"Export format not supported")
        return Response(data,media_type=media,headers={"Content-Disposition":f'attachment; filename="{name}"'})
    app.mount("/static",StaticFiles(directory=STATIC),name="static")
    @app.get("/",include_in_schema=False)
    def home(): return FileResponse(STATIC/"index.html")
    return app
