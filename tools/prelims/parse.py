"""Parse the Unacademy Prelims PYQ book (2013-2025) into a structured bank.

Output: bank_prelims.json + debug report. Every page is either a question page or an
explanation page (footer says which); chapters are runs of question pages followed by
their explanation pages. Text is rebuilt line by line from word positions so that
bold, sub/superscripts, list markers and table columns survive.
"""
import pdfplumber, json, re, collections, html, sys

PDF = '/mnt/user-data/uploads/e9795746-Prelims_PYQ_upto_2025_ENG.pdf'
P = pdfplumber.open(PDF)

# ---- subjects from the book's index (printed page ranges) ----
SUBJECTS = [
    ('Modern India', 2, 24), ('Ancient India', 26, 39), ('Medieval India', 41, 48),
    ('Art & Culture', 50, 65), ('World Geography', 67, 84), ('Indian Geography', 86, 105),
    ('Environment & Ecology and Disaster Management', 107, 149),
    ('Indian Polity and Governance', 151, 192), ('International Relations', 194, 205),
    ('Indian Economy', 207, 278), ('Science & Tech and Basic Science', 280, 311),
    ('Current Affairs and Miscellaneous', 313, 341),
]
def subject_of(bookpage):
    for i, (_, a, b) in enumerate(SUBJECTS):
        if a <= bookpage <= b: return i
    raise ValueError(f'book page {bookpage} outside index ranges')

PARA_GAP = 12.6      # line pitch above this starts a new row
SEG_GAP = 14.5       # horizontal gap above this starts a new cell
SMALL = 8.0          # font size below this = sub/superscript
MARK = re.compile(r'^(\(?[a-z]\)|\(?[ivx]+\)|[IVX]+\.|\d+\.|[A-H]\.|[•▪●◦\-–])$')

def is_body_font(fn):
    return 'WorkSans' not in fn and 'Poppins' not in fn and 'Averta' not in fn and 'Myriad' not in fn

SYM = {  # Wingdings2 / Symbol glyphs that come through as private-use characters
}

def esc(s): return html.escape(s, quote=False)

def word_html(w):
    txt = w['text']
    if 'Wingdings' in w['fontname']: txt = {'y': '•'}.get(txt, txt)
    t = esc(txt)
    if 'Bold' in w['fontname']: t = f'<b>{t}</b>'
    return t

class Line:
    def __init__(self, words):
        main = [w for w in words if w['size'] >= SMALL] or words
        self.top = min(w['top'] for w in main); self.bottom = max(w['bottom'] for w in main)
        self.words = sorted(words, key=lambda w: w['x0'])
        self.x0 = self.words[0]['x0']
        nb = sum(len(w['text']) for w in main if 'Bold' in w['fontname']); nt = sum(len(w['text']) for w in main)
        self.bold = nb >= 0.8 * nt and any(len(w['text']) > 2 and 'Bold' in w['fontname'] for w in main)
        # segments split at wide gaps
        segs, cur = [], [self.words[0]]
        for a, b in zip(self.words, self.words[1:]):
            if b['x0'] - a['x1'] > SEG_GAP and b['size'] >= SMALL: segs.append(cur); cur = [b]
            else: cur.append(b)
        segs.append(cur)
        self.segs = segs
    def seg_text(self, seg, base_bottom=None):
        out, prev = [], None
        bb = self.bottom
        for w in seg:
            t = word_html(w)
            if w['size'] < SMALL:
                kind = 'sub' if w['bottom'] > bb - 0.5 and w['top'] > self.top + 1 else 'sup'
                t = f'<{kind}>{esc(w["text"])}</{kind}>'
                out.append(t)  # attached directly to previous word
                prev = w; continue
            if out and not (prev is not None and prev['size'] < SMALL):
                out.append(' ')
            elif out and prev is not None and prev['size'] < SMALL:
                out.append(' ' if w['x0'] - prev['x1'] > 0.8 else '')
            out.append(t); prev = w
        s = ''.join(out)
        s = re.sub(r'</b>(\s*)<b>', r'\1', s)
        return s
    def plain(self):
        return ' '.join(w['text'] for w in self.words)

