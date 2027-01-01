#!/usr/bin/env python3
"""The master sheet: the database itself, and the only way to change it.

awards.csv is edited, never regenerated. Wikipedia, the awards' own sites, Wikidata and the rest are sources: they are
read, compared with the sheet and proposed from, and none of them writes to it.

    python3 -I scripts/master.py --dir DIR init --public BUILD.csv --full BUILD.csv
    python3 -I scripts/master.py --dir DIR propose --award BAFTA --year 2017 --source enwiki --out FILE.json
    python3 -I scripts/master.py --dir DIR propose --edited COPY.csv --out FILE.json
    python3 -I scripts/master.py --dir DIR apply FILE.json
    python3 -I scripts/master.py --dir DIR check
    python3 -I scripts/master.py --dir DIR export --public OUT.csv [--full OUT.csv] [--no-row-id]

DIR is a git repository of its own and holds
  awards.csv         the sheet: row_id (permanent, never reused) and the columns of the published file
  evidence.csv       what each source says about a row
  decisions.csv      every change to the sheet: old value, new value, reason, sources
  rejected.csv       what a source says that is not in the sheet: decided against ('rejected') or still open ('open')
  contributions.csv  what went from us to other sites. A source repeating it confirms nothing.

propose never changes the sheet. It writes a file with the evidence lines and, under "open", every point where the
source and the sheet differ. Each open point needs a "resolution" before apply takes the file:
    {"do": "keep",   "reason": ...}                      the sheet stays; the evidence line shows the difference
    {"do": "reject" | "open", "reason": ...}             an entry only the source has: not added / not yet settled
    {"do": "done",   "reason": ...}                      dealt with under "changes", "add" or "remove"; closes the entry's
                                                         line in rejected.csv ('settled') if it was open there
Changes are written by hand (or by a script) in the same file:
    "changes": [{"row_id", "field", "old", "new", "reason", "sources": [..], "own_list": true|false,
                 "second_check": who or what confirmed it, "status": "settled"|"disputed", "case": ""}]
    "add":     [{"row": {column: value}, "reason", "sources", "own_list", "second_check", "after": row_id}]
    "remove":  [{"row_id", "reason", "sources", "own_list", "second_check"}]
    "before":  [{"row_id", "field", "old", "reason", "sources"}]   a correction already in the sheet when it was made:
                 old is what the source has; nothing changes, the reason is kept and check passes over it
propose stays quiet about a difference that is already on an evidence line of the same source and row.
apply refuses a change without a reason or a source, one whose old value is not what the sheet holds, and, for a main
row's film, people, result, category or existing ID, one that has neither the award's own list nor two sources, or no
second check. An ID that an earlier decision took out of a cell comes back only with "again": why, on the change.
It writes all tables, runs check, and commits; if check fails, nothing is changed.
"""
import argparse, collections, csv, datetime, difflib, fcntl, importlib.util, io, json, os, re, subprocess, sys, time, unicodedata, urllib.parse, urllib.request

csv.field_size_limit(10 ** 9)
HERE = os.path.dirname(os.path.abspath(__file__))
TABLES = {
    'evidence': ['row_id', 'source', 'reference', 'read_on', 'verdict', 'differences', 'independent'],
    'decisions': ['decision_id', 'date', 'batch', 'action', 'row_id', 'field', 'old', 'new', 'reason', 'sources',
                  'own_list', 'second_check', 'status', 'decided_by', 'case'],
    'rejected': ['award', 'ceremony_year', 'source', 'reference', 'read_on', 'category', 'result', 'says', 'status', 'reason', 'batch'],
    'contributions': ['date', 'site', 'page_or_item', 'before', 'after', 'our_evidence', 'made_by', 'link', 'file_sent', 'row_id'],
}
KEY_FIELDS = {'award', 'ceremony_year', 'category', 'result', 'film', 'nominees', 'imdb', 'tmdb', 'tmdb_tv', 'wikidata',
              'nominee_imdb', 'nominee_tmdb', 'nominee_wikidata', 'scope'}
PRIVATE_AWARDS = {'Oscars'}  # in the sheet, not in the public export


def read(fn):
    with open(fn, newline='', encoding='utf-8') as f:
        rd = csv.DictReader(f)
        return list(rd.fieldnames), list(rd)


def text_of(cols, rows):
    b = io.StringIO(newline='')
    w = csv.DictWriter(b, cols)
    w.writeheader()
    w.writerows(rows)
    return b.getvalue()


def write(fn, cols, rows):
    tmp = f'{fn}.{os.getpid()}.tmp'
    with open(tmp, 'w', newline='', encoding='utf-8') as f:
        f.write(text_of(cols, rows))
    os.replace(tmp, fn)


def git(d, *args, check=True):
    r = subprocess.run(['git', '-C', d, *args], capture_output=True, text=True, encoding='utf-8')
    if check and r.returncode:
        sys.exit(f'git {args[0]}: {r.stderr.strip()}')
    return r.stdout


