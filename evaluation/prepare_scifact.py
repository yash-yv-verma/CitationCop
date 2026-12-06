"""Convert a labelled SciFact train/dev file plus corpus to fixed-abstract examples.
Download data under its own terms. Do not pass hidden-label test data or infer gold labels.
"""
import argparse,json
from .common import load_rows,write_rows


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--claims',required=True);p.add_argument('--corpus',required=True);p.add_argument('--output',required=True);p.add_argument('--confirm-labelled',action='store_true');a=p.parse_args()
    if not a.confirm_labelled:raise SystemExit('Explicit --confirm-labelled is required. Hidden test labels must never be guessed.')
    corpus={str(d['doc_id']):d for d in [json.loads(x) for x in open(a.corpus,encoding='utf-8') if x.strip()]};out=[]
    claims=[json.loads(x) for x in open(a.claims,encoding='utf-8') if x.strip()]
    for claim in claims:
        if 'evidence' not in claim:raise ValueError('No evidence label field; this may be an unlabelled test file')
        annotated=claim['evidence'];ids=list(annotated) if annotated else list(dict.fromkeys(str(x) for x in claim.get('cited_doc_ids',[])))
        for sid in ids:
            if sid not in corpus:continue
            annotations=annotated.get(sid,[]);labels={x['label'] for x in annotations}
            if len(labels)>1:continue
            label={'SUPPORT':'supported','CONTRADICT':'contradicted'}.get(next(iter(labels),''),'insufficient')
            text=' '.join(corpus[sid]['abstract'])
            out.append({'id':f"scifact_{claim['id']}_{sid}",'group_id':sid,'lineage_id':f"scifact_{claim['id']}",'source_paper_ids':[sid],'claim':claim['claim'],'label':label,'split':'dev','provenance':'SciFact labelled input; one claim/abstract pair, not document retrieval. Re-split before tuning.','evidence':[{'source_id':sid,'text':text,'scope':'abstract'}]})
    write_rows(a.output,out);print(f'Wrote {len(out)} fixed-evidence examples. This adapter does not create partial-support labels.')
if __name__=='__main__':main()