def page_lines(pg, side):
    mid = pg.width / 2
    ws = [w for w in pg.extract_words(extra_attrs=['fontname', 'size'], keep_blank_chars=False)
          if is_body_font(w['fontname']) and 40 < w['top'] < 690 and ((w['x0'] < mid) == (side == 0))]
    big = sorted([w for w in ws if w['size'] >= SMALL], key=lambda w: (w['top'], w['x0']))
    small = [w for w in ws if w['size'] < SMALL]
    groups = []
    for w in big:
        for g in groups:
            if abs(g[0]['top'] - w['top']) < 2.5: g.append(w); break
        else: groups.append([w])
    for w in small:  # attach sub/superscripts to the line they overlap
        c = (w['top'] + w['bottom']) / 2
        best = min(groups, key=lambda g: abs((min(x['top'] for x in g) + max(x['bottom'] for x in g)) / 2 - c))
        best.append(w)
    lines = [Line(g) for g in groups]
    lines.sort(key=lambda l: l.top)
    return lines

def images_on(pg, side):
    mid = pg.width / 2
    return [im for im in pg.images if ((im['x0'] < mid) == (side == 0)) and 40 < im['top'] < 690]

# ---- page map ----
pages = []
for i, pg in enumerate(P.pages):
    ws = pg.extract_words(extra_attrs=['fontname', 'size'])
    foot = ' '.join(w['text'] for w in ws if w['top'] > pg.height - 50 and 'WorkSans' in w['fontname'])
    if not foot: continue
    m = re.match(r'^(\d+)\s+(.*)$', foot) or re.match(r'^(.*?)\s+(\d+)$', foot)
    if foot[0].isdigit(): num, title = int(m.group(1)), m.group(2)
    else: title, num = m.group(1), int(m.group(2))
    expl = title.endswith('Explanation') or 'Explanatio' in title
    pages.append({'i': i, 'book': num, 'title': title, 'expl': expl})

# chapters: Q pages then E pages
chapters = []
for p in pages:
    if not p['expl'] and (not chapters or chapters[-1]['epages']):
        chapters.append({'title': p['title'], 'qpages': [], 'epages': [], 'subject': subject_of(p['book'])})
    (chapters[-1]['epages'] if p['expl'] else chapters[-1]['qpages']).append(p)
INDEX = json.load(open('index.json'))
assert len(INDEX) == len(chapters), (len(INDEX), len(chapters))
def clean_title(t):
    t = re.sub(r'^\d[A-Z0-9]*:\s*', '', t)          # drop economy codes like '1A1: '
    return t.replace('Post- Gupta', 'Post-Gupta').replace('Agreeements', 'Agreements').replace('India’s', 'India’s')
for c, (t, a, b) in zip(chapters, INDEX):
    assert c['qpages'][0]['book'] == a, (t, c['qpages'][0]['book'], a)
    assert c['qpages'][-1]['book'] <= b and c['epages'][-1]['book'] <= b + 2, (t, c['epages'][-1]['book'], b)
    c['title'] = clean_title(t)
for c in chapters:
    assert all(subject_of(p['book']) == c['subject'] for p in c['qpages'] + c['epages']), c['title']

KEEP_IMAGES = {44, 202, 310}   # Sangam map, Chabahar map, rainbow diagram (photos of people on 18/27 skipped)
class ImgLine:
    def __init__(self, pg, im, side):
        import io, base64
        from PIL import Image
        crop = pg.crop((im['x0'], im['top'], im['x1'], im['bottom'])).to_image(resolution=170).original.convert('RGB')
        buf = io.BytesIO(); crop.save(buf, 'JPEG', quality=72, optimize=True)
        self.data = 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()
        self.w, self.h = crop.size
        self.top, self.bottom, self.x0 = im['top'], im['bottom'], im['x0']
        self.words = [{'text': '', 'fontname': '', 'x0': im['x0'], 'x1': im['x1'], 'size': 9}]
        self.segs = []; self.bold = False; self.is_img = True
    def plain(self): return '[image]'

