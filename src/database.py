"""Build a fresh transactional database from serialized raw records."""
import sqlite3
import os
import tempfile
from pathlib import Path
import re
from .normalizers import clean
from .storage import load_snapshot
from .entity_resolution import resolve
from .normalizers import date_value, amount_value, role_value


def meeting_date(doc, relation):
    """Use explicit board-meeting wording, not publication or licence dates.
    PDF visual-order board tables can cite multiple meetings; only the
    expressly labelled board meeting date is associated, as context.
    """
    segments={s['location']:s['text'] for s in doc['segments']}
    loc=relation['location']
    page=loc.split('/')[0]
    candidates=[]
    for m in doc['mentions']:
        if m['type']!='date' or m.get('context',{}).get('method')=='ocr': continue
        text=segments[m['location']]
        if doc['filename'].endswith('.txt') and m['location']==loc and m['end']<=relation['start']:
            prefix=clean(text[max(0,m['start']-100):m['start']])
            if re.search(r'صورت\s*جلسه\s+(?:هیات|هیئت)\s+مدیره\s+مورخ$',prefix): candidates.append(m)
        elif page.startswith('page:') and m['location']==page:
            suffix=clean(text[m['end']:m['end']+80])
            if re.match(r'^مورخ\s+مدیره\s+(?:هیات|هیئت)(?:\s+جلسه)?', suffix) or re.match(r'^مورخ\s+مدیره\s+(?:هیات|هیئت)',suffix): candidates.append(m)
    if len(candidates)==1:
        m=candidates[0]; v=date_value(m['text'])
        if v: return v,m['id']
    return None,None


