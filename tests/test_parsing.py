import io
import pytest
from docx import Document
from reportlab.pdfgen import canvas
from citationcop.services.parsing import NumericParser,citation_ids,normalize_doi,extract_file,latex_to_text
from citationcop.demo import demo_project

@pytest.mark.parametrize('text,expected',[
 ('A [1, 3-5].',['1','3','4','5']),('A [4; 4, 2].',['4','2']),('A [900-1000].',[]),('A [5-3].',[]),('A [1]. B [2].',['1','2']),('No citation',[])])
def test_marker_ranges(text,expected): assert citation_ids(text)==expected

def test_demo_sentence_coverage():
    doc=NumericParser().parse(demo_project()['document']['text'])
    assert any(s.text.startswith('We evaluate') for s in doc.sentences)
    assert len(doc.sentences)>=8
    for s in doc.sentences: assert doc.text[s.start:s.end]==s.text

def test_trailing_newline():
    doc=NumericParser().parse('Introduction\n\nA method improves accuracy [1].\n\nReferences\n[1] A. Title. 2020.\n')
    assert len(doc.sentences)==1
    assert doc.references[0].id=='1'

def test_reference_spans():
    doc=NumericParser().parse('X improves results [1].\n\nReferences\n[1] A. One. 2020.\n[2] B. Two. 2021.\n')
    assert len(doc.references)==2
    for r in doc.references: assert r.raw in doc.text[r.start:r.end]

def test_duplicate_refs_warning():
    doc=NumericParser().parse('A improves B [1].\n\nReferences\n[1] One\n[1] Two')
    assert any('Duplicate' in x for x in doc.warnings)

def test_author_year_is_not_silently_supported():
    d=NumericParser().parse('Methods improve accuracy (Smith, 2020).')
    assert any('Author-year' in x for x in d.warnings)

def test_doi_normalization(): assert normalize_doi('https://doi.org/10.1234/HELLO. ')=='10.1234/hello'

def test_latex_basic():
    text,notes=latex_to_text(r'\section{Introduction} Model A improves accuracy \cite{key}. \begin{thebibliography}{9}\bibitem{key} A. Paper. 2020.\end{thebibliography}')
    assert '[1]' in text and 'References' in text and notes

def test_txt_extract():
    text,pages,warnings=extract_file('x.txt',b'A method improves a result.')
    assert text=='A method improves a result.' and not pages

def test_invalid_extension():
    with pytest.raises(ValueError): extract_file('x.exe',b'abc')

def test_size_limit_no_truncation():
    with pytest.raises(ValueError): extract_file('x.txt',b'a'*100,max_chars=20)

def test_docx_extract():
    d=Document();d.add_paragraph('Method A improves accuracy [1].');b=io.BytesIO();d.save(b)
    text,_,_=extract_file('x.docx',b.getvalue());assert '[1]' in text

def test_pdf_extract():
    b=io.BytesIO();c=canvas.Canvas(b);c.drawString(30,750,'Method A improves accuracy [1]. This sentence is long enough to be parsed.');c.save()
    text,pages,_=extract_file('x.pdf',b.getvalue()); assert '[1]' in text and pages[0]['page']==1

def test_blank_pdf_not_verdict():
    b=io.BytesIO();c=canvas.Canvas(b);c.showPage();c.save()
    with pytest.raises(ValueError,match='No usable text'):extract_file('x.pdf',b.getvalue())