def column_stream(pagelist):
    """All lines of the given pages in reading order, tagged with page/side."""
    out = []
    for p in pagelist:
        pg = P.pages[p['i']]
        for side in (0, 1):
            ls = page_lines(pg, side)
            if p['i'] in KEEP_IMAGES:
                ls += [ImgLine(pg, im, side) for im in images_on(pg, side)]
                ls.sort(key=lambda l: l.top)
            base = 39.7 if side == 0 else 296.2  # x of question numbers (measured)
            for l in ls: l.page = p['i']; l.side = side; l.base = base
            out += ls
    return out

QNUM = re.compile(r'^(\d+)\.$')

def resegment(lines):
    """Split table rows whose column gap is narrow, using columns seen in other rows."""
    anchors = []
    for l in lines:
        if getattr(l, 'is_img', False): continue
        for sg in l.segs[1:]:
            anchors.append(sg[0]['x0'] - l.base)
    if not anchors: return
    for l in lines:
        if getattr(l, 'is_img', False) or len(l.words) < 2: continue
        segs, cur = [], [l.words[0]]
        for a, w in zip(l.words, l.words[1:]):
            gap = w['x0'] - a['x1']
            if w['size'] >= SMALL and (gap > SEG_GAP or (gap > 6 and any(abs(w['x0'] - l.base - x) < 3 for x in anchors))):
                segs.append(cur); cur = [w]
            else: cur.append(w)
        segs.append(cur)
        l.segs = segs

def rows_from(lines):
    """Turn body lines into rows: each row = list of cells [x0, html]."""
    resegment(lines)
    rows, prev = [], None
    for l in lines:
        if getattr(l, 'is_img', False):
            rows.append([['IMG', l.data, l.w, l.h]]); prev = None; continue
        starts_marker = bool(re.match(r'^(\(?[a-z]\)|\(?[ivx]+\)|[IVX]+\.|\d{1,2}\.|[A-H]\.|•)$', l.words[0]['text'])) or 'Wingdings' in l.words[0]['fontname'] or 'Symbol' in l.words[0]['fontname']
        relx = l.x0 - l.base - 18
        last_txt = re.sub(r'<[^>]+>', '', rows[-1][-1][1]).strip() if rows and rows[-1][0][0] != 'IMG' else ''
        first_txt = l.words[0]['text']
        unfinished = bool(last_txt) and not re.search(r'[.?:!;)\]”"’]$', last_txt) and len(rows[-1]) == 1 and len(l.segs) == 1 \
            and (not starts_marker or (re.match(r'^[IVX]+\.$', l.words[0]['text']) and len(l.words) == 1))
        if prev is not None and rows and rows[-1][0][0] != 'IMG' and unfinished and (
                ((l.top - prev.bottom) < (PARA_GAP - 9) and l.page == prev.page and l.side == prev.side and abs(relx - rows[-1][0][0]) < 22)
                or ((l.page != prev.page or l.side != prev.side) and relx <= rows[-1][0][0] + 22
                    and (re.match(r'^[a-z]', l.words[0]['text']) or re.search(r'\b(the|of|and|or|a|an|to|in|for|is|are|was|were|by|with|at|on|from|that|which|as|its|their|his|her|be|been|has|have|had|not)$', last_txt)))):
            rows[-1][0][1] = (rows[-1][0][1] + ' ' + l.seg_text(l.segs[0])).strip(); prev = l; continue
        back_to_edge = rows and rows[-1][0][0] != 'IMG' and len(rows[-1]) > 1 and relx < rows[-1][0][0] + 4
        cont = prev is not None and not starts_marker and not back_to_edge and rows and rows[-1][0][0] != 'IMG' and (
            (len(rows[-1]) == 1 and len(l.segs) == 1 and l.page == prev.page and l.side == prev.side and abs(relx - rows[-1][0][0]) < 3
             and last_txt and not re.search(r'[.?:!;)\]”"’]$', last_txt) and re.match(r'^[a-z(]', first_txt) and (l.top - prev.bottom) < 9) or
            ((l.top - prev.bottom) < (PARA_GAP - 9) and l.page == prev.page and l.side == prev.side)
            # a wrapped line that continues at the top of the next column/page, at the hanging indent
            or ((l.page != prev.page or l.side != prev.side) and relx > 8 and relx >= min(c[0] for c in rows[-1]) + 8)
            # a wrapped table cell further down (rows of a table are spaced like paragraphs)
            or (len(rows[-1]) > 1 and relx > min(c[0] for c in rows[-1]) + 8 and len(l.segs) <= len(rows[-1]) and
                all(any(abs(sg[0]['x0'] - l.base - 18 - c[0]) < 6 for c in rows[-1]) for sg in l.segs)))
        cells = []
        for seg in l.segs:
            cells.append([seg[0]['x0'] - l.base - 18, l.seg_text(seg)])   # x relative to the column's text edge
        if cont and rows:
            row = rows[-1]
            for x0, t in cells:
                # append to the cell whose start is the nearest at or left of x0
                tgt = max([c for c in row if c[0] <= x0 + 4] or [row[0]], key=lambda c: c[0])
                tgt[1] = (tgt[1] + ' ' + t).strip()
        else:
            rows.append(cells)
        prev = l
    return rows

