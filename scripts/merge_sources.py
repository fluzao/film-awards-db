#!/usr/bin/env python3
"""Combine the sources into one awards CSV (one row per film per category per ceremony).

  Golden Globes, BAFTA, Venice, Berlin
                 <- build_awards_db.py output (English Wikipedia + Wikidata)
  Cannes         <- build_awards_db.py output, plus competition films that only the
                    gt package's films.csv has (Posit; MIT)  https://github.com/rstudio/gt
  Oscars         <- optional: oscars.csv from DLu/oscar_data (official Academy database,
                    IMDb IDs; BSD-2-Clause)  https://github.com/DLu/oscar_data

film is the English title; original_title is the title in the film's original language,
from Wikidata (empty where Wikidata has none).

nominees / nominee_imdb / nominee_tmdb / nominee_wikidata hold the people on the row, separated by "|"
and aligned with each other; "?" stands for an ID that is not known.

Usage:
  Rebuild the Golden Globes and Cannes file from a fresh Wikipedia build:
    python3 -I merge_sources.py --wikipedia wikipedia.csv --gt gt_films.csv --out data/awards-db.csv
  Add the Oscars from DLu's current file to the published data:
    python3 -I merge_sources.py --base data/awards-db.csv --oscars oscars.csv --out all-awards.csv

What Wikidata answers (the item, TMDB number and label of an IMDb ID; a film's original title) is kept in
CACHE_DIR/merge-wikidata.json, each answer with the time it was fetched, "nothing found" included. A run asks only for
what the file does not hold, so a second run, or a run on a file that shares most films with the last one, takes
seconds. --refresh asks for everything again (before a release, and to pick up edits on Wikidata: a new title, a
merged item, an item or a title that did not exist yet); --refresh HOURS keeps the answers fetched in the last HOURS
hours, so the second merge of a release reuses what the first has just fetched. Run one merge at a time on a cache
folder: two at once would each write the file without the other's answers.
"""
import argparse, csv, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--out', required=True, help='CSV to write')
ap.add_argument('--base', help='an existing file in this format (e.g. data/awards-db.csv) to start from')
ap.add_argument('--wikipedia', help='build_awards_db.py output (every award except the Oscars is used)')
ap.add_argument('--gt', help="gt's data-raw/films.csv (Cannes competition films)")
ap.add_argument('--oscars', help="DLu/oscar_data's oscars.csv (tab-separated)")
ap.add_argument('--cache', metavar='CACHE_DIR', help="folder of the cache of Wikidata's answers (default: cache/ beside scripts/, the build's folder)")
ap.add_argument('--refresh', nargs='?', type=float, const=0.0, metavar='HOURS',
                help='ask Wikidata again instead of reading the cache; with HOURS, only for the answers fetched more than HOURS hours ago')
args = ap.parse_args()
if not (args.base or args.wikipedia or args.oscars):
    ap.error('give at least one of --base, --wikipedia, --oscars')
if args.refresh is not None and not 0 <= args.refresh < 1e6:
    ap.error('--refresh: HOURS is a number of hours, 0 or more')
UA = {'User-Agent': 'film-awards-db/0.1 (https://github.com/fluzao/film-awards-db)',
      'Accept': 'application/sparql-results+json', 'Content-Type': 'application/x-www-form-urlencoded'}
OSCAR_EARLY = {1: 1929, 2: 1930, 3: 1930, 4: 1931, 5: 1932, 6: 1934}
SMALL = {'a', 'an', 'and', 'as', 'at', 'by', 'for', 'from', 'in', 'of', 'on', 'or', 'the', 'to', 'with'}


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def nice(cat):
    words = re.split(r'(\s+|\(|\))', cat.lower())
    out, first = [], True
    for w in words:
        if w.strip() and w not in '()':
            out.append(w.upper() if re.fullmatch(r'[ivx]+', w) and w not in ('vi', 'x') or w in ('ii', 'iii', 'iv') else
                       w if (w in SMALL and not first) else w[:1].upper() + w[1:])
            first = False
        else:
            out.append(w)
            if w == '(':
                first = True
    return ''.join(out)


def clean_detail(s):
    """Turn a leftover wikitable row ("| colspan=2| Film || data-sort-value=..| Director || Country") into "Film – Director – Country"."""
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r'\1', s).replace("''", '')
    s = s.replace('&ndash;', '–').replace('&mdash;', '—')  # left in 519 Golden Globes lines until 20 Dec 2026
    s = re.sub(r'(?:colspan|rowspan|style|align|scope|class|data-sort-value|width)\s*=\s*("[^"]*"|[^\s|]+)\s*\|?', '', s)
    cells = [c.strip(" '") for c in re.split(r'\|+|!!|^\s*!', s)]
    return re.sub(r'\s+', ' ', ' – '.join(c for c in cells if c)).strip()


def sparql(query):
    for attempt in range(6):
        try:
            req = urllib.request.Request('https://query.wikidata.org/sparql',
                                         data=urllib.parse.urlencode({'query': query}).encode(), headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)['results']['bindings']
        except Exception:
            time.sleep(8 * (attempt + 1))
    raise RuntimeError('SPARQL failed')


# ---------- the cache of Wikidata's answers ----------
# CACHE_DIR/merge-wikidata.json: one table per kind of question, key -> [time fetched (seconds), answer]; the answer is
# null when Wikidata had nothing, so that is not asked again either. Each answer depends on its own key alone (the
# queries below take the keys in batches, and no row of a result depends on the other keys of its batch), so a table
# filled over several runs, in other batches, holds what one run would have fetched.
CACHE_DIR = args.cache or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cache')
CACHE_FILE = os.path.join(CACHE_DIR, 'merge-wikidata.json')
CACHE_TABLES = ('imdb_P4947', 'imdb_P4985', 'original_titles')
STARTED = time.time()
# --refresh HOURS: an answer fetched before this moment is asked for again; plain --refresh asks for every answer
STALE_BEFORE = None if args.refresh is None else STARTED - args.refresh * 3600
ASKED = {t: set() for t in CACHE_TABLES}  # per table: the keys fetched in this run (never asked twice in one run)
READ = {t: [] for t in CACHE_TABLES}  # per table: the fetch times of the answers read from the cache


