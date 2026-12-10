"""Catalog-constrained, read-only shopping trip optimizer (stdlib only)."""
from collections import Counter,defaultdict
import logging
log=logging.getLogger('receipt.optimizer')
PRIORITY=['Eurospin','Lidl','Smart - Birkirkara','Pavi/Pama',"Carter's - Tarxien",'Wenzhou - Gzira']
STORE_ALIASES={'Smart':'Smart - Birkirkara',"Carter's":"Carter's - Tarxien",'Wenzhou':'Wenzhou - Gzira'}
def store(s):return STORE_ALIASES.get(s,s)
def key(s):return str(s).strip().casefold()
def optimize_shopping_list(ingredients,history,availability,existing_lists=None,preferences=None,min_count=2,equal_ratio=.70):
    """availability maps exact item names to confirmed stores; never guesses stock."""
    if not 0<equal_ratio<=1 or min_count<2:raise ValueError('Invalid thresholds')
    if availability is None:raise ValueError('Confirmed catalog availability required')
    existing_lists=existing_lists or {};preferences=preferences or {}
    known={key(k):list(dict.fromkeys(store(s) for s in v)) for k,v in availability.items()}
    hist={key(k):{store(s):int(n) for s,n in v.items() if int(n)>0} for k,v in history.items()}
    prefs={key(k):store(v) for k,v in preferences.items()}
    requested=list(dict.fromkeys(str(i).strip() for i in ingredients if str(i).strip()))
    loads=Counter({store(s):len(v) for s,v in existing_lists.items()})
    decisions={}; flexible=[]
    rank=lambda s: -PRIORITY.index(s) if s in PRIORITY else -999
    for item in requested:
        k=key(item);allowed=known.get(k,[]);counts=hist.get(k,{})
        explicit=prefs.get(k)
        if explicit:
            if allowed and explicit not in allowed:
                decisions[item]={'store':None,'reason':'preference_not_catalog_confirmed','eligible_stores':allowed};continue
            decisions[item]={'store':explicit,'reason':'explicit_preference'};loads[explicit]+=1;continue
        if not allowed:
            decisions[item]={'store':'Lidl','reason':'unmatched_catalog_fallback_unconfirmed'};loads['Lidl']+=1;continue
        observed={s:n for s,n in counts.items() if s in allowed}
        if not observed or max(observed.values())<min_count:
            chosen=max(allowed,key=rank);decisions[item]={'store':chosen,'reason':'catalog_priority_fallback'};loads[chosen]+=1;continue
        maximum=max(observed.values())
        eligible=[s for s,n in observed.items() if n>=min_count and n/maximum>=equal_ratio]
        if len(eligible)>1:flexible.append((item,eligible,observed));continue
        chosen=max(observed,key=lambda s:(observed[s],rank(s)))
        decisions[item]={'store':chosen,'reason':'strong_purchase_history'};loads[chosen]+=1
    while flexible:
        # Consolidate global flexible coverage, avoiding new stops where possible.
        uncovered=[f for f in flexible if not any(loads[s]>0 for s in f[1])]
        if uncovered:
            coverage=Counter(s for _,ss,_ in uncovered for s in ss)
            target=max(coverage,key=lambda s:(coverage[s],loads[s],rank(s)))
            batch=[f for f in flexible if target in f[1]]
        else:
            item,eligible,counts=flexible[0]
            target=max(eligible,key=lambda s:(loads[s],counts[s],rank(s)))
            batch=[flexible[0]]
        for item,eligible,counts in batch:
            decisions[item]={'store':target,'reason':'trip_consolidation','eligible_stores':sorted(eligible),'history':counts}
            loads[target]+=1;flexible.remove((item,eligible,counts))
    lists=defaultdict(list)
    for item in requested:
        if decisions[item]['store']:lists[decisions[item]['store']].append(item)
    log.info('optimizer=complete items=%s stores=%s unassigned=%s',len(requested),len(lists),sum(d['store'] is None for d in decisions.values()))
    return {'mode':'proposal_only','assignments':decisions,'proposed_lists':dict(lists),'unassigned':[i for i in requested if not decisions[i]['store']]}
