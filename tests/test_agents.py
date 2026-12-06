from citationcop.models import AuditOptions,Verdict
from citationcop.demo import demo_project
from citationcop.services.agents import support_score,ParseAgent
from citationcop.services.pipeline import audit_project

def v(label):return Verdict(claim='c',label=label,reason='r')

def test_support_score_is_share_of_supported_assertions():
    assert support_score([v('supported'),v('supported')])==1
    assert support_score([v('supported'),v('insufficient')])==.5
    assert support_score([v('partial')])==.5 and support_score([v('contradicted')])==0
    assert support_score([v('supported'),v('not_assessed')]) is None and support_score([v('error')]) is None

def test_parse_agent_inventories_every_marker():
    parsed=ParseAgent().run(demo_project(),AuditOptions(),250)
    assert parsed.citations['1'].access=='full_text' and parsed.citations['1'].in_bibliography
    assert parsed.citations['7'].access=='unmapped' and parsed.citations['7'].sentence_ids
    assert not parsed.citations['9'].in_bibliography

def test_audit_reports_citation_scores_and_analysis(settings,store):
    a=audit_project(demo_project(),AuditOptions(engine='heuristic'),settings,store,'audit_agents')
    cites={c['marker']:c for c in a['citations']}
    assert cites['1']['assessed_statements']==2 and cites['1']['support_score']==.25
    assert cites['7']['support_score'] is None and '7' in a['analysis']['unchecked_citations']
    partial=next(c for c in a['claims'] if c['label']=='partial');assert partial['support_score']==.5
    assert a['analysis']['next_steps'] and 'not a calibrated probability' in a['analysis']['score_definition']