def well_formed(table, entry):
    """[time fetched, answer]: the answer null, or what the lookup of that table returns for one key."""
    if not (isinstance(entry, list) and len(entry) == 2 and type(entry[0]) in (int, float) and 0 <= entry[0] < 1e11):
        return False  # (a time that is no time, NaN included, fails the comparison)
    if entry[1] is None:
        return True
    if table == 'original_titles':
        return isinstance(entry[1], str)
    return isinstance(entry[1], dict) and set(entry[1]) == {'wikidata', 'tmdb', 'label'} and all(isinstance(v, str) for v in entry[1].values())


def load_cache():
    cache = {}
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, encoding='utf-8') as f:
                cache = json.load(f)
        except ValueError:
            cache = None
        if not isinstance(cache, dict) or not all(isinstance(cache.get(t, {}), dict) for t in CACHE_TABLES):
            sys.exit(f'{CACHE_FILE} is not a cache this script wrote: delete it (the next run fetches everything again)')
    for t in CACHE_TABLES:
        table = cache.setdefault(t, {})
        for k in [k for k, e in table.items() if not well_formed(t, e)]:
            del table[k]  # an entry of another shape is asked for again
    return cache


def save_cache():
    """Written to a file beside it and moved over it, so a run stopped half-way never leaves a broken file."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    tmp = f'{CACHE_FILE}.{os.getpid()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(CACHE, f, separators=(',', ':'))
    os.replace(tmp, CACHE_FILE)


CACHE = load_cache()


def to_ask(table, keys):
    """The keys the cache has no answer for, or an answer --refresh does not accept: every answer (plain --refresh),
    or one fetched more than HOURS ago or stamped later than now (a clock that was wrong). The others are counted as read."""
    known = CACHE[table]

    def ask(k):
        if k not in known:
            return True
        if k in ASKED[table] or STALE_BEFORE is None:
            return False
        return args.refresh == 0 or known[k][0] < STALE_BEFORE or known[k][0] > time.time() + 60
    todo = sorted(k for k in keys if ask(k))
    asked = set(todo)
    READ[table] += [known[k][0] for k in keys if k not in asked]
    return todo


def ids_for_imdb(imdbs, tmdb_prop='P4947'):
    """IMDb ID -> Wikidata QID, TMDB ID, English label. tmdb_prop: P4947 for films, P4985 for people."""
    table = 'imdb_' + tmdb_prop
    known = CACHE[table]
    imdbs = sorted(imdbs)
    todo = to_ask(table, imdbs)
    print(f'  wikidata ids: {len(imdbs) - len(todo)} from the cache, {len(todo)} to ask', flush=True)
    numbers = {}  # IMDb ID -> the TMDB numbers on its item, for the note below
    for i in range(0, len(todo), 300):
        batch = todo[i:i + 300]
        q = ('SELECT ?imdb ?item ?tmdb ?label ?sl WHERE { VALUES ?imdb {' + ' '.join(f'"{x}"' for x in batch) + '} '
             '?item wdt:P345 ?imdb . OPTIONAL { ?item wdt:' + tmdb_prop + ' ?tmdb } OPTIONAL { ?item wikibase:sitelinks ?sl } '
             'OPTIONAL { ?item rdfs:label ?label FILTER(LANG(?label) = "en") } }')
        # several items can share an IMDb ID (a re-release, a fresh duplicate): keep the one with the most
        # sitelinks, then the oldest, so the choice does not depend on the order the query returns them in
        rows = sorted(sparql(q), key=lambda b: (-int(b.get('sl', {}).get('value', 0)), int(b['item']['value'].rsplit('/Q', 1)[1])))
        out = {}
        for b in rows:
            e = out.setdefault(b['imdb']['value'], {'wikidata': b['item']['value'].rsplit('/', 1)[1], 'tmdb': '', 'label': ''})
            if e['wikidata'] != b['item']['value'].rsplit('/', 1)[1]:
                continue
            if b.get('tmdb'):
                numbers.setdefault(b['imdb']['value'], set()).add(b['tmdb']['value'])
            if b.get('tmdb') and not e['tmdb']:
                e['tmdb'] = b['tmdb']['value']
            if b.get('label') and not e['label']:
                e['label'] = b['label']['value']
        now = int(time.time())
        for x in batch:
            known[x] = [now, out.get(x)]
        ASKED[table].update(batch)
        save_cache()
        time.sleep(1.5)
        print(f'  wikidata ids {i + len(batch)}/{len(todo)}', flush=True)
    # an item with two TMDB numbers: the one Wikidata returned first is kept, as it always was; another run may be
    # given the other first, so these are the cells that can differ between two runs that both ask Wikidata
    several = sorted(k for k, v in numbers.items() if len(v) > 1)
    if several:
        print(f'  {len(several)} of them have an item with several TMDB numbers (the first returned is kept): '
              + ', '.join(f"{k} {known[k][1]['tmdb']} of {'/'.join(sorted(numbers[k]))}" for k in several[:30]), flush=True)
    return {x: known[x][1] for x in imdbs if known[x][1] is not None}


def original_titles(qids):
    """Wikidata QID -> the film's title in its original language (Wikidata's "title" statement)."""
    table = 'original_titles'
    known = CACHE[table]
    qids = sorted(qids)
    todo = to_ask(table, qids)
    print(f'  original titles: {len(qids) - len(todo)} from the cache, {len(todo)} to ask', flush=True)
    for i in range(0, len(todo), 300):
        batch = todo[i:i + 300]
        q = ('SELECT ?item ?title ?olang WHERE { VALUES ?item {' + ' '.join('wd:' + x for x in batch) + '} '
             '?item wdt:P1476 ?title . OPTIONAL { ?item wdt:P364/wdt:P424 ?olang } }')
        found = {}
        for b in sparql(q):
            e = found.setdefault(b['item']['value'].rsplit('/', 1)[1], {'titles': set(), 'langs': set()})
            e['titles'].add((b['title'].get('xml:lang', ''), b['title']['value']))
            if b.get('olang'):
                e['langs'].add(b['olang']['value'])
        out = {}
        for k, e in found.items():
            # prefer a title in the film's original language, then any non-English one, then whatever there is
            ranked = sorted(e['titles'], key=lambda t: (t[0] not in e['langs'], t[0] in ('en', ''), t))
            out[k] = ranked[0][1]
        now = int(time.time())
        for x in batch:
            known[x] = [now, out.get(x)]
        ASKED[table].update(batch)
        save_cache()
        time.sleep(1.5)
        print(f'  original titles {i + len(batch)}/{len(todo)}', flush=True)
    return {x: known[x][1] for x in qids if known[x][1] is not None}


COLS = ['row_id', 'award', 'ceremony_year', 'ceremony', 'category', 'category_label', 'result', 'film', 'original_title', 'work_type', 'imdb', 'tmdb', 'wikidata',
        'wikipedia', 'nominees', 'nominee_imdb', 'nominee_tmdb', 'nominee_wikidata', 'detail', 'source', 'note',
        # scope: the part of the award a row belongs to (main = the coverage before the column existed); section: the
        # programme, jury or honour inside the scope; tmdb_tv: TMDB's TV-series number (tmdb is the film number only)
        'scope', 'section', 'tmdb_tv']
rows = []

if args.base:
    for r in csv.DictReader(open(args.base)):
        if args.oscars and r['award'] == 'Oscars':
            continue  # replaced by the --oscars file
        if args.wikipedia and r['source'] != 'Academy Awards database via DLu/oscar_data':
            continue  # replaced by the --wikipedia build
        r['ceremony_year'] = int(r['ceremony_year'])
        r.setdefault('nominee_wikidata', '')
        r.setdefault('nominee_tmdb', '')
        r.setdefault('scope', 'main')  # a file written before the three columns existed holds main rows only
        r.setdefault('section', '')
        r.setdefault('tmdb_tv', '')
        r['kept_note'] = r.get('note', '')  # part of a note is written by the build or by this script's first run and cannot be worked out again from here
        rows.append(r)

# --- Oscars from DLu/oscar_data
dlu = [{k: (v or '') for k, v in x.items() if k} for x in csv.DictReader(open(args.oscars), delimiter='\t')] if args.oscars else []
for x in dlu:
    n = int(x['Ceremony'])
    films = x['Film'].split('|') if x['Film'] else ['']
    fids = x['FilmId'].split('|') if x['FilmId'] else ['']
    details = x['Detail'].split('|') if x['Detail'] else []
    for k, f in enumerate(films):
        fid = fids[k] if k < len(fids) else ''
        rows.append({'award': 'Oscars', 'ceremony_year': OSCAR_EARLY.get(n, 1928 + n), 'ceremony': f'{ordinal(n)} Academy Awards',
                     'category': nice(x['CanonicalCategory']), 'category_label': nice(x['Category']),
                     'result': 'won' if x['Winner'] == 'True' else 'nominated', 'film': f,
                     'imdb': fid if fid.startswith('tt') else '', 'tmdb': '', 'wikidata': '', 'wikipedia': '',
                     'nominees': x['Nominees'] or x['Name'], 'nominee_imdb': x['NomineeIds'], 'nominee_tmdb': '', 'nominee_wikidata': '',
                     'detail': details[k] if len(details) == len(films) else x['Detail'],
                     'source': 'Academy Awards database via DLu/oscar_data',
                     'scope': 'main', 'section': '', 'tmdb_tv': ''})

# --- Golden Globes and Cannes from the Wikipedia build
# an honour to a person or a body (scope person) is not read from a Wikipedia page: it is a line of the reviewed list
# data/people-awards.csv, whose sources column names what each line rests on; a line with one source says so here
PEOPLE_SOURCE = "The award's own list and other sources, reviewed (data/people-awards.csv) + Wikidata"
# a row outside main that a data/*-additions.csv file adds: the page does not have it, so the page is not its source.
# (Added main rows keep the wording they were published with; their `detail` names the sources too.)
ADDED_SOURCE = 'Sources named in detail + Wikidata'
wiki = list(csv.DictReader(open(args.wikipedia))) if args.wikipedia else []
for r in wiki:
    if r['award'] == 'Oscars':
        continue  # the Wikipedia Oscars rows serve only to check the reader against the official data
    rows.append({'award': r['award'], 'ceremony_year': int(r['ceremony_year']), 'ceremony': r['ceremony'],
                 'category': r['category'], 'category_label': r['category_label'], 'result': r['result'],
                 'film': r['film'], 'work_type': r.get('work_type', 'film'), 'imdb': r['imdb'], 'tmdb': r['tmdb'], 'wikidata': r['wikidata'],
                 'wikipedia': r['wikipedia'], 'nominees': r.get('nominees', ''), 'nominee_imdb': r.get('nominee_imdb', ''),
                 'nominee_tmdb': r.get('nominee_tmdb', ''), 'nominee_wikidata': r.get('nominee_wikidata', ''),
                 # the detail of a reviewed honour is a sentence, not a line of a page: nothing to clean out of it
                 'detail': r['detail'] if r.get('matched_by', '').startswith('people-awards') else clean_detail(r['detail']),
                 'source': PEOPLE_SOURCE + (' (single source)' if 'single source' in r['matched_by'] else '')
                           if r.get('matched_by', '').startswith('people-awards') else
                           ADDED_SOURCE if '; sources: ' in r['detail'] else  # main rows too since 20 Dec 2026
                           'English Wikipedia + Wikidata' + (' (film matched by title)' if r.get('matched_by') == 'title' else ''),
                 # the build's own `section` is the page's heading path and is not published; scope_section is
                 'scope': r.get('scope') or 'main', 'section': r.get('scope_section', ''), 'tmdb_tv': r.get('tmdb_tv', ''),
                 # what the build knows that the reader of the row should be told; joined with data/notes.csv below
                 'auto_note': r.get('auto_note', '')})

# --- main rows and the others (17 Dec 2026). The steps below let one row decide something for another (a gt film is
# left out when the year has it already; a row without an ID takes the IDs of the same title elsewhere; a repeated row
# is dropped). The main rows are the file as it was before the scope column and must come out the same whatever else
# is in it, so each of these steps is done for the main rows among themselves first, exactly as before. Rows of other
# scopes come after: a film in a side section or with an outside jury's prize may take IDs from a main row or from
# its own scope, never the other way round, and television, podcast, person, classics and short-film line-up rows
# neither lend nor borrow in those first steps (the same title there is usually another work). A last step (19 Dec
# 2026, "the same film at the same festival") lets every scope but television, podcast and person lend and borrow,
# within one festival and year only and under stricter conditions. A row outside main read from the --base file
# went through these steps in the run that wrote that file and is not given IDs again (the full file then has the
# same rows outside main as the public one).
is_main = lambda r: r['scope'] == 'main'
# (not the sections another body runs: the build gives a parallel film an ID by its title only when the director
# agrees, and a prize of such a section the ID of its own line-up; the same title at another award is often another
# film there, e.g. Brother, Venice Critics' Week 2001, against Kitano's Brother of 2000)
BORROWING_SCOPES = ('sidebar', 'independent')
borrows = lambda r: r['scope'] in BORROWING_SCOPES and r.get('work_type', 'film') == 'film'
# an outside jury's prize borrows from its own award and year only (the film was in one of the festival's sections
# that year): never from the same title at another award or in a neighbouring year
borrows_near = lambda r: borrows(r) and r['scope'] != 'independent'

# --- Cannes competition films only gt has
gt = list(csv.DictReader(open(args.gt))) if args.gt else []
have = {(int(r['ceremony_year']), r['imdb']) for r in rows if r['award'] == 'Cannes' and r['imdb'] and is_main(r)}
added = 0
for g in gt:
    m = re.search(r'(tt\d+)', g['imdb_url'])
    if not m:
        continue
    y = int(g['year'])
    if (y, m.group(1)) in have:
        continue
    rows.append({'award': 'Cannes', 'ceremony_year': y, 'ceremony': f'{y} Cannes Film Festival', 'category': 'In Competition',
                 'category_label': 'In Competition', 'result': 'selected', 'film': g['title'], 'imdb': m.group(1),
                 'tmdb': '', 'wikidata': '', 'wikipedia': '', 'nominees': g['director'], 'nominee_imdb': '', 'nominee_tmdb': '', 'nominee_wikidata': '',
                 'detail': (g['original_title'] + ' – ' if g['original_title'] else '') + g['director'],
                 'source': 'gt package films dataset (Posit)',
                 'scope': 'main', 'section': '', 'tmdb_tv': ''})
    added += 1
if args.gt:
    print('Cannes competition films added from gt:', added)

# --- a prize line often names a film without linking it: borrow the IDs of the same title in the same year
# Every ID copied this way was checked by the film's own search on 18 Dec 2026 (IMDb's search by number and by title,
# Wikidata). Three were another film of the same title: those rows are named here and never copy; where the search
# found the right film, its own IDs are given. A new copy is printed by the build and is to be checked the same way.
COPY_FIXES = {
    # the 2021 British short by Jo Prichard, not Roman Polanski's feature of 2023 (Venice 2023): no entry found for it
    ('BAFTA', 2022, 'The Palace'): {},
    # Myriam U. Birara's Rwandan film (IMDb: The Bride, 2023), not Sérgio Tréfaut's A Noiva (Venice 2022, Orizzonti)
    ('Berlin', 2023, 'The Bride'): {'imdb': 'tt26343116'},
    # Fidel Devkota's Nepali feature (the row's own Wikidata item), not the Oscar-nominated short of 2022
    ('Venice', 2023, 'The Red Suitcase'): {'imdb': 'tt28495418'},
}
# (award, year, film, IMDb number) of the copies the same check confirmed: title, year and kind of film agree on IMDb
CONFIRMED_COPIES = {
    ('Cannes', 1955, 'Samba Fantástico', 'tt0778830'), ('Cannes', 1998, 'La vendedora de rosas', 'tt0157154'),
    ('Berlin', 2023, 'Samsara', 'tt21909682'), ('Venice', 2018, 'El Pepe: Una Vida Suprema', 'tt8900434'),
    ('BAFTA', 1955, 'The Great Adventure', 'tt0046373'), ('Venice', 1952, 'A Phantasy', 'tt0045028'),
    ('BAFTA', 1960, 'The Violinist', 'tt0053425'), ('BAFTA', 1999, 'The Canterbury Tales', 'tt0188478'),
    ('Cannes', 1964, "Help! My Snowman's Burning Down", 'tt0058189'), ('Venice', 1953, 'Rooty Toot Toot', 'tt0043980'),
    ('Venice', 1953, 'Madeline', 'tt0044865'), ('Venice', 1965, 'Time Piece', 'tt0059807'),
}
for r in rows:
    fx = COPY_FIXES.get((r['award'], r['ceremony_year'], r['film'])) if is_main(r) and not r['imdb'] else None
    if fx is not None:
        r['no_copy'] = True
        r.update(fx)
copied = []
norm = lambda t: re.sub(r'[^0-9a-z]+', ' ', t.lower()).strip()
known = {}
for r in rows:
    if r['imdb'] and r['award'] != 'Oscars' and is_main(r):
        known.setdefault((r['award'], r['ceremony_year'], norm(r['film'])), r)
filled = 0
for r in rows:
    if not r['imdb'] and r['film'] and is_main(r) and not r.get('no_copy'):
        k = known.get((r['award'], r['ceremony_year'], norm(r['film'])))
        if k:
            r.update({f: k[f] for f in ('imdb', 'tmdb', 'wikidata', 'wikipedia')})
            if not r['nominees'] and r['category'] == k['category']:
                r.update({f: k[f] for f in ('nominees', 'nominee_imdb', 'nominee_tmdb', 'nominee_wikidata')})
            copied.append((r, k))
            filled += 1
print('IDs borrowed from the same film in the same year:', filled)
# the other scopes: from a main row, else from a row of the same scope
def name_words(t):
    """The words of a name, without accents, apostrophes or hyphens (O'Reilly = Oreilly, Byoung-gon = Byounggon)."""
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().casefold()
    return [w for w in (re.sub(r"[^a-z]", '', w) for w in re.split(r'\s+', t)) if w]


def names_on(k):
    """The people a row names: its nominees, or, where it has none, the names after ' by ' in its own text."""
    if k.get('nominees'):
        return [n for n in k['nominees'].split('|') if n]
    m = re.search(r' by (.+?)(?: \(|;|$)', k.get('detail', '').split('; sources:')[0])
    return [n.strip() for n in re.split(r',| and ', m.group(1)) if n.strip()] if m else []


def people_agree(r, k):
    """A person on row k is named on row r: the same person item on both, or the last word of a name of k (the surname,
    or the given name of a name written family name first) among the words of r's people and text. A first name alone
    is not enough: Jean Denizo is not Jean Denizot. The same title in two sections of one festival is often two
    films (a student short and a feature both called Adam, Cannes 2019)."""
    if set(filter(None, k.get('nominee_wikidata', '').split('|'))) & set(filter(None, r.get('nominee_wikidata', '').split('|'))):
        return True
    mine = set(name_words(r.get('nominees', '').replace('|', ' ') + ' ' + r.get('detail', '').split('; sources:')[0]))
    return any(len(w[-1]) >= 3 and w[-1] in mine for w in map(name_words, names_on(k)) if w)


def may_copy(r, k):
    return is_main(r) or r['result'] != 'selected' or people_agree(r, k)


known_own = {}
not_copied = []  # candidates refused outside main, printed below: a right film can be among them
for r in rows:
    if r['imdb'] and r['award'] != 'Oscars' and borrows(r):
        known_own.setdefault((r['scope'], r['award'], r['ceremony_year'], norm(r['film'])), r)
filled = 0
from_base = lambda r: 'kept_note' in r and not is_main(r)
for r in rows:
    if not r['imdb'] and r['film'] and borrows(r) and not from_base(r):
        k = known.get((r['award'], r['ceremony_year'], norm(r['film']))) or known_own.get((r['scope'], r['award'], r['ceremony_year'], norm(r['film'])))
        if k and may_copy(r, k):
            r.update({f: k[f] for f in ('imdb', 'tmdb', 'wikidata', 'wikipedia')})
            copied.append((r, k))
            filled += 1
        elif k:
            not_copied.append((r, k, 'no person of that row is named on this line'))
if any(not is_main(r) for r in rows):
    print('the same, for rows outside main:', filled)

# --- still no ID: the same title at another award within a year either way, if it points to one film only
near = {}
for r in rows:
    if r['imdb'] and r['film'] and is_main(r):
        for y in (r['ceremony_year'] - 1, r['ceremony_year'], r['ceremony_year'] + 1):
            near.setdefault((y, norm(r['film'])), {})[r['imdb']] = r
filled = 0
for r in rows:
    if not r['imdb'] and r['film'] and len(norm(r['film'])) > 3 and is_main(r) and not r.get('no_copy'):
        c = near.get((r['ceremony_year'], norm(r['film'])), {})
        if len(c) == 1:
            k = next(iter(c.values()))
            r.update({f: k[f] for f in ('imdb', 'tmdb', 'wikidata', 'wikipedia')})
            copied.append((r, k))
            filled += 1
print('IDs borrowed from the same title at another award:', filled)
# the other scopes: the main rows and the row's own scope together must point to one film only, and (since 19 Dec
# 2026) only a film of the same festival and year is taken, so this step finds what the step above looks for, under
# the rule of one candidate; the candidates from another award or year are printed, not copied
near_own = {}
for r in rows:
    if r['imdb'] and r['film'] and borrows(r):
        for y in (r['ceremony_year'] - 1, r['ceremony_year'], r['ceremony_year'] + 1):
            near_own.setdefault((r['scope'], y, norm(r['film'])), {})[r['imdb']] = r
filled = 0
for r in rows:
    if not r['imdb'] and r['film'] and len(norm(r['film'])) > 3 and borrows_near(r) and not from_base(r):
        c = dict(near.get((r['ceremony_year'], norm(r['film'])), {}))
        c.update(near_own.get((r['scope'], r['ceremony_year'], norm(r['film'])), {}))
        # outside main only from the same festival and year: the same title at another award or a year away was
        # another film in three of the eight cases checked (student shorts named like a feature; 19 Dec 2026)
        elsewhere = [k for k in c.values() if (k['award'], k['ceremony_year']) != (r['award'], r['ceremony_year'])]
        c = {i: k for i, k in c.items() if k['award'] == r['award'] and k['ceremony_year'] == r['ceremony_year']}
        not_copied += [(r, k, 'another award or year') for k in elsewhere]
        if len(c) == 1 and not may_copy(r, next(iter(c.values()))):
            not_copied.append((r, next(iter(c.values())), 'no person of that row is named on this line'))
        if len(c) == 1 and may_copy(r, next(iter(c.values()))):
            k = next(iter(c.values()))
            r.update({f: k[f] for f in ('imdb', 'tmdb', 'wikidata', 'wikipedia')})
            copied.append((r, k))
            filled += 1
if any(not is_main(r) for r in rows):
    print('the same, for rows outside main:', filled)
def strip_no_ids(t):
    """A row's note once it has IDs from another row: what its own search found stays, the 'no IDs' goes."""
    t = re.sub(r'No Wikidata item was found by its title, director and year(?:, so the row has no IDs)?\.',
               'Its own search on Wikidata (title, director and year) found no item.', t)
    return re.sub(r', so the row has no IDs(?=[.:])', '', t, count=1)


for r, k in copied:
    r['_copied'] = True
seen_nc = set()
for r, k, why in not_copied:
    line = (f"  IDs not copied ({why}): {r['award']} {r['ceremony_year']} | {r['category']} | {r['film']} [{r['scope']}] "
            f"<- {k['award']} {k['ceremony_year']} | {k['category']} | {k['film']} ({k['imdb']}, {k['wikidata']})")
    if not r['imdb'] and line not in seen_nc:
        seen_nc.add(line); print(line)
# every copied ID is printed: each is to be confirmed by the film's own search (title, director, year) and the row
# given a note in data/notes.csv saying how its IDs were found (18 Dec 2026). A row outside main says so by itself.
for r, k in copied:
    print(f"  IDs copied by title: {r['award']} {r['ceremony_year']} | {r['category']} | {r['film']} [{r['scope']}] <- "
          f"{k['award']} {k['ceremony_year']} | {k['category']} | {k['film']} ({k['imdb']}, {k['wikidata']})")
    ok = (r['award'], r['ceremony_year'], r['film'], r['imdb']) in CONFIRMED_COPIES
    same_edition = (k['award'], k['ceremony_year']) == (r['award'], r['ceremony_year'])
    if not is_main(r) and same_edition:
        # a prize line or a second listing at the same festival in the same year: the same film's other row
        r['auto_note'] = ' '.join(x for x in (strip_no_ids(r.get('auto_note', '')),
            f"The source names this film without a link to it. Its IDs are those of the same film's row at the same festival that year ({k['category']}).") if x)
        continue
    r['auto_note'] = ' '.join(x for x in (r.get('auto_note', ''),
        f"The source names this film without a link to it. Its IDs are those of the row with the same title at {k['award']} {k['ceremony_year']} "
        f"({k['category']}). " + ('Confirmed on 18 Dec 2026 by a search of IMDb: title, year and kind of film agree.' if ok else
                                  "Not yet confirmed by a search of this film's own: treat the IDs with care.")) if x)
    if not ok:
        print('    ^ not in CONFIRMED_COPIES: check it')

# --- a gt row that repeats a film the Wikipedia reader already has (same award, year and IMDb ID, or a known duplicate IMDb entry) is dropped
GT_DUPLICATE_IDS = {'tt0243120': 'tt11378936'}
GT_NOT_SELECTED = {(1975, 'tt0071324')}  # The Valiant Ones: not in the Festival's 1975 list; King Hu's entry that year was A Touch of Zen (Sha-nu)  # IMDb lists Man in the Storm (Cannes 1952) twice; the Festival's own spelling "Arashi no naka no hara" is the duplicate entry
have_ids = {(r['award'], r['ceremony_year'], r['imdb']) for r in rows if r['imdb'] and not r['source'].startswith('gt package') and is_main(r)}
n_before = len(rows)
rows = [r for r in rows if not (r['source'].startswith('gt package') and (r['ceremony_year'], r['imdb']) in GT_NOT_SELECTED)]
rows = [r for r in rows if not (r['source'].startswith('gt package') and
                                ((r['award'], r['ceremony_year'], r['imdb']) in have_ids or
                                 (r['award'], r['ceremony_year'], GT_DUPLICATE_IDS.get(r['imdb'])) in have_ids))]
print('gt rows dropped as duplicates:', n_before - len(rows))

# --- fill Wikidata / TMDB / English titles for rows that have only an IMDb ID
need = {r['imdb'] for r in rows if r['imdb'] and not r['wikidata']}
ids = ids_for_imdb(need)
for r in rows:
    e = ids.get(r['imdb'])
    if e and not r['wikidata']:
        r['wikidata'], r['tmdb'] = e['wikidata'], r['tmdb'] or e['tmdb']

# --- Wikidata items for people who have only an IMDb name ID (the Oscars rows)
need = {n for r in rows if r['nominee_imdb'] and not (r['nominee_wikidata'] and r['nominee_tmdb'])
        for n in r['nominee_imdb'].split('|') if n.startswith('nm')}
pq = ids_for_imdb(need, 'P4985') if need else {}
for r in rows:
    nms = r['nominee_imdb'].split('|') if r['nominee_imdb'] else []
    if any(n in pq for n in nms):
        r['nominee_wikidata'] = r['nominee_wikidata'] or '|'.join(pq[n]['wikidata'] if n in pq else '?' for n in nms)
        r['nominee_tmdb'] = r['nominee_tmdb'] or '|'.join(pq[n]['tmdb'] or '?' if n in pq else '?' for n in nms)

# --- original-language titles
for r in rows:
    r.setdefault('original_title', '')
    # only a missing work_type is a film (Oscars and gt rows, a --base file older than the column); a value that is
    # there is kept as it is, so a row that says what it is (no_work on a row without a film) never turns into film here
    if r.get('work_type') is None:
        r['work_type'] = 'film'
ot = original_titles({r['wikidata'] for r in rows if r['wikidata'] and not r['original_title']})
for r in rows:
    if not r['original_title']:
        r['original_title'] = ot.get(r['wikidata'], '') if is_main(r) else ot.get(r['wikidata'], '').strip('\u00a0 ')

# --- a row outside main still without IDs whose film has them on another row of the same festival and year, whatever
# the scope (the short in competition and its prize in main; an outside jury's prize and the film's line-up row in a
# parallel section). Stricter than the copies above: the title must equal that row's title or original title and all
# such rows must be one film. A line-up row also needs a person of that row named on this one (see people_agree); a
# prize row does not, because a prize at a festival goes to a film shown there that year, and a prize to an actor
# names the actor, not the director. What fails is printed, not copied. The row lent from is chosen by a fixed order
# (line-up rows first, then main, then by category), so the note names the same row in every run.
LENDS = lambda k: k['scope'] not in ('television', 'podcast', 'person') and k['award'] != 'Oscars' and k.get('work_type', 'film') == 'film'
by_title = {}
for k in rows:
    if k['wikidata'] and k['film'] and LENDS(k):
        for t in {norm(k['film']), norm(k.get('original_title', ''))} - {''}:
            by_title.setdefault((k['award'], k['ceremony_year'], t), []).append(k)
lend_order = lambda k: (k['result'] != 'selected', not is_main(k), k['category'], k['film'], k['imdb'])
filled, unsure = 0, []
printed = {id(r) for r, k, why in not_copied}
for r in rows:
    if is_main(r) or r['wikidata'] or r['imdb'] or not r['film'] or len(norm(r['film'])) < 4 or not LENDS(r) or r.get('no_copy') or from_base(r):
        continue
    c = sorted({id(k): k for k in by_title.get((r['award'], r['ceremony_year'], norm(r['film'])), [])}.values(), key=lend_order)
    if len({k['wikidata'] for k in c}) != 1:
        continue
    agree = next((k for k in c if people_agree(r, k)), None)
    k = agree or (c[0] if r['result'] != 'selected' else None)
    if not k:
        if id(r) not in printed:
            unsure.append((r, c[0]))
        continue
    r.update({f: k[f] for f in ('imdb', 'tmdb', 'wikidata', 'wikipedia')})
    r['_copied'] = True
    if not r.get('original_title'):
        r['original_title'] = k.get('original_title', '')
    why = ('the title and a person named on both rows agree' if agree else
           'the titles agree, and a prize at the festival goes to a film shown there that year')
    r['auto_note'] = ' '.join(x for x in (strip_no_ids(r.get('auto_note', '')),
        f"The source names this film without a link to it. Its IDs are those of the same film's row at the same festival that year "
        f"({k['category']}): {why}.") if x)
    filled += 1
if any(not is_main(r) for r in rows):
    print('rows outside main given the IDs of the same film at the same festival that year:', filled)
    for r, k in unsure:
        print(f"  IDs not copied (same title at the same festival that year, a line-up row with no person in common): {r['award']} {r['ceremony_year']} | "
              f"{r['category']} | {r['film']} [{r['scope']}] <- {k['category']} | {k['film']} ({k['imdb']}, {k['wikidata']})")

# --- footnotes: data/notes.csv (award, years, category_contains, film, note); several matching notes are joined with " | "
# An optional scope column says which rows a note is for; without it, or empty, the main rows (every note written
# before the column, so a "*" note on a Golden Globes year stays off that year's television rows). An optional person
# column keeps a note to the rows that name that person among the nominees, spelled as the nominees column spells
# them (a row of scope person has no film to pick it by)
notes_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'notes.csv')
notes = list(csv.DictReader(open(notes_file, encoding='utf-8'))) if os.path.exists(notes_file) else []


