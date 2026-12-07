"""Conservative normalizers. Never mutate the raw record."""
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from .extractors import matching_view


def clean(text):
    text = matching_view(text)[0]
    text = ''.join(c for c in unicodedata.normalize('NFKC', text) if unicodedata.category(c) not in {'Mn', 'Cf'} and c != 'ـ')
    return ' '.join(text.split())


def name_value(m):
    text = m['text']
    layout = m.get('context', {}).get('layout')
    if layout == 'visual_order_candidate':
        text = ' '.join(line[::-1] for line in text.splitlines())
    text = clean(text)
    if layout == 'reverse_word_order_candidate':
        text = ' '.join(reversed(text.split()))
    return text


def name_key(name, kind):
    name = clean(name).replace('أ', 'ا').replace('ؤ', 'و')
    if kind == 'organization':
        name = re.sub(r'^شرکت\s+', '', name)
        name = re.sub(r'\s*\((?:سهامی (?:عام|خاص)|با مسئولیت محدود)\)$', '', name)
    return name.strip()


def identifier(text, length):
    value = clean(text)
    if not re.fullmatch(r'[0-9]{%d}' % length, value) or len(set(value)) == 1:
        return None
    if length == 10:
        remainder = sum(int(value[i]) * (10-i) for i in range(9)) % 11
        if int(value[-1]) != (remainder if remainder < 2 else 11-remainder):
            return None
    elif length == 11:
        # Iranian legal-person national identifier checksum.
        offset = int(value[9]) + 2
        remainder = sum((int(value[i])+offset)*w for i,w in enumerate((29,27,23,19,17,29,27,23,19,17))) % 11
        if int(value[-1]) != (0 if remainder == 10 else remainder):
            return None
    return value


def date_value(text):
    parts = clean(text).split('/')
    if len(parts) != 3 or not all(p.isascii() and p.isdecimal() for p in parts):
        return None
    a,b,c = parts
    if len(a)==4: y,m,d = int(a),int(b),int(c)
    elif len(c)==4: y,m,d = int(c),int(b),int(a)
    elif len(c)==2 and 90 <= int(c) <= 99: y,m,d = 1300+int(c),int(b),int(a)
    else: return None  # do not invent century/order for ambiguous dates
    if not 1300 <= y <= 1499 or not 1 <= m <= 12 or not 1 <= d <= (31 if m <= 6 else 30):
        return None
    # Esfand 30 needs leap-year validation; leave unresolved rather than assume.
    if m == 12 and d == 30: return None
    return f'{y:04d}-{m:02d}-{d:02d}'


def amount_value(m):
    text = clean(m['text'])
    context = m.get('context', {})
    nums = re.findall(r'[-−]?[0-9]+(?:[,،٬][0-9]{3})*(?:\.[0-9]+)?', text)
    if len(nums) != 1: return None
    num = nums[0]
    # A dotted group of three digits in prose is ambiguous (decimal vs thousands).
    if re.search(r'\.[0-9]{3}$', num): return None
    try: value = Decimal(re.sub(r'[,،٬]', '', num).replace('−','-'))
    except InvalidOperation: return None
    if text.startswith('(') and text.endswith(')'): value = -abs(value)
    unit = context.get('unit_candidate')
    if unit is None:
        unit = 'billion_rial' if 'میلیارد' in text else 'million_rial' if 'میلیون' in text else 'thousand_rial' if 'هزار' in text else 'rial' if 'ریال' in text else None
    factors = {'rial':1,'thousand_rial':1000,'million_rial':1000000,'billion_rial':1000000000}
    if unit not in factors: return None
    value *= factors[unit]
    if value != value.to_integral_value() or abs(value) > 2**63-1: return None
    return int(value)


def role_value(m):
    if m.get('context', {}).get('semantic_role') == 'CEO': return 'مدیرعامل'
    text = name_value(m).replace('هیئت','هیات').replace('رئیس','رییس')
    return re.sub(r'مدیر\s+عامل','مدیرعامل',text)