class Sheet:
    def __init__(self, d):
        self.d = d
        self.cols, self.rows = read(os.path.join(d, 'awards.csv'))
        self.t = {n: read(os.path.join(d, n + '.csv'))[1] for n in TABLES}
        self.by_id = {r['row_id']: r for r in self.rows}

    def next_row(self):
        if not getattr(self, 'top', 0):  # counted once, then one up for every new row
            self.top = max([int(r['row_id']) for r in self.rows] + [int(x['row_id']) for x in self.t['decisions'] if x['row_id']])
        self.top += 1
        return self.top

    def save(self):
        write(os.path.join(self.d, 'awards.csv'), self.cols, self.rows)
        for n, cols in TABLES.items():
            write(os.path.join(self.d, n + '.csv'), cols, self.t[n])


def load(name):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + '.py'))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


# ---------- init and export ----------
def init(a):
    if os.path.exists(os.path.join(a.dir, 'awards.csv')):
        sys.exit('there is a master sheet here already: init never overwrites one')
    pc, pub = read(a.public)
    fc, full = read(a.full)
    if pc != fc:
        sys.exit('the two files have different columns')
    pub = iter(pub)
    rows = []
    for r in full:  # the order of the full file, the values of the public one
        r = r if r['award'] in PRIVATE_AWARDS else next(pub)
        rows.append({'row_id': str(len(rows) + 1), **r})
    if next(pub, None) is not None:
        sys.exit('the public file has rows the full file lacks')
    os.makedirs(a.dir, exist_ok=True)
    write(os.path.join(a.dir, 'awards.csv'), ['row_id'] + pc, rows)
    for n, cols in TABLES.items():
        write(os.path.join(a.dir, n + '.csv'), cols, [])
    if not os.path.isdir(os.path.join(a.dir, '.git')):
        git(a.dir, 'init', '-q', '-b', 'main')
        git(a.dir, 'config', 'core.autocrlf', 'false')
    print(f'{len(rows)} rows numbered in {a.dir}. Set the author in its git config, commit, and tag the commit "start".')


def export(a):
    s = Sheet(a.dir)
    cols = [c for c in s.cols if not (a.no_row_id and c == 'row_id')]
    for fn, keep in ((a.public, lambda r: r['award'] not in PRIVATE_AWARDS), (a.full, lambda r: True)):
        if fn:
            rows = [{c: r[c] for c in cols} for r in s.rows if keep(r)]
            write(fn, cols, rows)
            print(f'{fn}: {len(rows)} rows')


# ---------- check ----------
def replay(start_rows, decisions):
    """The rows the decisions lead to, from the sheet as it was at the start."""
    rows = {r['row_id']: dict(r) for r in start_rows}
    bad = []
    for d in decisions:
        i = d['row_id']
        if d['action'] == 'before':  # made before the sheet existed: a record, not a change
            continue
        if d['action'] == 'add':
            if i in rows:
                bad.append(f"decision {d['decision_id']}: row {i} added twice")
            rows[i] = json.loads(d['new'])
        elif i not in rows:
            bad.append(f"decision {d['decision_id']}: row {i} is not in the sheet at that point")
        elif d['action'] == 'remove':
            del rows[i]
        else:
            if rows[i][d['field']] != d['old']:
                bad.append(f"decision {d['decision_id']}: row {i} {d['field']} was not {d['old']!r}")
            rows[i][d['field']] = d['new']
    return rows, bad


def problems(s):
    bad = []
    ids = [r['row_id'] for r in s.rows]
    if len(set(ids)) != len(ids):
        bad.append('a row number is used twice')
    start = list(csv.DictReader(io.StringIO(git(s.d, 'show', 'start:awards.csv'), newline='')))
    now, b = replay(start, s.t['decisions'])
    bad += b
    for i in sorted(set(now) | set(s.by_id), key=int):
        x, y = now.get(i), s.by_id.get(i)
        if x is None or y is None:
            bad.append(f"row {i} {'appeared' if x is None else 'disappeared'} without a decision")
        elif x != y:
            bad.append(f'row {i} changed without a decision: ' + ', '.join(c for c in s.cols if x.get(c) != y[c]))
    old = {r['row_id']: r for r in start}
    for r in s.rows:
        n = len(r['nominees'].split('|')) if r['nominees'] else 0
        for c in ('nominee_imdb', 'nominee_tmdb', 'nominee_wikidata'):
            if r[c] and len(r[c].split('|')) != n and old.get(r['row_id']) != r:  # (what was so at the start is printed by check)
                bad.append(f"row {r['row_id']}: {n} nominees but {len(r[c].split('|'))} in {c}")
    known = set(s.by_id) | set(old) | {d['row_id'] for d in s.t['decisions']}
    for e in s.t['evidence']:
        if e['row_id'] not in known:
            bad.append(f"evidence for row {e['row_id']}, which never existed")
    same = collections.Counter(tuple(r[c] for c in s.cols if c != 'row_id') for r in s.rows)
    bad += [f'the same row twice: {k[:6]}' for k, v in same.items() if v > 1]
    return bad


