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

def test_explicit_lineage_leakage_rejected():
    with pytest.raises(ValueError,match='lineage leakage'):
        assert_disjoint([{'source_paper_ids':['p1'],'lineage_id':'same','split':'train'},{'source_paper_ids':['p2'],'lineage_id':'same','split':'test'}])