def note_applies(n, r):
    if n['award'] != r['award'] or (n.get('scope') or 'main') != r['scope']:
        return False
    y0, _, y1 = n['years'].partition('-')
    if not (int(y0) <= r['ceremony_year'] <= int(y1 or y0)):
        return False
    # the category as unified or as the page named it that year (a note written for "Foreign Language Film" still finds
    # the rows now filed under the award's current name)
    if n['category_contains'] not in ('', '*') and not any(x.lower() in (r['category'] + ' || ' + r['category_label']).lower() for x in n['category_contains'].split('|')):
        return False
    if n.get('person') and n['person'] not in r['nominees'].split('|'):
        return False
    return not n['film'] or n['film'].lower() == r['film'].lower()


# a film listed in two sections of one festival in one year has a row in each (18 Dec 2026): the rows outside main say so
by_film = {}
for r in rows:
    if r['wikidata'] and r['result'] == 'selected' and r['award'] in ('Cannes', 'Venice', 'Berlin'):
        by_film.setdefault((r['award'], r['ceremony_year'], r['wikidata']), []).append(r)
twice = 0
for same in by_film.values():
    for r in same:
        if r['scope'] not in ('classics', 'parallel') or 'kept_note' in r:
            continue
        others = sorted({(o['section'] or o['category'], o['scope']) for o in same if (o['section'] or o['category']) != (r['section'] or r['category'])})
        if not others:
            continue
        twice += 1
        said = '; '.join(f'{s} (scope {sc})' for s, sc in others)
        extra = ''
        if r['award'] == 'Cannes' and {r['section']} | {s for s, _ in others} >= {'Cannes Classics', 'Cinéma de la Plage'}:
            extra = (" Restorations of Cannes Classics are also screened on the beach, and the festival's press releases list such a film in "
                     "both programmes; the festival's own database files each film under one section only, so it is not a record of where a "
                     'film was shown.')
        r['auto_note'] = ' '.join(x for x in (r.get('auto_note', ''),
            f'The same film has another row this year: {said}. The page lists it in both, and each row is one listing; counting films '
            f'across sections counts it twice.{extra}') if x)
