#!/usr/bin/env python3
"""Build a film-awards database from English Wikipedia, with Wikidata IDs.

Covers:
  - Oscars: every ceremony (1st 1929 .. latest), every category, nominees and winners.
  - Golden Globes: every ceremony, film categories only (television left out).
  - BAFTA: every British Academy Film Awards ceremony, nominees and winners.
  - Cannes: every festival's official selection (competition, out of competition,
    Un Certain Regard, Cannes Premiere, special/midnight screenings) and its
    official prizes (main competition, Un Certain Regard, Camera d'Or).
  - Venice: official selection (competition, out of competition, Orizzonti, special
    screenings) and official prizes (main competition, Orizzonti, Lion of the Future).
  - Berlin: official selection (competition, out of competition, Berlinale Special,
    Encounters, Perspectives, Panorama) and official prizes (main competition,
    Encounters, Perspectives, first feature and documentary awards).

One row per film per category per ceremony. result is won / nominated / selected.
Films are linked to Wikidata, IMDb and TMDB IDs through the Wikipedia article.
The people linked on the same line (the nominee; for a Cannes selection, the director)
are linked to Wikidata, IMDb name IDs and TMDB person IDs the same way.

Usage:  python3 -I build_awards_db.py OUT_CSV CACHE_DIR [--oscars N] [--globes N] [--bafta N]
                                    [--cannes YEAR] [--venice N] [--berlin N]   (0 leaves an award out)
The cache keeps each page's wikitext; delete a page's file to fetch it again
(e.g. after a ceremony, to pick up the winners).
"""
import csv, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

UA = {'User-Agent': 'film-awards-db/0.1 (https://github.com/fluzao/film-awards-db)'}
_last = [0.0]


def get(url, data=None, accept=None, gap=0.8):
    for attempt in range(10):
        wait = gap - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        h = dict(UA)
        if accept:
            h['Accept'] = accept
        if data is not None:
            h['Content-Type'] = 'application/x-www-form-urlencoded'
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                ra = e.headers.get('Retry-After')
                time.sleep(float(ra) if ra and ra.isdigit() else 6 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(6 * (attempt + 1))
    raise RuntimeError('failed: ' + url[:150])


def wp(**p):
    p.update(format='json', formatversion=2)
    return get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(p))


def cache_file(page, cache):
    return os.path.join(cache, re.sub(r'[^A-Za-z0-9]+', '_', page) + '.json')


def prefetch(pages, cache, log):
    """Fetch the wikitext of many pages, 50 per request, into the cache."""
    todo = [p for p in pages if not os.path.exists(cache_file(p, cache))]
    for i in range(0, len(todo), 50):
        batch = todo[i:i + 50]
        r = wp(action='query', prop='revisions', rvprop='content', rvslots='main', titles='|'.join(batch), redirects=1)
        q = r.get('query', {})
        norm = {x['from']: x['to'] for x in q.get('normalized', [])}
        red = {x['from']: x['to'] for x in q.get('redirects', [])}
        pages_by_title = {p['title']: p for p in q.get('pages', [])}
        for p in batch:
            t = red.get(norm.get(p, p), norm.get(p, p))
            pg = pages_by_title.get(t)
            if pg is None:
                continue  # not returned (continuation); page_text() will fetch it alone
            text = None if pg.get('missing') else pg['revisions'][0]['slots']['main']['content']
            json.dump(text, open(cache_file(p, cache), 'w'))
        log(f'prefetched {min(i + 50, len(todo))}/{len(todo)} pages')


def page_text(page, cache):
    fn = cache_file(page, cache)
    if os.path.exists(fn):
        return json.load(open(fn))
    r = wp(action='parse', page=page, prop='wikitext', redirects=1)
    out = None if 'error' in r else r['parse']['wikitext']
    json.dump(out, open(fn, 'w'))
    return out