def split_marker_cells(rows):
    out = []
    for row in rows:
        r = []
        for x0, t in row:
            m = re.match(r'^(<b>)?(\(?[a-z]\)|\(?[ivx]+\)|[IVX]+\.|\d+\.|[A-H]\.)(</b>)?\s+(.*)$', t, re.S)
            if m and len(row) > 1:
                r.append([x0, (m.group(1) or '') + m.group(2) + (m.group(3) or '')]); r.append([x0 + 12, m.group(4)])
            else: r.append([x0, t])
        out.append(r)
    return out

MK = re.compile(r'^(<b>)?(\(?[a-z]\)|\(?[ivx]+\)|[IVX]+\.|\d{1,2}\.|[A-H]\.)(</b>)?$')
def tidy_table(trows):
    n = len(trows[0])
    # shift a header cell out of a column that otherwise only holds list markers
    for k in range(n - 1):
        body = [r[k] for r in trows[1:] if r[k]]
        if body and all(MK.match(c) for c in body):
            for r in trows:
                if r[k] and not MK.match(r[k]) and not r[k + 1]:
                    r[k + 1], r[k] = r[k], ''
    # merge neighbouring columns that never both hold text in the same row
    k = 0
    while k < len(trows[0]) - 1:
        if not any(r[k] and r[k + 1] for r in trows):
            for r in trows: r[k] = r[k] or r[k + 1]; del r[k + 1]
        else: k += 1
    # drop empty columns
    keep = [k for k in range(len(trows[0])) if any(r[k] for r in trows)]
    return [[r[k] for k in keep] for r in trows]

