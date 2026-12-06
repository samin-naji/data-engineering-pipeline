"""Conservative layout rules; original cell strings remain the evidence."""
import re
from collections import defaultdict
from .models import Mention, Relation

CELL = re.compile(r'(?P<table>.*(?:table|sheet):[^/]+)/row:(?P<row>\d+)/cell:(?P<col>\d+)$')
NUMBER = re.compile(r'\(?[-−]?\d+(?:[,،٬]\d{3})*(?:\.\d+)?\)?')

def extract_tables(doc, matching_view, mentions):
    groups = defaultdict(lambda: defaultdict(dict))
    by_location = {s.location:s for s in doc.segments}
    for seg in doc.segments:
        m = CELL.fullmatch(seg.location)
        if m:
            groups[m['table']][int(m['row'])][int(m['col'])] = seg
    out, relations = [], []
    existing = {(m.location,m.type,m.start,m.end):m for m in mentions}
    def view(s):
        if not s: return ''
        # Only the visual-order Persian cells in this corpus are reversed.
        text = s.text
        if s.method == 'pdf_cell' and re.search(r'[\u0600-\u06ff\ufb50-\ufeff]', text):
            text = ' '.join(line[::-1] for line in text.splitlines())
        return matching_view(text)[0].strip()
    def emit(s, kind, rule, context=None, span=None):
        if not s or not s.text.strip(): return None
        a,b = span or (0,len(s.text))
        key = (s.location,kind,a,b)
        if key in existing: return existing[key]
        meta = {'method':s.method, **(context or {})}
        if s.method == 'pdf_cell': meta['layout'] = 'visual_order_candidate'
        item = Mention(doc.filename,kind,s.text[a:b],s.location,a,b,rule,f'{doc.filename}:{s.location}:{kind}:{a}:{b}',meta)
        existing[key] = item; out.append(item); return item
    def link(person, org, role, sources, relation_type="appointment"):
        if not all((person,org,role)): return
        relations.append(Relation(person.id,org.id,role.id,person.location,person.text,person.start,person.end,list(dict.fromkeys([person.location,org.location,role.location,*sources])),relation_type))
    # Header in visual word order on these PDFs; never rewrite raw string.
    targets = {}
    for s in doc.segments:
        if re.fullmatch(r'page:\d+',s.location):
            text, offsets = matching_view(s.text)
            m = re.search(r'نماد\s*-\s*(?P<value>[^\n]+?\s+شرکت)(?=\s+مدیر|\s+عامل\s+مدیر|\s+سرمایه|\s+تغییر|\s+اطلاع|\s+دعوت|\s+ثبت|\s*$)',text)
            if m:
                a,b=m.span('value'); targets[s.location]=emit(s,'organization','pdf_visual_heading',{'layout':'reverse_word_order_candidate'},(offsets[a],offsets[b-1]+1))
    for table, rows in groups.items():
        if not rows: continue
        header = rows[min(rows)]
        page = table.split('/table:')[0] if table.startswith('page:') else None
        # CEO header and body are detected as separate one-row tables.
        if page and len(rows)==1 and len(header)==4 and 'نام مدیرعامل' in view(header.get(4)) and 'کد ملی' in view(header.get(3)):
            next_key = table.rsplit(':',1)[0]+':'+str(int(table.rsplit(':',1)[1])+1)
            body = groups.get(next_key,{})
            if len(body)==1:
                cells=body[min(body)]; name,code=cells.get(4),cells.get(3)
                if name and re.fullmatch(r'\d{10}',view(code)) and re.search(r'[آ-ی]',view(name)):
                    p=emit(name,'person','ceo_table_name'); emit(code,'person_national_code','ceo_table_code',{'person_id':p.id})
                    role=emit(header[4],'role','ceo_column_header',{'semantic_role':'CEO'})
                    link(p,targets.get(page),role,[code.location])
        # Board layout: verify structural headers and row shape, not filenames.
        if page and any('نماینده' in view(s) and 'مدیره' in view(s) for row in rows.values() for s in row.values() if len(s.text)>100):
            for row in rows.values():
                if not all(c in row for c in (7,11,12)): continue
                if not re.fullmatch(r'\d{11}',view(row[11])) or not re.search(r'(مدیره|مدیرعامل)',view(row[7])): continue
                org=emit(row[12],'organization','board_legal_member'); emit(row[11],'organization_national_id','board_member_id',{'organization_id':org.id})
                role=emit(row[7],'role','board_role'); link(org,targets.get(page),role,[row[11].location],"legal_board_membership")
                name,code=row.get(9),row.get(8)
                if name and 'فاقد' not in view(name) and re.search(r'[آ-ی]',view(name)):
                    p=emit(name,'person','board_new_representative',{'represented_organization_id':org.id})
                    if re.fullmatch(r'\d{10}',view(code)): emit(code,'person_national_code','board_person_code',{'person_id':p.id})
                    # Representation is explicit in the row; role is not a direct personal board membership claim.
                    rel_role=emit(row[7],'role','board_role')
                    link(p,org,rel_role,[name.location,row[12].location],"representation")
        # Explicit currency header (Word/PDF) or financial-statement columns with a unit note.
        note=by_location.get(table+'/unit-note')
        for r,row in rows.items():
            if r==min(rows): continue
            for c,s in row.items():
                value=view(s); h=header.get(c); hv=view(h)
                if not NUMBER.fullmatch(value): continue
                unit = None; sources=[]
                if h and 'ریال' in hv and 'درصد' not in hv:
                    unit='million_rial' if 'میلیون' in hv else 'rial'; sources=[h.location]
                elif note and 'میلیون ریال' in view(note) and h and re.search(r'پایان عملکرد واقعی|پایان سال مالی قبل|واقعی دوره منتهی|واقعی سال مالی',hv):
                    label=row.get(1 if c<=4 else 5) if len(header)>=8 else row.get(1)
                    lv=view(label)
                    if not lv or re.search(r'درصد|تعداد|هر سهم|EPS|نسبت',lv): continue
                    unit='million_rial'; sources=[h.location,note.location,label.location]
                if unit: emit(s,'amount','table_currency_context',{'unit_candidate':unit,'source_locations':sources})
    return out,relations