print('rows outside main of a film listed in two sections of one year:', twice)

# An added line-up row whose note says the page does not list the film, while the page names the same film among that
# year's prizes (a row read from the page, not from an additions file, with the same item): the note says so instead
NOT_LISTED = 'the English Wikipedia page of the festival does not list it.'
prize_rows = {}
for r in rows:
    # only a prize row whose film is the page's own (its link, not a match by title and not a copy from another row)
    if r['result'] != 'selected' and r['wikidata'] and '; sources: ' not in r['detail'] and r['source'] == 'English Wikipedia + Wikidata' and not r.get('_copied'):
        prize_rows.setdefault((r['award'], r['ceremony_year'], r['wikidata']), r)
for r in rows:
    if not is_main(r) and r['result'] == 'selected' and r['wikidata'] and NOT_LISTED in r.get('auto_note', '') and 'kept_note' not in r:
        k = prize_rows.get((r['award'], r['ceremony_year'], r['wikidata']))
        if k:
            r['auto_note'] = r['auto_note'].replace(NOT_LISTED, 'the English Wikipedia page of the festival does not list it in this section; '
                                                    f"it names the film among the prizes of that year (the row \"{k['category']}\").")

# --- IDs found by research where Wikidata has none or gives the wrong one (since 21 Dec 2026): data/found-ids.csv
# (award, ceremony_year, scope, category, film, wikidata, imdb, tmdb, note). A line with an empty wikidata is for a row
# with no item: its imdb and tmdb fill the row's empty ones. A line that names an item is for the row with that item:
# its imdb or tmdb takes the place of the number Wikidata gives (or of none). Every line says in note how the numbers
# were checked; the note goes on the row. A row of the --base file already has them. Lines that find no row are printed.
fi_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'found-ids.csv')
found_ids = list(csv.DictReader(open(fi_file, encoding='utf-8-sig'))) if os.path.exists(fi_file) else []
fi_used = set()
for r in rows:
    if 'kept_note' in r:
        continue
    for i, m in enumerate(found_ids):
        if (m['award'], int(m['ceremony_year']), m['scope'] or 'main', m['category'], m['film'].casefold()) != \
                (r['award'], r['ceremony_year'], r['scope'], r['category'], r['film'].casefold()) or m['wikidata'] != r['wikidata']:
            continue
        for col in ('imdb', 'tmdb'):
            if m[col] and (m['wikidata'] or not r[col]):
                r[col] = m[col]
        if m['note'] and not m['wikidata']:  # the row's own note may say it has no IDs: it has now
            r['auto_note'] = re.sub(r' ?No Wikidata item was found by its title, director and year, so the row has no IDs\.|, so the row has no IDs(?=[.:])',
                                    '', r.get('auto_note', ''))
        if m['note']:
            r['auto_note'] = ' '.join(x for x in (r.get('auto_note', ''), m['note']) if x)
        fi_used.add(i)
