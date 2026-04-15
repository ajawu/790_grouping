import pandas as pd
import itertools
import random
import re
import math
from collections import defaultdict, Counter
from copy import deepcopy

random.seed(42)

df = pd.read_excel('/Users/ajawudavid/Desktop/grouping/group_responses.xlsx')

students = []
for i, row in df.iterrows():
    fn = str(row['First name']).strip()
    ln = str(row['Last name']).strip()
    dept = str(row['Programme']).strip()
    interest_col = 'Enter the subject area you are interested in. e.g. Agriculture, education, finance, banking, law and security e.t.c (Optional)'
    comfort_col = 'On a scale of 1 to 10, how comfortable are you with the course material? (1 = not comfortable, 10 = very comfortable)'
    interest = str(row[interest_col]).strip().lower() if pd.notna(row[interest_col]) else ''
    comfort = float(row[comfort_col]) if pd.notna(row[comfort_col]) else 4.0
    p1 = str(row['Partner 1']).strip() if pd.notna(row['Partner 1']) else ''
    p2 = str(row['Partner 2']).strip() if pd.notna(row['Partner 2']) else ''
    sid = str(row['Student ID number']).strip()

    students.append({
        'idx': len(students), 'first': fn, 'last': ln,
        'name': f"{fn} {ln}".strip(),
        'dept': dept, 'interest': interest, 'comfort': comfort,
        'p1_raw': p1, 'p2_raw': p2, 'sid': sid,
    })

dc = Counter(s['dept'] for s in students)
print(f"Total: {len(students)}")
for d, c in dc.most_common():
    print(f"  {d}: {c}")

# ---- Partner resolution ----
def resolve(raw, self_idx):
    if not raw: return None
    raw_clean = re.sub(r'\(.*?\)', '', raw.lower()).strip()
    raw_clean = re.sub(r'^mrs?\s+', '', raw_clean).strip()
    raw_clean = re.sub(r'^\d+\s*', '', raw_clean).strip()

    # Normalize apostrophes
    raw_clean = raw_clean.replace('\u2018', "'").replace('\u2019', "'").replace('\u0060', "'")

    # Discard known non-existent
    if raw_clean in ['nabil yusuf', 'nabir yusuf', 'john']:
        return None

    # Sophie -> Safiya
    if raw_clean in ['sophie', 'sofiya']:
        return next((s['idx'] for s in students if s['first'].lower() == 'safiya'), None)
    # Aisha/Aishat -> Aishat Baba
    if raw_clean in ['aisha', 'aishat']:
        return next((s['idx'] for s in students if s['first'].lower() == 'aishat' and s['last'].lower() == 'baba'), None)
    # Abdulsattar variants
    if any(v in raw_clean for v in ['abdulsattar', 'abdulsaltar', 'abdulsatter']):
        return next((s['idx'] for s in students if s['first'].lower() == 'abdulsattar' and s['last'].lower() == 'beyioku'), None)
    # Steve/Stephen
    if raw_clean in ['steve', 'stephen']:
        return next((s['idx'] for s in students if s['first'].lower() == 'stephen' and s['last'].lower() == 'ayeni'), None)
    # Freda
    if 'freda' in raw_clean:
        return next((s['idx'] for s in students if s['first'].lower() == 'freda'), None)
    # Gabriella / Ojima
    if raw_clean in ["gabriella ob'lama", 'gabriella oblama', 'gabriella']:
        return next((s['idx'] for s in students if s['first'].lower() == 'ojima'), None)
    # Precious Ekpo variants
    if 'ekpo' in raw_clean or ('precious' in raw_clean and 'emmanuel' in raw_clean):
        return next((s['idx'] for s in students if s['first'].lower() == 'precious' and s['last'].lower() == 'ekpo'), None)
    # Ademola Ojo
    if raw_clean in ['ademola ojo', 'ademola']:
        return next((s['idx'] for s in students if s['first'].lower() == 'ademola' and s['last'].lower() == 'ojo'), None)
    # Ayobami Moses (full name only — avoid ambiguity with Ayobami Gegeoju)
    if raw_clean == 'ayobami moses':
        return next((s['idx'] for s in students if s['first'].lower() == 'ayobami' and s['last'].lower() == 'moses'), None)
    # Elijah
    if raw_clean == 'elijah':
        return next((s['idx'] for s in students if s['first'].lower() == 'elijah'), None)
    # Precious Ekpo (bare "precious ekpo")
    if raw_clean == 'precious ekpo':
        return next((s['idx'] for s in students if s['first'].lower() == 'precious' and s['last'].lower() == 'ekpo'), None)

    # Full name match
    for s in students:
        if s['idx'] == self_idx: continue
        if raw_clean == s['name'].lower() or raw_clean == f"{s['first'].lower()} {s['last'].lower()}":
            return s['idx']
    # First name match (only if unambiguous)
    matches = [s for s in students if s['first'].lower() == raw_clean and s['idx'] != self_idx]
    if len(matches) == 1:
        return matches[0]['idx']

    return None

