from math import ceil
from .contracts import CutBar,Layout,REUSABLE_TAIL_MM


def axial_limit(billet,blank,kerf):
    if min(billet,blank,kerf)<=0:
        return 0
    whole,tail = divmod(billet,blank+kerf)
    return whole + int(tail==blank)


def balance(quantity,minimum_bars,capacity):
    if min(quantity,minimum_bars,capacity)<=0 or minimum_bars>quantity:
        raise ValueError('排样数量与棒料分割不成立')
    base, extra = divmod(quantity,minimum_bars)
    if base + bool(extra) > capacity:
        raise ValueError('切分结果超出单棒容纳量')
    return (base+1,)*extra + (base,)*(minimum_bars-extra)


def layout(spec,quantity,blank,kerf):
    if not 1<=quantity<=60 or not 0<=spec.transverse_waste<=1:
        raise ValueError('工单用量与横向损耗需要可核验')
    capacity = axial_limit(spec.usable_mm,blank,kerf)
    if capacity==0:
        return None
    used = ceil(quantity/capacity)
    if used>spec.bars:
        return None
    dispatch = balance(quantity,used,capacity)
    losses,tails = [],[]
    for count in dispatch:
        exact_face = spec.usable_mm==count*blank+(count-1)*kerf
        lost = (count-int(exact_face))*kerf
        leftover = spec.usable_mm-count*blank-lost
        if leftover < 0:
            raise ValueError('排样破坏长度守恒')
        losses.append(lost)
        tails.append(leftover)
    total,product = used*spec.usable_mm,quantity*blank
    conserved = sum(tail for tail in tails if tail>=REUSABLE_TAIL_MM)
    scrap = sum(tail for tail in tails if tail<REUSABLE_TAIL_MM)
    waste = (sum(losses)+scrap+product*spec.transverse_waste)/total
    return Layout(spec.id,dispatch,tuple(tails),used,total,product,sum(losses),conserved,scrap,waste)


def cut_proof(layout):
    consumed = layout.finished_mm+layout.kerf_mm+layout.retained_offcuts_mm+layout.scrap_offcuts_mm
    reusable_bars = sum(tail>=REUSABLE_TAIL_MM for tail in layout.offcuts_mm)
    return {'difference_mm':layout.input_mm-consumed,'reusable_offcuts':reusable_bars,
            'mean_cut_piece_mm':layout.finished_mm/sum(layout.pieces_per_bar),
            'material_used_percent':round(layout.finished_mm/layout.input_mm*100,3),
            'reusable_percent':round(layout.retained_offcuts_mm/layout.input_mm*100,3)}


def demand_fit(stock,quantity,blank,kerf):
    accepted,blocked = [],{}
    for row in stock:
        billet = CutBar(row['id'],row['after_clamp_mm'],row['available'],row['heat'],row['transverse_waste'])
        proposal = layout(billet,quantity,blank,kerf)
        if proposal is None:
            blocked[billet.id] = '同余料规格不能完整供应本批锻件'
        else:
            accepted.append(proposal)
    return sorted(accepted,key=lambda row:(row.waste_fraction,row.id)),blocked