# ---------- wikitext helpers ----------
REF = re.compile(r'<ref[^>/]*/>|<ref[^>]*>.*?</ref>', re.S | re.I)
COMMENT = re.compile(r'<!--.*?-->', re.S)
HEAD = re.compile(r'^(={2,6})\s*(.*?)\s*\1\s*$', re.M)
LINK = re.compile(r'\[\[([^\]|]+)(?:\|([^\]]*))?\]\]')
FILM_LINK = re.compile(r"(?<!')(?:''|''''')\s*\[\[([^\]|]+)(?:\|([^\]]*))?\]\]")
FILM_TEXT = re.compile(r"(?<!')(?:''|''''')([^'\[\]{}\n|]{2,}?)''")


def clean(t):
    return COMMENT.sub('', REF.sub('', t))


def templates_to_text(t):
    t = re.sub(r'\{\{\s*(?:ndash|snd|spaced ndash)\s*\}\}', ' – ', t, flags=re.I)
    t = re.sub(r'\{\{\s*(?:mdash|spaced mdash)\s*\}\}', ' — ', t, flags=re.I)
    t = re.sub(r'\{\{\s*(?:sortname)\s*\|([^|}]*)\|([^|}]*)[^}]*\}\}', r'\1 \2', t, flags=re.I)
    t = re.sub(r'\{\{\s*(?:lang|lang-[a-z]+)\s*\|(?:[^|}]*\|)?([^|}]*)\}\}', r'\1', t, flags=re.I)
    t = re.sub(r'\{\{\s*(?:abbr|small|nowrap|nobold|noitalic|sc|smallcaps)\s*\|([^|}]*)[^}]*\}\}', r'\1', t, flags=re.I)
    for _ in range(3):
        t = re.sub(r'\{\{[^{}]*\}\}', '', t)
    return t


def plain(t):
    t = templates_to_text(clean(t))
    t = LINK.sub(lambda m: m.group(2) if m.group(2) is not None else m.group(1), t)
    t = re.sub(r"'{2,}", '', t)
    t = re.sub(r'<[^>]+>', '', t)
    t = t.replace('&nbsp;', ' ').replace('‡', '').replace('†', '')
    return re.sub(r'\s+', ' ', t).strip(' :;,-–—')


def category_of(t):
    """Canonical category from a header/template text: prefer the award article it links to."""
    t = clean(t)
    m = re.search(r'\{\{\s*Award category\s*\|(?:\{\{[^{}]*\}\}|[^|{}])*\|(.*)\}\}', t, re.I | re.S)
    if m:
        t = m.group(1)
    t = re.sub(r'^(?:\s*(?:colspan|rowspan|style|valign|width|align|class|scope)\s*=\s*(?:"[^"]*"|[^\s|]+)\s*)+\|', '', t)
    label = plain(t)
    canon = label
    for target, _ in LINK.findall(t):
        mm = re.match(r'(?:Academy Award|Golden Globe Award|Golden Globe|BAFTA Award)s? for (.+)$', target.strip())
        if mm:
            canon = mm.group(1).strip()
            break
    return canon, label


def sections(text):
    out = []
    stack = []
    ms = list(HEAD.finditer(text))
    out.append({'path': [], 'body': text[:ms[0].start()] if ms else text})
    for i, m in enumerate(ms):
        lvl = len(m.group(1))
        while stack and stack[-1][0] >= lvl:
            stack.pop()
        stack.append((lvl, plain(m.group(2)), m.group(2)))
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        out.append({'path': [s[1] for s in stack], 'raw': m.group(2), 'body': text[m.end():end]})
    return out


def film_in(t):
    """First italic film reference in a line: (link target or None, display title)."""
    m = FILM_LINK.search(t)
    if m:
        target = m.group(1).split('#')[0].strip()
        return target, plain(m.group(2) if m.group(2) is not None else m.group(1))
    m = FILM_TEXT.search(templates_to_text(t))
    if m:
        return None, plain(m.group(1))
    return None, None


SORTNAME = re.compile(r'\{\{\s*sortname\s*\|([^{}]*)\}\}', re.I)


