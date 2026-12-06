"""Connected-source split: every example sharing ANY source paper stays together."""
from __future__ import annotations
import argparse,hashlib,json,random
from pathlib import Path
from .common import Example,load_rows,write_rows


def source_disjoint_split(rows: list[dict],seed: int=42) -> list[dict]:
    data=[Example.model_validate(r).model_dump() for r in rows];parent={}
    def find(x):
        parent.setdefault(x,x)
        if parent[x]!=x:parent[x]=find(parent[x])
        return parent[x]
    def union(a,b):parent[find(a)]=find(b)
    for row in data:
        ids=row['source_paper_ids']
        for x in ids:find(x);union(ids[0],x)
    # Variants and multi-source pairs from one original claim stay together too.
    lineages={}
    for row in data:
        lineage=row.get('lineage_id','')
        if lineage:
            if lineage in lineages:union(row['source_paper_ids'][0],lineages[lineage])
            else:lineages[lineage]=row['source_paper_ids'][0]
    groups={}
    for row in data:groups.setdefault(find(row['source_paper_ids'][0]),[]).append(row)
    keys=sorted(groups);random.Random(seed).shuffle(keys)
    if len(keys)<3:raise ValueError('Need at least 3 disconnected source groups for train/dev/test. Shared sources must not be split.')
    n=len(keys);n_test=max(1,round(.2*n));n_dev=max(1,round(.2*n))
    out=[]
    for i,key in enumerate(keys):
        split='test' if i<n_test else 'dev' if i<n_test+n_dev else 'train'
        members=sorted({p for r in groups[key] for p in r['source_paper_ids']})
        gid='papers_'+hashlib.sha256('|'.join(members).encode()).hexdigest()[:12]
        for row in groups[key]:row.update(split=split,group_id=gid);out.append(row)
    assert_disjoint(out);return out


def assert_disjoint(rows: list[dict]):
    assignment={};lineages={}
    for row in rows:
        lineage=row.get('lineage_id','')
        if lineage:
            if lineage in lineages and lineages[lineage]!=row['split']:raise ValueError('Claim-lineage leakage: '+lineage)
            lineages[lineage]=row['split']
        for source in row['source_paper_ids']:
            if source in assignment and assignment[source]!=row['split']:raise ValueError('Source-paper leakage: '+source)
            assignment[source]=row['split']


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',required=True);p.add_argument('--output-dir',required=True);p.add_argument('--seed',type=int,default=42);a=p.parse_args()
    rows=source_disjoint_split(load_rows(a.input),a.seed);root=Path(a.output_dir)
    for split in ['train','dev','test']:write_rows(root/f'{split}.jsonl',[r for r in rows if r['split']==split])
    (root/'split_manifest.json').write_text(json.dumps({'seed':a.seed,'examples':len(rows),'groups':len({r['group_id'] for r in rows}),'counts':{s:sum(r['split']==s for r in rows) for s in ['train','dev','test']},'warning':'Connected-source split; not an official benchmark split. Report this difference.'},indent=2))
if __name__=='__main__':main()
