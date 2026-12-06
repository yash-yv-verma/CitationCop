import pytest
from evaluation.split import source_disjoint_split,assert_disjoint
from evaluation.metrics import metrics,bootstrap

def example(id,papers):return {'id':id,'source_paper_ids':papers,'claim':'C','label':'supported','evidence':[],'provenance':'test fixture'}

def test_connected_papers_stay_together():
    rows=[example('a',['p1']),example('b',['p1','p2']),example('c',['p2']),example('d',['p3']),example('e',['p4']),example('f',['p5'])]
    split=source_disjoint_split(rows);assert len({r['split'] for r in split if r['id'] in {'a','b','c'}})==1
    assert len({r['group_id'] for r in split if r['id'] in {'a','b','c'}})==1

def test_overlap_rejected():
    with pytest.raises(ValueError,match='leakage'):assert_disjoint([{'source_paper_ids':['p'],'split':'train'},{'source_paper_ids':['p'],'split':'test'}])

def test_abstentions_count_against_f1():
    rows=[{'gold':x,'prediction':x} for x in ['supported','partial','contradicted','insufficient']]
    assert metrics(rows)['macro_f1']==1
    rows[0]['prediction']='not_assessed';assert metrics(rows)['macro_f1']<1 and metrics(rows)['coverage']==.75

def test_paired_bootstrap():
    rows=[{'id':str(i),'group_id':str(i),'gold':x,'prediction':x} for i,x in enumerate(['supported','partial','contradicted','insufficient'])]
    result=bootstrap(rows,100,other=rows);assert result['paired_delta_macro_f1_other_minus_primary']['ci_95']==[0.0,0.0]


def test_same_claim_lineage_cannot_cross_source_splits():
    rows=[example(str(i),[f'p{i}']) for i in range(6)]
    rows[0]['lineage_id']=rows[1]['lineage_id']='same_original_claim'
    data=source_disjoint_split(rows)
    assert len({r['split'] for r in data if r['lineage_id']=='same_original_claim'})==1
    assert len({r['group_id'] for r in data if r['lineage_id']=='same_original_claim'})==1

def test_scifact_repeated_cited_doc_yields_one_pair(tmp_path,monkeypatch):
    import json,sys
    from evaluation import prepare_scifact
    from evaluation.common import load_rows
    (tmp_path/'claims.jsonl').write_text(json.dumps({'id':1,'claim':'C','evidence':{},'cited_doc_ids':[7,7]})+'\n')
    (tmp_path/'corpus.jsonl').write_text(json.dumps({'doc_id':7,'abstract':['A.']})+'\n')
    monkeypatch.setattr(sys,'argv',['x','--claims',str(tmp_path/'claims.jsonl'),'--corpus',str(tmp_path/'corpus.jsonl'),'--output',str(tmp_path/'out.jsonl'),'--confirm-labelled'])
    prepare_scifact.main();assert [r['id'] for r in load_rows(tmp_path/'out.jsonl')]==['scifact_1_7']

def test_support_score_ranking_and_partial_remap():
    from evaluation.analyze import auroc,remap,reliability
    rows=[{'gold':'supported','prediction':'supported','support_score':1.0},{'gold':'insufficient','prediction':'partial','support_score':.5},{'gold':'contradicted','prediction':'error','support_score':None}]
    assert auroc(rows)==1.0 and remap(rows)[1]['prediction']=='insufficient'
    assert [b['n'] for b in reliability(rows)]==[1,0,1,1]

def test_explicit_lineage_leakage_rejected():
    with pytest.raises(ValueError,match='lineage leakage'):
        assert_disjoint([{'source_paper_ids':['p1'],'lineage_id':'same','split':'train'},{'source_paper_ids':['p2'],'lineage_id':'same','split':'test'}])
