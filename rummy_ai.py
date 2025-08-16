
"""
Rummy AI — Pro version
Features:
- Wild-joker support (per-deal rank treated as jokers)
- Printed JOKER support
- Improved grouping (pure sequence, impure sequence using jokers, sets)
- Suggest discard and pickup decisions
"""

from collections import defaultdict
import itertools

RANK_ORDER = ['A','2','3','4','5','6','7','8','9','10','J','Q','K']
RANK_TO_VAL = {r:i+1 for i,r in enumerate(RANK_ORDER)}
VAL_TO_RANK = {v:r for r,v in RANK_TO_VAL.items()}
RANK_POINTS = {**{str(i):i for i in range(2,11)}, **{'A':10,'J':10,'Q':10,'K':10}}

def normalize_card(card):
    c = card.strip().upper()
    if c == 'JOKER':
        return 'JOKER'
    suit_map = {'H':'♥','D':'♦','C':'♣','S':'♠'}
    if c and c[-1] in suit_map and not c.endswith(('♥','♦','♣','♠')):
        rank = c[:-1]
        suit = suit_map[c[-1]]
        return f"{rank}{suit}"
    if c and c[-1] in '♥♦♣♠':
        return c
    return c

def parse_hand(text):
    if not text:
        return []
    parts = [p.strip() for p in text.split(',') if p.strip()]
    out = []
    for p in parts:
        if p.strip().upper() == 'JOKER':
            out.append('JOKER')
        else:
            out.append(normalize_card(p))
    return out

def rank(card):
    if card == 'JOKER': return 'JOKER'
    return card[:-1]

def suit(card):
    if card == 'JOKER': return None
    return card[-1]

def is_wild(card, wild_rank):
    if card == 'JOKER': return True
    if wild_rank is None: return False
    r = rank(card)
    return r == wild_rank

def group_candidates(hand, wild_rank=None):
    """
    Return candidate groups (pure sequences, impure with jokers/wilds, sets)
    and counts of available jokers (printed + wilds considered separately)
    """
    jokers = [c for c in hand if c=='JOKER']
    wilds = [c for c in hand if wild_rank and rank(c)==wild_rank and c!='JOKER']
    non_special = [c for c in hand if c!='JOKER' and not (wild_rank and rank(c)==wild_rank)]
    # Build pure sequences from non_special by suit
    by_suit = defaultdict(list)
    for c in non_special:
        by_suit[suit(c)].append(rank(c))
    pure_seqs = []
    for s, ranks in by_suit.items():
        vals = sorted(RANK_TO_VAL[r] for r in ranks if r in RANK_TO_VAL)
        start = 0
        for i in range(1, len(vals)+1):
            if i==len(vals) or vals[i] != vals[i-1]+1:
                run = vals[start:i]
                if len(run) >= 3:
                    seq = [f"{VAL_TO_RANK[v]}{s}" for v in run]
                    pure_seqs.append({'type':'pure_seq','cards':seq})
                start = i
    # Sets from non_special
    by_rank = defaultdict(list)
    for c in non_special:
        by_rank[rank(c)].append(c)
    sets = []
    for r, cs in by_rank.items():
        if len(set(suit(c) for c in cs)) >= 3:
            seen = set(); uniq = []
            for c in cs:
                if suit(c) not in seen:
                    uniq.append(c); seen.add(suit(c))
            sets.append({'type':'set','cards': uniq[:3]})
    # We will consider adding jokers/wilds later to incomplete groups
    groups = pure_seqs + sets
    spare_jokers = len(jokers)
    spare_wilds = len(wilds)
    return groups, spare_jokers, spare_wilds

def complete_with_specials(groups, spare_jokers, spare_wilds):
    # Greedily fill groups of size<3 using available jokers/wilds
    used_j = 0; used_w = 0
    enriched = []
    for g in groups:
        need = max(0, 3 - len(g['cards']))
        use_j = min(need, spare_jokers - used_j)
        use_w = min(need - use_j, spare_wilds - used_w)
        g2 = dict(g)
        g2['used_jokers'] = use_j
        g2['used_wilds'] = use_w
        used_j += use_j; used_w += use_w
        enriched.append(g2)
    return enriched, spare_jokers - used_j, spare_wilds - used_w

def deadwood_and_protection(hand, groups):
    used = set()
    for g in groups:
        for c in g.get('cards',[]):
            used.add(c)
    deadwood = [c for c in hand if c not in used and c!='JOKER']
    return deadwood