def check(a):
    s = Sheet(a.dir)
    bad = problems(s)
    for b in bad[:30]:
        print('  ' + b)
    print(f"{len(s.rows)} rows, {len(s.t['decisions'])} decisions, {len(s.t['evidence'])} evidence lines, "
          f"{sum(x['status'] == 'open' for x in s.t['rejected'])} open and {sum(x['status'] == 'rejected' for x in s.t['rejected'])} rejected entries: "
          + (f'{len(bad)} PROBLEMS' if bad else 'OK'))
    return bool(bad)


# ---------- names ----------
FOLD = str.maketrans({'ł': 'l', 'Ł': 'L', 'ø': 'o', 'Ø': 'O', 'đ': 'd', 'Đ': 'D', 'ß': 'ss', 'æ': 'ae', 'Æ': 'AE',
                      'œ': 'oe', 'Œ': 'OE', 'ı': 'i', 'þ': 'th', 'ð': 'd', '&': ' and '})


def words(t):
    t = unicodedata.normalize('NFKD', (t or '').translate(FOLD).replace("'", '').replace('’', '')).casefold()
    return re.findall(r'\w+', ''.join(c for c in t if not unicodedata.combining(c)))


def norm(t):
    return ''.join(words(re.sub(r'\s*\([^)]*\)\s*$', '', t or '') or t))


def title_keys(*ts):
    out = set()
    for t in ts:
        w = words(re.sub(r'\s*\([^)]*\)\s*$', '', t or '') or t)
        if w:
            out.add(''.join(w))
            if len(w) > 1 and w[0] in ('the', 'a', 'an', 'la', 'le', 'les', 'l', 'il', 'el', 'der', 'die', 'das'):
                out.add(''.join(w[1:]))
    return out


# ---------- the sources ----------
def fetch_wiki(lang, title, copy_dir, fresh):
    """(wikitext, permanent address, date read) of a page, from a saved copy unless --fresh."""
    fn = os.path.join(copy_dir, f"{lang}wiki-{'_'.join(re.findall(r'[A-Za-z0-9]+', title))}.json")
    if fresh or not os.path.exists(fn):
        q = urllib.parse.urlencode({'action': 'query', 'prop': 'revisions', 'rvprop': 'ids|timestamp|content', 'rvslots': 'main',
                                    'titles': title, 'redirects': 1, 'format': 'json', 'formatversion': 2})
        d = json.loads(get(f'https://{lang}.wikipedia.org/w/api.php?{q}'))
        pg = d['query']['pages'][0]
        if pg.get('missing'):
            sys.exit(f'{lang}.wikipedia.org has no page {title}')
        rv = pg['revisions'][0]
        os.makedirs(copy_dir, exist_ok=True)
        with open(fn, 'w', encoding='utf-8') as f:
            json.dump({'title': pg['title'], 'revid': rv['revid'], 'edited': rv['timestamp'], 'read_on': str(datetime.date.today()),
                       'text': rv['slots']['main']['content']}, f, ensure_ascii=False)
    d = json.load(open(fn, encoding='utf-8'))
    return d['text'], f"https://{lang}.wikipedia.org/w/index.php?oldid={d['revid']}", d['read_on']


def get(url):
    for n in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'awards-data-check/1.0 (generic script)'}), timeout=90) as r:
                return r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or n == 4:
                sys.exit(f'HTTP {e.code} from {url[:120]}')
            w = e.headers.get('Retry-After', '')
            time.sleep(min(float(w) if w.isdigit() else 20 * (n + 1), 180))


# links on a line that lead to a country or an award, not to a person
NOT_PEOPLE = re.compile(r'(Cinema of|List of) |.* (Award|Prize)$|Grand Prix$|Marché du Film$|Metro Manila$')
COUNTRIES = {norm(x) for x in '''Argentina|Australia|Austria|Belgium|Brazil|Bulgaria|Canada|Chile|China|Cuba|Czechoslovakia|Czech Republic|Denmark|East Germany|Egypt|
England|Finland|France|Germany|Greece|Hong Kong|Hungary|Iceland|India|Indonesia|Iran|Ireland|Israel|Italy|Japan|Lebanon|Mexico|Netherlands|New Zealand|Norway|Pakistan|Peru|Philippines|
Poland|Portugal|Romania|Russia|Scotland|Senegal|South Africa|South Korea|Soviet Union|Spain|Sweden|Switzerland|Taiwan|Thailand|Tunisia|Turkey|Ukraine|United Kingdom|United States|
Venezuela|Vietnam|Wales|West Germany|Yugoslavia'''.replace('\n', '').split('|')}


def plain_name(t):
    return re.sub(r'\s*\([^)]*\)\s*$', '', t)