if found_ids:
    print(f'data/found-ids.csv: {len(fi_used)} of {len(found_ids)} lines used')
    for i, m in enumerate(found_ids):
        if i not in fi_used and (any(r['award'] == m['award'] and r['scope'] == (m['scope'] or 'main') for r in rows if 'kept_note' not in r)):
            print(f"  found-ids line with no row (or the row's item differs): {m['award']} {m['ceremony_year']} | {m['category']} | {m['film']} ({m['wikidata']})")

# --- section on main rows (since 20 Dec 2026): data/main-sections.csv (award, category, from_year, to_year, section,
# note) names the programme, jury or honour of each main category, as the build does for the rows outside main, so one
# filter on section works the same in every scope. Applied after the notes above, which name main rows by category.
# The Oscars of the full file have no lines: their section stays empty. A main row with no line, or with two, is printed.
ms_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'main-sections.csv')
main_sections = {}
for m in (csv.DictReader(open(ms_file, encoding='utf-8-sig')) if os.path.exists(ms_file) else []):
    # an empty to_year: the category is still given (as in data/category-map.csv)
    main_sections.setdefault((m['award'], m['category']), []).append((int(m['from_year']), int(m['to_year']) if m['to_year'] else 9999, m['section']))
no_section = {}
for r in rows:
    if r['scope'] != 'main' or r['award'] == 'Oscars' or not main_sections:
        continue
    hit = [s for y0, y1, s in main_sections.get((r['award'], r['category']), []) if y0 <= r['ceremony_year'] <= y1]
    if len(hit) == 1:
        r['section'] = hit[0]
    else:
        no_section.setdefault((r['award'], r['category'], len(hit)), []).append(r['ceremony_year'])