def _sortname(m):
    parts = [x.strip() for x in m.group(1).split('|')]
    pos = [x for x in parts if '=' not in x]
    if len(pos) < 2 or any(re.match(r'nolink\s*=', x) for x in parts):
        return ' '.join(pos[:2])
    name = f'{pos[0]} {pos[1]}'.strip()
    return f'[[{pos[2]}|{name}]]' if len(pos) > 2 and pos[2] else f'[[{name}]]'


def people_in(t):
    """Link targets on a line that may be people: every link except the italic film links,
    files/categories, and anything after " as " (the character played) or after
    "based on" / "from the novel by" (the author of the source material)."""
    t = SORTNAME.sub(_sortname, clean(t))
    films = {m.start(1) for m in FILM_LINK.finditer(t)}
    masked = LINK.sub(lambda m: 'x' * len(m.group(0)), t)
    cut = re.search(r"\bas\b(?=\s*(?:'|x|[A-Z\"“]))", masked)
    end = cut.start() if cut else len(t)
    src = re.search(r"\b(?:based (?:up)?on|adapted from|inspired by|suggested by|from (?:the|an?|his|her|their|stories|material)\b|"
                    r"from\s+(?:''+|\")[^'\"]*(?:''+|\")\s+by\b)", masked, re.I)  # the source material's author
    if src:
        end = min(end, src.start())
    out = []
    for m in LINK.finditer(t):
        if m.start() >= end or m.start(1) in films:
            continue
        target = m.group(1).split('#')[0].strip()
        if not target or ':' in target[:12] and re.match(r'(?i)(file|image|category|wikt|[a-z]{2,3}):', target):
            continue
        if target not in out:
            out.append(target)
    return out


def first_link_is_film(t):
    t = templates_to_text(clean(t))
    fl = FILM_LINK.search(t)
    al = LINK.search(t)
    return fl is not None and al is not None and fl.start(1) == al.start(1)


# ---------- Oscars / Golden Globes ----------
EXC_AG = re.compile(r'televis|series|presenter|performer|ceremony|box office|critic|reception|rating|memoriam|^notes?$|'
                    r'reference|see also|external|rule|background|broadcast|controvers|podcast|telecast|viewer|eligib|venue|'
                    r'host|category change|multiple|gallery|bibliograph|overview|statistic|record|trivia|scientific|technical|'
                    r'sawyer|governors|thalberg|hersholt|humanitarian|demille|cecil|carol burnett|jur(y|ies)|footnote|'
                    r'nomination process|voting|snub|ratings|production|sources|further reading|in memoriam', re.I)
INC_AG = re.compile(r'winner|nominee|nominat|award|film|honorary|special|best |picture|actor|actress|director', re.I)


def parse_ag(body, path, award='Oscars'):
    heading_cat = category_of(path[-1]) if path else ('', '')
    winners_only = any(re.search(r'winner', p, re.I) for p in path) and not any(re.search(r'nominee|nominat', p, re.I) for p in path)
    special = any(re.search(r'honorary|special', p, re.I) for p in path)
    film_first = special and award == 'Oscars'
    cat = heading_cat
    headers, col, row_header = [], -1, None
    entries = []
    for ln in clean(body).split('\n'):
        s = ln.strip()
        if s.startswith('{|'):
            headers, col, row_header = [], -1, None
            continue
        if s.startswith('|}'):
            headers, col, row_header = [], -1, None
            continue
        if s.startswith('|-'):
            col, row_header = -1, None
            continue
        if s.startswith('|+'):
            continue
        if s.startswith('!'):
            if row_header is not True:
                headers = []
                row_header = True
            for cell in re.split(r'!!', s[1:]):
                content = cell.split('|', 1)[1] if ('|' in cell and '[[' not in cell.split('|', 1)[0] and '{{' not in cell.split('|', 1)[0]) else cell
                span = re.search(r'colspan\s*=\s*"?(\d+)', cell)
                headers.extend([category_of(content)] * (int(span.group(1)) if span else 1))
            continue
        if s.startswith('|'):
            row_header = False
            for cell in re.split(r'\|\|', s[1:]):
                col += 1
                if headers and col < len(headers):
                    cat = headers[col]
                if re.search(r'\{\{\s*Award category', cell, re.I):
                    cat = category_of(cell)
            continue
        if re.match(r'\{\{\s*Award category', s, re.I):
            cat = category_of(s)
            continue
        m = re.match(r'^(\*+)\s*(.*)$', s)
        if m:
            entries.append((cat, len(m.group(1)), m.group(2)))
            continue
        if s.startswith("'''") and FILM_LINK.search(s):
            entries.append((cat, 1, s))  # winner written as a bold line above the nominee bullets
            continue
        if re.fullmatch(r"'''[^']{2,120}'''", s) and not s.startswith("''''"):
            cat = category_of(s)
    nested = {}
    for c, d, _ in entries:
        if d >= 2:
            nested[c] = True
    rows = []
    for c, d, line in entries:
        if film_first and not first_link_is_film(line):
            continue
        target, title = film_in(line)
        if not title:
            continue
        bold = bool(re.match(r"\s*'''", line))
        won = winners_only or special or '‡' in line or bold or (d == 1 and nested.get(c, False))
        rows.append({'category': c[0], 'category_label': c[1], 'result': 'won' if won else 'nominated',
                     'link': target, 'title': title, 'detail': plain(line)[:300], 'people': people_in(line)})
    return rows


