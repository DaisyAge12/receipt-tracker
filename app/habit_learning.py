"""Conservative, read-only receipt observations. Does not mutate catalog or lists."""
import logging
import re
log=logging.getLogger('receipt.habits')
META=re.compile(r'^(?:total|subtotal|vat|tax|cash|card|change|balance|payment|receipt|transaction|date|time|bcrs|deposit|shopping bag)\b',re.I)
def reliable_candidates(parsed, known_names, aliases=None):
    """Return unique matched product names; exclude price-column guesses and unknown OCR."""
    aliases=aliases or {}
    lookup={str(k).casefold():v for k,v in known_names.items()}
    alias={str(k).casefold():v for k,v in aliases.items()}
    found=set(); result=[]
    for item in parsed.get('items',[]):
        name=str(item.get('description','')).strip()
        if META.match(name) or len(re.findall(r'[A-Za-z]',name))<3:continue
        # A column-paired price does not make the product name untrustworthy, but
        # there is no independent OCR confidence for its description. Review it.
        if item.get('price_source')=='column_paired':continue
        key=name.casefold(); matched=lookup.get(key) or alias.get(key)
        if matched and str(matched).casefold() not in found:
            found.add(str(matched).casefold());result.append(matched)
    return result

def habit_summary(receipt_id, store, candidates):
    status='usable' if store and store!='Unknown' and candidates else 'discarded'
    log.info('receipt=%s stage=habits status=%s store=%s trusted_items=%s',receipt_id,status,store,len(candidates))
    return {'status':status,'store':store,'items':candidates}