def source_enwiki(a, rows, copy_dir):
    page = next(r['ceremony'] for r in rows)
    text, ref, day = fetch_wiki('en', page, copy_dir, a.fresh)
    b = load('build_awards_db')
    b.ENABLED = set(b.SCOPES)  # (every section of the page, not only the main ones)
    out = []
    for r in b.parse_page(a.award, text, year=int(a.year)):
        if a.scope != 'all' and r.get('scope', 'main') not in a.scope.split(','):
            continue
        out.append({'category': r['category'], 'result': r['result'], 'films': [x for x in (r['title'], plain_name(r.get('link') or '')) if x],
                    'people': [q for q in map(plain_name, r['people']) if norm(q) not in COUNTRIES and not NOT_PEOPLE.match(q)], 'says': r['detail'], 'reference': ref})
    # honours to people: the reader leaves them out, so each person row is looked up on its own: a list line with the name,
    # under a heading or label that names the honour (an honour is seldom in bold, so the page's list says nothing on the result). An honour only the page has is not noticed here.
    lines = b.COMMENT.sub('', text).split('\n')
    for r in rows:
        if r['scope'] != 'person' or a.scope != 'all':
            continue
        key = [w for w in words(r['category']) if w not in ('academy', 'award', 'best', 'in', 'to', 'the', 'of')]
        for i, ln in enumerate(lines):
            shown = b.plain(re.sub(r'<ref.*', '', ln))
            if re.match(r'\s*\*', ln) and all(norm(p) in norm(shown) for p in r['nominees'].split('|')) and \
                    any(all(w in words(h) for w in key) for h in lines[max(0, i - 8):i]):
                out.append({'category': r['category'], 'result': 'won' if "'''" in ln else r['result'], 'films': [], 'people': r['nominees'].split('|'),
                            'says': shown.strip('* '), 'reference': ref})
                break
    return 'en.wikipedia.org', day, out, False


def source_bafta(a, rows, copy_dir):
    """bafta.org's results page of the year, from the Internet Archive (bafta.org refuses scripts)."""
    fn = os.path.join(copy_dir, 'official', 'bafta', f'{a.year}.html')
    if a.fresh or not os.path.exists(fn):
        os.makedirs(os.path.dirname(fn), exist_ok=True)
        t = get(f'https://web.archive.org/web/{datetime.date.today().year}/https://www.bafta.org/awards/film?award-year={a.year}')
        if 'tile--nomination' not in t:
            sys.exit('the archived page holds no nominations')
        with open(fn, 'w', encoding='utf-8') as f:
            f.write(t)
    day = str(datetime.date.fromtimestamp(os.path.getmtime(fn)))
    out = []
    for r in load('parse_official').bafta(copy_dir):
        if str(r['year']) == a.year:
            names = [r['title']] + [p for p in r['people'].split('|') if p]
            out.append({'category': r['prize'], 'result': r['result'], 'films': names, 'people': names, 'says': ' – '.join(dict.fromkeys(names)),
                        'reference': f"https://www.bafta.org/awards/film/?award-year={a.year} ({r['official_ref'].replace('bafta.org ', '')})"})
    return 'bafta.org', day, out, True


SOURCES = {'enwiki': source_enwiki, 'bafta': source_bafta}


# ---------- propose ----------
def same_title(names, r):
    a_, b_ = title_keys(*names), title_keys(r['film'], r['original_title'])
    return bool(a_ & b_) or any(len(x) >= 12 and len(y) >= 12 and (x.startswith(y) or y.startswith(x)) for x in a_ for y in b_)


SOUNDS = [('shch', 's'), ('schtsch', 's'), ('tsch', 'c'), ('sch', 's'), ('sh', 's'), ('zh', 'z'), ('dzh', 'z'), ('ch', 'c'), ('kh', 'c'), ('ts', 'z'),
          ('tz', 'z'), ('cz', 'c'), ('sz', 's'), ('ph', 'f'), ('th', 't'), ('ck', 'k'), ('ks', 'x'), ('w', 'v'), ('j', 'i'), ('y', 'i'),
          ('q', 'k'), ('ou', 'u'), ('oo', 'u'), ('ee', 'i'), ('ie', 'i')]


def sound(w):
    """A rough key for one word of a name: transliterations of one name meet (Todorowskij, Todorovsky; Tarkowskij, Tarkovski)."""
    for a, b in SOUNDS:
        w = w.replace(a, b)
    return re.sub(r'(.)\1+', r'\1', w)


def same_sound(x, y):
    """Two names (lists of words) that are one name in two transliterations, in either order of family and given name."""
    x, y = sorted(sound(w) for w in x), sorted(sound(w) for w in y)
    if len(x) < 2 or len(y) < 2 or len(''.join(x)) < 7:
        return False
    if len(x) > len(y):
        x, y = y, x
    rest, got = list(y), []
    for w in x:   # every word of the shorter name needs its own word in the longer one
        best = max(rest, key=lambda z: difflib.SequenceMatcher(None, w, z).ratio())
        got.append(difflib.SequenceMatcher(None, w, best).ratio())
        rest.remove(best)
    return min(got) >= .75 and sum(got) / len(got) >= .88   # tested in 240,000 pairs of different people: two taken for one


def close(x, y):
    """Two spellings of one name: the same surname and an agreeing first name or initial, or nearly the same letters."""
    x, y = words(x), words(y)
    if not x or not y:
        return False
    if ''.join(x) == ''.join(y) or set(x) <= set(y) or set(y) <= set(x):
        return True
    if x[-1] == y[-1] and x[0][0] == y[0][0]:
        return True
    if len(''.join(x)) >= 7 and sorted(''.join(x)) == sorted(''.join(y)):
        return True  # the same letters in another order or division (Kore-eda Hirokazu, Hirokazu Koreeda)
    return difflib.SequenceMatcher(None, ''.join(x), ''.join(y)).ratio() >= .85 or same_sound(x, y)


