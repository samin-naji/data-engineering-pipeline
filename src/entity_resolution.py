"""ID-first, exact-name-second linking. No fuzzy auto-merges."""
from collections import defaultdict
import re
from .normalizers import name_value, name_key, identifier, clean


def resolve(records):
    names, ids, issues, registrations = {}, {}, [], defaultdict(set)
    def issue(mid, reason): issues.append((mid,reason))
    for doc in records:
        mentions = {m['id']:m for m in doc['mentions']}
        segs = {s['location']:s['text'] for s in doc['segments']}
        local = [m for m in mentions.values() if m['type'] in ('person','organization')]
        for m in local:
            if m.get('context',{}).get('review_required') or m.get('context',{}).get('method') == 'ocr':
                issue(m['id'],'OCR requires manual review'); continue
            n = name_value(m)
            k = name_key(n,m['type'])
            if not k: issue(m['id'],'Empty normalized name'); continue
            if re.search(r'به عنوان|به سمت|آقایان|آقای|خانم|[،؛]|\sبا$', n):
                issue(m['id'],'Possible over-captured name; excluded pending review'); continue
            names[m['id']] = (m['type'],n,k,m)
        for m in mentions.values():
            kind = m['type']
            if kind not in ('person_national_code','organization_national_id','registration_number'): continue
            if m.get('context',{}).get('method') == 'ocr': issue(m['id'],'OCR requires manual review'); continue
            target_kind = 'person' if kind=='person_national_code' else 'organization'
            target = m.get('context',{}).get('person_id' if target_kind=='person' else 'organization_id')
            if not target:
                # Only labelled identifiers following a compatible name, within one segment.
                preceding = sorted((x for x in local if x['type']==target_kind and x['location']==m['location'] and x['end']<=m['start']),key=lambda x:x['end'],reverse=True)
                for x in preceding[:1]:
                    gap = clean(segs[m['location']][x['end']:m['start']])
                    if target_kind=='person':
                        ok = len(gap)<=65 and bool(re.fullmatch(r'(?:به )?(?:با )?(?:شماره ملی|کد\s*ملی|ک م)\s*[:：،,]?',gap))
                    else:
                        # Heading may contain legal form and other labelled registration fields.
                        ok = len(gap)<=100 and not re.search(r'آقای|خانم|نماینده|بازرس|جلسه|مورخ|به سمت',gap) and bool(re.search(r'(?:شناسه ملی|شماره ملی|ش م|شماره ثبت)\s*[:：،,]?$',gap))
                    if ok: target=x['id']
            if target not in names or names[target][0]!=target_kind:
                issue(m['id'],'Identifier not confidently linked to a name'); continue
            if kind=='registration_number':
                v=clean(m['text'])
                if re.fullmatch(r'[0-9]{1,9}',v): registrations[target].add((v,m['id']))
                else: issue(m['id'],'Invalid registration number')
                continue
            v=identifier(m['text'],10 if target_kind=='person' else 11)
            if v is None: issue(m['id'],'Identifier failed format/checksum validation'); continue
            ids.setdefault(target,[]).append((v,m['id']))
    known=defaultdict(set)
    for mid, (kind,_,key,_) in names.items():
        values={v for v,_ in ids.get(mid,[])}
        known[(kind,key)].update(values)
    groups=defaultdict(list); mapping={}
    for mid,(kind,name,key,m) in names.items():
        direct={v for v,_ in ids.get(mid,[])}
        possible=known[(kind,key)]
        if len(direct)>1 or (not direct and len(possible)>1):
            issue(mid,'Conflicting identifier candidates; entity not resolved'); continue
        if not direct and len(possible)==1:
            issue(mid,'Linked by exact normalized name to a unique observed identifier; review homonyms')
        v=next(iter(direct or possible),None)
        group=(kind,'id',v) if v else (kind,'name',key)
        if not v: issue(mid,'Name-only match; identity not independently verified')
        groups[group].append((mid,name,m)); mapping[mid]=group
    return groups,mapping,ids,registrations,issues