# ---------- Cannes ----------
INC_SEL = re.compile(r'competition|un certain regard|official selection|premiere|special screening|midnight|feature|gala|opening|closing', re.I)
EXC_SEL = re.compile(r'short|classic|cin[ée]fondation|plage|beach|immersive|critic|fortnight|quinzaine|acid|jur(y|ies)|award|prize|palme|'
                     r'cam[ée]ra|parallel|tribute|homage|hommage|restored|retrospect|junior|ecumenical|fipresci|queer|[œo]e?il|'
                     r'march[ée]|market|poster|controvers|ukraine|reference|note|external|independent|see also|ocic|program', re.I)
INC_AW = re.compile(r'award|prize|palmar', re.I)
EXC_AW = re.compile(r'short|cin[ée]fondation|independent|fipresci|ecumenical|ocic|queer|critic|fortnight|quinzaine|acid|[œo]e?il|'
                    r'immersive|chalais|soundtrack|palm dog|chopard|cst|vulcain|technical|special mention|reference|note|external|'
                    r'see also|youth|junior|golden eye|cannes classics|jur(y|ies)|other|honorary|commission', re.I)


# Venice and Berlin: the same page layout as Cannes, with their own section names
INC_SEL_VB = re.compile(r'competition|main selection|official selection|orizzonti|horizons|special screening|venezia|'
                        r'berlinale special|encounters|perspectives|panorama|gala|opening|closing', re.I)
EXC_SEL_VB = re.compile(r'short|classic|immersive|virtual|\bvr\b|biennale college|final cut|critic|independent|venice days|giornate|'
                        r'series|generation|forum|homage|retrospect|kino|talents|culinary|native|jur(y|ies)|award|prize|'
                        r'reference|note|external|see also|controvers|tribute|restored|market|documentar|\btv\b|officina|italian', re.I)
INC_AW_VB = re.compile(r'award|prize|palmar', re.I)
EXC_AW_VB = re.compile(r'independent|collateral|parallel|short|jur(y|ies)|honorary|lifetime|career|camera$|classic|immersive|virtual|'
                       r'final cut|series|generation|panorama|forum|teddy|critic|venice days|giornate|reference|note|external', re.I)
OK_AW_VB = re.compile(r'main competition|in competition|competition$|venezia|official|orizzonti|horizons|lion of the future|'
                      r'laurentiis|debut|first feature|encounters|perspectives|documentary award|special awards?$|major awards?$', re.I)


