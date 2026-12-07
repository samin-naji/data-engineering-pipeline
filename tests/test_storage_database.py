import json
import sqlite3
from pathlib import Path
import pytest
from src.models import Document, Segment, Mention
from src.storage import record,save_snapshot,load_snapshot,validate
from src.normalizers import clean,identifier,date_value,amount_value
from src.database import build_database
from src.parsers import parse_document
from src.extractors import extract
from contextlib import closing


def test_raw_roundtrip(tmp_path):
    p=tmp_path/'a.txt'; p.write_text('منصور سلطاني',encoding='utf-8')
    d=Document(p.name,[Segment('text','منصور سلطاني')])
    m=Mention(p.name,'person',d.segments[0].text,'text',0,len(d.segments[0].text),'test','m')
    v=record(d,[m],[],p)
    save_snapshot(tmp_path/'raw',[v])
    assert list(load_snapshot(tmp_path/'raw'))==[v]
    v['mentions'][0]['text']='منصور سلطانی'
    with pytest.raises(ValueError): validate(v)


def test_normalization():
    assert clean('شركت  ايران ۱۲۳')=='شرکت ایران 123'
    assert identifier('۰۰۳۵۳۸۵۱۲۱',10)=='0035385121'
    assert identifier('10101548510',11)=='10101548510'
    assert identifier('0000000000',10) is None
    assert identifier('0035385122',10) is None
    assert date_value('31/01/1402')=='1402-01-31'
    assert date_value('19/11/98')=='1398-11-19'
    assert date_value('31/12/1402') is None
    assert date_value('12/02/03') is None
    assert amount_value({'text':'۳۰۰۰ میلیارد ریال'})==3000000000000
    assert amount_value({'text':'(255,117)','context':{'unit_candidate':'million_rial'}})==-255117000000
    assert amount_value({'text':'5.000 میلیارد ریال'}) is None


def test_id_first_and_rebuild(tmp_path):
    records=[]
    for i,name in enumerate(('کارگزاری توسعه معاملات کیان','کارگزاری بورس آثل')):
        p=tmp_path/f'doc_{i}.txt'
        p.write_text(f'آگهی تغییرات شرکت {name} سهامی خاص به شماره ثبت 111128 و شناسه ملی 10101548510 به استناد صورتجلسه هیئت مدیره مورخ 31/01/1402 تصمیمات ذیل اتخاذ شد: منصور سلطاني با کد ملی 0035385121 به سمت مدیرعامل انتخاب شد',encoding='utf-8')
        d=parse_document(p); ms,rs=extract(d); records.append(record(d,ms,rs,p))
    raw=tmp_path/'raw'; db=tmp_path/'entities.db'
    save_snapshot(raw,records)
    first=build_database(raw,db)
    with closing(sqlite3.connect(db)) as c:
        assert c.execute('SELECT count(*) FROM organizations').fetchone()==(1,)
        assert c.execute('SELECT count(*) FROM organization_aliases').fetchone()==(2,)
        assert c.execute('SELECT count(*) FROM people').fetchone()==(1,)
        assert c.execute('SELECT count(*) FROM relationships').fetchone()==(1,)
        assert c.execute('SELECT count(*) FROM relation_sources').fetchone()==(2,)
        assert c.execute('SELECT event_date FROM relationships').fetchone()==('1402-01-31',)
        before=list(c.iterdump())
    assert build_database(raw,db)==first
    with closing(sqlite3.connect(db)) as c:
        assert list(c.iterdump())==before
        assert c.execute('PRAGMA foreign_key_check').fetchall()==[]
    # Manifest prevents stale document files from being imported.
    save_snapshot(raw,records[:1])
    assert build_database(raw,db)['documents']==1


def test_ocr_quarantine(tmp_path):
    p=tmp_path/'scan.pdf'; p.write_bytes(b'fake')
    d=Document(p.name,[Segment('page:1/ocr','شناسه ملی 10101548510',method='ocr')])
    m=Mention(p.name,'organization_national_id','10101548510','page:1/ocr',10,21,'test','ocr-id',{'method':'ocr','review_required':True})
    # Derive positions from the actual transcription.
    m.start=d.segments[0].text.index(m.text); m.end=m.start+len(m.text)
    save_snapshot(tmp_path/'raw',[record(d,[m],[],p)])
    counts=build_database(tmp_path/'raw',tmp_path/'entities.db')
    assert counts['mentions']==1 and counts['organizations']==0 and counts['review_queue']==1