def pair_categories(claims, rows):
    """Source category -> sheet category: by what the two list, then by the name."""
    A, B = collections.defaultdict(set), collections.defaultdict(set)
    for c in claims:
        A[c['category']] |= {norm(x) for x in c['films'] + c['people'] if norm(x)}
    for r in rows:
        B[r['category']] |= {norm(x) for x in [r['film'], r['original_title']] + r['nominees'].split('|') if norm(x)}
    sc = []
    for x in A:
        for y in B:
            wx, wy = set(words(x)) - {'best', 'award', 'in', 'a', 'the', 'by'}, set(words(y)) - {'best', 'award', 'in', 'a', 'the', 'by'}
            name = len(wx & wy) / max(len(wx | wy), 1)
            both = len(A[x] & B[y]) / max(min(len(A[x]), len(B[y])), 1)
            if x == y or both + name > .6:
                sc.append((2 * (x == y) + both + name, x, y))
    out, used = {}, set()
    for _, x, y in sorted(sc, reverse=True):
        if x not in out and y not in used:
            out[x] = y
            used.add(y)
    return out


def compare(claims, rows, again=True):
    """(row -> (claim, differences), claims without a row, rows without a claim, category pairs)"""
    cats = pair_categories(claims, rows)
    left = collections.defaultdict(list)
    for r in rows:
        left[r['category']].append(r)
    hits, extra = [], []

    def score(c, r):
        f = bool(r['film'] and same_title(c['films'], r))
        ppl = [p for p in r['nominees'].split('|') if p]
        n = sum(any(close(p, q) for q in c['people']) or norm(p) in norm(c['says']) for p in ppl)
        same = norm(c['says']) == norm(r['detail'].split('; sources:')[0])  # the line the row was read from
        return 10 * f + 8 * same + n + (c['result'] == r['result']) * .5 if f or n or same else 0
    pairs = sorted(((score(c, r), -i, -j) for i, c in enumerate(claims) for j, r in enumerate(rows) if cats.get(c['category']) == r['category']), reverse=True)
    dc, dr = {}, set()
    for s, i, j in pairs:
        if s and -i not in dc and -j not in dr:
            dc[-i] = -j
            dr.add(-j)
    for i, c in enumerate(claims):
        if i not in dc:
            extra.append(c)
            continue
        r, d, fine = rows[dc[i]], [], []
        if c['result'] != r['result']:
            d.append(f"result: {c['result']}")
        film_ok = not r['film'] or same_title(c['films'], r)
        if not film_ok:
            d.append('film: ' + c['says'])
        ppl = [p for p in r['nominees'].split('|') if p]
        said, said_words = norm(c['says']), set(words(c['says']))
        film_words = {w for t in c['films'] for w in words(t)}
        # a source that names nobody (only the film, and perhaps its country) does not contradict the people of the row
        silent = r['film'] and not any(close(p, q) for p in ppl for q in c['people']) and not any(set(words(p)) & (said_words - film_words) for p in ppl)
        for p in ppl:
            if norm(p) in said or any(norm(p) == norm(q) for q in c['people']) or set(words(p)) <= said_words:  # (Joel and Ethan Coen)
                continue
            q = next((q for q in c['people'] if close(p, q)), '')
            if q:
                fine.append(f'name form: {q} for {p}')
            else:
                (fine if silent and not c['people'] else d).append(f'person not named: {p}')
        for q in c['people']:
            if any(close(q, p) for p in ppl) or (r['film'] and same_title([q], r)) or (not film_ok and q == c['films'][0]):
                continue
            if norm(q) not in said and any(set(words(p)) <= said_words for p in ppl):
                fine.append(f'also links: {q}')  # the article behind the words is a duo's, an award's or a country's cinema
                continue
            # (a person without an item is named in detail, not in nominees)
            (fine if norm(q) in norm(r['detail']) else d).append(f"{'named in detail only' if norm(q) in norm(r['detail']) else 'also names'}: {q}")
        hits.append((r, c, d, fine))
    left, rest = [r for j, r in enumerate(rows) if j not in dr], []
    for c in extra:  # what is left on both sides under different category names: the same film
        best = max(((2 * bool(r['film'] and same_title(c['films'], r)) + (c['result'] == r['result']) * .5 + bool({norm(x) for x in c['people']} & {norm(x) for x in r['nominees'].split('|')})
                     + (c.get('scope') == r['scope']) * .25, -i) for i, r in enumerate(left)), default=(0, 0)) if again else (0, 0)
        if best[0] >= 2:
            r = left[-best[1]]
            h = compare([dict(c, category=r['category'])], [r], again=False)[0]
            if h:
                left.remove(r)
                hits.append((r, c, h[0][2] + ([f"category: {c['category']}"] if c['category'] != r['category'] else []), h[0][3]))
                continue
        rest.append(c)
    return hits, rest, left, cats