def selection_category(name):
    """A stable name for a selection section: "In Competition (Venezia 80)" -> "In Competition"."""
    n = re.sub(r'\s*\([^)]*\)', '', name).strip()
    low = n.lower()
    if re.fullmatch(r'(main |official )?(competition|selection)s?|in[- ]competition( films?)?|films? in competition|main (film )?competition', low):
        return 'In Competition'
    if re.fullmatch(r'(films? )?out of competition( films?)?', low):
        return 'Out of Competition'
    if low in ('horizons', 'orizzonti'):
        return 'Orizzonti'
    if low in ('special screening', 'special screenings'):
        return 'Special Screenings'
    return n


def page_year(text):
    """Year a ceremony or festival was held, from the infobox or the first sentence."""
    m = re.search(r'^\s*\|\s*(?:date|dates|year)\s*=\s*([^\n]*)', text, re.M)
    ys = re.findall(r'(?:19|20)\d\d', m.group(1)) if m else []
    if ys:
        return int(ys[-1])
    lead = clean(text.split('\n==', 1)[0])
    m = re.search(r"'{3}.{0,400}?(?:held|took place|take place|presented|opened|ran)[^.]{0,200}?((?:19|20)\d\d)", lead, re.S)
    if m:
        return int(m.group(1))
    ys = re.findall(r'(?:19|20)\d\d', lead[max(lead.find("'" * 3), 0):])
    return int(ys[0]) if ys else None


def parse_cannes_selection(body, path):
    rows = []
    b = clean(body)
    cat = selection_category(path[-1])
    if '{|' in b:
        chunks = re.split(r'\n\s*\|-[^\n]*', b)[1:]
    else:
        chunks = [ln for ln in b.split('\n') if ln.strip().startswith('*')]
    for ch in chunks:
        ch = ch.split('|}')[0]
        target, title = film_in(ch)
        if title:
            rows.append({'category': cat, 'category_label': cat, 'result': 'selected', 'link': target, 'title': title,
                         'detail': plain(ch)[:300], 'people': people_in(ch)})
    return rows


def split_colon(content):
    depth = 0
    i = 0
    while i < len(content):
        two = content[i:i + 2]
        if two in ('[[', '{{'):
            depth += 1; i += 2; continue
        if two in (']]', '}}'):
            depth -= 1; i += 2; continue
        if content[i] == ':' and depth == 0:
            return content[:i], content[i + 1:]
        i += 1
    return None, content


def parse_cannes_awards(body, path, grouped=False):
    """grouped: a bullet naming a prize with no film ("* Volpi Cup") heads the nested bullets below it."""
    rows = []
    prize = None
    for ln in clean(body).split('\n'):
        m = re.match(r'^\s*(\*+)\s*(.*)$', ln)
        if not m:
            continue
        d, content = len(m.group(1)), m.group(2)
        head, rest = split_colon(content)
        if head is not None and head.rstrip().endswith("''") and not head.lstrip().startswith("''"):
            rest = "''" + rest.lstrip()  # misplaced italics: [[Prize]]'': [[Film]]''
        if head is not None and d == 1:
            prize = plain(head)
            target, title = film_in(rest)
            if title:
                rows.append({'category': prize, 'category_label': prize, 'result': 'won', 'link': target, 'title': title,
                             'detail': plain(content)[:300], 'people': people_in(content)})
            continue
        if d >= 2 and prize:
            target, title = film_in(content)
            if title and grouped:
                pre = re.split(r"''", templates_to_text(clean(content)), maxsplit=1)[0]
                label = plain(pre)
                ok = '[[' not in pre and 2 < len(label) < 50 and label.lower() != prize.lower() and not re.search(r'\b(for|by|in|to)$', label)
                cat = f'{prize} – {label}' if ok else prize
                rows.append({'category': cat, 'category_label': cat, 'result': 'won', 'link': target, 'title': title,
                             'detail': plain(content)[:300], 'people': people_in(content)})
            elif title:
                rows.append({'category': prize, 'category_label': prize, 'result': 'won', 'link': target, 'title': title,
                             'detail': plain(content)[:300], 'people': people_in(content)})
            continue
        if d == 1:
            prize = None
            target, title = film_in(content)
            if grouped and not title and 2 < len(plain(content)) < 60:
                prize = plain(content)
                continue
            if title and path:
                rows.append({'category': path[-1], 'category_label': path[-1], 'result': 'won', 'link': target,
                             'title': title, 'detail': plain(content)[:300], 'people': people_in(content)})
    return rows


