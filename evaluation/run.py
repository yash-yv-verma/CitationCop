"""Evaluate fixed claim/evidence examples; no retrieval differences confound methods."""
from __future__ import annotations
import argparse,json,time,hashlib
from pathlib import Path
from .common import Example,load_rows,write_rows,config_hashes
from citationcop.config import Settings
from citationcop.storage import Store,uid,now
from citationcop.models import Evidence,AuditOptions,Verdict
from citationcop.components import make_engine
from citationcop.services.verification import aggregate
from citationcop.services.agents import support_score


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',required=True);p.add_argument('--output',required=True)
    p.add_argument('--engine',choices=['heuristic','live'],default='heuristic')
    p.add_argument('--provider',default='',help='Named .env profile such as gemini, openai or anthropic; empty uses LLM_*')
    p.add_argument('--method',choices=['direct','atomic','direct_review'],default='direct')
    p.add_argument('--limit',type=int,default=5,help='Start with 5-10; use 0 only after a cost pilot')
    p.add_argument('--max-calls',type=int,default=60);p.add_argument('--consent-live',action='store_true')
    p.add_argument('--sleep',type=float,default=0.0,help='Seconds to wait between examples (rate-limit pacing)')
    p.add_argument('--allow-test',action='store_true');p.add_argument('--frozen-config')
    args=p.parse_args();rows=[Example.model_validate(r) for r in load_rows(args.data)]
    if any(r.split=='test' for r in rows):
        if not args.allow_test or not args.frozen_config:raise SystemExit('Test rows require --allow-test and --frozen-config; tune on train/dev only.')
        frozen=json.loads(Path(args.frozen_config).read_text())
        if frozen['hashes']!=config_hashes():raise SystemExit('Code/prompts changed since freeze. Do not silently tune against test data.')
    if args.limit:rows=rows[:args.limit]
    if not rows:raise SystemExit('No evaluation examples found')
    settings=Settings();store=Store(settings.data_dir);run_id=uid('eval')
    opts=AuditOptions(engine=args.engine,provider=args.provider,method=args.method,max_calls=args.max_calls,consent_live=args.consent_live)
    engine=make_engine(opts,settings,store,run_id);predictions=[]
    out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists():raise SystemExit('Refusing to overwrite predictions. Use a new path.')
    for i,row in enumerate(rows):
        if i and args.sleep:time.sleep(args.sleep)
        start=time.perf_counter();verdicts=[]
        ev=[Evidence(id=e.get('id',f'{row.id}_e{i}'),source_id=e['source_id'],text=e['text'],start=e.get('start',0),end=e.get('start',0)+len(e['text']),scope=e.get('scope','abstract')) for i,e in enumerate(row.evidence)]
        try:
            atoms=engine.decompose(row.claim,row.context,8) if args.method=='atomic' else [row.claim]
            for atom in atoms:verdicts.append(engine.verify(atom,ev,direct=args.method!='atomic',review=args.method=='direct_review'))
        except Exception as exc:
            verdicts.append(Verdict(claim=row.claim,label='error',reason=f'{type(exc).__name__}: {exc}',engine=args.engine))
        predictions.append({'id':row.id,'group_id':row.group_id or '|'.join(sorted(row.source_paper_ids)),'source_paper_ids':row.source_paper_ids,'split':row.split,'gold':row.label,'prediction':aggregate(verdicts),'support_score':support_score(verdicts),'latency_seconds':time.perf_counter()-start,'verdicts':[v.model_dump() for v in verdicts]})
        write_rows(out,predictions)
        print(f"{i+1}/{len(rows)}",row.id,predictions[-1]['prediction'],flush=True)
    usage=store.usage(run_id)
    metadata={'run_id':run_id,'created':now(),'engine':args.engine,'provider':args.provider,'method':args.method,'model':settings.for_provider(args.provider).llm_model if args.engine=='live' else 'literal-screen-v1','input_sha256':hashlib.sha256(Path(args.data).read_bytes()).hexdigest(),'hashes':config_hashes(),'examples':len(predictions),'usage':usage,'cost_usd':sum(x['cost'] for x in usage),'warning':'Offline / synthetic fixture outputs are software checks, not research findings.'}
    out.with_suffix('.meta.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    print(json.dumps({'examples':len(predictions),'cost_usd':metadata['cost_usd'],'calls':len(usage),'errors':sum(p['prediction']=='error' for p in predictions)},indent=2),flush=True)
if __name__=='__main__':main()
