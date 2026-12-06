import json
import httpx
import pytest
from citationcop.config import Settings
from citationcop.services.llm import JSONClient,LLMError
from citationcop.services.scholarly import ScholarClient,ScholarError,rebuild_abstract

@pytest.fixture
def live_settings(settings):
    settings.llm_enabled=True;settings.llm_base_url='https://api.openai.com/v1';settings.llm_model='mock-model';settings.llm_api_key='test-secret';settings.llm_input_rate=1;settings.llm_output_rate=2
    return settings

def provider_response(request):
    assert request.url.path=='/v1/chat/completions'
    return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':'{"label":"supported"}'}}],'usage':{'prompt_tokens':20,'completion_tokens':10}})

def test_llm_cache_and_ledger(live_settings,store):
    c=JSONClient(live_settings,store,'r',5,transport=httpx.MockTransport(provider_response))
    assert c.ask('JSON',{'x':1})['label']=='supported';c.ask('JSON',{'x':1})
    assert c.cache_hits==1 and len(store.usage())==1
    assert 'test-secret' not in json.dumps(store.usage())

def test_fail_closed_if_disabled(settings,store):
    with pytest.raises(LLMError,match='not configured'):JSONClient(settings,store,'r',1).ask('x',{})

def test_missing_prices_block(live_settings,store):
    live_settings.llm_input_rate=0
    with pytest.raises(LLMError,match='not configured'):JSONClient(live_settings,store,'r',1).ask('x',{})

def test_call_limit(live_settings,store):
    c=JSONClient(live_settings,store,'r',1,transport=httpx.MockTransport(provider_response));c.ask('x',{'i':1})
    with pytest.raises(LLMError,match='call limit'):c.ask('x',{'i':2})

def test_budget_no_request(live_settings,store):
    live_settings.daily_budget=0
    c=JSONClient(live_settings,store,'r',1,transport=httpx.MockTransport(lambda r: (_ for _ in ()).throw(AssertionError('must not call'))))
    with pytest.raises(LLMError,match='budget'):c.ask('x',{})

def test_invalid_json_retains_reservation(live_settings,store):
    c=JSONClient(live_settings,store,'r',2,transport=httpx.MockTransport(lambda r:httpx.Response(200,json={'choices':[{'message':{'content':'not json'}}]})))
    with pytest.raises(LLMError):c.ask('x',{})
    row=store.usage()[0];assert row['status']=='failed_or_unknown' and row['reserved']>0

def test_rate_limit_retries_once(live_settings,store,monkeypatch):
    calls=[]; monkeypatch.setattr('citationcop.services.llm.time.sleep',lambda *_:None)
    def fail(req):calls.append(req);return httpx.Response(429,json={})
    with pytest.raises(LLMError,match='429'):JSONClient(live_settings,store,'r',5,transport=httpx.MockTransport(fail)).ask('x',{})
    assert len(calls)==2

def test_non_rate_limit_failure_no_retry(live_settings,store):
    calls=[]
    def fail(req):calls.append(req);return httpx.Response(500,json={})
    with pytest.raises(LLMError,match='500'):JSONClient(live_settings,store,'r',5,transport=httpx.MockTransport(fail)).ask('x',{})
    assert len(calls)==1

def test_external_search_opt_in(settings,store):
    with pytest.raises(ScholarError,match='disabled'):ScholarClient(settings,store).search('X')

def test_crossref_adapter(settings,store):
    settings.external_search=True
    def handler(req):
        assert req.url.host=='api.crossref.org'
        return httpx.Response(200,json={'message':{'items':[{'DOI':'10.1234/x','title':['Exact title'],'author':[{'given':'A','family':'B'}],'published':{'date-parts':[[2024]]}}]}})
    found=ScholarClient(settings,store,httpx.MockTransport(handler)).search('test')
    assert found[0].metadata_verified and found[0].scope=='metadata_only' and not found[0].text

def test_openalex_abstract():assert rebuild_abstract({'A':[0],'sentence':[1],'here.':[2]})=='A sentence here.'

def test_openalex_adapter(settings,store):
    settings.external_search=True;settings.openalex_key='secret'
    def handler(req):
        assert req.headers['Authorization']=='Bearer secret'
        return httpx.Response(200,json={'results':[{'id':'https://openalex.org/W1','display_name':'Title','publication_year':2025,'abstract_inverted_index':{'Evidence':[0],'exists.':[1]}}]})
    found=ScholarClient(settings,store,httpx.MockTransport(handler)).search('test','openalex')
    assert found[0].text=='Evidence exists.' and found[0].scope=='abstract'

def test_live_orchestration_with_mocked_provider(live_settings,store,monkeypatch):
    from citationcop.demo import demo_project
    from citationcop.models import AuditOptions,Evidence
    from citationcop.services import pipeline
    from citationcop.services.verification import LLMEngine,HeuristicEngine
    def handler(request):
        body=json.loads(request.content);system=body['messages'][0]['content'];payload=json.loads(body['messages'][1]['content'])
        baseline=HeuristicEngine()
        if 'independently checkable factual assertions' in system:out={'atoms':baseline.decompose(payload['claim'])}
        elif 'citation-worthiness screening' in system or 'externally verifiable claim' in system:
            needed,reason=baseline.citation_needed(payload['text'],payload['section']);out={'needed':needed,'reason':reason}
        else:
            evidence=[Evidence(id=e['id'],source_id=e['source_id'],text=e['text'],start=0,end=len(e['text']),scope=e['scope']) for e in payload['evidence']]
            v=baseline.verify(payload['claim'],evidence,direct=True)
            out={'label':v.label if v.label!='not_assessed' else 'insufficient','reason':'Mock provider transport test','quotes':[{'evidence_id':q.evidence_id,'text':q.text} for q in v.quotes],'limitations':['Mocked model; not a quality test']}
        return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(out)}}],'usage':{'prompt_tokens':50,'completion_tokens':50}})
    engine=LLMEngine(JSONClient(live_settings,store,'live_mock',80,httpx.MockTransport(handler)))
    monkeypatch.setattr(pipeline,'make_engine',lambda *args:engine)
    a=pipeline.audit_project(demo_project(),AuditOptions(engine='live',consent_live=True),live_settings,store,'live_mock')
    assert a['status']=='completed' and a['summary']['partial']==1
    assert a['summary']['missing_citation_suggestions']==1 and len(store.usage())>0
