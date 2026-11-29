from dataclasses import asdict
from .cut_patterns import cut_proof,demand_fit


def run(case,prior):
    ticket = prior['billet_request']['ticket']
    plans, rejected = demand_fit(prior['stock_geometry']['eligible'],ticket['quantity'],
                                 ticket['purchase_piece_min_mm'],ticket['saw_kerf_mm'])
    packaged = []
    for plan in plans:
        rows = asdict(plan)
        evidence = cut_proof(plan)
        rows.update(audit=evidence,pieces_per_bar=list(plan.pieces_per_bar),offcuts_mm=list(plan.offcuts_mm),
                    ledger_ok=evidence['difference_mm']==0)
        packaged.append(rows)
    return {'layouts':packaged,'rejected':rejected,'reusable_shortest_mm':160}
