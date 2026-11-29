from dataclasses import asdict
from .stock_shapes import find,measured


def run(case,prior):
    docs = prior['billet_request']
    inventory,invalid = [],[]
    for index,row in enumerate(case.get('inventory',())):
        try:
            inventory.append(measured(row))
        except (KeyError,ValueError,TypeError) as exc:
            invalid.append({'item':index,'reason':str(exc)})
    matched, refused = find(inventory,prior['heat_certificates']['accepted'],prior['grade_paths']['paths'],
                            docs['ticket'],docs['query_rules'])
    return {'eligible':[asdict(row) for row in matched],'rejected':refused,'invalid':invalid}
