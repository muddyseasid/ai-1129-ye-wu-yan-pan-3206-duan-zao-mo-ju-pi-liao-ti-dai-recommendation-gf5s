from datetime import datetime
from math import ceil,hypot,pi,prod
from .contracts import Remnant,StockChoice


def measured(row):
    ready = datetime.fromisoformat(row['ready'])
    values = tuple(int(item) for item in row['cross_mm'])
    length,clamp,stock,reserved = (int(row[key]) for key in ('length','clamp','stock','reserved'))
    if row['shape'] not in {'圆棒','方坯'} or len(values)!=2 or min(values)<=0:
        raise ValueError('库存截面形状或测量值有误')
    if row['shape']=='圆棒' and values[0]!=values[1]:
        raise ValueError('圆棒实测直径有冲突')
    if ready.utcoffset() is None or not 0<=clamp<length or not 0<=reserved<=stock<=500:
        raise ValueError('库存占用、夹持量或时标无效')
    return Remnant(row['id'],row['heat'],row['grade'],row['title'],row['shape'],values,
                   length,clamp,stock,reserved,row['lot'],ready)


def area(shape,measure):
    return pi*(measure[0]/2)**2 if shape=='圆棒' else prod(measure)


def cross_section(source,ticket,same_form):
    material = sorted(source.transverse)
    needed = sorted(n+2*ticket['machining_mm'] for n in ticket['cross_mm'])
    if same_form and source.shape!=ticket['form']:
        return None
    if source.shape=='圆棒' and ticket['form']=='方坯':
        needed = [ceil(hypot(*needed))]*2
    if any(outer<inner or outer-inner>ticket['tolerance_mm'] for outer,inner in zip(material,needed,strict=True)):
        return None
    final = area(ticket['form'],ticket['cross_mm'])
    return max(0,1-final/area(source.shape,material))


def find(rows,certificates,dependencies,ticket,query):
    open_at = datetime.fromisoformat(ticket['cutoff'])
    release_at = datetime.fromisoformat(ticket['latest_release'])
    accepted,rejected = [],{}
    seen = {}
    duplicates = set()
    for row in rows:
        before = seen.setdefault(row.id,row)
        if row != before:
            duplicates.add(row.id)
    for row in seen.values():
        if row.id in duplicates:
            rejected[row.id] = '相同库存号存在不可对账的实物差异'
            continue
        proof = certificates.get(row.heat)
        if proof is None or proof['grade']!=row.grade or row.heat not in dependencies:
            rejected[row.id] = '实物牌号、炉批证或替代链未能对应'
        elif row.stock-row.reserved<=0 or row.ready>release_at or (query['available_now'] and row.ready>open_at):
            rejected[row.id] = '实料被预留或晚于可用时点'
        else:
            wasted = cross_section(row,ticket,query['same_form'])
            if wasted is None:
                rejected[row.id] = '横截面无法满足机加工余量'
            else:
                accepted.append(StockChoice(row.id,row.heat,row.title,row.length-row.clamp,row.stock-row.reserved,
                                            wasted,row.lot,row.ready.isoformat(),row.grade))
    return sorted(accepted,key=lambda row:row.id),rejected