def build_database(raw_folder, destination):
    records = list(load_snapshot(raw_folder))
    groups, mapping, ids, registrations, issues = resolve(records)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd,temp = tempfile.mkstemp(dir=destination.parent,suffix='.db')
    os.close(fd)
    conn = None
    try:
        conn=sqlite3.connect(temp)
        conn.executescript(Path(__file__).with_name('schema.sql').read_text(encoding='utf-8'))
        def execute(sql,*args): return conn.execute(sql,args)
        def issue(mid,reason): execute('INSERT OR IGNORE INTO review_queue VALUES (?,?)',mid,reason)
        all_mentions={}
        with conn:
            for doc in records:
                did=execute('INSERT INTO documents(filename,sha256) VALUES (?,?)',doc['filename'],doc['sha256']).lastrowid
                for warning in doc['warnings']: execute('INSERT OR IGNORE INTO document_warnings VALUES (?,?)',did,warning)
                for m in doc['mentions']:
                    mid=m['id']; all_mentions[mid]=m
                    method=m.get('context',{}).get('method','native')
                    execute('INSERT INTO mentions VALUES (?,?,?,?,?,?,?,?,?)',mid,did,m['type'],m['text'],m['location'],m['start'],m['end'],m['rule'],method)
                    if method=='ocr' or m.get('context',{}).get('review_required'):
                        issue(mid,'OCR requires manual review'); continue
                    if m.get('context',{}).get('layout'):
                        issue(mid,'PDF layout reconstruction is heuristic; verify original')
                    if m['type']=='date':
                        v=date_value(m['text'])
                        if v: execute('INSERT INTO dates VALUES (?,?)',mid,v)
                        else: issue(mid,'Invalid or ambiguous Jalali date')
                    elif m['type']=='amount':
                        v=amount_value(m)
                        if v is not None: execute('INSERT INTO amounts VALUES (?,?)',mid,v)
                        else: issue(mid,'Ambiguous amount or unsupported currency/unit')
            for mid,reason in issues: issue(mid,reason)
            group_ids={}
            for group, items in sorted(groups.items()):
                kind,method,key=group
                # Prefer an ID-backed, non-layout gazette name; deterministic ties.
                ordered=sorted(items,key=lambda x:(not bool(ids.get(x[0])), x[2]['rule']!='gazette_heading',bool(x[2].get('context',{}).get('layout')),x[0]))
                name=ordered[0][1]
                eid=execute('INSERT INTO entities(kind,canonical_name) VALUES (?,?)',kind,name).lastrowid
                group_ids[group]=eid
                table='people' if kind=='person' else 'organizations'
                execute(f'INSERT INTO {table} VALUES (?,?)',eid,key if method=='id' else None)
                for mid,n,m in items:
                    execute('INSERT INTO entity_mentions VALUES (?,?,?)',mid,eid,n)
                    for v,source in ids.get(mid,[]):
                        if method=='id' and v==key: execute('INSERT OR IGNORE INTO identifier_sources VALUES (?,?)',source,eid)
                    for reg,source in sorted(registrations.get(mid,[])):
                        execute('INSERT OR IGNORE INTO organization_registrations VALUES (?,?)',eid,reg)
                        execute('INSERT OR IGNORE INTO registration_sources VALUES (?,?,?)',source,eid,reg)
            def lookup(table,col,value):
                execute(f'INSERT OR IGNORE INTO {table}(name) VALUES (?)',value)
                return execute(f'SELECT {col} FROM {table} WHERE name=?',value).fetchone()[0]
            for doc in records:
                for r in doc['relations']:
                    s,o,role=(r[x] for x in ('subject_id','object_id','role_id'))
                    if s not in mapping or o not in mapping or mapping[s]==mapping[o]:
                        issue(s,'Relation endpoint unresolved or self-link'); continue
                    kind=r['relation_type']; expected={'appointment':('person','organization'),'representation':('person','organization'),'legal_board_membership':('organization','organization')}
                    if expected.get(kind)!=(mapping[s][0],mapping[o][0]):
                        issue(s,'Unsupported relation endpoint types'); continue
                    rm=all_mentions[role]
                    if rm.get('context',{}).get('method')=='ocr': issue(role,'OCR role requires review'); continue
                    name=role_value(rm)
                    if not name: issue(role,'Missing normalized role'); continue
                    a,b=group_ids[mapping[s]],group_ids[mapping[o]]
                    ri=lookup('roles','role_id',name); ti=lookup('relation_types','type_id',kind)
                    date,date_id=meeting_date(doc,r)
                    execute('INSERT OR IGNORE INTO relationships(subject_id,object_id,role_id,type_id,event_date) VALUES (?,?,?,?,?)',a,b,ri,ti,date)
                    rid=execute('SELECT relationship_id FROM relationships WHERE subject_id=? AND object_id=? AND role_id=? AND type_id=? AND event_date IS ?',a,b,ri,ti,date).fetchone()[0]
                    args=(rid,s,o,role,date_id,r['location'],r['evidence'],r['start'],r['end'])
                    execute('INSERT OR IGNORE INTO relation_sources(relationship_id,subject_mention_id,object_mention_id,role_mention_id,date_mention_id,location,evidence,start_offset,end_offset) VALUES (?,?,?,?,?,?,?,?,?)',*args)
                    sid=execute('SELECT source_id FROM relation_sources WHERE relationship_id=? AND subject_mention_id=? AND object_mention_id=? AND role_mention_id=? AND location=? AND start_offset=? AND end_offset=?',rid,s,o,role,r['location'],r['start'],r['end']).fetchone()[0]
                    for loc in sorted(set(r.get('sources',[]))): execute('INSERT OR IGNORE INTO relation_source_locations VALUES (?,?)',sid,loc)
                    if date is None: issue(role,'Relation date not explicitly linked; stored as NULL')
            if execute('PRAGMA foreign_key_check').fetchall(): raise ValueError('Foreign key integrity failure')
            if execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('SQLite integrity check failed')
            counts={t:execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in ('documents','mentions','organizations','people','relationships','relation_sources','dates','amounts','review_queue')}
        conn.close(); conn=None
        os.replace(temp,destination)
        return counts
    finally:
        if conn: conn.close()
        Path(temp).unlink(missing_ok=True)
