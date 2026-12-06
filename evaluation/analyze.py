"""Compare prediction files from evaluation.run as preregistered in docs/experiment_plan.md.
Reports label metrics, the partial->insufficient secondary mapping, binary acceptance, support-score
ranking quality (AUROC) and a reliability table, plus a paired grouped bootstrap against --primary.
"""
from __future__ import annotations
import argparse,json
from pathlib import Path
from .common import load_rows
from .metrics import metrics,bootstrap


def remap(rows: list[dict]) -> list[dict]:
    return [{**r,'prediction':'insufficient' if r['prediction']=='partial' else r['prediction']} for r in rows]


def binary(rows: list[dict]) -> dict:
    tp=sum(r['gold']=='supported' and r['prediction']=='supported' for r in rows)
    fp=sum(r['gold']!='supported' and r['prediction']=='supported' for r in rows)
    fn=sum(r['gold']=='supported' and r['prediction']!='supported' for r in rows)
    p=tp/(tp+fp) if tp+fp else 0.0;rc=tp/(tp+fn) if tp+fn else 0.0
    return {'precision':p,'recall':rc,'f1':2*p*rc/(p+rc) if p+rc else 0.0}


def score_of(row: dict) -> float:
    # Unassessed/error rows count as zero support so abstention cannot inflate ranking quality.
    return row.get('support_score') if row.get('support_score') is not None else 0.0


def auroc(rows: list[dict]) -> float | None:
    pos=[score_of(r) for r in rows if r['gold']=='supported'];neg=[score_of(r) for r in rows if r['gold']!='supported']
    if not pos or not neg:return None
    return sum((p>n)+.5*(p==n) for p in pos for n in neg)/(len(pos)*len(neg))


def reliability(rows: list[dict],edges=(0,.25,.5,.75,1.0001)) -> list[dict]:
    out=[]
    for lo,hi in zip(edges,edges[1:]):
        b=[r for r in rows if lo<=score_of(r)<hi]
        out.append({'score_range':[lo,min(hi,1.0)],'n':len(b),'gold_supported_rate':sum(r['gold']=='supported' for r in b)/len(b) if b else None})
    return out


def summarize(rows: list[dict],labels: list[str],meta: dict | None) -> dict:
    atoms=[len(r['verdicts']) for r in rows]
    out={'n':len(rows),'primary':metrics(rows,labels),'partial_as_insufficient':metrics(remap(rows),labels),'binary_acceptance':binary(rows),
         'support_score_auroc':auroc(rows),'reliability':reliability(rows),'errors':sum(r['prediction']=='error' for r in rows),
         'partial_predictions':sum(r['prediction']=='partial' for r in rows),'mean_assessments_per_claim':sum(atoms)/len(atoms),
         'single_assessment_rate':sum(a==1 for a in atoms)/len(atoms),'mean_latency_seconds':sum(r['latency_seconds'] for r in rows)/len(rows)}
    if meta:out.update(model=meta.get('model'),provider=meta.get('provider'),calls=len(meta.get('usage',[])),cost_usd=meta.get('cost_usd'))
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',action='append',required=True,help='name=path/to/predictions.jsonl; repeat per method')
    p.add_argument('--primary',default='direct',help='Run name used as the bootstrap reference')
    p.add_argument('--labels',default='supported,contradicted,insufficient')
    p.add_argument('--bootstrap',type=int,default=2000);p.add_argument('--seed',type=int,default=42)
    p.add_argument('--output',required=True);a=p.parse_args()
    labels=a.labels.split(',');runs={}
    for spec in a.run:
        name,_,path=spec.partition('=')
        if not path:raise SystemExit('Use --run name=path')
        runs[name]=(load_rows(path),Path(path).with_suffix('.meta.json'))
    ids={n:{r['id'] for r in rows} for n,(rows,_) in runs.items()}
    if len({frozenset(x) for x in ids.values()})!=1:raise SystemExit('All runs must cover exactly the same example IDs.')
    report={'labels':labels,'methods':{}}
    for name,(rows,meta_path) in runs.items():
        meta=json.loads(meta_path.read_text()) if meta_path.exists() else None
        report['methods'][name]=summarize(rows,labels,meta)
    if len(runs)>1:
        by_id={n:{r['id']:r for r in rows} for n,(rows,_) in runs.items()}
        order=sorted(next(iter(ids.values())))
        ensemble=[{**by_id[next(iter(runs))][i],'support_score':sum(score_of(by_id[n][i]) for n in runs)/len(runs)} for i in order]
        report['ensemble_support_score']={'members':list(runs),'auroc':auroc(ensemble),'reliability':reliability(ensemble)}
    if a.primary in runs:
        primary=runs[a.primary][0]
        report['paired_vs_'+a.primary]={n:bootstrap(primary,a.bootstrap,a.seed,rows,labels) for n,(rows,_) in runs.items() if n!=a.primary}
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
