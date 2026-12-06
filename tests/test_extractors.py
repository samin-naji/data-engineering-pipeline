from src.models import Document, Segment
from src.extractors import extract

def test_provenance():
    text = 'تاریخ ۱۴۰۲/۰۳/۰۸ مبلغ ۳۰۰۰ ميليارد ريال'
    mentions,_ = extract(Document('sample.txt',[Segment('text',text)]))
    assert {'date','amount'} <= {m.type for m in mentions}
    assert all(m.text == text[m.start:m.end] for m in mentions)

def test_appointment():
    text = 'آگهی تغییرات شرکت نمونه شرکت سهامی خاص\nآقای علی رضایی به شماره ملی ۰۰۱۲۳۴۵۶۷۸ به سمت مدیرعامل انتخاب گردید.'
    mentions, relations = extract(Document('sample.txt',[Segment('text',text)]))
    assert any(m.type=='person' and m.text=='علی رضایی' for m in mentions)
    assert len(relations)==1
