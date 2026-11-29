from dataclasses import asdict
from datetime import datetime
from .certificate_book import chemistry_limits,read_sheet,verified


def run(case,prior):
    ticket = prior['billet_request']['ticket']
    cutoff,release = (datetime.fromisoformat(ticket[key]) for key in ('cutoff','latest_release'))
    cards, invalid = [],[]
    for index,raw in enumerate(case.get('certificates',())):
        try:
            cards.append(read_sheet(raw))
        except (KeyError,ValueError,TypeError) as exc:
            invalid.append({'record':index,'reason':str(exc)})
    ranges = chemistry_limits(case.get('material_bands', {}))
    accepted, denied = verified(cards,cutoff,release,ticket['critical'],ranges)
    return {'accepted':{key:asdict(row) | {'announced':row.announced.isoformat(),'expires':row.expires.isoformat()}
                        for key,row in accepted.items()},'rejected':denied,'invalid':invalid,
            'checked_rows':len(cards),'grade_band_ref':ranges,'required_through':release.isoformat()}
