import pytest
from citationcop.models import Source,Evidence,Verdict
from citationcop.services.retrieval import BM25Retriever,passages
from citationcop.services.verification import HeuristicEngine,aggregate,VerifyOutput,validate_quotes,LLMEngine

@pytest.fixture
def engine():return HeuristicEngine()

def ev(text):return Evidence(id='e1',source_id='src',text=text,start=20,end=20+len(text),scope='excerpt')

def test_exact_support(engine):
    v=engine.verify('AtlasNet improves accuracy',[ev('AtlasNet improves accuracy.')]);assert v.label=='supported';assert v.quotes[0].start==20

def test_negation_not_accidentally_supported(engine):
    assert engine.verify('AtlasNet improves accuracy',[ev('It is not established that AtlasNet improves accuracy.')]).label=='insufficient'

def test_topical_similarity_not_support(engine):
    assert engine.verify('AtlasNet improves accuracy',[ev('AtlasNet may change accuracy on a different benchmark.')]).label=='insufficient'

def test_number_mismatch(engine):assert engine.verify('Model A achieves 96% accuracy',[ev('Model A achieves 91% accuracy.')]).label=='contradicted'

def test_no_source_not_assessed(engine):assert engine.verify('A',[ ]).label=='not_assessed'

def test_decomposition(engine):assert engine.decompose('AtlasNet improves accuracy and reduces latency [1].')==['AtlasNet improves accuracy','AtlasNet reduces latency']

def test_no_noun_list_split(engine):assert len(engine.decompose('Models A and B improve accuracy.'))==1

def test_max_atoms_does_not_drop_assertions(engine):assert len(engine.decompose('A improves accuracy and reduces latency.',max_atoms=1))==1

def test_own_work_not_missing_cite(engine):assert not engine.citation_needed('We evaluate a new model on our data.','Methods')[0]

def test_missing_citation_cue(engine):assert engine.citation_needed('BeaconNet improves calibration.','Introduction')[0]

def test_partial_aggregation():assert aggregate([Verdict(claim='A',label='supported',reason=''),Verdict(claim='B',label='insufficient',reason='')])=='partial'

def test_quote_validation():
    raw=VerifyOutput(label='supported',reason='x',quotes=[{'evidence_id':'e1','text':'Invented quote'}]);quotes,warnings=validate_quotes(raw,[ev('A true passage.')]);assert not quotes and warnings

def test_quote_substring_exact():
    raw=VerifyOutput(label='supported',reason='x',quotes=[{'evidence_id':'e1','text':'true passage'}]);quotes,_=validate_quotes(raw,[ev('A true passage.')]);assert quotes[0].start==22
    from citationcop.services.verification import normalize_verify_payload
    raw=VerifyOutput.model_validate(normalize_verify_payload({'label':'supported','reason':'x','quotes':[{'id':'e1','text':'true passage'}],'limitations':[]}))
    quotes,_=validate_quotes(raw,[ev('A true passage.')]);assert quotes and quotes[0].evidence_id=='e1'
    raw=VerifyOutput.model_validate(normalize_verify_payload({'label':'supported','reason':'x','quotes':[{'id':'e1','evidence_id':'e1','text':'true passage'}],'limitations':[]}))
    assert raw.quotes[0].evidence_id=='e1'

def test_bm25_offsets():
    s=Source(id='s',title='T',text=('Alpha changes temperature. Beta improves accuracy. '*100),scope='full_text')
    retrieved=BM25Retriever().retrieve('Beta accuracy',[s],3)
    assert len(retrieved)==3
    for e in retrieved:assert s.text[e.start:e.end]==e.text

def test_metadata_only_not_evidence():assert BM25Retriever().retrieve('hello',[Source(id='s',title='Hello world',scope='metadata_only')])==[]

class FakeClient:
    def __init__(self,output):self.output=output
    def ask(self,*args):return self.output

def test_live_invalid_quote_downgraded():
    e=LLMEngine(FakeClient({'label':'supported','reason':'claim','quotes':[{'evidence_id':'e1','text':'invented words'}],'limitations':[]}))
    assert e.verify('X',[ev('Real evidence.')]).label=='insufficient'

def test_decomposition_lost_number_falls_back():
    e=LLMEngine(FakeClient({'atoms':['Model A improves accuracy.']}))
    assert e.decompose('Model A achieves 91% accuracy.')==['Model A achieves 91% accuracy']


def test_errors_do_not_become_partial_support():
    from citationcop.models import Verdict
    from citationcop.services.verification import aggregate
    values=[Verdict(claim='a',label='supported',reason='match'),Verdict(claim='b',label='error',reason='provider failure')]
    assert aggregate(values)=='error'
    values[1].label='not_assessed'
    assert aggregate(values)=='not_assessed'
