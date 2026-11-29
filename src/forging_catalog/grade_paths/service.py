from dataclasses import asdict
from datetime import datetime
from .qualification import classify,from_rule,paths_by_grade,with_capacity


def run(case,prior):
    source = prior['billet_request']
    ticket = source['ticket']
    rights = source['query_rules']
    sheets = prior['heat_certificates']['accepted']
    rules,invalid = [],[]
    for position,row in enumerate(case.get('substitutions',())):
        try:
            rules.append(from_rule(row))
        except (KeyError,ValueError,TypeError) as exc:
            invalid.append({'record':position,'reason':str(exc)})
    options = paths_by_grade(rules,ticket,rights['allow_substitution'])
    hours = (datetime.fromisoformat(ticket['latest_release'])-datetime.fromisoformat(ticket['cutoff'])).total_seconds()/3600
    current = with_capacity(options,hours)
    fallback = {key:routes[0] for key,routes in options.items()}
    valid,rejected = classify(sheets,fallback | current,hours)
    alternative = {heat:[asdict(route) for route in options[row['grade']] if route.extra_hours<=hours]
                   for heat,row in sheets.items() if heat in valid}
    # 未按投炉时限截断的非劣路线，供同班排程判断“能否等下一炉走低风险路线”。
    route_options = {heat:[asdict(route) for route in options[row['grade']]]
                     for heat,row in sheets.items() if row['grade'] in options}
    return {'paths':{key:asdict(route) for key,route in valid.items()},'rejected':rejected,
            'reachable_grades':sorted(options),'alternate_paths':alternative,'route_options':route_options,
            'invalid':invalid}
