import re
import unicodedata
from .models import Mention, Relation

# A matching-only view: offsets remain mapped to the unmodified parser output.
def matching_view(text):
    chars, offsets = [], []
    for i, char in enumerate(text):
        for c in unicodedata.normalize('NFKC', char):
            c = {'ي':'ی','ى':'ی','ك':'ک','ۀ':'ه','ة':'ه','ھ':'ه','ئ':'ئ','\u200c':' '}.get(c,c)
            if c.isdecimal():
                c = str(unicodedata.decimal(c))
            chars.append(c)
            offsets.append(i)
    return ''.join(chars), offsets

ROLE = r'(?:نایب\s*ر[یئ]یس|ر[یئ]یس|عضو(?:\s+اصلی)?)(?:\s+(?:هیات|هیئت)\s+مدیره)?|مدیر\s*عامل|بازرس\s+(?:اصلی|علی\s*البدل)'
PERSON_ID = r'(?:به\s+شماره\s+ملی|با\s+کد\s*ملی|کد\s*ملی|ک\s+م)'
ORG_ID = r'(?:شناسه\s+ملی|شماره\s+ملی|ش\s+م)'
NAME = r'[آ-ی]+(?:[ \t]+[آ-ی]+){1,6}'
PATTERNS = [
 ('date', r'(?<!\d)\d{1,4}/\d{1,2}/\d{1,4}(?!\d)', 'date_candidate'),
 ('amount', r'(?<![\d/])\d+(?:[,،٬]\d{3})*(?:\.\d+)?\s*(?:(?:هزار|میلیون|میلیارد)\s+)?ریال(?:ی)?', 'amount_forward'),
 ('amount', r'ریال\s+(?:(?:هزار|میلیون|میلیارد)\s*)?\d+(?:[,،٬]\d{3})*', 'amount_reverse_candidate'),
 ('person_national_code', PERSON_ID+r'\s*(?P<value>\d{10})(?!\d)', 'labelled_person_id'),
 ('organization_national_id', ORG_ID+r'\s*(?P<value>\d{11})(?!\d)', 'labelled_org_id'),
 ('registration_number', r'شماره\s+ثبت\s*(?P<value>\d{1,9})(?!\d)', 'registration'),
 ('organization', r'آگهی\s+تغییرات\s+شرکت\s+(?P<value>[^\n]+?)(?=\s+(?:شرکت\s+)?سهامی\s+(?:خاص|عام))', 'gazette_heading'),
 ('person', r'(?:آقای(?:/خانم)?|خانم)\s+(?P<value>'+NAME+r')(?=\s+(?:'+PERSON_ID+r'|به\s+عنوان|به\s+سمت))', 'honorific_person'),
 ('person', r'(?:^|[:؛]|\sو\s+)\s*(?P<value>'+NAME+r')(?=\s+با\s+کد\s*ملی)', 'person_before_code_candidate'),
 ('organization', r'(?P<value>(?:موسسه|مؤسسه)\s+حسابرسی\s+[^\n\d]+?)(?=\s+(?:به\s+)?'+ORG_ID+r')', 'auditor_org'),
 ('organization', r'(?:نماینده|نمایندگی(?:\s+از)?)\s+(?P<value>[^\n\d]+?)(?=\s+(?:به\s+سمت|(?:به\s+)?'+ORG_ID+r'))', 'represented_org'),
 ('organization', r'(?P<value>شرکت\s+[آ-ی ]{3,90}?)(?=\s*\((?:سهامی\s+(?:عام|خاص)|با\s+مسئولیت\s+محدود)\))', 'explicit_legal_form'),
 ('role', ROLE, 'role_candidate'),
]

def extract(document):
    mentions, relations = [], []
    for segment in document.segments:
        if segment.method == "pdf_cell":
            continue  # table-specific rules; avoid duplicate generic page matches
        view, offsets = matching_view(segment.text)
        seen = set()
        local = []
        for kind, pattern, rule in PATTERNS:
            for m in re.finditer(pattern, view):
                a,b = m.span('value') if 'value' in m.groupdict() else m.span()
                start,end = offsets[a],offsets[b-1]+1
                key = (kind,start,end)
                if key in seen: continue
                seen.add(key)
                item = Mention(document.filename,kind,segment.text[start:end],segment.location,start,end,rule,f'{document.filename}:{segment.location}:{kind}:{start}:{end}', {'method':segment.method, 'review_required':segment.method=='ocr'})
                local.append(item)
        local.sort(key=lambda m:(m.start,m.end,m.type))
        mentions.extend(local)
        # Conservative baseline: explicit appointment in gazette text only.
        headings = [m for m in local if m.rule == 'gazette_heading']
        if document.filename.endswith('.txt') and headings:
            target = headings[0]
            persons = [m for m in local if m.type == 'person']
            for i, person in enumerate(persons):
                limit = min(persons[i+1].start if i+1<len(persons) else len(segment.text), person.end+250)
                fragment = segment.text[person.end:limit]
                # Never interpret boilerplate after the appointment as a role.
                stop = re.search(r'کلیه|كليه|انتخاب گرد|انتخاب شد', fragment)
                if stop: limit = person.end+stop.start()
                for role in local:
                    if role.type != 'role' or not person.end <= role.start < role.end <= limit: continue
                    prefix = segment.text[person.end:role.start]
                    normalized,_ = matching_view(prefix)
                    if not re.search(r'به\s+(?:سمت|عنوان)',normalized): continue
                    relations.append(Relation(person.id,target.id,role.id,segment.location,segment.text[person.start:role.end],person.start,role.end))
    from .table_extraction import extract_tables
    extra, links = extract_tables(document, matching_view, mentions)
    mentions.extend(extra)
    relations.extend(links)
    return mentions, relations
