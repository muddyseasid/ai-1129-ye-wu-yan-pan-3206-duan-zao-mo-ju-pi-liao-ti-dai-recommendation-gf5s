from dataclasses import asdict
from .work_order import from_ticket,restrictions


def run(case,prior):
    item = from_ticket(case)
    serialized = asdict(item)
    shapes = {'轴向原长':item.length_mm,'夹持加工':item.machining_mm*2,'每刀锯缝':item.saw_kerf_mm}
    serialized.update(size_breakdown_mm=shapes,cutoff=item.cutoff.isoformat(),latest_release=item.latest_release.isoformat(),
                      cross_mm=list(item.cross_mm),purchase_piece_min_mm=item.length_mm + 2*item.machining_mm)
    return {'ticket':serialized,'query_rules':restrictions(case.get('query','')), 'length_unit':'mm'}
