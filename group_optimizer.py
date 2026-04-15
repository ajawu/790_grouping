import pandas as pd
import itertools
import random
import re
import math
from collections import defaultdict, Counter
from copy import deepcopy

DISCARD_NAMES = {'nabil yusuf', 'nabir yusuf', 'john'}

# (set of aliases) -> (first, last or None)
EXACT_ALIASES = {
    frozenset(['sophie', 'sofiya']): ('safiya', None),
    frozenset(['aisha', 'aishat']): ('aishat', 'baba'),
    frozenset(['steve', 'stephen']): ('stephen', 'ayeni'),
    frozenset(["gabriella ob'lama", 'gabriella oblama', 'gabriella']): ('ojima', None),
    frozenset(['ademola ojo', 'ademola']): ('ademola', 'ojo'),
    frozenset(['ayobami moses']): ('ayobami', 'moses'),
    frozenset(['elijah']): ('elijah', None),
}

# (substring triggers) -> (first, last or None)
CONTAINS_ALIASES = {
    ('abdulsattar', 'abdulsaltar', 'abdulsatter'): ('abdulsattar', 'beyioku'),
    ('freda',): ('freda', None),
    ('ekpo',): ('precious', 'ekpo'),
}


def load_students(path):
    df = pd.read_excel(path)
    students = []
    for _, row in df.iterrows():
        fn = str(row['First name']).strip()
        ln = str(row['Last name']).strip()
        dept = str(row['Programme']).strip()
        interest_col = 'Enter the subject area you are interested in. e.g. Agriculture, education, finance, banking, law and security e.t.c (Optional)'
        comfort_col = 'On a scale of 1 to 10, how comfortable are you with the course material? (1 = not comfortable, 10 = very comfortable)'
        interest_raw = str(row[interest_col]).strip().lower() if pd.notna(row[interest_col]) else ''
        comfort = float(row[comfort_col]) if pd.notna(row[comfort_col]) else 4.0
        p1_raw = str(row['Partner 1']).strip() if pd.notna(row['Partner 1']) else ''
        p2_raw = str(row['Partner 2']).strip() if pd.notna(row['Partner 2']) else ''
        sid = str(row['Student ID number']).strip()

        if interest_raw and interest_raw != 'nan':
            interest_tokens = set(re.split(r'[,\s]+', interest_raw.replace('and', ' '))) - {''}
        else:
            interest_tokens = set()

        students.append({
            'idx': len(students), 'first': fn, 'last': ln,
            'name': f"{fn} {ln}".strip(),
            'dept': dept, 'interest': interest_raw, 'interest_tokens': interest_tokens,
            'comfort': comfort, 'p1_raw': p1_raw, 'p2_raw': p2_raw, 'sid': sid,
        })
    return students


def build_lookups(students):
    by_first_last = {}
    by_first = defaultdict(list)
    for s in students:
        by_first_last[(s['first'].lower(), s['last'].lower())] = s['idx']
        by_first[s['first'].lower()].append(s['idx'])
    return by_first_last, by_first


def find_student(by_first_last, by_first, first, last=None):
    if last:
        return by_first_last.get((first, last))
    candidates = by_first.get(first, [])
    return candidates[0] if len(candidates) == 1 else None


def resolve(raw, self_idx, students, by_first_last, by_first):
    if not raw:
        return None
    raw_clean = re.sub(r'\(.*?\)', '', raw.lower()).strip()
    raw_clean = re.sub(r'^mrs?\s+', '', raw_clean).strip()
    raw_clean = re.sub(r'^\d+\s*', '', raw_clean).strip()
    raw_clean = raw_clean.replace('\u2018', "'").replace('\u2019', "'").replace('\u0060', "'")

    if raw_clean in DISCARD_NAMES:
        return None

    # Exact alias match
    for aliases, (first, last) in EXACT_ALIASES.items():
        if raw_clean in aliases:
            return find_student(by_first_last, by_first, first, last)

    # Substring alias match
    for triggers, (first, last) in CONTAINS_ALIASES.items():
        if any(t in raw_clean for t in triggers):
            return find_student(by_first_last, by_first, first, last)

    # "precious ... emmanuel" -> precious ekpo
    if 'precious' in raw_clean and 'emmanuel' in raw_clean:
        return find_student(by_first_last, by_first, 'precious', 'ekpo')

    # Full name match
    for s in students:
        if s['idx'] == self_idx:
            continue
        if raw_clean == s['name'].lower() or raw_clean == f"{s['first'].lower()} {s['last'].lower()}":
            return s['idx']

    # Unambiguous first name match
    matches = [s for s in students if s['first'].lower() == raw_clean and s['idx'] != self_idx]
    if len(matches) == 1:
        return matches[0]['idx']

    return None