def to_blocks(rows, base):
    """Rows -> render blocks: ['p', indent, html] or ['t', [[cells...]...]] with aligned columns."""
    blocks, i = [], 0
    while i < len(rows):
        if rows[i][0][0] == 'IMG':
            blocks.append(['img', rows[i][0][1], rows[i][0][2], rows[i][0][3]]); i += 1; continue
        if len(rows[i]) == 1:
            x0, t = rows[i][0]
            blocks.append(['p', max(0, round((x0 - base) / 12)), t]); i += 1; continue
        j = i
        while j < len(rows) and len(rows[j]) > 1 and rows[j][0][0] != 'IMG': j += 1
        # a trailing odd item ('3. Rodents' after '1. Bats  2. Bears') joins the grid if its number continues the sequence
        ROM = {'I': 1, 'II': 2, 'III': 3, 'IV': 4, 'V': 5, 'VI': 6, 'VII': 7, 'VIII': 8, 'IX': 9, 'X': 10}
        def mval(tok):
            return int(tok) if tok.isdigit() else ROM.get(tok)
        def nums_in(rr):
            out = []
            for r in rr:
                for _, t in r:
                    m = re.match(r'^(?:<b>)?(\d{1,2}|[IVX]{1,4})\.(?:</b>)?(?:\s|$)', t)
                    if m and mval(m.group(1)): out.append(mval(m.group(1)))
            return out
        while j < len(rows) and len(rows[j]) == 1 and rows[j][0][0] != 'IMG':
            seen = nums_in(rows[i:j]); m = re.match(r'^(\d{1,2}|[IVX]{1,4})\.\s', re.sub(r'<[^>]+>', '', rows[j][0][1]))
            if seen and m and mval(m.group(1)) == max(seen) + 1 and abs(rows[j][0][0] - rows[i][0][0]) < 4:
                t_ = rows[j][0][1]; mm = re.match(r'^((?:<b>)?(?:\d{1,2}|[IVX]{1,4})\.(?:</b>)?)\s+(.*)$', t_, re.S)
                rows[j] = [[rows[j][0][0], mm.group(1)], [rows[j][0][0] + 12, mm.group(2)]]; j += 1
            else: break
        grp = split_marker_cells(rows[i:j])
        xs = sorted(x for r in grp for x, _ in r)
        cols = []
        for x in xs:
            if not cols or x - cols[-1][-1] > 7: cols.append([x])
            else: cols[-1].append(x)
        starts = [min(c) for c in cols]
        trows = []
        for r in grp:
            cells = [''] * len(starts)
            for x, t in r:
                k = max(k for k, s in enumerate(starts) if s <= x + 7)
                cells[k] = (cells[k] + ' ' + t).strip()
            trows.append(cells)
        trows = tidy_table(trows)
        blocks.append(['t', round((starts[0] - base) / 12), trows]); i = j
    return blocks

YRX = re.compile(r'\s*(?:\(([^()]*?(?:20\d\d|Pre\s*\d\d)[^()]*?)\)|\[([^\[\]]*?(?:20\d\d|Pre\s*\d\d)[^\[\]]*?)\])\s*$')
def yr_of(m):
    t = m.group(1) or m.group(2)
    y = re.search(r'(20\d\d)', t)
    if y: return int(y.group(1))
    return 2000 + int(re.search(r'Pre\s*(\d\d)', t).group(1))
OPT = re.compile(r'^\(([a-d])\)\s*(.*)$', re.S)

problems = []
def prob(*a):
    problems.append(' '.join(str(x) for x in a))

def strip_num(l):
    """If line starts with a question number at the column edge, return (n, rest_line)."""
    if getattr(l, 'is_img', False) or abs(l.x0 - l.base) > 6: return None
    ws = l.words
    m = re.match(r'^(\d+)\.?$', ws[0]['text'])
    if not m: return None
    k = 1
    if not ws[0]['text'].endswith('.'):
        if len(ws) > 1 and ws[1]['text'] == '.' and ws[1]['x0'] - ws[0]['x1'] < 2: k = 2
        elif len(ws) > 1 and re.match(r'^(Answer|Correct)', ws[1]['text']): k = 1   # '14 Answer: (a)' (no period)
        else: return None
    rest = ws[k:]
    if not rest: return int(m.group(1)), None
    nl = Line(rest); nl.page, nl.side, nl.base = l.page, l.side, l.base
    return int(m.group(1)), nl

