from dataclasses import asdict
from .release_rank import rank


def run(case,prior):
    request = prior['billet_request']
    ticket = request['ticket']
    proposals, rejected = rank(prior['stock_geometry']['eligible'],prior['cut_yield']['layouts'],
                               prior['grade_paths']['paths'],prior['heat_certificates']['accepted'],ticket,
                               prior['grade_paths']['alternate_paths'])
    errors = request['query_rules']['unknown']
    result = [asdict(row) | {'score':round(row.details.score,5),'reason':row.clearance}
              for row in proposals] if not errors else []
    stops = tuple(key for key in ('heat_certificates','grade_paths','stock_geometry','cut_yield')
                  if prior[key]['rejected'])
    rejections = {key:prior[key]['rejected'] for key in stops}
    return {'rejections_by_stage':rejections,'results':result,'deadline':ticket['latest_release'],'order_id':ticket['id'],
            'status':'待复核放行' if result else '需转外采或工艺复核','rejected':rejected,
            'unsupported_query_words':errors}