def build_mutual_pairs(students):
    mutual_pairs = set()
    pair_positions = {}
    for s in students:
        for slot, t in [('p1', s['p1']), ('p2', s['p2'])]:
            if t is None:
                continue
            other = students[t]
            if s['idx'] in [other['p1'], other['p2']]:
                pair = tuple(sorted([s['idx'], t]))
                mutual_pairs.add(pair)
                if pair not in pair_positions:
                    pair_positions[pair] = {}
                if s['idx'] == pair[0]:
                    pair_positions[pair]['a_has_b'] = slot
                else:
                    pair_positions[pair]['b_has_a'] = slot
    return mutual_pairs, pair_positions


def get_pref_weight(s_idx, t_idx, students, mutual_pairs, pair_positions):
    pair = tuple(sorted([s_idx, t_idx]))
    if pair not in mutual_pairs:
        return 0.3 if students[s_idx]['p1'] == t_idx else 0.15

    pos = pair_positions.get(pair, {})
    a_slot = pos.get('a_has_b')
    b_slot = pos.get('b_has_a')

    if a_slot == 'p1' and b_slot == 'p1':
        return 1.0
    elif a_slot == 'p2' and b_slot == 'p2':
        return 0.5
    else:
        return 0.7


def score_group(group_indices, students, mutual_pairs, pair_positions):
    group = [students[i] for i in group_indices]
    gi_set = set(group_indices)
    n = len(group)

    dept_counts = Counter(s['dept'] for s in group)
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

    # Preference (max 1.5)
    weighted_hits = 0
    max_weighted = 0
    for s in group:
        for t in [s['p1'], s['p2']]:
            if t is None:
                continue
            w = get_pref_weight(s['idx'], t, students, mutual_pairs, pair_positions)
            max_weighted += w
            if t in gi_set:
                weighted_hits += w
    pref_score = 1.5 * (weighted_hits / max_weighted) if max_weighted > 0 else 0.75

    # Comfort (max 2.0)
    comfort_score = 2.0 * (sum(s['comfort'] for s in group) / n / 10.0)

    # Interest (max 1.5)
    non_blank = [s['interest_tokens'] for s in group
                 if s['interest'] and s['interest'] != 'nan']
    if len(non_blank) <= 1:
        interest_score = 1.0
    else:
        pairs = matches = 0
        for a, b in itertools.combinations(non_blank, 2):
            pairs += 1
            if a & b:
                matches += 1
        interest_score = 1.5 * (matches / pairs) if pairs else 1.0

    total = prog_score + pref_score + comfort_score + interest_score
    breakdown = {
        'programme': round(prog_score, 2),
        'preference': round(pref_score, 2),
        'comfort': round(comfort_score, 2),
        'interest': round(interest_score, 2),
    }
    return total, breakdown