def potential_links(card, hand, wild_rank=None):
    if card=='JOKER': return 999
    if wild_rank and rank(card)==wild_rank: return 999
    r = rank(card); s = suit(card)
    if r not in RANK_TO_VAL: return 0
    v = RANK_TO_VAL[r]
    neighbors = {v-2,v-1,v+1,v+2}
    suit_vals = [RANK_TO_VAL.get(rank(c), -99) for c in hand if suit(c)==s and c!=card and not (wild_rank and rank(c)==wild_rank)]
    suit_links = sum(1 for x in suit_vals if x in neighbors)
    same_rank = sum(1 for c in hand if rank(c)==r and c!=card and not (wild_rank and rank(c)==wild_rank))
    return suit_links*2 + same_rank*3

def suggest_discard(hand_text, wild_rank=None):
    hand = parse_hand(hand_text) if isinstance(hand_text, str) else hand_text
    if len(hand) == 0:
        return {'error':'Empty hand'}
    groups, spare_jokers, spare_wilds = group_candidates(hand, wild_rank)
    groups, spare_jokers, spare_wilds = complete_with_specials(groups, spare_jokers, spare_wilds)
    protected = set().union(*[set(g.get('cards',[])) for g in groups]) if groups else set()
    candidates = []
    for c in hand:
        if c=='JOKER' or (wild_rank and rank(c)==wild_rank):
            # avoid discarding special unless necessary
            continue
        conn = potential_links(c, hand, wild_rank)
        pts = RANK_POINTS.get(rank(c), 10)
        is_prot = c in protected
        # prefer discarding cards outside protected groups, with low connectivity, but higher points
        score = (0 if is_prot else 1, -conn, pts)
        candidates.append((score, c))
    if not candidates:
        # fallback: if only specials present, suggest lowest-value special (!) or random
        non_special = [c for c in hand if c!='JOKER' and not (wild_rank and rank(c)==wild_rank)]
        chosen = non_special[0] if non_special else hand[0]
        return {'suggest_discard': chosen, 'groups': groups, 'spare_jokers':spare_jokers, 'spare_wilds':spare_wilds}
    candidates.sort(reverse=True)
    chosen = candidates[0][1]
    deadwood = deadwood_and_protection(hand, groups)
    return {'suggest_discard': chosen, 'groups': groups, 'spare_jokers':spare_jokers, 'spare_wilds':spare_wilds, 'deadwood_points': sum(RANK_POINTS.get(rank(c),10) for c in deadwood)}

def forms_meld_with(card, hand, wild_rank=None):
    if card=='JOKER': return True
    if wild_rank and rank(card)==wild_rank: return True
    # set possibility
    same_rank = [c for c in hand if rank(c)==rank(card) and c!='JOKER' and (not (wild_rank and rank(c)==wild_rank))]
    jokers = [c for c in hand if c=='JOKER']
    wilds = [c for c in hand if wild_rank and rank(c)==wild_rank and c!='JOKER']
    if len(same_rank) + len(jokers) + len(wilds) >= 2:
        return True
    # sequence possibility
    s = suit(card)
    vals = [RANK_TO_VAL.get(rank(c), -99) for c in hand if suit(c)==s and c!='JOKER' and not (wild_rank and rank(c)==wild_rank)]
    v = RANK_TO_VAL.get(rank(card), -999)
    for start in range(v-2, v+1):
        run = {start, start+1, start+2}
        have = sum(1 for x in run if x in vals or x==v)
        missing = 3 - have
        if missing <= len(jokers) + len(wilds):
            return True
    return False

def suggest_pickup(hand_text, top_text, wild_rank=None):
    hand = parse_hand(hand_text) if isinstance(hand_text, str) else hand_text
    top = parse_hand(top_text)[0] if isinstance(top_text, str) and top_text else None
    if not top:
        return {'pickup': False, 'reason': 'No top card provided.'}
    decision = forms_meld_with(top, hand, wild_rank)
    reason = "Top card completes/extends a meld." if decision else "Top card does not help immediate meld; draw from deck."
    return {'pickup': decision, 'top': top, 'reason': reason}

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--hand', required=True)
    parser.add_argument('--top', default='')
    parser.add_argument('--wild', default='')
    args = parser.parse_args()
    wild = args.wild.strip().upper() if args.wild else None
    disc = suggest_discard(args.hand, wild)
    pick = suggest_pickup(args.hand, args.top, wild)
    print("Hand:", parse_hand(args.hand))
    print("Suggested discard:", disc.get('suggest_discard'))
    print("Pickup?:", pick['pickup'], pick.get('reason'))
