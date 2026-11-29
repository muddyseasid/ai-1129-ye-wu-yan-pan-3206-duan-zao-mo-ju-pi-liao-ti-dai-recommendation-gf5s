from collections import defaultdict
from datetime import datetime
from heapq import heappop,heappush
from .contracts import Link,MAX_RISK_POINTS,Route


def from_rule(raw):
    since,until = (datetime.fromisoformat(raw[key]) for key in ('valid_from','valid_until'))
    rating = int(raw['rating'])
    hours = int(raw['added_hours'])
    if since.utcoffset() is None or until.utcoffset() is None or since>=until:
        raise ValueError('换料指令需要有效的带时区起止时间')
    if raw['original']==raw['alternate'] or not 1<=rating<=12 or not 0<=hours<=48:
        raise ValueError('替代关系含自循环或超限代价')
    if not raw['approval'] or not isinstance(raw['critical_allowed'],bool):
        raise ValueError('缺少换料授权及关键件审批')
    return Link(raw['original'],raw['alternate'],rating,raw['approval'],since,until,raw['furnace'],
                raw['critical_allowed'],hours)


def paths_by_grade(edges,ticket,allowed):
    origin = ticket['grade']
    cutoff = datetime.fromisoformat(ticket['cutoff'])
    by_source = defaultdict(list)
    for edge in edges:
        if edge.valid_from<=cutoff<edge.valid_until and (not ticket['critical'] or edge.critical_allowed):
            if edge.furnace in ('*',ticket['furnace']):
                by_source[edge.original].append(edge)
    queue = [(0,0,(origin,),())]
    candidates = defaultdict(list)
    while queue:
        risk,extra,grades,rules = heappop(queue)
        last = grades[-1]
        previous = candidates[last]
        if not any(route.risk<=risk and route.extra_hours<=extra for route in previous):
            previous.append(Route(grades,rules,risk,extra))
        if not allowed or len(rules)>=ticket['max_steps']:
            continue
        for edge in by_source[last]:
            if edge.alternate not in grades and risk+edge.rating<=MAX_RISK_POINTS:
                heappush(queue,(risk+edge.rating,extra+edge.added_hours,(*grades,edge.alternate),(*rules,edge.approval)))
    return candidates


def paths(edges,ticket,allowed):
    return {key:routes[0] for key,routes in paths_by_grade(edges,ticket,allowed).items()}


def with_capacity(alternatives,time_budget):
    return {key: admissible[0] for key,routes in alternatives.items()
            if (admissible := [route for route in routes if route.extra_hours<=time_budget])}


def classify(certs, routes, latest_hours):
    uses,blocked = {},{}
    for heat,row in certs.items():
        route = routes.get(row['grade'])
        if route is None:
            blocked[heat] = '无生效替代路径'
        elif route.extra_hours > latest_hours:
            blocked[heat] = '替代热处理超出投炉时限'
        else:
            uses[heat] = route
    return uses, blocked
