"""Merge duplicate questions and write the final compact Prelims bank.

A question that the book lists in two chapters is kept once (the copy outside the
Economy section, whose wording follows UPSC more closely) and tagged with both chapters.
"""
import json, re, collections, difflib

b = json.load(open('bank_prelims_raw.json'))
Q = b['q']
ECON = b['subjects'].index('Indian Economy')

def flat(blocks):
    out = []
    for bl in blocks:
        if bl[0] == 'p': out.append(bl[2])
        elif bl[0] == 't':
            for r in bl[2]: out += r
    return ' '.join(out)
def words(q):
    return re.sub(r'[^a-z0-9 ]', ' ', re.sub(r'<[^>]+>', '', (q['q'] + ' ' + flat(q['body']) + ' ' + ' '.join(q['o'])).lower())).split()

# candidate pairs: same year, similar text
by = collections.defaultdict(list)
for i, q in enumerate(Q): by[q['y']].append(i)
pairs = []
for y, ids in by.items():
    W = {i: words(Q[i]) for i in ids}
    for a in range(len(ids)):
        for c in range(a + 1, len(ids)):
            i, j = ids[a], ids[c]
            sa, sb = set(W[i]), set(W[j])
            if not sa or not sb or len(sa & sb) / len(sa | sb) < 0.5: continue
            r = difflib.SequenceMatcher(None, W[i], W[j]).ratio()
            if r >= 0.7: pairs.append((r, i, j))

# pairs below 0.9 that were checked by eye and are NOT the same question
NOT_SAME = [
    ('Consider the following pairs:', 86, 88),          # Botswana/Chile vs Mallorca/Normandy (2025)
    ('Which of the following is/are tributary', 94, 314),  # Brahmaputra tributaries vs viruses (2016)
    ('With reference to “Coriolis force”', 76, 79),     # Coriolis force vs water vapour (2024)
]
# pairs below the automatic thresholds that were checked by eye and ARE the same question
SAME = [(247, 335, 'Find correct statement(s):')]   # New Development Bank (2016)
# not from Civil Services Prelims 2013-2025 although the book labels it so
EXCLUDE = [(291, 'Consider the following statements:', 'In November, 2006, DRDO')]  # IAS Prelims 2007 (book: [2016-I])
def key(i): return (Q[i]['page'])
merges = []
for r, i, j in sorted(pairs, reverse=True):
    qi, qj = Q[i], Q[j]
    same_ans = qi['a'] == qj['a']
    flagged = any({qi['page'], qj['page']} == {pa, pb} for _, pa, pb in NOT_SAME) and r < 0.9
    if flagged: continue
    if r >= 0.9 and same_ans: merges.append((r, i, j)); continue
    if r >= 0.75 and same_ans and r < 0.9:
        # options must match word for word (ignoring case/punctuation) for a merge below 0.9
        norm = lambda o: [re.sub(r'[^a-z0-9]', '', re.sub(r'<[^>]+>', '', x.lower())) for x in o]
        if norm(qi['o']) == norm(qj['o']): merges.append((r, i, j)); continue
    print(f'NOT merged ({r:.3f}, answers {qi["a"]}/{qj["a"]}): p{qi["page"]} vs p{qj["page"]}: {re.sub("<[^>]+>","",qi["q"])[:60]}')

for pa, pb, start in SAME:
    ii = [i for i, q in enumerate(Q) if q['page'] in (pa, pb) and q['y'] == 2016 and 'New Development Bank has been set up by' in flat(q['body'])]
    assert len(ii) == 2, ii
    merges.append((0, ii[0], ii[1]))
excluded = set()
for pg, start, body in EXCLUDE:
    ii = [i for i, q in enumerate(Q) if q['page'] == pg and re.sub('<[^>]+>', '', q['q']).startswith(start) and body in flat(q['body'])]
    assert len(ii) == 1, ii
    excluded.add(ii[0])
# union-find
parent = list(range(len(Q)))
def find(x):
    while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
    return x
for r, i, j in merges: parent[find(i)] = find(j)
groups = collections.defaultdict(list)
for i in range(len(Q)):
    if i not in excluded: groups[find(i)].append(i)