def parse_questions(ch, ci):
    lines = column_stream(ch['qpages'])
    qs, cur = [], None
    for l in lines:
        sn = strip_num(l)
        if sn:
            n, rest = sn
            if n != len(qs) + 1: prob(f'[{ch["title"]}] question numbered {n} where {len(qs)+1} expected (p{l.page+1})')
            cur = {'n': len(qs) + 1, 'printed': n, 'lines': [rest] if rest else [], 'page': l.page}
            qs.append(cur); continue
        if cur is None:
            prob(f'[{ch["title"]}] text before first question: {l.plain()[:80]}'); continue
        cur['lines'].append(l)
    out = []
    for q in qs:
        L = q['lines']
        # stem = leading fully-bold lines (first line minus the number)
        stem_l, k = [], 0
        while k < len(L) and L[k].bold:
            stem_l.append(L[k]); k += 1
            if YRX.search(L[k-1].plain()): break      # the year closes the stem
        body_l = L[k:]
        first = stem_l[0] if stem_l else L[0]
        if not stem_l: prob(f'[{ch["title"]}] Q{q["n"]}: no bold stem')
        stem_txt = []
        for idx, l in enumerate(stem_l):
            words = l.words
            t = ' '.join(w['text'] for w in words if w['size'] >= SMALL)
            stem_txt.append((l, words))
        # build stem html with sub/sup support
        parts = []
        for l, words in stem_txt:
            segs = []
            fake = Line(words) if words else None
            if fake:
                fake.top, fake.bottom = l.top, l.bottom
                parts.append(' '.join(fake.seg_text(s) for s in fake.segs))
        stem = ' '.join(parts)
        stem = re.sub(r'</?b>', '', stem)
        YR = YRX
        year, ysrc = None, None
        m_ = YR.search(re.sub(r'</?b>', '', stem))
        stem = re.sub(r'</?b>', '', stem)
        if m_:
            year = yr_of(m_); stem = stem[:m_.start()].strip(); ysrc = 'stem'
        stem = re.sub(r'\s+', ' ', stem).strip()
        # options
        oi = None
        for idx, l in enumerate(body_l):
            if re.match(r'^\(a\)$', l.words[0]['text']): oi = idx
        if oi is None:
            prob(f'[{ch["title"]}] Q{q["n"]}: no options found'); continue
        # make sure (a) we picked is the first of a,b,c,d sequence: take first (a) line that is followed by (b)...
        cand = [idx for idx, l in enumerate(body_l) if l.words[0]['text'] == '(a)']
        oi = cand[0] if len(cand) == 1 else cand[-1]
        if len(cand) > 1: prob(f'[{ch["title"]}] Q{q["n"]}: several (a) lines, using last; check')
        opt_lines = body_l[oi:]
        joined = ' '.join(l.seg_text(seg) for l in opt_lines for seg in l.segs)
        joined = re.sub(r'<b>(\([a-d]\))</b>', r'\1', joined)
        opts, pos = {}, 0
        marks = []
        for letter in 'abcd':
            mm = re.compile(r'\(' + letter + r'\)').search(joined, pos)
            if not mm: break
            marks.append((letter, mm.start(), mm.end())); pos = mm.end()
        for k_, (letter, a0, a1) in enumerate(marks):
            e0 = marks[k_ + 1][1] if k_ + 1 < len(marks) else len(joined)
            opts[letter] = re.sub(r'\s+', ' ', joined[a1:e0]).strip()
        if marks and joined[:marks[0][1]].strip(): prob(f'[{ch["title"]}] Q{q["n"]}: text before (a): {joined[:marks[0][1]][:60]}')
        if list(opts) != ['a', 'b', 'c', 'd']:
            prob(f'[{ch["title"]}] Q{q["n"]}: options {list(opts)}')
        body_rows = rows_from(body_l[:oi])
        body = to_blocks(body_rows, 0)
        if year is None and body:
            b0 = body[0]
            if b0[0] == 'p':
                m_ = YR.search(re.sub(r'</?b>', '', b0[2]))
                if m_:
                    year = yr_of(m_); ysrc = 'body'
                    rest = re.sub(r'</?b>', '', b0[2])[:m_.start()].strip()
                    if '<b>' in b0[2] and rest and all('<b>' in b0[2] for _ in [0]) and re.sub(r'</?b>','',b0[2]).startswith(rest) and b0[2].startswith('<b>'):
                        stem = (stem + ' ' + rest).strip(); body = body[1:]   # bold continuation of the stem
                    elif rest: b0[2] = rest
                    else: body = body[1:]
            elif b0[0] == 't' and len(b0[2]) == 1:
                cells = b0[2][0]
                if len(cells) == 2 and re.fullmatch(r'\((20\d\d)\)', re.sub(r'</?b>','',cells[1]).strip()):
                    year = int(re.sub(r'\D','',cells[1])); ysrc = 'cell'
                    first_c = cells[0]
                    if first_c.startswith('<b>'): stem = (stem + ' ' + re.sub(r'</?b>','',first_c)).strip(); body = body[1:]
                    else: body[0] = ['p', b0[1], first_c]
        out.append({'ch': ci, 'n': q['n'], 'y': year, 'q': stem, 'body': body,
                    'o': [opts.get(x, '') for x in 'abcd'], 'page': q['page'] + 1, 'ysrc': ysrc, 'printed': q['printed']})
    return out

