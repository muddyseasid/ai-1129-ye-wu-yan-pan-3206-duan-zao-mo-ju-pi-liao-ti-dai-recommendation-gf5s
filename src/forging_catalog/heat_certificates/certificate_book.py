from datetime import datetime
from .contracts import Certificate,STATES


def read_sheet(raw):
    posted,expires = (datetime.fromisoformat(raw[key]) for key in ('announced','expires'))
    cert = Certificate(raw['heat'],int(raw['version']),raw['grade'],raw['status'],posted,expires,
                       float(raw['hardness']),float(raw['carbon_pct']),raw['ultrasonic'],raw['lab'])
    if posted.utcoffset() is None or expires.utcoffset() is None or expires<posted:
        raise ValueError('炉批证书的签发与有效期无效')
    if cert.status not in STATES or cert.version < 1 or not all((cert.heat,cert.grade,cert.lab)):
        raise ValueError('缺少可追溯的炉批签发信息')
    if cert.status == '可用' and not cert.plausible:
        raise ValueError('炉批实验数值超出复核范围')
    return cert


def select_as_of(certificates, when):
    visible = {}
    conflict = set()
    for cert in certificates:
        if cert.announced>when:
            continue
        prior = visible.get(cert.heat)
        latest = (cert.version,cert.announced)
        if prior is None or latest > (prior.version,prior.announced):
            visible[cert.heat]=cert
            conflict.discard(cert.heat)
        elif latest == (prior.version,prior.announced) and cert!=prior:
            conflict.add(cert.heat)
    return visible, conflict


def chemistry_limits(registry):
    table = {}
    for grade,raw in registry.items():
        carbon = tuple(float(value) for value in raw['carbon_pct'])
        hardness = tuple(float(value) for value in raw['hardness_hb'])
        if len(carbon)!=2 or len(hardness)!=2 or not 0<carbon[0]<=carbon[1]<=2.3 or not 100<=hardness[0]<=hardness[1]<=700:
            raise ValueError('炉批复核区间反向或越界')
        table[grade] = carbon,hardness
    return table


def inside_band(sheet,table):
    tested = table.get(sheet.grade)
    if tested is None:
        return True
    carbon,hardness = tested
    return carbon[0]<=sheet.carbon_pct<=carbon[1] and hardness[0]<=sheet.hardness<=hardness[1]


def verified(certificates, cutoff, release, strict, material_bands=None):
    latest, collision = select_as_of(certificates,cutoff)
    approved, reason = {},{}
    for heat, sheet in sorted(latest.items()):
        if heat in collision:
            reason[heat] = '炉批证同版存在冲突'
        elif sheet.status!='可用':
            reason[heat] = sheet.status
        elif sheet.expires<release:
            reason[heat] = '质保时间不能覆盖计划投炉'
        elif not inside_band(sheet,material_bands or {}):
            reason[heat] = '炉批实验读数超牌号复核区间'
        elif strict and sheet.ultrasonic!='一级':
            reason[heat] = '关键锻件缺少一级超声证据'
        else:
            approved[heat] = sheet
    return approved,reason
