import time,io,zipfile

def complete(client,pid,**kwargs):
    j=client.post(f'/api/projects/{pid}/audits',json={'engine':'heuristic',**kwargs}).json()
    for _ in range(100):
        result=client.get('/api/jobs/'+j['id']).json()
        if result['status'] in {'completed','failed'}:break
        time.sleep(.02)
    assert result['status']=='completed',result
    return client.get('/api/audits/'+result['audit_id']).json()

def test_health_and_static(client):
    assert client.get('/api/health').json()['ok']
    r=client.get('/');assert r.status_code==200 and 'CitationCop' in r.text
    assert "default-src 'self'" in r.headers['content-security-policy']

def test_config_no_secrets(client):
    data=client.get('/api/config').json();assert 'llm_api_key' not in data and not data['live_ready']

def test_write_header_required(client):
    r=client.post('/api/demo',headers={'X-CitationCop':'0'});assert r.status_code==403

def test_cross_origin_write_blocked(client):assert client.post('/api/demo',headers={'Origin':'https://evil.example'}).status_code==403

def test_full_offline_workflow(client):
    p=client.post('/api/demo').json();a=complete(client,p['id'])
    assert a['summary']['missing_citation_suggestions']==1
    s=next(c for c in a['claims'] if c['sentence'].startswith('BeaconNet'))
    r=client.post(f"/api/audits/{a['id']}/recommendations",json={'sentence_id':s['sentence_id']}).json()
    proposal=next(x['repair_id'] for x in r['results'] if x['eligible'])
    assert client.put(f"/api/audits/{a['id']}/repairs/{proposal}",json={'status':'accepted'}).status_code==200
    preview=client.get(f"/api/audits/{a['id']}/preview").json();assert '[10]' in preview['text']
    exported=client.get(f"/api/audits/{a['id']}/export/zip")
    with zipfile.ZipFile(io.BytesIO(exported.content)) as z:assert z.testzip() is None
    fork=client.post(f"/api/audits/{a['id']}/fork-reviewed").json()
    assert fork['id']!=p['id'] and any('10' in s['ref_ids'] for s in fork['sources'])
    second=complete(client,fork['id']);assert second['summary']['supported']>=1

def test_live_requires_configuration(client):
    p=client.post('/api/demo').json()
    assert client.post(f"/api/projects/{p['id']}/audits",json={'engine':'live','consent_live':True}).status_code==422

def test_stale_audit_edits_blocked(client):
    p=client.post('/api/demo').json();a=complete(client,p['id']);rid=a['repairs'][0]['id']
    client.put(f"/api/projects/{p['id']}/manuscript",json={'title':'Changed','text':'Changed manuscript text.'})
    assert client.put(f"/api/audits/{a['id']}/repairs/{rid}",json={'status':'accepted'}).status_code==409

def test_upload_and_mapping(client):
    p=client.post('/api/projects/upload',files={'file':('paper.txt',b'Model A improves accuracy [1].\n\nReferences\n[1] A paper. 2020.','text/plain')},data={'title':'Paper'}).json()
    r=client.post(f"/api/projects/{p['id']}/sources/upload",files={'file':('ref.txt',b'Model A improves accuracy.','text/plain')},data={'title':'Reference','ref_ids':'1'})
    assert r.status_code==201
    a=complete(client,p['id']);assert a['summary']['supported']==1

def test_source_no_silent_truncation(client):
    p=client.post('/api/demo').json()
    assert client.post(f"/api/projects/{p['id']}/sources",json={'title':'Too large','text':'a'*250001}).status_code==422

def test_project_delete(client):
    p=client.post('/api/demo').json();assert client.delete('/api/projects/'+p['id']).status_code==200
    assert client.get('/api/projects/'+p['id']).status_code==404


def test_source_upload_retains_author_year_metadata(client):
    c=client
    p=c.post('/api/projects',headers={'X-CitationCop':'1'},json={'title':'Test','text':'An inspectable scientific statement [1].'}).json()
    r=c.post(f"/api/projects/{p['id']}/sources/upload",headers={'X-CitationCop':'1'},files={'file':('source.txt',b'An inspectable scientific statement.','text/plain')},data={'title':'Source','authors':'Ada Example; Ben Example','year':'2024','ref_ids':'1'})
    assert r.status_code==201,r.text
    assert r.json()['source']['year']==2024
    assert r.json()['source']['authors']==['Ada Example','Ben Example']