def pref(i):
    q = Q[i]; s = b['chapters'][q['ch']][0]
    return (s == ECON, q['page'])   # non-economy first, then earliest in book
final = []
log = []
for g in groups.values():
    g.sort(key=pref)
    keep = Q[g[0]]
    years = {Q[i]['y'] for i in g}; answers = {Q[i]['a'] for i in g}
    assert len(years) == 1 and len(answers) == 1, ([(Q[i]['page'], Q[i]['y'], Q[i]['a']) for i in g])
    chs = []
    for i in g:
        if Q[i]['ch'] not in chs: chs.append(Q[i]['ch'])
    keep = dict(keep); keep['chs'] = chs
    if len(g) > 1:
        log.append(f'merged {len(g)}: keep p{Q[g[0]]["page"]} ({b["chapters"][Q[g[0]]["ch"]][1][:24]}), also p' + ', p'.join(str(Q[i]['page']) for i in g[1:]))
    final.append(keep)

final.sort(key=lambda q: (q['chs'][0], q['n']))
print(len(merges), 'merges;', len(Q), '->', len(final), 'questions')
yc = collections.Counter(q['y'] for q in final)
print('per year', sorted(yc.items(), key=lambda x: (x[0] is None, x[0])))
open('merge_log.txt', 'w').write('\n'.join(log))

# missing space after a full stop or a 'Statement I:' label (book typesetting), text only
def spacefix(t):
    t = re.sub(r'(?<=[a-z0-9)]{2})\.(?=[A-Z][a-z])', '. ', t)
    t = re.sub(r'\b(I|II|III|IV):(?=[A-Z])', r'\1: ', t)
    t = re.sub(r'(</b>)(?=[A-Za-z0-9(])', r'\1 ', t) if False else t
    return t
def fixblocks(bl):
    out = []
    for x in bl:
        if x[0] == 'p': out.append(['p', x[1], spacefix(x[2])])
        elif x[0] == 't': out.append(['t', x[1], [[spacefix(c) for c in r] for r in x[2]]])
        else: out.append(x)
    return out
for q in final:
    q['q'] = spacefix(q['q']); q['o'] = [spacefix(o) for o in q['o']]
    q['body'] = fixblocks(q['body']); q['ex'] = fixblocks(q['ex'])
# compact output: ids are stable per chapter position in the book
out = {'subjects': b['subjects'], 'chapters': b['chapters'], 'q': []}
for q in final:
    out['q'].append({'id': f'p{q["chs"][0]}-{q["n"]}', 'c': q['chs'], 'y': q['y'], 'q': q['q'], 'b': q['body'],
                     'o': q['o'], 'a': q['a'], 'e': q['ex'], 'pg': q['page']})
assert len({q['id'] for q in out['q']}) == len(out['q'])
# years the book does not print, supplied by the user (9 Dec 2026); each check text must be in that question
YEARS_GIVEN = [
    ('p42-2', 2024, 'largest source of sulphur dioxide'),
    ('p42-3', 2024, 'chewing gums'),
    ('p42-4', 2024, 'perfluoroalkyl and polyfluoroalkyl'),
    ('p46-7', 2019, 'cirrus cloud thinning'),
    ('p51-11', 2024, 'Article 368'),
    ('p51-12', 2024, 'Money Bill'),
    ('p82-1', 2024, 'Maan-dhan'),
    ('p85-3', 2025, 'Dornier 228'),
    ('p95-1', 2025, 'Gukesh'),
]
byid = {q['id']: q for q in out['q']}
for qid, y, check in YEARS_GIVEN:
    q = byid[qid]
    assert q['y'] is None and check in re.sub('<[^>]+>', '', q['q'] + json.dumps(q['b'], ensure_ascii=False)), (qid, check)
    q['y'] = y
yc2 = collections.Counter(q['y'] for q in out['q'])
print('per year after supplied years', sorted(yc2.items(), key=lambda x: (x[0] is None, x[0])))
json.dump(out, open('bank_prelims.json', 'w'), ensure_ascii=False, separators=(',', ':'))
import os; print('size', os.path.getsize('bank_prelims.json') // 1024, 'KB')
