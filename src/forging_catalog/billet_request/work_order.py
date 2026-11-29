from datetime import datetime,timedelta
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from re import fullmatch, split
from unicodedata import normalize
from .contracts import AVAILABLE_FORMS, BilletOrder, FORM_LABELS


def mm(value,unit='mm'):
    try:
        scaled = Decimal(str(value)) * {'mm':1,'cm':10,'m':1000}[unit]
    except (KeyError,InvalidOperation) as exc:
        raise ValueError('锻件须注明数值及有效尺寸单位') from exc
    if not scaled.is_finite() or not 0 <= scaled <= 20000:
        raise ValueError('坯料尺寸超出加工范围')
    return int(scaled.to_integral_value(rounding=ROUND_CEILING))


def grade(value):
    cleaned = normalize('NFKC',value).strip().upper().replace(' ', '')
    if not fullmatch(r'[A-Z0-9][A-Z0-9.-]{1,19}',cleaned):
        raise ValueError('牌号格式无效')
    return cleaned


def instant(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError('炉批时间必须含时区')
    return stamp


def identifier(raw,key):
    value = normalize('NFKC',raw[key]).strip()
    if not value or len(value)>60:
        raise ValueError('生产单及炉台编号须保留可追溯值')
    return value


def from_ticket(case):
    row = case['order']
    form = FORM_LABELS.get(row['form'],row['form'])
    dimensions = tuple(mm(side,row['unit']) for side in row['cross'])
    if form not in AVAILABLE_FORMS or len(dimensions)!=2 or min(dimensions)<10:
        raise ValueError('截面形状或尺寸无效')
    if form=='圆棒' and dimensions[0]!=dimensions[1]:
        raise ValueError('圆棒规格只允许同一径向尺寸')
    cutoff = instant(case['as_of'])
    deadline = instant(row['latest_release'])
    quantity = int(row['quantity'])
    if isinstance(row['quantity'],bool) or quantity!=Decimal(str(row['quantity'])):
        raise ValueError('锻件用量必须是整件数量')
    if not 1 <= quantity <= 60 or not isinstance(row['critical'],bool):
        raise ValueError('订单数量、放行日期或工序等级不成立')
    if (deadline-cutoff).total_seconds()<0:
        raise ValueError('计划投炉时点不得早于工单')
    length = mm(row['length'],row['unit'])
    machining = mm(row['machining_mm'])
    maximum = mm(row['tolerance_mm'])
    kerf = mm(row['saw_kerf_mm'])
    if not 20 <= length <= 2500 or machining > maximum or not 1 <= kerf <= 12:
        raise ValueError('余量、锯损和下料长度不匹配')
    if maximum>120 or machining>40:
        raise ValueError('余量超出库存车间允许的上限')
    if deadline-cutoff > timedelta(days=7):
        raise ValueError('即时库存用料单跨度不得超过七天')
    return BilletOrder(identifier(row,'id'),grade(row['grade']),form,dimensions,length,quantity,maximum,machining,kerf,
                       1 if row['critical'] else 3,cutoff,deadline,row['critical'],identifier(row,'furnace'))


def restrictions(query):
    parts = set(split(r'[\s，,、]+',normalize('NFKC',query).strip()))
    valid = {'替代','全部','原牌号','同形状','现货',''}
    return {'allow_substitution':'原牌号' not in parts,'same_form':'同形状' in parts,
            'available_now':'现货' in parts,'unknown':sorted(parts-valid)}