for s in students:
    s['p1'] = resolve(s['p1_raw'], s['idx'])
    s['p2'] = resolve(s['p2_raw'], s['idx'])

# Fixes
# Favour's "Zainab" -> Zainab Sulaiman (CS)
favour_idx = next(s['idx'] for s in students if s['first'].lower() == 'favour' and s['last'].lower() == 'yusuf')
zainab_cs_idx = next(s['idx'] for s in students if s['first'].lower() == 'zainab' and s['last'].lower() == 'sulaiman')
students[favour_idx]['p2'] = zainab_cs_idx

# Ademola P2 = himself -> None
ademola_idx = next(s['idx'] for s in students if s['first'].lower() == 'ademola' and s['last'].lower() == 'ojo')
students[ademola_idx]['p2'] = None

print("\n=== Partner Resolution ===")
for s in students:
    if s['p1_raw'] or s['p2_raw']:
        p1n = students[s['p1']]['name'] if s['p1'] is not None else f"UNRESOLVED({s['p1_raw']})"
        p2n = students[s['p2']]['name'] if s['p2'] is not None else f"UNRESOLVED({s['p2_raw']})"
        print(f"  {s['name']}: P1={p1n}, P2={p2n}")

# Mutual pairs with position detail
mutual_pairs = set()
# Build a lookup: for each pair, what positions do they hold each other at?
# pair_positions[(a,b)] = {'a_has_b': 'p1'|'p2', 'b_has_a': 'p1'|'p2'}
pair_positions = {}
for s in students:
    for slot, t in [('p1', s['p1']), ('p2', s['p2'])]:
        if t is None: continue
        other = students[t]
        is_mutual = s['idx'] in [other['p1'], other['p2']]
        if is_mutual:
            pair = tuple(sorted([s['idx'], t]))
            mutual_pairs.add(pair)
            if pair not in pair_positions:
                pair_positions[pair] = {}
            if s['idx'] == pair[0]:
                pair_positions[pair]['a_has_b'] = slot
            else:
                pair_positions[pair]['b_has_a'] = slot

def get_pref_weight(s_idx, t_idx):
    """Get weight for s preferring t, considering mutual status and position."""
    pair = tuple(sorted([s_idx, t_idx]))
    is_mutual = pair in mutual_pairs
    
    if not is_mutual:
        # One-way: check if t is s's P1 or P2
        s = students[s_idx]
        if s['p1'] == t_idx:
            return 0.3   # one-way P1
        else:
            return 0.15  # one-way P2
    
    # Mutual: determine position alignment
    pos = pair_positions.get(pair, {})
    a_slot = pos.get('a_has_b', None)
    b_slot = pos.get('b_has_a', None)
    
    if a_slot == 'p1' and b_slot == 'p1':
        return 1.0   # both P1
    elif (a_slot == 'p1' and b_slot == 'p2') or (a_slot == 'p2' and b_slot == 'p1'):
        return 0.7   # P1/P2 mismatch
    elif a_slot == 'p2' and b_slot == 'p2':
        return 0.5   # both P2
    else:
        return 0.7   # fallback mutual

print(f"\n=== Mutual Pairs ({len(mutual_pairs)}) ===")
for a, b in sorted(mutual_pairs):
    pos = pair_positions.get((a,b), {})
    w = get_pref_weight(a, b)
    print(f"  {students[a]['name']} <-> {students[b]['name']} ({students[a]['dept']} / {students[b]['dept']}) | positions: {pos} | weight: {w}")

# ---- Scoring ----
def score_group(group_indices):
    group = [students[i] for i in group_indices]
    gi_set = set(group_indices)
    n = len(group)

    dept_counts = defaultdict(int)
    for s in group:
        dept_counts[s['dept']] += 1
    num_depts = len(dept_counts)
    max_c = max(dept_counts.values())

    # Programme (max 5)
    if n >= 5 and max_c > 3:
        prog_score = 0.0
    elif n == 6 and num_depts == 3 and all(c == 2 for c in dept_counts.values()):
        prog_score = 5.0
    elif n == 3 and num_depts == 3:
        prog_score = 5.0
    elif num_depts == 3:
        prog_score = max(0, 4.5 - (max_c - 2) * 0.75)
    elif num_depts == 2:
        prog_score = 2.5
    else:
        prog_score = 0.5

    # Preference (max 1.5) - position-aware weighting
    weighted_hits = 0
    max_weighted = 0
    for s in group:
        for t in [s['p1'], s['p2']]:
            if t is None: continue
            w = get_pref_weight(s['idx'], t)
            max_weighted += w
            if t in gi_set:
                weighted_hits += w
    if max_weighted > 0:
        pref_score = 1.5 * (weighted_hits / max_weighted)
    else:
        pref_score = 0.75

    # Comfort (max 2.0)
    avg = sum(s['comfort'] for s in group) / n
    comfort_score = 2.0 * (avg / 10.0)

    # Interest (max 1.5)
    non_blank = [s['interest'] for s in group if s['interest'] and s['interest'] != 'nan']
    if len(non_blank) <= 1:
        interest_score = 1.0
    else:
        pairs = matches = 0
        for a, b in itertools.combinations(non_blank, 2):
            pairs += 1
            wa = set(re.split(r'[,\s]+', a.replace('and', ' '))) - {''}
            wb = set(re.split(r'[,\s]+', b.replace('and', ' '))) - {''}
            if wa & wb:
                matches += 1
        interest_score = 1.5 * (matches / pairs) if pairs else 1.0

    return prog_score + pref_score + comfort_score + interest_score, {
        'programme': round(prog_score, 2),
        'preference': round(pref_score, 2),
        'comfort': round(comfort_score, 2),
        'interest': round(interest_score, 2),
    }

