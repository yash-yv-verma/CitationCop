"""Fixed-label macro F1, false acceptance and clustered/paired bootstrap intervals."""
from __future__ import annotations
import argparse,json,random
from collections import defaultdict
from pathlib import Path
from .common import load_rows,LABELS


def metrics(rows: list[dict],labels: list[str]=LABELS) -> dict:
    f1s=[];details={}
    for label in labels:
        tp=sum(r['gold']==label and r['prediction']==label for r in rows)
        fp=sum(r['gold']!=label and r['prediction']==label for r in rows)
        fn=sum(r['gold']==label and r['prediction']!=label for r in rows)
        f1=2*tp/(2*tp+fp+fn) if (2*tp+fp+fn) else 0.0
        f1s.append(f1);details[label]={'f1':f1,'n':sum(r['gold']==label for r in rows)}
    negatives=[r for r in rows if r['gold']!='supported']
    return {'macro_f1':sum(f1s)/len(labels),'false_acceptance':sum(r['prediction']=='supported' for r in negatives)/len(negatives) if negatives else None,'coverage':sum(r['prediction'] in labels for r in rows)/len(rows) if rows else 0,'n':len(rows),'per_class':details}


def percentile(values: list[float],q: float) -> float:
    x=sorted(values);i=(len(x)-1)*q;lo=int(i);hi=min(lo+1,len(x)-1);return x[lo]+(x[hi]-x[lo])*(i-lo)


def bootstrap(rows: list[dict],n: int=2000,seed: int=42,other: list[dict] | None=None,labels: list[str]=LABELS) -> dict:
    groups=defaultdict(list)
    for row in rows:groups[row['group_id']].append(row)
    keys=sorted(groups)
    if len(keys)<2:return {'warning':'At least two independent source groups are required for a bootstrap interval.'}
    alternate={r['id']:r for r in other} if other is not None else None
    if alternate is not None:
        if set(alternate)!={r['id'] for r in rows}:raise ValueError('Paired comparisons require exactly matching example IDs')
        if any((alternate[r['id']]['gold'],alternate[r['id']]['group_id'])!=(r['gold'],r['group_id']) for r in rows):raise ValueError('Paired gold labels and group assignments differ')
    rng=random.Random(seed);samples={'macro_f1':[],'false_acceptance':[]};delta=[]
    for _ in range(n):
        sample=[r for _ in keys for r in groups[rng.choice(keys)]]
        result=metrics(sample,labels)
        for k in samples:
            if result[k] is not None:samples[k].append(result[k])
        if alternate is not None:delta.append(metrics([alternate[r['id']] for r in sample],labels)['macro_f1']-result['macro_f1'])
    out={'groups':len(keys),'resamples':n,'seed':seed,'unit':'connected source-paper group','ci_95':{k:[percentile(v,.025),percentile(v,.975)] if v else None for k,v in samples.items()}}
    if delta:out['paired_delta_macro_f1_other_minus_primary']={'point':metrics(other,labels)['macro_f1']-metrics(rows,labels)['macro_f1'],'ci_95':[percentile(delta,.025),percentile(delta,.975)]}
    if len(keys)<10:out['warning']='Very few independent groups; intervals may be unstable. Do not overinterpret.'
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--predictions',required=True);p.add_argument('--compare');p.add_argument('--output',required=True);p.add_argument('--bootstrap',type=int,default=2000);p.add_argument('--seed',type=int,default=42);p.add_argument('--labels',default=','.join(LABELS),help='Comma-separated preregistered label set; SciFact usually uses supported,contradicted,insufficient');a=p.parse_args()
    rows=load_rows(a.predictions);other=load_rows(a.compare) if a.compare else None
    labels=a.labels.split(',')
    if not labels or any(x not in LABELS for x in labels) or len(set(labels))!=len(labels):raise SystemExit('Invalid label set')
    if any(r['gold'] not in labels for r in rows):raise SystemExit('Gold labels outside the configured label set')
    if not rows:raise SystemExit('No predictions')
    if a.bootstrap<100:raise SystemExit('Use at least 100 bootstrap draws; 2000 or more is recommended.')
    report={'point_estimates':metrics(rows,labels),'bootstrap':bootstrap(rows,a.bootstrap,a.seed,other,labels),'labels':labels,'warning':'Absent classes receive F1=0 under the explicitly configured label convention. Adapt and preregister the label set for a three-label benchmark; do not compare incompatible macro averages.'}
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