def ours(s, source, row_id):
    """True when something we contributed to this source is about this row."""
    return any(c['site'] and c['site'] in source and row_id in c['row_id'].split('|') for c in s.t['contributions'])


def label(r):
    return f"{r['award']} {r['ceremony_year']} {r['category']}: {r['film'] or r['nominees']}" + (f" ({r['nominees']})" if r['film'] and r['nominees'] else '')


def propose(a):
    s = Sheet(a.dir)
    if a.edited:
        return propose_edited(a, s)
    if not (a.award and a.year and a.source):
        sys.exit('propose needs --award, --year and --source, or --edited')
    every = [r for r in s.rows if r['award'] == a.award and r['ceremony_year'] == a.year]
    rows = [r for r in every if a.scope == 'all' or r['scope'] in a.scope.split(',')]
    if not every:
        sys.exit('no rows for that award and year in the sheet')
    src, day, claims, complete = SOURCES[a.source](a, every, a.copies)
    hits, extra, missing, cats = compare(claims, rows)
    ev, op = [], []
    seen = {e['row_id']: e['differences'] for e in s.t['evidence'] if e['source'] == src}
    old = 0
    for r, c, d, fine in hits:
        ev.append({'row_id': r['row_id'], 'source': src, 'reference': c['reference'], 'read_on': day, 'verdict': 'differs' if d else 'agrees',
                   'differences': '; '.join(d + fine), 'independent': 'no' if ours(s, src, r['row_id']) else 'yes'})
        if d and '; '.join(d) in seen.get(r['row_id'], ''):
            old += 1  # already on the evidence line, so already looked at or listed as open
        elif d:
            op.append({'kind': 'differs', 'row_id': r['row_id'], 'sheet': label(r), 'result': r['result'], 'differences': d, 'source_says': c['says'], 'resolution': None})
    known = {(x['award'], x['ceremony_year'], x['source'], x['category'], x['says']) for x in s.t['rejected']}  # (open ones are listed there already)
    quiet = 0
    for c in extra:
        if (a.award, a.year, src, c['category'], c['says']) in known:
            quiet += 1
            continue
        op.append({'kind': 'only in the source', 'category': c['category'], 'sheet_category': cats.get(c['category'], ''), 'result': c['result'],
                   'source_says': c['says'], 'reference': c['reference'], 'resolution': None})
    here, elsewhere = {e['row_id'] for e in s.t['evidence'] if e['source'] == src and e['verdict'] != 'not listed'}, {e['row_id'] for e in s.t['evidence'] if e['source'] != src and e['verdict'] != 'not listed'}
    never = [r for r in missing if r['row_id'] in elsewhere and r['row_id'] not in here]  # from another source, and this one never had them: nothing new
    for r in missing:
        if complete:
            ev.append({'row_id': r['row_id'], 'source': src, 'reference': claims[0]['reference'].split(' (')[0], 'read_on': day, 'verdict': 'not listed',
                       'differences': '', 'independent': 'no' if ours(s, src, r['row_id']) else 'yes'})
        if any(r is x for x in never):
            continue
        op.append({'kind': 'only in the sheet', 'row_id': r['row_id'], 'sheet': label(r), 'result': r['result'], 'resolution': None})
    out = {'batch': f'{a.award} {a.year} {src}', 'decided_by': '', 'award': a.award, 'ceremony_year': a.year, 'source': src, 'read_on': day,
           'category_pairs': cats, 'evidence': ev, 'open': op, 'changes': [], 'add': [], 'remove': []}
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    n = collections.Counter(e['verdict'] for e in ev)
    print(f"{src}, {a.award} {a.year}: {len(claims)} entries read, {len(rows)} rows in the sheet; {n['agrees']} agree, {n['differs']} differ, "
          f"{len(extra) - quiet} only in the source, {len(missing) - len(never)} only in the sheet" + (f'; {len(never)} rows known from other sources' if never else '') + (f'; {quiet} already in rejected.csv' if quiet else '') + (f'; {old} of the differences already recorded' if old else ''))
    for o in op[:a.show]:
        print('  ' + o['kind'] + ' | ' + (o.get('sheet') or o['category'] + ': ' + o['source_says']) + (' | ' + '; '.join(o['differences']) if o.get('differences') else ''))


def propose_edited(a, s):
    cols, rows = read(a.edited)
    ch, add, seen = [], [], set()
    for r in rows:
        if not r.get('row_id'):
            add.append({'row': {c: r.get(c, '') for c in s.cols if c != 'row_id'}, 'reason': '', 'sources': []})
            continue
        seen.add(r['row_id'])
        o = s.by_id.get(r['row_id'])
        if o is None:
            sys.exit(f"row {r['row_id']} is not in the sheet")
        ch += [{'row_id': r['row_id'], 'field': c, 'old': o[c], 'new': r[c], 'reason': '', 'sources': []} for c in cols if c in o and o[c] != r[c]]
    gone = [r for r in s.rows if r['row_id'] not in seen and (r['award'], r['ceremony_year']) in {(x['award'], x['ceremony_year']) for x in rows}]
    out = {'batch': 'edits of ' + os.path.basename(a.edited), 'decided_by': '', 'evidence': [], 'open': [], 'changes': ch, 'add': add, 'remove': [],
           'rows_not_in_the_copy': [r['row_id'] for r in gone]}
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{len(ch)} cells changed, {len(add)} rows without a number, {len(gone)} rows of the same awards and years not in the copy (nothing is removed for that)')