if main_sections:
    print('main rows given a section (before exact duplicates are dropped):', sum(1 for r in rows if r['scope'] == 'main' and r['section']),
          '| main rows with no line or two lines in data/main-sections.csv:', sum(len(v) for v in no_section.values()))
    for (a, c, n), ys in sorted(no_section.items()):
        print(f"  {'two lines' if n else 'no line'}: {a} | {c} | {', '.join(map(str, sorted(set(ys))))}")

for r in rows:
    # a row of the --base file keeps its note (and adds what this run found out about it); the notes of data/notes.csv
    # reach it through the run that wrote the base file
    r['note'] = ' | '.join([x for x in [r.get('kept_note', ''), r.get('auto_note', '')] if x]) if 'kept_note' in r else \
        ' | '.join([x for x in [r.get('auto_note', '')] if x] + [n['note'] for n in notes if note_applies(n, r)])
unused = [n for n in notes if (n.get('scope') or 'main') != 'main' and any(r['scope'] == n['scope'] for r in rows)
          and not any(note_applies(n, r) for r in rows)]
for n in unused:  # (main notes are left alone: a --base file of one award leaves most of them without a row)
    print(f"a note of scope {n['scope']} found no row: {n['award']} {n['years']} {n['category_contains']} {n.get('person', '')}")