ANS = re.compile(r'^Answer\s*:?\s*(.*)$')

def parse_answers(ch, ci):
    lines = column_stream(ch['epages'])
    ans, cur = [], None
    for l in lines:
        sn = strip_num(l)
        rest = sn[1].plain() if sn and sn[1] else ''
        hm = re.match(r'^(?:Correct\s+)?Answer\s*:?\s*(.*)$', rest)
        if sn and hm:
            n = sn[0]
            if n != len(ans) + 1: prob(f'[{ch["title"]}] answer numbered {n} where {len(ans)+1} expected (p{l.page+1})')
            cur = {'n': len(ans) + 1, 'printed': n, 'head': hm.group(1), 'lines': [], 'page': l.page}
            ans.append(cur); continue
        if cur is None:
            prob(f'[{ch["title"]}] expl text before first answer: {l.plain()[:80]}'); continue
        cur['lines'].append(l)
    out = []
    for a in ans:
        m = re.match(r'^\(?\s*([a-dA-DxX])\s*\)?$', a['head'].strip())
        if not m and a['head'].strip() == '' and a['lines'] and 'dropped' in a['lines'][0].plain().lower():
            letter = 'x'
        elif not m:
            prob(f'[{ch["title"]}] A{a["n"]}: odd answer head "{a["head"]}"'); letter = None
        else: letter = m.group(1).lower()
        rows = rows_from(a['lines'])
        out.append({'n': a['n'], 'ans': letter, 'ex': to_blocks(rows, 0), 'page': a['page'] + 1,
                    'imgs': sorted({l.page for l in a['lines']})})
    return out

bank = {'subjects': [s[0] for s in SUBJECTS], 'chapters': [], 'q': []}
for ci, ch in enumerate(chapters):
    bank['chapters'].append([ch['subject'], ch['title']])
    qs = parse_questions(ch, ci)
    an = parse_answers(ch, ci)
    if len(qs) != len(an):
        prob(f'[{ch["title"]}] {len(qs)} questions vs {len(an)} answers')
    amap = {a['n']: a for a in an}
    for q in qs:
        a = amap.get(q['n'])
        if not a: prob(f'[{ch["title"]}] Q{q["n"]} has no answer'); continue
        q['a'] = a['ans']; q['ex'] = a['ex']; q['epage'] = a['page']
        bank['q'].append(q)

CORRECTIONS = [
    # (chapter title, question no, field, from, to, why)
    ('Legislature', 14, 'o', ['Only one', 'Only two', 'All three (a) None', ''], ['Only one', 'Only two', 'All three', 'None'], 'book prints "(a) None" for option (d), p169'),
]
TEXTFIX = [('Indi(a)', 'India.', 'book typesetting artifact, p216'), ('μ g/', 'μg/', 'unit split by extraction')]
ct = {t: i for i, (_, t) in enumerate(bank['chapters'])}
for title, n, f, old, new, why in CORRECTIONS:
    q = next(q for q in bank['q'] if q['ch'] == ct[title] and q['n'] == n)
    assert q[f] == old, (title, n, q[f])
    q[f] = new
def fixtext(x):
    if isinstance(x, list): return [fixtext(y) for y in x]
    if isinstance(x, str):
        for a, b_, _ in TEXTFIX: x = x.replace(a, b_)
    return x
for q in bank['q']:
    for f in ('q', 'body', 'o', 'ex'): q[f] = fixtext(q[f])
json.dump(bank, open('bank_prelims_raw.json', 'w'), ensure_ascii=False, indent=0)
yc = collections.Counter(q['y'] for q in bank['q'])
print('chapters', len(chapters), 'questions', len(bank['q']))
print('per year', sorted(yc.items(), key=lambda x: (x[0] is None, x[0])))
print('answers', collections.Counter(q['a'] for q in bank['q']))
print('problems', len(problems))
for p in problems: print(' -', p)
