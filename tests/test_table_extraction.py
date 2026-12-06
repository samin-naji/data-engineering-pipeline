from src.models import Document, Segment
from src.extractors import extract
from src.parsers import parse_document


def test_amount_context():
    doc=Document('example.docx',[Segment('table:1/row:1/cell:1','مبلغ (میلیون ریال)'),Segment('table:1/row:1/cell:2','درصد'),Segment('table:1/row:2/cell:1','۲۵۵,۱۱۷'),Segment('table:1/row:2/cell:2','95')])
    mentions,_=extract(doc)
    amounts=[m for m in mentions if m.type=='amount']
    assert len(amounts)==1 and amounts[0].text=='۲۵۵,۱۱۷'
    assert amounts[0].context['unit_candidate']=='million_rial'
    assert amounts[0].context['source_locations']==['table:1/row:1/cell:1']


def test_ceo_table():
    segments=[Segment('page:1','نماد - نمونه شرکت مدیرعامل'),Segment('page:1/table:1/row:1/cell:4','لماعریدم مان','pdf_cell'),Segment('page:1/table:1/row:1/cell:3','یلم دک','pdf_cell'),Segment('page:1/table:1/row:1/cell:2','تحصیل','pdf_cell'),Segment('page:1/table:1/row:1/cell:1','رشته','pdf_cell'),Segment('page:1/table:2/row:1/cell:4','ییاضر یلع','pdf_cell'),Segment('page:1/table:2/row:1/cell:3','0012345678','pdf_cell')]
    mentions,relations=extract(Document('example.pdf',segments))
    assert len(relations)==1
    assert any(m.type=='person' and m.text=='ییاضر یلع' for m in mentions)
    by_loc={s.location:s.text for s in segments}
    assert all(m.text==by_loc[m.location][m.start:m.end] for m in mentions)
    assert all(r.subject_id in {m.id for m in mentions} and r.object_id in {m.id for m in mentions} for r in relations)


def test_ocr_fallback(tmp_path, monkeypatch):
    import pymupdf
    from src import parsers
    p=tmp_path/'blank.pdf'
    with pymupdf.open() as pdf:
        pdf.new_page(); pdf.save(p)
    monkeypatch.setattr(parsers,'ocr_page',lambda page:'مبلغ ۱۰۰ ریال')
    assert not parse_document(p).segments
    doc=parse_document(p,ocr=True)
    assert doc.segments[0].method=='ocr'
    mentions,_=extract(doc)
    assert mentions[0].context['review_required'] is True


def test_registration_not_national_id():
    mentions,_=extract(Document('example.txt',[Segment('text','شماره ثبت 12345678901')]))
    assert not any(m.type=='registration_number' for m in mentions)