def make_initial(by_dept, num_students):
    cs_pool = by_dept['Computer Science'][:]
    se_pool = by_dept['Software Engineering'][:]
    it_pool = by_dept['IT'][:]
    random.shuffle(cs_pool)
    random.shuffle(se_pool)
    random.shuffle(it_pool)

    groups = []
    balanced = min(len(cs_pool) // 2, len(se_pool) // 2, len(it_pool) // 2)
    for _ in range(balanced):
        groups.append([cs_pool.pop(), cs_pool.pop(), se_pool.pop(), se_pool.pop(), it_pool.pop(), it_pool.pop()])

    remaining = cs_pool + se_pool + it_pool
    random.shuffle(remaining)
    while len(remaining) >= 6:
        groups.append(remaining[:6])
        remaining = remaining[6:]
    if remaining:
        groups.append(remaining)
    return groups


def optimize(groups, students, mutual_pairs, pair_positions):
    def total(gs):
        return sum(score_group(g, students, mutual_pairs, pair_positions)[0] for g in gs)

    cur_score = total(groups)
    best = [g[:] for g in groups]
    best_score = cur_score

    temperature = 3.0
    for _ in range(100000):
        g1i, g2i = random.sample(range(len(groups)), 2)
        if not groups[g1i] or not groups[g2i]:
            continue
        i1 = random.randrange(len(groups[g1i]))
        i2 = random.randrange(len(groups[g2i]))

        # Swap in-place
        groups[g1i][i1], groups[g2i][i2] = groups[g2i][i2], groups[g1i][i1]

        cand_score = total(groups)
        delta = cand_score - cur_score

        if delta > 0 or random.random() < math.exp(delta / max(temperature, 0.01)):
            cur_score = cand_score
            if cur_score > best_score:
                best = [g[:] for g in groups]
                best_score = cur_score
        else:
            groups[g1i][i1], groups[g2i][i2] = groups[g2i][i2], groups[g1i][i1]

        temperature *= 0.99997

    return best, best_score


def main():
    random.seed(42)

    students = load_students('/Users/ajawudavid/Desktop/grouping/group_responses.xlsx')
    by_first_last, by_first = build_lookups(students)

    dept_counts = Counter(s['dept'] for s in students)
    print(f"Total: {len(students)}")
    for d, c in dept_counts.most_common():
        print(f"  {d}: {c}")

    # Partner resolution
    for s in students:
        s['p1'] = resolve(s['p1_raw'], s['idx'], students, by_first_last, by_first)
        s['p2'] = resolve(s['p2_raw'], s['idx'], students, by_first_last, by_first)

    # Manual fixes
    favour_idx = by_first_last[('favour', 'yusuf')]
    zainab_cs_idx = by_first_last[('zainab', 'sulaiman')]
    students[favour_idx]['p2'] = zainab_cs_idx

    ademola_idx = by_first_last[('ademola', 'ojo')]
    students[ademola_idx]['p2'] = None

    print("\n=== Partner Resolution ===")
    for s in students:
        if s['p1_raw'] or s['p2_raw']:
            p1n = students[s['p1']]['name'] if s['p1'] is not None else f"UNRESOLVED({s['p1_raw']})"
            p2n = students[s['p2']]['name'] if s['p2'] is not None else f"UNRESOLVED({s['p2_raw']})"
            print(f"  {s['name']}: P1={p1n}, P2={p2n}")

    mutual_pairs, pair_positions = build_mutual_pairs(students)

    print(f"\n=== Mutual Pairs ({len(mutual_pairs)}) ===")
    for a, b in sorted(mutual_pairs):
        pos = pair_positions.get((a, b), {})
        w = get_pref_weight(a, b, students, mutual_pairs, pair_positions)
        print(f"  {students[a]['name']} <-> {students[b]['name']} ({students[a]['dept']} / {students[b]['dept']}) | positions: {pos} | weight: {w}")

    # Grouping
    by_dept = defaultdict(list)
    for s in students:
        by_dept[s['dept']].append(s['idx'])

    cs_count = len(by_dept['Computer Science'])
    se_count = len(by_dept['Software Engineering'])
    it_count = len(by_dept['IT'])
    print(f"\nCS={cs_count}, SE={se_count}, IT={it_count}, Total={len(students)}")
    print(f"Groups: {len(students)//6} x 6 + remainder {len(students)%6}")

    best_ever = None
    best_ever_score = -999

    for restart in range(15):
        random.seed(restart * 11 + 7)
        current = make_initial(by_dept, len(students))
        best, best_score = optimize(current, students, mutual_pairs, pair_positions)

        if best_score > best_ever_score:
            best_ever = best
            best_ever_score = best_score

    # Output
    print(f"\n{'='*60}")
    print(f"FINAL GROUPS — Score: {best_ever_score:.2f}")
    print(f"{'='*60}\n")

    scored_groups = [(score_group(g, students, mutual_pairs, pair_positions), g) for g in best_ever]
    scored_groups.sort(key=lambda x: -x[0][0])

    total = 0
    for gi, ((score, breakdown), g) in enumerate(scored_groups):
        total += score
        depts = Counter(students[i]['dept'] for i in g)
        dept_str = ', '.join(f"{d}:{c}" for d, c in sorted(depts.items()))

        print(f"GROUP {gi+1} (size={len(g)}) | Score: {score:.2f}/10 | {dept_str}")
        print(f"  prog={breakdown['programme']} pref={breakdown['preference']} comfort={breakdown['comfort']} interest={breakdown['interest']}")
        for i in g:
            m = students[i]
            prefs = []
            for label, t in [('P1', m['p1']), ('P2', m['p2'])]:
                if t is None:
                    continue
                pair = tuple(sorted([m['idx'], t]))
                mtype = "M" if pair in mutual_pairs else "1w"
                hit = '\u2713' if t in g else '\u2717'
                prefs.append(f"{students[t]['name']}({hit},{mtype})")
            pref_str = ', '.join(prefs) if prefs else '-'
            print(f"    {m['name']:25s} | {m['dept']:22s} | comfort={m['comfort']:.0f} | {pref_str}")
        print()

    print(f"Total: {total:.2f} | Average: {total/len(scored_groups):.2f}/10")


if __name__ == '__main__':
    main()