# ---------- driver ----------
def ordinal(n):
    suffix = 'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')
    return f'{n}{suffix}'


OSCAR_EARLY = {1: 1929, 2: 1930, 3: 1930, 4: 1931, 5: 1932, 6: 1934}


def jobs(max_oscars, max_globes, max_cannes, max_bafta=0, max_venice=0, max_berlin=0):
    """(award, Wikipedia page, year held). Year None = read it from the page."""
    for n in range(1, max_oscars + 1):
        yield 'Oscars', f'{ordinal(n)} Academy Awards', OSCAR_EARLY.get(n, 1928 + n)
    for n in range(1, max_globes + 1):
        yield 'Golden Globes', f'{ordinal(n)} Golden Globe Awards', 1943 + n
    for n in range(1, max_bafta + 1):
        yield 'BAFTA', f'{ordinal(n)} British Academy Film Awards', None
    for y in range(1946, max_cannes + 1):
        yield 'Cannes', f'{y} Cannes Film Festival', y
    for n in range(1, max_venice + 1):
        yield 'Venice', f'{ordinal(n)} Venice International Film Festival', None
    for n in range(1, max_berlin + 1):
        yield 'Berlin', f'{ordinal(n)} Berlin International Film Festival', 1950 + n


def parse_page(award, text):
    rows = []
    for sec in sections(text):
        path = sec['path']
        if not path:
            continue
        if award in ('Oscars', 'Golden Globes', 'BAFTA'):
            if any(EXC_AG.search(p) for p in path) or not any(INC_AG.search(p) for p in path):
                continue
            for r in parse_ag(sec['body'], path, award):
                r['section'] = ' > '.join(path)
                rows.append(r)
        elif award in ('Venice', 'Berlin'):
            joined = ' > '.join(path)
            if INC_AW_VB.search(joined) and not EXC_AW_VB.search(joined) and (len(path) == 1 or OK_AW_VB.search(path[-1])):
                for r in parse_cannes_awards(sec['body'], path, grouped=True):
                    r['section'] = joined
                    rows.append(r)
            elif ((INC_SEL_VB.search(path[-1]) or (award == 'Venice' and re.search(r'official selections?$', path[0], re.I)))
                  and not any(EXC_SEL_VB.search(p) for p in path)):
                for r in parse_cannes_selection(sec['body'], path):
                    r['section'] = joined
                    rows.append(r)
        else:
            joined = ' > '.join(path)
            if INC_AW.search(joined) and not EXC_AW.search(joined) and not re.search(r'^jur', path[0], re.I):
                for r in parse_cannes_awards(sec['body'], path):
                    r['section'] = joined
                    rows.append(r)
            elif INC_SEL.search(path[-1]) and not any(EXC_SEL.search(p) for p in path):
                for r in parse_cannes_selection(sec['body'], path):
                    r['section'] = joined
                    rows.append(r)
    return rows


