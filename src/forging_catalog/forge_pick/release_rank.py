from datetime import datetime,timedelta
from .contracts import Reasons,Recommendation


def score(plan,path,minutes):
    if not 0<=plan['waste_fraction']<=1 or not plan['ledger_ok'] or plan['input_mm']<=0:
        raise ValueError('排样比例或守恒证据无效')
    lost = 44*(1-plan['waste_fraction'])
    grade = 24*(1-min(path['risk']/18,1))
    hours = 14*(1-min(minutes/(8*60),1))
    retrieval = 10/max(1,plan['bar_count'])
    retain = 8*min(plan['retained_offcuts_mm']/plan['input_mm']*2,1)
    return Reasons(lost,grade,hours,retrieval,retain)


def choose_qualification(paths, available, deadline):
    for path in sorted(paths,key=lambda path:(path['risk'],path['extra_hours'],path['rules'])):
        readiness = available+timedelta(hours=path['extra_hours'])
        if readiness<=deadline:
            return path,readiness
    return None,None


def rank(stock,plans,paths,certificates,ticket,alternatives=None):
    known = {row['id']:row for row in stock}
    begin,limit = (datetime.fromisoformat(ticket[key]) for key in ('cutoff','latest_release'))
    accepted,rejected = [],{}
    for plan in plans:
        ident = plan['id']
        physical = known[ident]
        default = paths[physical['heat']]
        possible = (alternatives or {}).get(physical['heat'],[default])
        proof = certificates[physical['heat']]
        arrived = datetime.fromisoformat(physical['ready'])
        path,available_at = choose_qualification(possible,max(arrived,begin),limit)
        if path is None:
            rejected[ident] = '实料入库后再做替代热处理会错过投炉时点'
            continue
        if not plan['ledger_ok']:
            rejected[ident] = '锯切台账不守恒，暂停放行'
            continue
        expires = proof.get('expires')
        if expires and datetime.fromisoformat(expires)<available_at:
            rejected[ident] = '实际到位时点超过炉批有效期'
            continue
        lag = (available_at-begin).total_seconds()/60
        evidence = {'heat_certificate':proof['version'],'certificate_lab':proof['lab'],
                    'approval_path':list(path['rules']),'grade_path':list(path['grades']),'pickup_zone':physical['slot']}
        evidence['readiness_minutes'] = lag
        evidence['tested_approvals'] = len(possible)
        evidence['approval_substitution'] = path!=default
        reason = '原牌号余料可复用' if not path['rules'] else '经工艺替代路径复核'
        accepted.append(Recommendation(ident,physical['title'],ticket['furnace'],physical['grade'],physical['heat'],
                                       reason,available_at.isoformat(),score(plan,path,lag),plan,evidence))
    accepted.sort(key=lambda row:(-row.details.score,row.readiness,row.id))
    return accepted,rejected