# ---------- apply ----------
def apply(a):
    lock = open(os.path.join(a.dir, '.lock'), 'w')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit('another session is changing the sheet')
    if git(a.dir, 'status', '--porcelain', '--', *(n + '.csv' for n in ['awards', *TABLES])).strip():
        sys.exit('the tables hold changes that did not go through apply: commit or undo them first')
    s, p, today, bad = Sheet(a.dir), json.load(open(a.file, encoding='utf-8')), str(datetime.date.today()), []
    if not p.get('decided_by'):
        bad.append('decided_by is empty')

    def only_fills(x):
        """True when an ID cell only gets a number where it had '?': every known ID stays in its place."""
        old, new = x['old'].split('|'), x['new'].split('|')
        return x['field'].startswith('nominee_') and len(old) == len(new) and all(o in ('?', n) for o, n in zip(old, new))

    def gate(x, key, what):
        if not (x.get('reason') or '').strip():
            bad.append(f'{what}: no reason')
        if not x.get('sources'):
            bad.append(f'{what}: no source')
        if key:
            if not x.get('own_list') and len(set(x.get('sources') or [])) < 2:
                bad.append(f"{what}: needs the award's own list or two sources")
            if not x.get('second_check'):
                bad.append(f'{what}: needs a second check')
        for c in s.t['contributions']:
            if x.get('row_id') and x['row_id'] in c['row_id'].split('|') and any(c['site'] and c['site'] in q for q in x.get('sources') or []):
                bad.append(f"{what}: {c['site']} has this from us, so it cannot be a source here")

    n = max([int(d['decision_id']) for d in s.t['decisions']] or [0])

    def decide(action, row_id, field, old, new, x):
        nonlocal n
        n += 1
        s.t['decisions'].append({'decision_id': str(n), 'date': today, 'batch': p['batch'], 'action': action, 'row_id': row_id, 'field': field,
                                 'old': old, 'new': new, 'reason': x.get('reason', '') + (f" (brought back: {x['again']})" if x.get('again') else ''), 'sources': ' | '.join(x.get('sources') or []),
                                 'own_list': 'yes' if x.get('own_list') else '', 'second_check': x.get('second_check', ''),
                                 'status': x.get('status') or 'settled', 'decided_by': p.get('decided_by', ''), 'case': x.get('case', '')})
    for x in p.get('before', []):
        r = s.by_id.get(x['row_id'])
        what = f"earlier correction of row {x['row_id']} {x['field']}"
        if r is None or x['field'] not in s.cols:
            bad.append(f'{what}: no such cell')
            continue
        gate(x, False, what)
        decide('before', x['row_id'], x['field'], x.get('old', ''), r[x['field']], x)
    parts = lambda v: {q for q in v.split('|') if q not in ('', '?')}
    gone = collections.defaultdict(dict)  # the IDs an earlier decision took out of a cell
    for d in s.t['decisions']:
        if d['action'] == 'change' and (d['field'] in ('imdb', 'tmdb', 'wikidata') or d['field'].startswith('nominee_')):
            gone[(d['row_id'], d['field'])].update({q: d for q in parts(d['old']) - parts(d['new'])})
    for x in p.get('changes', []):
        r = s.by_id.get(x['row_id'])
        what = f"change of row {x['row_id']} {x['field']}"
        if r is None or x['field'] not in s.cols or x['field'] == 'row_id':
            bad.append(f'{what}: no such cell')
            continue
        if r[x['field']] != x['old']:
            bad.append(f"{what}: the sheet holds {r[x['field']]!r}, not {x['old']!r}")
            continue
        for q in (parts(x['new']) - parts(x['old'])) & set(gone[(x['row_id'], x['field'])]):
            if not x.get('again'):
                bad.append(f"{what}: decision {gone[(x['row_id'], x['field'])][q]['decision_id']} took {q} out; say in \"again\" why it comes back")
        gate(x, r['scope'] == 'main' and x['field'] in KEY_FIELDS and x['old'] != '' and not only_fills(x), what)
        decide('change', x['row_id'], x['field'], x['old'], x['new'], x)
        r[x['field']] = x['new']
    for x in p.get('remove', []):
        r = s.by_id.pop(x['row_id'], None)
        if r is None:
            bad.append(f"removal of row {x['row_id']}: no such row")
            continue
        gate(x, r['scope'] == 'main', f"removal of row {x['row_id']}")
        decide('remove', x['row_id'], '', json.dumps(r, ensure_ascii=False), '', x)
        s.rows.remove(r)
    last, behind = {}, collections.defaultdict(list)
    for y in s.rows:
        last[(y['award'], y['ceremony_year'])] = last[(y['award'], y['ceremony_year'], y['category'])] = last['end'] = y
    end = last.get('end')
    for x in p.get('add', []):
        extra = set(x['row']) - set(s.cols)
        if extra:
            bad.append(f'new row: unknown columns {sorted(extra)}')
            continue
        r = {**{c: '' for c in s.cols}, **x['row'], 'row_id': str(s.next_row())}
        gate(x, r['scope'] == 'main', f'new row {label(r)}')
        decide('add', r['row_id'], '', '', json.dumps(r, ensure_ascii=False), x)
        ed, cat = (r['award'], r['ceremony_year']), (r['award'], r['ceremony_year'], r['category'])
        at = s.by_id.get(str(x.get('after', ''))) or last.get(cat) or last.get(ed) or end
        behind[id(at)].append(r)  # placed behind that row when all are read
        for k in (cat, ed, 'end'):
            if k not in last or last[k] is at:
                last[k] = r
        end = last['end']
        s.by_id[r['row_id']] = r
    if behind:
        out, todo = [], s.rows[::-1]
        while todo:
            y = todo.pop()
            out.append(y)
            todo += behind.pop(id(y), [])  # the last one added comes first, as when each was put in at once
        s.rows = out
    for o in p.get('open', []):
        z = o.get('resolution') or {}
        what = f"open point ({o['kind']}: {o.get('sheet') or o.get('source_says')})"
        if z.get('do') not in ('keep', 'reject', 'open', 'done') or not (z.get('reason') or '').strip():
            bad.append(f'{what}: no resolution with a reason')
        elif z['do'] == ('keep' if o['kind'] == 'only in the source' else 'reject'):
            bad.append(f"{what}: cannot be resolved with '{z['do']}'")
        elif z['do'] in ('reject', 'open') or o['kind'] == 'only in the source':
            g = lambda k: o.get(k) or p[k]  # (a batch over many ceremonies names them on each point)
            key = (g('award'), g('ceremony_year'), g('source'), o.get('category', ''), o.get('source_says') or o.get('sheet'))
            was = [x for x in s.t['rejected'] if (x['award'], x['ceremony_year'], x['source'], x['category'], x['says']) == key]
            s.t['rejected'] = [x for x in s.t['rejected'] if not any(x is y for y in was)]  # decided again: the new line replaces it, git keeps the old
            if z['do'] == 'done' and not was:
                continue
            s.t['rejected'].append({'award': g('award'), 'ceremony_year': g('ceremony_year'), 'source': g('source'), 'reference': o.get('reference', ''),
                                    'read_on': g('read_on'), 'category': o.get('category', ''), 'result': o['result'], 'says': o.get('source_says') or o.get('sheet'),
                                    'status': {'reject': 'rejected', 'done': 'settled'}.get(z['do'], 'open'), 'reason': z['reason'], 'batch': p['batch']})
    new = {(e['row_id'], e['source']) for e in p.get('evidence', [])}  # a source read again replaces its older line; git keeps that
    new |= {(e['row_id'], e['source']) for e in p.get('drop_evidence', [])}  # lines put in under a wrong source name
    s.t['evidence'] = [e for e in s.t['evidence'] if (e['row_id'], e['source']) not in new]
    s.t['evidence'] += [{c: e.get(c, '') for c in TABLES['evidence']} for e in p.get('evidence', [])]
    s.t['evidence'].sort(key=lambda e: (int(e['row_id']), e['source']))
    bad = bad or problems(s)
    if bad:
        print(f'NOTHING APPLIED: {len(bad)} problems')
        for b in bad[:30]:
            print('  ' + b)
        return True
    if a.dry_run:
        print('would apply; nothing written')
        return False
    s.save()
    k = [len(p.get(x, [])) for x in ('changes', 'add', 'remove', 'evidence')]
    git(a.dir, 'add', '-A')
    git(a.dir, 'commit', '-q', '-m', f"{p['batch']}: {k[0]} cells changed, {k[1]} rows added, {k[2]} removed, {k[3]} evidence lines")
    print(f"applied {p['batch']}: {k[0]} cells changed, {k[1]} rows added, {k[2]} removed, {k[3]} evidence lines")
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dir', required=True, help='the folder of the master sheet')
    sub = ap.add_subparsers(dest='cmd', required=True)
    x = sub.add_parser('init'); x.add_argument('--public', required=True); x.add_argument('--full', required=True)
    x = sub.add_parser('export'); x.add_argument('--public'); x.add_argument('--full'); x.add_argument('--no-row-id', action='store_true')
    sub.add_parser('check')
    x = sub.add_parser('propose'); x.add_argument('--award'); x.add_argument('--year'); x.add_argument('--source', choices=sorted(SOURCES))
    x.add_argument('--scope', default='all'); x.add_argument('--edited'); x.add_argument('--out', required=True); x.add_argument('--show', type=int, default=40)
    x.add_argument('--fresh', action='store_true', help='read the source again, not the saved copy')
    x.add_argument('--copies', default=os.path.join(HERE, '..', 'cache', 'sources'), help='where the copies of the pages read are kept')
    x = sub.add_parser('apply'); x.add_argument('file'); x.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    sys.exit(1 if {'init': init, 'export': export, 'check': check, 'propose': propose, 'apply': apply}[a.cmd](a) else 0)


if __name__ == '__main__':
    main()