def resolve(links, log, cache):
    """Wikipedia link target -> (article title, Wikidata QID). Cached in CACHE_DIR/links.json."""
    fn = os.path.join(cache, 'links.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    out = {l: tuple(known[l]) for l in links if l in known}
    links = sorted(l for l in links if l not in known)
    log(f'links: {len(out)} cached, {len(links)} to look up')
    for i in range(0, len(links), 50):
        batch = links[i:i + 50]
        r = wp(action='query', titles='|'.join(batch), redirects=1, prop='pageprops', ppprop='wikibase_item')
        q = r.get('query', {})
        norm = {x['from']: x['to'] for x in q.get('normalized', [])}
        red = {x['from']: x['to'] for x in q.get('redirects', [])}
        pages = {p['title']: p for p in q.get('pages', [])}
        for l in batch:
            t = norm.get(l, l)
            t = red.get(t, t)
            p = pages.get(t)
            if p and not p.get('missing') and not p.get('invalid'):
                out[l] = (p['title'], p.get('pageprops', {}).get('wikibase_item'))
        if (i // 50) % 40 == 0:
            log(f'resolved {i + len(batch)}/{len(links)} links')
    known.update(out)
    json.dump(known, open(fn, 'w'))
    return out


def wikidata(qids, log, cache):
    fn = os.path.join(cache, 'wikidata.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    out = {q: known[q] for q in qids if q in known}
    qids = sorted(q for q in qids if q and q not in known)
    log(f'wikidata: {len(out)} cached, {len(qids)} to look up')
    for i in range(0, len(qids), 250):
        batch = qids[i:i + 250]
        query = ('SELECT ?item ?imdb ?tmdb ?label ?isFilm WHERE { VALUES ?item {' + ' '.join('wd:' + q for q in batch) + '} '
                 'OPTIONAL { ?item wdt:P345 ?imdb } OPTIONAL { ?item wdt:P4947 ?tmdb } '
                 'OPTIONAL { ?item rdfs:label ?label FILTER(LANG(?label) = "en") } '
                 'BIND(EXISTS { ?item wdt:P31/wdt:P279* wd:Q11424 } AS ?isFilm) }')
        r = get('https://query.wikidata.org/sparql', data=urllib.parse.urlencode({'query': query}).encode(),
                accept='application/sparql-results+json', gap=1.5)
        for b in r['results']['bindings']:
            q = b['item']['value'].rsplit('/', 1)[1]
            e = out.setdefault(q, {'imdb': '', 'tmdb': '', 'label': '', 'film': False})
            v = b.get('imdb', {}).get('value', '')
            if v.startswith('tt') and not e['imdb']:
                e['imdb'] = v
            if b.get('tmdb') and not e['tmdb']:
                e['tmdb'] = b['tmdb']['value']
            if b.get('label') and not e['label']:
                e['label'] = b['label']['value']
            if b.get('isFilm', {}).get('value') == 'true':
                e['film'] = True
        log(f'wikidata {i + len(batch)}/{len(qids)}')
    known.update(out)
    json.dump(known, open(fn, 'w'))
    return out


def wikidata_people(qids, log, cache):
    """Wikidata QID -> {'imdb': nm ID, 'tmdb': TMDB person ID, 'label': name, 'person': bool}. Cached in CACHE_DIR/people.json."""
    fn = os.path.join(cache, 'people.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    known = {q: e for q, e in known.items() if 'tmdb' in e}
    out = {q: known[q] for q in qids if q in known}
    qids = sorted(q for q in qids if q and q not in known)
    log(f'people: {len(out)} cached, {len(qids)} to look up')
    for i in range(0, len(qids), 250):
        batch = qids[i:i + 250]
        query = ('SELECT ?item ?imdb ?tmdb ?label ?isHuman WHERE { VALUES ?item {' + ' '.join('wd:' + q for q in batch) + '} '
                 'OPTIONAL { ?item wdt:P345 ?imdb } OPTIONAL { ?item wdt:P4985 ?tmdb } '
                 'OPTIONAL { ?item rdfs:label ?label FILTER(LANG(?label) = "en") } '
                 'BIND(EXISTS { ?item wdt:P31 wd:Q5 } AS ?isHuman) }')
        r = get('https://query.wikidata.org/sparql', data=urllib.parse.urlencode({'query': query}).encode(),
                accept='application/sparql-results+json', gap=1.5)
        for q in batch:
            out[q] = {'imdb': '', 'tmdb': '', 'label': '', 'person': False}
        for b in r['results']['bindings']:
            e = out[b['item']['value'].rsplit('/', 1)[1]]
            v = b.get('imdb', {}).get('value', '')
            if v.startswith('nm') and not e['imdb']:
                e['imdb'] = v
            if b.get('tmdb') and not e['tmdb']:
                e['tmdb'] = b['tmdb']['value']
            if b.get('label') and not e['label']:
                e['label'] = b['label']['value']
            if b.get('isHuman', {}).get('value') == 'true':
                e['person'] = True
        log(f'people {i + len(batch)}/{len(qids)}')
        known.update(out)
        json.dump(known, open(fn, 'w'))
    return out


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out_csv, cache = sys.argv[1], sys.argv[2]
    args = sys.argv[3:]
    def opt(name, default):
        return int(args[args.index(name) + 1]) if name in args else default
    max_o, max_g, max_c = opt('--oscars', 98), opt('--globes', 84), opt('--cannes', 2026)
    all_jobs = list(jobs(max_o, max_g, max_c, opt('--bafta', 79), opt('--venice', 83), opt('--berlin', 76)))
    os.makedirs(cache, exist_ok=True)
    log = lambda m: print(time.strftime('%H:%M:%S'), m, flush=True)
    rows, missing = [], []
    prefetch([p for _, p, _ in all_jobs], cache, log)
    for k, (award, page, year) in enumerate(all_jobs):
        text = page_text(page, cache)
        if text is None or text.lstrip()[:9].upper() == '#REDIRECT':
            missing.append(page)
            continue
        year = year or page_year(text)
        if not year:
            missing.append(page + ' (no year found)')
            continue
        for r in parse_page(award, text):
            r.update(award=award, ceremony=page, ceremony_year=year)
            rows.append(r)
        if k % 20 == 0:
            log(f'{k} pages, {len(rows)} rows ({page})')
    log(f'parsed: {len(rows)} rows; missing pages: {missing}')
    res = resolve({r['link'] for r in rows if r['link']}, log, cache)
    wd = wikidata({v[1] for v in res.values()}, log, cache)
    pres = resolve({p for r in rows for p in r['people']}, log, cache)
    pwd = wikidata_people({v[1] for v in pres.values() if v[1]}, log, cache)
    final, dropped = [], {}
    for r in rows:
        art, q = res.get(r['link'], (None, None)) if r['link'] else (None, None)
        e = wd.get(q, {}) if q else {}
        if r['link'] and q and not e.get('film'):
            dropped[r['title']] = dropped.get(r['title'], 0) + 1
            continue
        names, nms, tms, pqs = [], [], [], []
        for p in r['people']:
            pq = pres.get(p, (None, None))[1]
            pe = pwd.get(pq) if pq else None
            if pe and pe['person'] and pq not in pqs:
                names.append(pe['label'] or p)
                nms.append(pe['imdb'] or '?')
                tms.append(pe['tmdb'] or '?')
                pqs.append(pq)
        final.append({'award': r['award'], 'ceremony_year': r['ceremony_year'], 'ceremony': r['ceremony'],
                      'category': r['category'], 'category_label': r['category_label'], 'result': r['result'],
                      'film': e.get('label') or r['title'], 'film_as_listed': r['title'],
                      'wikipedia': art or '', 'wikidata': q or '', 'imdb': e.get('imdb', ''), 'tmdb': e.get('tmdb', ''),
                      'section': r['section'], 'detail': r['detail'],
                      'nominees': '|'.join(names), 'nominee_imdb': '|'.join(nms), 'nominee_tmdb': '|'.join(tms),
                      'nominee_wikidata': '|'.join(pqs)})
    seen, dedup = set(), []
    for r in final:
        key = (r['award'], r['ceremony'], r['category'], r['wikidata'] or r['film_as_listed'], r['result'], r['detail'])
        if key in seen:
            continue
        seen.add(key)
        dedup.append(r)
    order = {a: i for i, a in enumerate(('Oscars', 'Golden Globes', 'BAFTA', 'Cannes', 'Venice', 'Berlin'))}
    dedup.sort(key=lambda r: (order[r['award']], r['ceremony_year'], r['ceremony'], r['section'], r['category']))
    with open(out_csv, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(dedup[0].keys()))
        w.writeheader()
        w.writerows(dedup)
    top = sorted(dropped.items(), key=lambda x: -x[1])[:40]
    log(f'wrote {len(dedup)} rows to {out_csv}; dropped non-film links: {sum(dropped.values())} e.g. {top}')


if __name__ == '__main__':
    main()
