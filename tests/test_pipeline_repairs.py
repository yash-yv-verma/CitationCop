import json,io,zipfile
import pytest
from citationcop.demo import demo_project
from citationcop.models import AuditOptions
from citationcop.services.pipeline import audit_project,recommend
from citationcop.services.repairs import apply_accepted,validate_accept,replace_marker
from citationcop.services.exports import export_bundle,report_pdf

@pytest.fixture
def run(settings,store):
    p=demo_project();a=audit_project(p,AuditOptions(),settings,store,'audit_test');return p,a

def test_all_main_issue_categories(run):
    _,a=run;codes={i['code'] for i in a['issues']}
    assert {'CIT001','CIT003','CIT004','CIT006','CIT009','CIT010'}<=codes

def test_no_bogus_support_percentage(run):assert 'health_score' not in run[1]['summary']

def test_swap_evidence_both_directions(run):
    _,a=run;r=next(r for r in a['repairs'] if r['kind']=='swap_citations')
    assert len(r['patches'])==2 and len(r['evidence_source_ids'])>=2

def test_sources_unavailable_not_unsupported(run):
    _,a=run;c=next(c for c in a['claims'] if '[7]' in c['sentence']);assert c['label']=='not_assessed'

def test_recommendation_and_new_bib_entry(run,settings,store):
    p,a=run;s=next(s for s in a['document']['sentences'] if s['text'].startswith('BeaconNet'))
    results=recommend(a,p,s['id'],[],3,settings,store)
    assert any(r['eligible'] for r in results)
    repair=next(r for r in a['repairs'] if r['kind']=='add_citation');repair['status']='accepted'
    text,_=apply_accepted(a)
    assert 'BeaconNet improves calibration [10].' in text
    assert '[10] Demo Authors' in text

def test_unaccepted_edits_do_not_change_text(run):
    _,a=run;assert apply_accepted(a)[0]==a['document']['text']

def test_conflicting_repair_rejected(run):
    _,a=run;r=a['repairs'][0];r['status']='accepted'
    copy=json.loads(json.dumps(r));copy.update(id='conflict',status='pending');a['repairs'].append(copy)
    with pytest.raises(ValueError,match='overlaps'):validate_accept(a,'conflict')

def test_stale_offsets_rejected(run):
    _,a=run;r=a['repairs'][0];r['patches'][0]['before']='WRONG'
    with pytest.raises(ValueError,match='offsets'):validate_accept(a,r['id'])

def test_group_marker_replacement():assert replace_marker('A [1, 3-4].','3','7')=='A [1, 7, 4].'

def test_export_bundle(run):
    _,a=run;data=export_bundle(a)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        assert {'audit.json','audit_report.pdf','reviewed_manuscript.docx','references.bib'}<=set(z.namelist())
        assert z.read('audit_report.pdf').startswith(b'%PDF')

def test_sentence_limit_explicit(settings,store):
    a=audit_project(demo_project(),AuditOptions(max_sentences=2),settings,store,'limited')
    assert a['status']=='partial' and a['summary']['not_processed_sentences']>0

def test_canonical_metadata_repair(settings,store):
    from citationcop.components import make_parser
    from citationcop.models import Source
    p=demo_project()
    p['document']=make_parser().parse('Model A improves accuracy [1].\n\nReferences\n[1] Wrong title. 2020. DOI: 10.1234/test\n').model_dump()
    p['sources']=[Source(id='canonical',title='Canonical title',text='Model A improves accuracy.',year=2021,doi='10.1234/test',ref_ids=['1'],metadata_verified=True,origin='crossref').model_dump()]
    a=audit_project(p,AuditOptions(),settings,store,'metadata')
    r=next(r for r in a['repairs'] if r['kind']=='metadata');r['status']='accepted'
    revised,_=apply_accepted(a)
    assert 'Canonical title' in revised and 'Wrong title' not in revised