# ---- Grouping ----
by_dept = defaultdict(list)
for s in students:
    by_dept[s['dept']].append(s['idx'])

cs = by_dept['Computer Science'][:]
se = by_dept['Software Engineering'][:]
it = by_dept['IT'][:]
print(f"\nCS={len(cs)}, SE={len(se)}, IT={len(it)}, Total={len(students)}")
print(f"Groups: {len(students)//6} x 6 + remainder {len(students)%6}")

def make_initial():
    c, s, i = cs[:], se[:], it[:]
    random.shuffle(c); random.shuffle(s); random.shuffle(i)
    groups = []
    bal = min(len(c)//2, len(s)//2, len(i)//2)
    for _ in range(bal):
        groups.append([c.pop(), c.pop(), s.pop(), s.pop(), i.pop(), i.pop()])
    remaining = c + s + i
    random.shuffle(remaining)
    while len(remaining) >= 6:
        groups.append(remaining[:6])
        remaining = remaining[6:]
    if remaining:
        groups.append(remaining)
    return groups

def total_score(groups):
    return sum(score_group(g)[0] for g in groups)

best_ever = None
best_ever_score = -999

for restart in range(15):
    random.seed(restart * 11 + 7)
    current = make_initial()
    cur_score = total_score(current)
    best = deepcopy(current)
    best_score = cur_score

    temp = 3.0
    for step in range(100000):
        candidate = deepcopy(current)
        g1i, g2i = random.sample(range(len(candidate)), 2)
        if not candidate[g1i] or not candidate[g2i]: continue
        i1 = random.randrange(len(candidate[g1i]))
        i2 = random.randrange(len(candidate[g2i]))
        candidate[g1i][i1], candidate[g2i][i2] = candidate[g2i][i2], candidate[g1i][i1]

        cand_score = total_score(candidate)
        delta = cand_score - cur_score
        if delta > 0 or random.random() < math.exp(delta / max(temp, 0.01)):
            current = candidate
            cur_score = cand_score
            if cur_score > best_score:
                best = deepcopy(current)
                best_score = cur_score
        temp *= 0.99997

    if best_score > best_ever_score:
        best_ever = deepcopy(best)
        best_ever_score = best_score

# ---- Output ----
print(f"\n{'='*60}")
print(f"FINAL GROUPS — Score: {best_ever_score:.2f}")
print(f"{'='*60}\n")

total = 0
sorted_groups = sorted(best_ever, key=lambda g: -score_group(g)[0])
for gi, g in enumerate(sorted_groups):
    sc, bd = score_group(g)
    total += sc
    members = [students[i] for i in g]
    depts = defaultdict(int)
    for m in members: depts[m['dept']] += 1
    dept_str = ', '.join(f"{d}:{c}" for d, c in sorted(depts.items()))

    print(f"GROUP {gi+1} (size={len(g)}) | Score: {sc:.2f}/10 | {dept_str}")
    print(f"  prog={bd['programme']} pref={bd['preference']} comfort={bd['comfort']} interest={bd['interest']}")
    for m in members:
        prefs = []
        for label, t in [('P1', m['p1']), ('P2', m['p2'])]:
            if t is None: continue
            pair = tuple(sorted([m['idx'], t]))
            mtype = "M" if pair in mutual_pairs else "1w"
            hit = '✓' if t in g else '✗'
            prefs.append(f"{students[t]['name']}({hit},{mtype})")
        pref_str = ', '.join(prefs) if prefs else '-'
        print(f"    {m['name']:25s} | {m['dept']:22s} | comfort={m['comfort']:.0f} | {pref_str}")
    print()

print(f"Total: {total:.2f} | Average: {total/len(sorted_groups):.2f}/10")