print('rows with a note:', sum(1 for r in rows if r['note']))

order = {a: i for i, a in enumerate(('Oscars', 'Golden Globes', 'BAFTA', 'Cannes', 'Venice', 'Berlin'))}
# --- the same entry listed twice on one page (e.g. Berlin 2020 Panorama, If It Were Love): keep one
seen, kept = set(), []
for r in rows:
    k = (r['award'], r['ceremony'], r['category'], r['result'], r['film'], r['imdb'], r['nominees'],
         re.sub(r'[\s|–-]+', ' ', r['detail']).strip().casefold(), r['scope'])  # the scope: a row outside main never stands in for a main row
    if k not in seen:
        seen.add(k)
        kept.append(r)
print('exact duplicates dropped:', len(rows) - len(kept))
rows = kept

rows.sort(key=lambda r: (order[r['award']], r['ceremony_year'], r['ceremony'], r['category'], r['result'] != 'won', r['film']))
with open(args.out, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=COLS, extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
print('wrote', len(rows), 'rows to', args.out, {a: sum(1 for r in rows if r['award'] == a) for a in order})
read = [t for ts in READ.values() for t in ts]
print(f"Wikidata's answers: {sum(len(v) for v in ASKED.values())} asked now, {len(read)} read from the cache"
      + (f" (the oldest fetched {time.strftime('%d %b %Y %H:%M', time.localtime(min(read)))}; --refresh asks again)" if read else ''))
