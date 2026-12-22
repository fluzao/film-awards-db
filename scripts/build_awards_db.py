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
A film that has no English Wikipedia article is looked up on Wikidata by its title
(English or original, in any language), and accepted only when the year and the director
or another credited person agree, so it does not depend on English Wikipedia coverage.
The people linked on the same line (the nominee; for a Cannes selection, the director)
are linked to Wikidata, IMDb name IDs and TMDB person IDs the same way.

Usage:  python3 -I build_awards_db.py OUT_CSV CACHE_DIR [--oscars N] [--globes N] [--bafta N]
                                    [--cannes YEAR] [--venice N] [--berlin N]   (0 leaves an award out)
                                    [--scopes main|all|LIST] [--offline] [--no-reask] [--sections-only]
The cache keeps each page's wikitext; delete a page's file to fetch it again
(e.g. after a ceremony, to pick up the winners).

--scopes: which parts of each award to build: main (the default: the film categories, official selections and
prizes described above), all, or a comma-separated list of main, television, podcast, shorts, sidebar, classics,
parallel, independent, person. Every row carries its scope; built so far: main, independent (the prizes of
outside juries and sponsors at Cannes, Venice and Berlin, from the sections data/sections.csv maps to that scope)
person (honours to a person or a body with no film named, from the reviewed list data/people-awards.csv),
television (the Golden Globes' television categories, and the series the festivals show: Venezia TV, Berlinale
Series, the "Series" strands and a series inside one of a festival's own sections; work_type tv, tmdb_tv filled
from Wikidata's TMDB TV series ID), podcast (the Golden Globes' podcast award), classics (old films shown again at
Cannes, Venice and Berlin: Cannes Classics, Cinéma de la Plage, Venice Classics with its two prizes, the Venice and
Berlin retrospectives, Berlinale Classics, Homage, Teddy 30 and 40) and parallel (the sections another body runs
beside the festival: Critics' Week, Directors' Fortnight and ACID at Cannes, the Critics' Week and Giornate degli
Autori at Venice, each with its line-up and its own prizes). A line-up row of these two is one film shown, result
"selected", category the section's name; its IDs come from the page's link to the film, for a parallel section
else from Wikidata by title, year and director, and never from the title alone. Their short films (a "Short films"
part of a section, a row marked short) are not rows yet: they are counted in OUT-skipped-sections.csv.
The main rows are built first and on their own, exactly as before the column existed; the rows of the other scopes
are built in a second pass that reads the first and cannot change it (see the note above main()).
--offline: build from the cache alone. Any request to Wikipedia or Wikidata raises instead of being sent. What an
earlier build looked up and did not find (a link with no article, a recent film with no Wikidata item) stays not
found instead of being asked again, and is counted in the log.
--no-reask: for a quick rebuild after a small change. A build asks Wikidata again, every time, for the films of each
award's last two years that it found no item for before (they often get one after the festival); that search by title
is the slow part of a build from a full cache. With --no-reask such a film keeps the answer of its last search as
long as the search would be the same one: the same line on the page (titles, linked people), the same other
spellings of its title among the films searched, the same search code. A film never asked, or one for which any of
that changed, is searched. The result is that of a build without the flag unless Wikidata has changed for one of
those films since. Leave the flag out before a release, and before the first build with a new edition
(--cannes YEAR and the like): the two years move with the newest edition, and the films of the year that drops
out would miss their last search. (Links to articles that do not exist are asked for again by every build, with or
without the flag: a few requests to Wikipedia.)
--sections-only: read the pages, write OUT-skipped-sections.csv and stop. That file is written by every build: one
line per section, in-table sub-section or "(short)" mark the main rules leave out, with what data/sections.csv makes
of it (a scope and section, "not data", or unmapped) and how many rows a built scope read from it.
OUT-held-back.csv, also written by every build: the entries of those sections that name a person or a body and no
film; they wait for the rows of scope person and are never written with an empty film.
"""
import collections, copy, csv, difflib, hashlib, http.client, inspect, json, os, re, sys, time, types, unicodedata, urllib.error, urllib.parse, urllib.request

UA = {'User-Agent': 'film-awards-db/0.1 (https://github.com/fluzao/film-awards-db)'}
_last = [0.0]
OFFLINE = [False]  # --offline: every request goes through get(), which then raises instead of fetching
NO_REASK = [False]  # --no-reask: the recent films an earlier build found no item for are not searched by title again (see resolve_unlinked)
# the parts of an award a row can belong to (the scope column); main is what the build covered before the column existed
SCOPES = ('main', 'television', 'podcast', 'shorts', 'sidebar', 'classics', 'parallel', 'independent', 'person')
ENABLED = {'main'}  # set by --scopes
# the scopes whose rows are a festival section's line-up and its prizes: read by own_sections, IDs only from the
# row's own link or search, the item's director checked (classics, parallel 17 Dec 2026; sidebar, shorts 18 Dec 2026)
LINEUP_SCOPES = ('classics', 'parallel', 'sidebar', 'shorts')


# the lines of data/sections.csv that named a prize inside a section (section_prizes), which the report of the
# sections left out does not see
PRIZE_LINES_USED = set()


def lineup_like(r):
    """A row read from a festival's own line-up or section prizes: scopes classics, parallel, sidebar, shorts, and the
    partners' prizes given inside a parallel section (scope independent since 19 Dec 2026, read by the same reader),
    which keep the same checks (the director on a link, no ID by title alone)."""
    return r['scope'] in LINEUP_SCOPES or bool(r.get('parallel_partner'))
# the festivals' own strands for series, from their own lists (19 Dec 2026): a series shown in one of these is a row of
# scope television; a series shown in any other section is a film row of that section (see series_copy)
SERIES_STRANDS = {('Berlin', 'Berlinale Special'): {2015, 2016, 2017, 2026},
                  ('Venice', 'Out of Competition'): set(range(2021, 2100)),
                  ('Venice', 'Venice Open — Out of Competition'): set(range(2021, 2100))}
# sections that show immersive works only (virtual reality, installations): every row of them is work_type immersive
IMMERSIVE_SECTIONS = ('Venice Immersive', 'Immersive Competition', 'Virtual Reality')


def get(url, data=None, accept=None, gap=0.8):
    if OFFLINE[0]:
        raise RuntimeError('--offline: not in the cache, would fetch ' + url[:150])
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
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead):
            time.sleep(6 * (attempt + 1))
    raise RuntimeError('failed: ' + url[:150])


def wp(**p):
    p.update(format='json', formatversion=2)
    return get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(p))


def wp_lang(lang, **p):
    p.update(format='json', formatversion=2)
    return get(f'https://{lang}.wikipedia.org/w/api.php?' + urllib.parse.urlencode(p))


def cache_file(page, cache):
    return os.path.join(cache, re.sub(r'[^A-Za-z0-9]+', '_', page) + '.json')


def keep(obj, fn):
    """Writes a cache file: to a file beside it, then moved over it, so a build stopped half-way never leaves half a
    file where hours of lookups were."""
    tmp = f'{fn}.{os.getpid()}.tmp'
    with open(tmp, 'w') as f:
        json.dump(obj, f)
    os.replace(tmp, fn)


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
            keep(text, cache_file(p, cache))
        log(f'prefetched {min(i + 50, len(todo))}/{len(todo)} pages')


def page_text(page, cache):
    fn = cache_file(page, cache)
    if os.path.exists(fn):
        return json.load(open(fn))
    r = wp(action='parse', page=page, prop='wikitext', redirects=1)
    out = None if 'error' in r else r['parse']['wikitext']
    keep(out, fn)
    return out


# ---------- wikitext helpers ----------
REF = re.compile(r'<ref[^>/]*/>|<ref[^>]*>.*?</ref>', re.S | re.I)
COMMENT = re.compile(r'<!--.*?-->', re.S)
HEAD = re.compile(r'^(={2,6})\s*(.*?)\s*\1\s*$', re.M)
LINK = re.compile(r'\[\[([^\]|]+)(?:\|([^\]]*))?\]\]')
FILM_LINK = re.compile(r"(?<!')(?:''|''''')\s*\[\[([^\]|]+)(?:\|([^\]]*))?\]\]")
MORE_FILMS = re.compile(r"(?:'')?\s*(?:/|,|\band\b)\s*")  # between two italic film links on one line
FILM_TEXT = re.compile(r"(?<!')(?:''|''''')([^'\[\]{}\n|](?:[^'\[\]{}\n|]|'(?!'))+?)''")  # a single apostrophe may be part of the title (Daumier's Law)


def clean(t):
    t = COMMENT.sub('', REF.sub('', t))
    # ''{{lang|de|[[Der große König]]}}'' and ''{{lang|it|Alfa Tau!}}'' (Venice 1942): keep the title, drop the language wrapper
    return re.sub(r"(''\s*)\{\{\s*lang(?:-[a-z]+)?\s*\|[^|{}]*\|(\[\[[^\]]+\]\]|[^|{}\[\]]+)\}\}", r'\1\2', t, flags=re.I)


def templates_to_text(t):
    t = re.sub(r'\{\{\s*(?:ndash|snd|spaced ndash)\s*\}\}', ' – ', t, flags=re.I)
    t = re.sub(r'\{\{\s*(?:mdash|spaced mdash)\s*\}\}', ' — ', t, flags=re.I)
    t = re.sub(r'\{\{\s*(?:sortname)\s*\|([^|}]*)\|([^|}]*)[^}]*\}\}', r'\1 \2', t, flags=re.I)
    # {{Lang|fr|[[Palme d'Or]]|italic=no}}: a link inside, or named options after the text, once emptied the whole template
    t = re.sub(r'\{\{\s*lang\s*\|[^|{}\[\]]*\|((?:\[\[[^\]]*\]\]|[^|{}\[\]])*)(?:\|\s*[a-z]+\s*=[^|{}]*)*\}\}', r'\1', t, flags=re.I)
    t = re.sub(r'\{\{\s*lang-[a-z]+\s*\|((?:\[\[[^\]]*\]\]|[^|{}\[\]])*)(?:\|\s*[a-z]+\s*=[^|{}]*)*\}\}', r'\1', t, flags=re.I)
    t = re.sub(r'\{\{\s*(?:lang|lang-[a-z]+)\s*\|(?:[^|}]*\|)?([^|}]*)\}\}', r'\1', t, flags=re.I)
    t = re.sub(r'\{\{\s*(?:abbr|small|nowrap|nobold|noitalic|sc|smallcaps)\s*\|([^|}]*)[^}]*\}\}', r'\1', t, flags=re.I)
    # {{fontcolor|black|Drama}}: the colour first, then the text (Golden Globes 2009 headings; 20 Dec 2026)
    t = re.sub(r'\{\{\s*(?:font ?colou?r|colou?r)\s*\|[^|{}]*\|([^|{}]*)\}\}', r'\1', t, flags=re.I)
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


CATEGORY_CURRENT = {}  # (award, category as linked) -> the category article's current title, without the award's name
CATEGORY_LINKS = {}  # category name as linked -> the award articles it links to (followed through redirects in main)
# The scope of the section being parsed. Main sections write to the tables above, which decide the names of the main
# categories; a section of another scope must not add to them (one more article linked under a name would change
# which name the main rows take), so its links are kept apart.
PARSING = ['main']
CATEGORY_LINKS_OTHER = {}  # the same, from sections outside main: scope -> category name as linked -> articles
CATEGORY_ARTICLE = re.compile(r'(?:Golden Globe Award|BAFTA Award)s? for (.+)$')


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
        if target.startswith('='):  # [[=Name|label]]: a name the television reader worked out (globes_tv_body); no page writes such a link
            canon = target[1:].strip()
            break
        mm = re.match(r'(?:Academy Award|Golden Globe Award|Golden Globe|BAFTA Award)s? for (.+)$', target.strip())
        if mm:
            canon = mm.group(1).strip()
            (CATEGORY_LINKS if PARSING[0] == 'main' else CATEGORY_LINKS_OTHER.setdefault(PARSING[0], {})).setdefault(canon, set()).add(target.split('#')[0].strip())
            break
    # one name for one award across years: BAFTA's pages abbreviate or vary the wording
    canon = {'UN Award': 'United Nations Award', 'Most Promising Newcomer To Film': 'Most Promising Newcomer to Film'}.get(canon, canon)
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


# Links that Wikipedia redirects to the wrong film (found by checking IDs against IMDb's title file).
WRONG_REDIRECTS = {'Glory Day'}
# Wikidata items whose English label is wrong (checked against the article title and the page's own title); the title as listed is used
# a row the page files under the wrong prize: (award, year, title as listed[, category, when only that row moves]) -> (category, the award's own name for it)
# The hand-made tables below (ROW_DROPS, CATEGORY_MOVES, PEOPLE_FIXES, GROUP_LINK_SKIP, SONG_PEOPLE, RESULT_FIXES,
# LINK_FIXES) are keyed on award, year and title, without the scope: they were written for the main rows and apply to
# main rows only (17 Dec 2026). A television programme or a classics screening with the title of a film in these
# tables is another row and takes nothing from them; a fix for a row of another scope goes in a table of its own,
# keyed on the scope as well, when the first one is needed.
# Rows left out although the page lists them, each confirmed by two independent sources: (award, year, title as listed[, category]) -> reason
ROW_DROPS = {
    # the FIPRESCI critics' prize, an independent jury's, listed inside the pages' list of the festival's own prizes
    ('Berlin', 1990, 'Karaul', 'FIPRESCI Award'): 'independent jury',
    ('Berlin', 2007, 'I Served the King of England', 'FIPRESCI Award'): 'independent jury',
    # 1985: the page writes 'Volpi Cup for Best Actress: NOT ASSIGNED' and names the two actresses the jury preferred; the
    # Biennale's archive has no actress prize that year and the New York Times (7 Sep 1985) reports it was not given
    ('Venice', 1985, 'Vagabond', 'Volpi Cup for Best Actress'): 'prize not assigned',
    ('Venice', 1985, 'Dust', 'Volpi Cup for Best Actress'): 'prize not assigned',
    # 1965: the Biennale's archive files Modiga mindre män under the 17th children's film festival (Film per la fanciullezza),
    # and Bianco e nero (October-November 1965) gives its Special Jury Prize to that festival's jury; the main jury's prize
    # went ex aequo to Simón del desierto and Mne dvadtsat let only, and the eleven films in competition do not include it
    ('Venice', 1965, 'Modiga mindre män'): "children's film festival, not the main competition",
    # 1968: the English page lists Mandabi among the Special Jury Prizes; it was shown in the Informativa, outside the
    # competition. The Biennale's archive gives the jury's special prize to Le Socrate and Nostra Signora dei Turchi only,
    # as the reports of the verdict do (Het Rotterdamsch Parool, Reuter/AP, and Algemeen Handelsblad, 9 September 1968)
    ('Venice', 1968, 'Mandabi', 'Special Jury Prize'): 'Informativa, not a prize of the main jury',
    # 1958: the English page lists At Midnight both in the competition and in the Informativa; the Biennale's archive and Bianco
    # e nero (October-November 1958, which reviews fourteen films in competition) have it in the Informativa only
    ('Venice', 1958, 'At Midnight'): 'Informativa, not the competition',
    # 1986: the English page lists My Case both in and out of competition; the Biennale's archive and l'Unità's festival
    # schedule (30 August 1986, p. 15: "Mon cas ... fuori concorso") have it out of competition only
    ('Venice', 1986, 'My Case', 'In Competition'): 'out of competition, not in it',
    # 1956: listed both in and out of competition on the English page; the Biennale's archive ("Fuori Concorso") and Variety
    # (29 August 1956: "20th-Fox out of competition - 'Bus Stop'") have it out of competition only
    ('Venice', 1956, 'Bus Stop', 'In Competition'): 'out of competition, not in it',
    # 2004: the closing film, listed both in the competition and out of it on the English page; the Berlinale's own programme
    # ("Competition", not "out of competition"), German and French Wikipedia have it in competition
    ('Berlin', 2004, '25 Degrees in Winter', 'Out of Competition'): 'in competition (closing film)',
    # l'Unità's daily programme (29 August 1996) and review (30 August), and Variety's review (23 September 1996: "Reviewed
    # at Venice Film Festival (Window on Images)"): the English page also lists it in the competition
    ('Venice', 1996, 'Chronicle of a Disappearance', 'In Competition'): 'Window on Images, not the competition',
    # 1996: the English page (since an edit of November 2011 that follows IMDb) gives Kolya an Honorable Mention of the main
    # jury; the film was in Corsia di sorpasso, outside the competition, and the Biennale's archive has no such prize. l'Unità
    # (8 September 1996, Spettacoli page, the report on the Catholic jury) gives the 'menzione speciale per Kolja' after the
    # OCIC prizes to The Funeral and Ponette
    ('Venice', 1996, 'Kolya', 'Honorable Mention'): "not a prize of the main jury: the Biennale's archive has none; l'Unità reports the mention with the OCIC jury's prizes",
    # Golden Globes 1956: 'The American Comedy' is no programme (no title on IMDb or Wikidata). The Globes' own history page
    # (goldenglobes.com/articles/history) gives the 1956 honours as Trailblazer awards to Walt Disney (American story-telling),
    # Dinah Shore (American song) and Lucille Ball and Desi Arnaz (American comedy), and the Globes' database files the record
    # 'American Comedy, The' under Desi Arnaz with Ball in its credits: an honour to two people, rows of scope person in
    # data/people-awards.csv. Other reading: Sheward's book and Today.com (21 Jan 2004) list 'The American Comedy' as a
    # winner of its own beside Arnaz and Ball / I Love Lucy; the award's own site is followed
    ('Golden Globes', 1956, 'The American Comedy'): "an honour to Desi Arnaz and Lucille Ball for American comedy (the Globes' own history page), not a programme; rows of scope person",
    # Cannes 1947: the page lists a 'Grand Prix – Films d'Avant-garde' to Meshes of the Afternoon; the festival's own lists
    # have neither the film nor an avant-garde prize (six Grand Prix, as Variety of 1 Oct 1947 reports), and the Amateur
    # Cinema Database gives the prize to the international amateur film contest held at Cannes during the festival
    # (Dutch press, Aug-Sep 1947; Movie Makers, 1947)
    ('Cannes', 1947, 'Meshes of the Afternoon', 'Best Avant-garde Film'): "the amateur film contest's prize, not the festival's",
    # 1935: the English page lists Disney's gold medal twice, as 'Golden Medal' and as 'Best Animation'; the Biennale's
    # archive has one prize for the film ('Medaglia d'oro della Confederazione Nazionale Fascista Professionisti e Artisti')
    # and Variety (11 September 1935, Rome, 10 September) one gold medal 'for the best animated cartoon'; kept as Best Animation
    ('Venice', 1935, 'The Band Concert', 'Golden Medal'): 'the same prize as the Best Animation row',
    # 1960: the English page repeats the 1959 short-film extraordinary prize (Horse on Holiday, which has its 1959 row); the
    # Berlinale's own awards list has it in 1959 only ("Hest paa ferie") and no such prize in 1960, and AP's report of the
    # 1959 awards (The Japan Times, 9 July 1959) names "Hest Paa Ferie" among the short documentaries given Silver Bears
    ('Berlin', 1960, 'Hest på sommerferie'): 'won in 1959, not 1960',
    # 2017: three series the page lists in its Berlinale Special table without marking them; the Berlinale's archive files them
    # under "Berlinale Special Series" (programme 201719841, 201719853, 201719817), the festival's own strand for series, as do
    # France Televisions (Zone blanche), filmportal.de (Der gleiche Himmel: "IFF - Berlinale Series") and the Danish Film Institute
    ('Berlin', 2017, 'Below the Surface', 'Berlinale Special'): "series in the festival's series strand",
    ('Berlin', 2017, 'Black Spot', 'Berlinale Special'): "series in the festival's series strand",
    ('Berlin', 2017, 'The Same Sky', 'Berlinale Special'): "series in the festival's series strand",
    # 2010: the page lists Portrait of the Fighter as a Young Man out of competition; the Berlinale's archive (programme 20100471),
    # the Forum's own catalogue (Arsenal, forum pdf2010) and perlentaucher's Berlinale blog (13 February 2010, "Forum 2010") have it
    # in the Forum, and the archive's out-of-competition list does not have it; its Forum row (scope parallel) stays
    ('Berlin', 2010, 'Portrait of the Fighter as a Young Man', 'Out of Competition'): 'Forum, not out of competition',
    # 1983: listed both in the competition and out of it on the English page; the Berlinale's programme has "Competition (out of
    # competition)" (programme 19830660), and Die Welt's preview (18 February 1983, Doris Blum) names the three West German films in
    # the race (Heller Wahn, Utopia, Dies rigorose Leben) and counts 23 competing films: the page's 24 less Das Gespenst
    ('Berlin', 1983, 'The Ghost', 'In Competition'): 'out of competition, not in it',
    # 2016: the page lists Little Men in the Panorama; the Berlinale's archive (programme 201613748), the Teddy Award's archive
    # ("Berlinale Section: Generation") and Next Projection's interview with Ira Sachs (16 February 2016: "this year to the
    # Generation section") have it in Generation only; its Generation row (scope sidebar) stays
    ('Berlin', 2016, 'Little Men', 'Panorama'): 'Generation, not Panorama',
}

# Rows a page lists inside a main section that belong to another scope (an independent jury's prize in the list of
# the festival's own, a film of a side section listed in the competition):
# (award, year, title as listed[, category]) -> (scope, section, category). The main pass leaves such a row out, as it
# did before; when its scope is built, the second pass takes the row up again with the scope, section and category
# given here. An entry here can never change main: every key must be a key of ROW_DROPS as well (checked when the
# build starts, check_scope_moves), so the row is left out of main by ROW_DROPS whether or not its scope is built,
# and SCOPE_MOVES only says where the copy goes.
SCOPE_MOVES = {
    # the two FIPRESCI prizes the Berlin pages list among the festival's own (ROW_DROPS, above)
    ('Berlin', 1990, 'Karaul', 'FIPRESCI Award'): ('independent', 'FIPRESCI Prize', 'FIPRESCI Prize'),
    ('Berlin', 2007, 'I Served the King of England', 'FIPRESCI Award'): ('independent', 'FIPRESCI Prize', 'FIPRESCI Prize'),
    # the amateur film contest's prize the Cannes page of 1947 lists among the festival's (ROW_DROPS, above)
    ('Cannes', 1947, 'Meshes of the Afternoon', 'Best Avant-garde Film'): ('independent', 'International Amateur Film Festival', 'International Amateur Film Festival – Grand Prix'),
    # Kolya's mention at Venice 1996, filed with the OCIC jury's prizes as l'Unità reports it (ROW_DROPS, above)
    ('Venice', 1996, 'Kolya', 'Honorable Mention'): ('independent', 'SIGNIS Award', 'SIGNIS Award – Honorable Mention'),
    # the three 2017 series of the Berlinale Special table (ROW_DROPS, above)
    ('Berlin', 2017, 'Below the Surface', 'Berlinale Special'): ('television', 'Berlinale Special – Series', 'Berlinale Special – Series'),
    ('Berlin', 2017, 'Black Spot', 'Berlinale Special'): ('television', 'Berlinale Special – Series', 'Berlinale Special – Series'),
    ('Berlin', 2017, 'The Same Sky', 'Berlinale Special'): ('television', 'Berlinale Special – Series', 'Berlinale Special – Series'),
}


# Rows outside main that are left out, by (scope, award, year, title as listed, category): the twin of ROW_DROPS for
# the second pass, which reads none of the main tables. The reason goes to the dropped file.
OUTSIDE_DROPS = {
    # Cannes 2000: the page lists two short films of the Directors' Fortnight in its feature list as well as under
    # its short films; the short-film rows are kept
    ('parallel', 'Cannes', 2000, 'Jocelyne', "Directors' Fortnight"): 'a short film, listed again under the short films of the section on the same page',
    ('parallel', 'Cannes', 2000, 'Grüezi wohl Frau Stirnimaa', "Directors' Fortnight"): 'a short film, listed again under the short films of the section on the same page',
    # Berlin 2025, Forum Expanded: the page lists "Wilfred Buck" and links Lisa Jackson's feature of 2024; the
    # Berlinale's programme archive has the 21-minute "Wilfred Buck's Star Stories" (Lisa Jackson, The Macronauts),
    # which is the row kept (data/berlin-additions.csv)
    ('parallel', 'Berlin', 2025, 'Wilfred Buck', 'Forum Expanded'): "another work than the one shown: the Berlinale's archive lists Wilfred Buck's Star Stories, which has its own row",
    # Cannes 2005: the page lists The Buried Forest (93 minutes) in the Directors' Fortnight line-up and a second time
    # at the head of its short films; the line-up row is kept
    ('parallel', 'Cannes', 2005, 'The Buried Forest', "Directors' Fortnight – Short films"): 'a feature, already in the line-up of the section on the same page',
    # Golden Globes 1959: the English page lists five programmes under "Best TV Show"; the Globes' own list and Variety
    # (11 March 1959) name six people as the year's television winners and no programme.
    # The six are rows of scope person (data/people-awards.csv); the programmes are not added beside them.
    **{('television', 'Golden Globes', 1959, t, 'Best TV Show'): "the Globes' own list and Variety name people, not programmes (the rows of scope person)"
       for t in ('The Ann Sothern Show', 'Letter to Loretta', 'The Red Skelton Show', 'Toast of the Town', 'Tonight!')},
    # Cannes 2001: Tu Duu-chih's technical prize is a main row for each of the two films ("Technical Prize",
    # data/cannes-additions.csv, from the festival's own list); the page files it under Independent Awards >
    # Commission Supérieure Technique, and read from there it was the same prize a second time (17 Dec 2026)
    ('independent', 'Cannes', 2001, 'What Time Is It There?', 'CST Prize – Technical Grand Prize'): 'in main as Technical Prize (the festival\'s own list)',
    ('independent', 'Cannes', 2001, 'Millennium Mambo', 'CST Prize – Technical Grand Prize'): 'in main as Technical Prize (the festival\'s own list)',
    # Cannes 1990: the page's heading "International Critics' Week" under Independent Awards holds the international
    # critics' prize (FIPRESCI's: The Sting of Death, from the competition, already a row of scope independent) and
    # an audience award to two films, none of the three in the Critics' Week line-up of the same page: not prizes
    # of the section as far as the page shows, and not written as such
    ('parallel', 'Cannes', 1990, 'The Sting of Death', "Critics' Week – Prix de la Critique Internationale"): "the FIPRESCI prize under another heading; the film was in competition, not in the Critics' Week",
    ('parallel', 'Cannes', 1990, "Abraham's Gold", "Critics' Week – Audience Award"): "not in the Critics' Week line-up of the page (Un Certain Regard); whose audience award it was is not established",
    ('parallel', 'Cannes', 1990, 'Sur', "Critics' Week – Audience Award"): "not in the Critics' Week line-up of the page; whose audience award it was is not established",
    # Cannes 1993, 1994: the Kodak Short Film Award listed under the Critics' Week went to a short the same page
    # lists among the Directors' Fortnight's (1993) or in a list of shorts with no section named (1994); the pages
    # of 1998-2001 file the prize under the Fortnight. Which section gave it in these two years is not established
    ('independent', 'Cannes', 1993, "L'Exposé", "Critics' Week – Kodak Short Film Award"): "the page lists the film among the Directors' Fortnight's shorts; which section gave the prize is not established",
    ('independent', 'Cannes', 1994, 'Éternelles', "Critics' Week – Kodak Short Film Award"): "the page lists the film outside the Critics' Week; which section gave the prize is not established",
    # Cannes 2003, 2004: the page's "Kodak Short Film Award" under the Critics' Week is the Semaine's own Prix Découverte Kodak:
    # its own pages (prix.html of 2003, "Kodak s'associe à la Semaine ... pour lancer le Prix Découverte Kodak", a jury the
    # Semaine names; the palmarès of 2004 among "the prizes of the Semaine", apart from "les autres prix"); the row comes
    # from data/cannes-additions.csv as "Kodak Discovery Award for Best Short Film" (parallel), the name of 2008-2010 (19 Dec 2026)
    ('independent', 'Cannes', 2003, 'The Truth About the Head', "Critics' Week – Kodak Short Film Award"): "the Semaine's own Prix Découverte Kodak: a row of scope parallel from data/cannes-additions.csv",
    ('independent', 'Cannes', 2004, 'Ryan', "Critics' Week – Kodak Short Film Award"): "the Semaine's own Prix Découverte Kodak: a row of scope parallel from data/cannes-additions.csv",
    # Venice 2023: the page gives a Critics' Week "Best Technical Contribution" to Malqueridas, which won the Mario
    # Serandrei prize for the best technical contribution (a row of its own); the SIC@SIC short-film prize for the best
    # technical contribution went to We Should All Be Futurists by the Critics' Week's own list and the Biennale's
    # list of collateral awards (19 Dec 2026): that row comes from data/venice-additions.csv
    ('parallel', 'Venice', 2023, 'Malqueridas', "Venice International Critics' Week – Best Technical Contribution"): "the Serandrei prize a second time; the SIC@SIC technical prize went to We Should All Be Futurists (the Critics' Week's own list and the Biennale's)",
    # Cannes 2013: the page files the special mention to Los dueños under the France 4 Visionary Award; the Semaine's
    # own palmarès lists it under the Grand Prix Nespresso, given by the jury chaired by Miguel Gomes, as press
    # reports of the day do (19 Dec 2026): that row comes from data/cannes-additions.csv
    ('parallel', 'Cannes', 2013, 'Los Dueños', "Critics' Week – France 4 Visionary Award – Special Mention"): "the special mention of the Grand Prix jury by the Semaine's own palmarès, not of the France 4 Visionary Award",
    # Berlin 2016, Teddy 30: on the page, and in neither of the two lists of the programme: the Teddy Award's own
    # announcement of 17 December 2015 (16 films) and the Berlinale's page on the anniversary programme (17 films)
    ('classics', 'Berlin', 2016, 'I Shot Andy Warhol', 'Teddy 30'): "not in the Teddy 30 programme as the Teddy Award announced it or as the Berlinale lists it",
    # Venice 2001: the page gives Cinema del Presente's Lion of the Year to Seafood; the Biennale's archive and l'Unità
    # (9 September 2001, p. 18) give it to L'emploi du temps, and Seafood shared the section's special jury prize with
    # Le souffle: those rows come from data/venice-additions.csv
    ('sidebar', 'Venice', 2001, 'Seafood', 'Cinema del Presente Award'): "the Lion of the Year went to L'emploi du temps; Seafood shared the special jury prize (the Biennale's archive; l'Unità, 9 September 2001)",
    # Venice 2005, 2006: the page lists a 'Venice Authors Prize' under the Giornate degli Autori. The Giornate's own lists of
    # all prizes to their films (10 September 2005; 19 September 2006) and the Biennale's archive have no such prize; IMDb,
    # the page's other source, lists Love as a nominee (its name for the line-up). The line-up rows stay
    ('parallel', 'Venice', 2005, 'Love', 'Giornate degli Autori – Venice Authors Prize'): "no such prize on the Giornate's own list of 2005 or in the Biennale's archive; the film's line-up row stays",
    ('parallel', 'Venice', 2006, 'Chicha tu madre', 'Giornate degli Autori – Venice Authors Prize'): "no such prize on the Giornate's own list of 2006 or in the Biennale's archive; the film's line-up row stays",
    ('parallel', 'Venice', 2006, 'Mientras tanto', 'Giornate degli Autori – Venice Authors Prize'): "no such prize on the Giornate's own list of 2006 or in the Biennale's archive; the film's line-up row stays",
    # Berlin 1958: English Wikipedia nests La Passe du diable under the OCIC Award as "Special Mention (Berlin Senate
    # Education Prize)"; German Wikipedia lists it as the year's Jugendfilmpreis (documentary). The prize named is the
    # West Berlin Senate's youth film prize (the Senator für Volksbildung opened the festival's youth programme in 1958,
    # Landesarchiv Berlin), not the Catholic OCIC jury's; the row is written again from data/berlin-additions.csv
    ('independent', 'Berlin', 1958, 'La Passe du diable', 'OCIC Award – Special Mention (Berlin Senate Education Prize)'): "the Berlin Senate's youth film prize, not an OCIC mention: its row in data/berlin-additions.csv",
}


def check_scope_moves():
    """SCOPE_MOVES may only say where a row that main already leaves out goes: a key that is not in ROW_DROPS would
    take a row out of main, and one with an unknown scope or no section and category would write a broken row."""
    for k, v in SCOPE_MOVES.items():
        if k not in ROW_DROPS:
            sys.exit(f'SCOPE_MOVES {k}: not a key of ROW_DROPS. A row main keeps cannot be moved to another scope here; '
                     'taking it out of main is a change to main, made in ROW_DROPS with its two sources')
        if len(v) != 3 or v[0] not in SCOPES or v[0] == 'main' or not v[1] or not v[2]:
            sys.exit(f'SCOPE_MOVES {k}: needs (scope other than main, section, category), got {v}')

CATEGORY_MOVES = {
    # one prize under one name (21 Dec 2026, CONFLICTS 94): the festival's own list calls both years' prize 'Prix
    # International' (1954, 1959) and 'Prix du film de nature - court métrage' (1954, 1957); the English pages word them
    # differently in one year only (INA's lists of winners agree with the festival)
    ('Cannes', 1959, 'Nazarín', 'International Award'): ('International Prize', 'International Award'),
    ('Cannes', 1957, 'Wiesensommer', 'Short Film Prize for Film in Nature'): ('Short Film Prize for Nature Film', 'Prize for Film in Nature'),
    # Cannes 2013: the page nests the two special distinctions under the Short Film Palme d'Or line; the festival's list
    # (festival-cannes.com/en/2013/awards-short-film-palme-d-or) gives the Palme to Safe and a 'Short Film Special
    # Distinction (Ex-Aequo)' to 37°4 S and Hvalfjordur (also the Danish Film Institute: 'Whale Valley gets Special Mention')
    ('Cannes', 2013, '37°4 S', "Short Film Palme d'Or"): ('Short Film Special Mention', 'Special Distinction'),
    ('Cannes', 2013, 'Hvalfjordur', "Short Film Palme d'Or"): ('Short Film Special Mention', 'Special Distinction'),
    # 1961: the page lists the three foreign-film winners under the Samuel Goldwyn Award, which went to Never on Sunday
    # (the Golden Globes' records; Variety, 22 March 1961, p. 21)
    ('Golden Globes', 1961, 'The Trials of Oscar Wilde'): ('Best English-Language Foreign Film', 'Foreign Film – English Language'),
    ('Golden Globes', 1961, 'La Vérité'): ('Best Motion Picture – Non-English Language', 'Foreign Film – Foreign Language'),
    ('Golden Globes', 1961, 'The Virgin Spring'): ('Best Motion Picture – Non-English Language', 'Foreign Film – Foreign Language'),
    ('Golden Globes', 1963, 'Girls! Girls! Girls!'): ('Best Motion Picture – Musical or Comedy', 'Best Film - Musical'),  # added row; the page names the musical group so
    # 1st awards: Wikipedia's page lists The World Is Rich under Special Award; BAFTA's records and Canadian Film Weekly's
    # year books ("The Best Documentary Picture: 1947 — The World Is Rich") give it the documentary award
    ('BAFTA', 1949, 'The World Is Rich'): ('Best Documentary', 'Documentary'),
    # 12th awards: Wikipedia's page swaps two actresses; BAFTA's records and Kinematograph Weekly (15 January and 26 March 1959)
    # name Karuna Banerjee among the British actresses and Elizabeth Taylor among the foreign ones
    ('BAFTA', 1959, 'Aparajito', 'Best Foreign Actress'): ('Best British Actress', 'Best British Actress'),
    ('BAFTA', 1959, 'Cat on a Hot Tin Roof', 'Best British Actress'): ('Best Foreign Actress', 'Best Foreign Actress'),
    # 1980: the English page lists 14 films in the main competition; the Biennale's archive has ten in "Cinema 80" and these
    # four in "Cinema 80 - Fuori Concorso", as Italian Wikipedia; l'Unità (28 August 1980, p. 9) counts ten films competing in
    # the section and its schedule marks Phobia, Voltati Eugenio and The Human Factor "sezione cinema 80 (fuori concorso)"
    ('Venice', 1980, 'Phobia'): ('Out of Competition', 'Out of Competition'),
    ('Venice', 1980, 'The Human Factor'): ('Out of Competition', 'Out of Competition'),
    ('Venice', 1980, 'Eugenio'): ('Out of Competition', 'Out of Competition'),
    ('Venice', 1980, 'Al-ayyam al-tawila'): ('Out of Competition', 'Out of Competition'),
    # 1940: one "Mussolini Cup" heading for the two cups of 1940-1942, each line naming which (Best Foreign Film: ...)
    # (the prize row only: the same films' lines in the competition list stay In Competition; 20 Dec 2026)
    ('Venice', 1940, 'Der Postmeister', 'Mussolini Cup'): ('Mussolini Cup – Best Foreign Film', 'Mussolini Cup'),
    ('Venice', 1940, 'The Siege of the Alcazar', 'Mussolini Cup'): ('Mussolini Cup – Best Italian Film', 'Mussolini Cup'),
    # Berlin short-film prizes as the Berlinale's own awards archive gives them (berlinale.de, Archive > Awards & Juries):
    # 1958, the jury's extraordinary prize, which the page calls the Silver Bear for Best Short Film
    ('Berlin', 1958, 'Glass'): ('Short Film Silver Bear Extraordinary Jury Prize', 'Silver Bear Extraordinary Jury Prize (Short Film)'),
    ('Berlin', 1958, 'Königin im Frauenreich'): ('Short Film Silver Bear Extraordinary Jury Prize', 'Silver Bear Extraordinary Jury Prize (Short Film)'),
    # 1960, honourable mentions the page nests under the extraordinary prize
    ('Berlin', 1960, 'Austria Gloriosa'): ('Short Film Honorable Mention', 'Honourable Mention (Short Film)'),
    ('Berlin', 1960, 'Hafenrhythmus'): ('Short Film Honorable Mention', 'Honourable Mention (Short Film)'),
    # 2003 and 2005, the jury prize (ex aequo), which the page gives as the Golden Bear; the Golden Bears went to (A)Torzija
    # and Milk (data/berlin-additions.csv)
    ('Berlin', 2003, 'In Absentia'): ('Short Film Silver Bear Jury Prize', 'Jury Prize Silver Bear (Short Film)'),
    ('Berlin', 2003, 'The Tram #9 Was Going'): ('Short Film Silver Bear Jury Prize', 'Jury Prize Silver Bear (Short Film)'),
    ('Berlin', 2005, 'The Intervention'): ('Short Film Silver Bear Jury Prize', 'The Jury Prize - Silver Bear'),
    ('Berlin', 2005, 'Jam Session'): ('Short Film Silver Bear Jury Prize', 'The Jury Prize - Silver Bear'),
    # Cannes 1953: the page heads Neville's honour 'Homage'; the festival's own list calls it 'Hommage' (English pages:
    # 'Tribute'), as it does its honours of 1952, 1955 and 1964; Variety (6 May 1953) reported it as a special mention
    ('Cannes', 1953, 'Flamenco', 'Homage'): ('Tribute', 'Tribute'),
    # Cannes 1964: the page lists Munk's honour as a Special Mention; the festival's own list calls it 'Hommage'
    # ('Tribute'), as in 1952, 1953 and 1955; De Tijd (15 May 1964) an honourable mention
    ('Cannes', 1964, 'Passenger', 'Special Mention'): ('Tribute', 'Tribute'),
    # Cannes 1962: the page lists Pan (Herman van der Horst) under the short-film technical prize; the festival's own list
    # and film page give it the short-film special jury prize, ex aequo with Oczekiwanie, and do not have it among the CST's;
    # Reuter/AP and ANP reports of 24 May 1962: one of the two special prizes for short films
    ('Cannes', 1962, 'Pan', 'Short Film Technical Prize'): ('Short Film Special Jury Prize', 'Prix spécial du Jury'),
    # Cannes 1949: the page heads the short-film photography prize like the feature prize; the festival's own list gives
    # 'Prix pour la photographie - court métrage' to Biały redyk, and Variety's cable (21 September 1949) lists it among the
    # short-film awards, apart from The Set-Up's photography prize
    ('Cannes', 1949, 'Biały redyk', 'Best Cinematography'): ('Short Film Prize for Photography', 'Prize for Best Cinematography'),
    # 1938: the page lists Natur und Technik's medal apart, as 'Medal'; it is one of the archive's twenty 'Medaglie', the
    # batch the page calls Special Recommendation (the archive; Dutch papers of 3 and 10 September 1938: twenty medals)
    ('Venice', 1938, 'Natur und Technik', 'Medal'): ('Special Recommendation', 'Medaglia'),
    # 2012: the page lists Young Adult out of competition; the Berlinale's archive files it under Berlinale Special (programme
    # 20122038), not in its out-of-competition list, and the festival's press release of 17 January 2012 (Screen Daily the same
    # day) adds it to the Berlinale Special Gala screenings at the Friedrichstadt-Palast
    ('Berlin', 2012, 'Young Adult'): ('Berlinale Special', 'Berlinale Special'),
    # 1984: the page lists Star 80 in the competition; the Berlinale's archive has it as "Competition (out of competition)"
    # (programme 19844067), and Die Welt's preview (16 February 1984) names it with Terms of Endearment and Testament as the three
    # American films shown "außer Konkurrenz"; German Wikipedia the same
    ('Berlin', 1984, 'Star 80'): ('Out of Competition', 'Out of Competition'),
    # Berlin 2013: the page heads five films "Berlinale Special Gala" and says they were "selected to be screened out of
    # competition"; the Berlinale's programme files all five as "Competition (out of competition)" (its Berlinale
    # Special films of 2013 are filed apart), and Screen Daily's line-up marks each out of competition
    ('Berlin', 2013, 'Before Midnight'): ('Out of Competition', 'Out of Competition'),
    ('Berlin', 2013, 'The Croods'): ('Out of Competition', 'Out of Competition'),
    ('Berlin', 2013, 'Dark Blood'): ('Out of Competition', 'Out of Competition'),
    ('Berlin', 2013, 'The Grandmaster'): ('Out of Competition', 'Out of Competition'),
    ('Berlin', 2013, 'Night Train to Lisbon'): ('Out of Competition', 'Out of Competition'),
}
# a result the page leaves unmarked or marks wrongly: (award, year, title as listed) -> result
# (award, ceremony year, title as listed, category) -> people's Wikidata items, added to the row's people: for a page that
# misspells or romanises a name differently from Wikidata, or names a person without a link (checked by hand, 16 Dec 2026)
PEOPLE_FIXES = {
    # (21 Dec 2026, CONFLICTS 94) Berlin 2022: the page misspells the director 'Bruno Ribiero'; the Berlinale's list has
    # Bruno Ribeiro, whom the film's item names as director (Q110946268 P57)
    ('Berlin', 2022, 'Sunday Morning', 'Short Film Silver Bear Jury Prize'): ['Q110946321'],
    # Cannes 2013: Adriano Valerio, named by the festival's list (Adriano VALERIO); Q118054284 (IMDb nm2384515)
    ('Cannes', 2013, '37°4 S', 'Short Film Special Mention'): ['Q118054284'],
    # Berlin 1957 and 1961: the directors the Berlinale's list and the films' items name (Herbert Seggelke, Q18748743,
    # nm0782032; Wolfgang Müller-Sehn, Q94828167)
    ('Berlin', 1957, 'Tausend kleine Zeichen', 'Silver Bear for Best Short Film'): ['Q18748743'],
    ('Berlin', 1961, 'Dreamland of Desire', 'Silver Bear Special Prize (Documentaries)'): ['Q94828167'],
    # Golden Globes 1972, Klute: the page writes "Andy and Dave Lewis" without links (20 Dec 2026). Andy Lewis (Q20670175,
    # nm0506920) and his brother David E. "Dave" Lewis (Q20127389, nm5557134, 1915-1981): Klute's full credits on IMDb and
    # TMDB (466: persons 6350 and 2103373), IMDb's Golden Globes 1972 page, the Globes' film page ("Andy Lewis, Dave Lewis").
    # Not Q112469607 ("Dave Lewis", 1909-1992): library records that joined Klute's credit to David P. Lewis's dates
    ('Golden Globes', 1972, 'Klute', 'Best Screenplay'): ['Q20670175', 'Q20127389'],
    # the page links the screenwriting duo Swift and Shannon; BAFTA's nominee is Mark Swift the film's producer (bafta.org,
    # IMDb's credits; English Wikipedia's "Mark Swift"). Wikidata's film item gives the screenwriter as producer.
    ('BAFTA', 2023, 'Puss in Boots: The Last Wish', 'Best Animated Film'): ['Q72937954'],
    # Golden Globe co-nominees the page names without a link (17 Dec 2026). Each on the wire list of nominations of the
    # time (AP via the Deseret News 28 Dec 1991 and 24 Dec 1993; digitalhit's 1986 list) or the Globes' own nomination
    # line (JFK, Madame Sousatzka), and tied to the film by TMDB's credits (Barhydt: the only Frank Barhydt, screenwriter
    # in the German National Library's record). The Globes' database gives only the first writer for some of them.
    ('Golden Globes', 1992, 'JFK', 'Best Screenplay'): ['Q22110456'],
    ('Golden Globes', 1986, "Prizzi's Honor", 'Best Screenplay'): ['Q22106131'],
    ('Golden Globes', 1992, 'Grand Canyon', 'Best Screenplay'): ['Q1916956'],
    ('Golden Globes', 1994, 'Short Cuts', 'Best Screenplay'): ['Q131773514'],
    ('Golden Globes', 1989, 'Madame Sousatzka', 'Best Original Score'): ['Q107125817'],
    # the Festival's site, and from it the Wikipedia page, write "Marcello Balbi"; the director is Marcello Baldi (Italian
    # Wikipedia, Wikidata, his obituaries in ADN Kronos and montagna.tv)
    ('Cannes', 1955, 'Italia K2', 'Out of Competition'): ['Q535202'],
    # "Alisher Khamidhodjaev and Maxim Drozdov": Wikidata credits Alisher Khamidkhodzhaev and Maksim Drozdov as the film's cinematographers
    ('Venice', 2008, 'Paper Soldier', 'Golden Osella for Best Cinematography'): ['Q4495278', 'Q80809541'],
    # "Kim Soo-hyun": the director Wikidata credits, as "Soo-Hyun Kim"
    ('Berlin', 2011, 'Ashamed', 'Panorama'): ['Q114080331'],
    # people the page names without a link (no English article) whom Wikidata does not credit on the film, or credits on
    # the film but the line names otherwise; each also on the Festival de Cannes' own list of the year's prizes, which names
    # every winner (16 Dec 2026). Lost Boundaries: Wikidata gives only the author of the source as writer; Variety (21
    # September 1949) credits Virginia Shaler and Eugene Ling's scenario
    # Cannes 1946 documentary prize: the festival names Raizman and Yelizaveta Svilova, the page only Raizman
    ('Cannes', 1946, 'Fall of Berlin – 1945', 'Best Documentary'): ['Q4410713'],
    ('Cannes', 1949, 'Lost Boundaries', 'Best Screenplay'): ['Q22938088', 'Q95701641'],
    ('Cannes', 1963, 'Codine', 'Best Screenplay'): ['Q116253', 'Q18543813', 'Q3573720'],
    ('Cannes', 1984, 'Voyage to Cythera', 'Best Screenplay'): ['Q3562411'],
    ('Cannes', 1999, 'Humanité', 'Best Actor'): ['Q1338398'],
    ('Cannes', 2000, 'Nurse Betty', 'Best Screenplay'): ['Q139987040', 'Q112478110'],  # both items carry the Cannes award
    # names the page leaves out: the festival's list and French Wikipedia (Mephisto: "István Szabó et Peter Dobai")
    ('Cannes', 1981, 'Mephisto', 'Best Screenplay'): ['Q906990'],
    ('Cannes', 1967, 'We Still Kill the Old Way', 'Best Screenplay'): ['Q33801'],  # the festival and the film's credits on Wikidata
    # Globes 2010 songs: the page names the songs only, the Globes' records too; writers from Wikipedia's category article and the
    # Recording Academy's report of the nominations (December 2009); Brothers is U2's, a band, which the row cannot name as a
    # person. Avatar's "I See You": the Globes' own pages for Horner, Franglen and Harrell and Wikipedia's list of Avatar's
    # accolades; the category article names the singer, Leona Lewis, for Franglen.
    ('Golden Globes', 2010, 'Avatar', 'Best Original Song'): ['Q106221', 'Q16195065', 'Q1653721'],
    # Globes 2011 songs: the category article and the Globes' own person pages agree. Country Strong: Bob DiPiero, whom the
    # article leaves out, from the Globes' page for him and BMI's report of the nominations (Dec 2010, Wayback copy).
    # The two Burlesque songs share one key and are left.
    ('Golden Globes', 2011, 'The Chronicles of Narnia: The Voyage of the Dawn Treader', 'Best Original Song'): ['Q215546', 'Q362886', 'Q5762568'],
    ('Golden Globes', 2011, 'Country Strong', 'Best Original Song'): ['Q4932283', 'Q7815636', 'Q7847023', 'Q5762568'],
    ('Golden Globes', 2011, 'Tangled', 'Best Original Song'): ['Q317272', 'Q3427403'],
    ('Golden Globes', 2010, 'Crazy Heart', 'Best Original Song'): ['Q1339448', 'Q1225141'],
    ('Golden Globes', 2010, "Everybody's Fine", 'Best Original Song'): ['Q2599'],
    ('Golden Globes', 2010, 'Nine', 'Best Original Song'): ['Q203977'],
    # Venice 1947: the page names the films only; the Biennale's archive names the winners (photography: Gabriel Figueroa;
    # music: E. F. Burian; original story: Grigori Aleksandrov); Dutch reports of September 1947 confirm the first two
    ('Venice', 1947, 'The Pearl', 'Best Cinematography'): ['Q1489209'],
    ('Venice', 1947, 'The Strike', 'Best Score'): ['Q457687'],
    ('Venice', 1947, 'Spring', 'Best Screenplay'): ['Q561459'],
    # Cannes 1955: the festival's own list gives its 'Hommage' (Tribute) to the actress Haya Harareet for the film; the
    # page names the director only. Variety (18 May 1955) and the Dutch wire report of 12 May 1955 name her
    ('Cannes', 1955, "Hill 24 Doesn't Answer", 'Tribute'): ['Q238391'],
    # Venice 1938: the page writes 'Ulrich K. T. Schultz' without a link; Ulrich K. T. Schulz, the Ufa Kulturfilm director
    # (filmportal; Wikidata's director of Der Bienenstaat, Q16089573)
    ('Venice', 1938, 'Der Bienenstaat', 'Best Educative or Scientific Film'): ['Q1628237'],
    ('Venice', 1938, 'Natur und Technik', 'Special Recommendation'): ['Q1628237'],  # the category after CATEGORY_MOVES
}
# rows whose link to a duo (data/people-groups.csv) is not to be read as its members: (award, year, title as listed, category)
GROUP_LINK_SKIP = {
    # "Roderick Jaynes", the Coens' pseudonym as editors: BAFTA's records name Jaynes (the 2008 line says "Joel Coen and Ethan Coen")
    ('BAFTA', 1997, 'Fargo', 'Best Editing'),
    ('BAFTA', 2008, 'No Country for Old Men', 'Best Editing'),
    ('BAFTA', 2006, "Antonio's Breakfast", 'Best Short Film'),  # BAFTA names Amber Templemore-Finlayson, one of Bert and Bertie
    # the page links Mark Swift the screenwriter (of Swift and Shannon); the nominee is Mark Swift the film's producer
    ('BAFTA', 2023, 'Puss in Boots: The Last Wish', 'Best Animated Film'),
}
# Golden Globe songs whose writers the page leaves unlinked or names as a duo or band: (award, ceremony year, title as
# listed, song title as the row's detail opens) -> people. The writers are those the Globes' own film pages credit
# (goldenglobes.com/film/..., read 16 Dec 2026), checked against Wikipedia's article on the category and, where the song
# was nominated there too, the Academy's credits. Songs the Globes credit to a band by its name are left without people:
# The Association 1970, U2 1994, 2003 and 2010.
SONG_PEOPLE = {
    # 1965-1967: the Globes' film pages give some writers by their birth names (Edward Babcock and Samuel Cohen for Jimmy
    # Van Heusen and Sammy Cahn, Bernard Nierow for Peter Nero, Walden Cassotto for Bobby Darin); the category article and,
    # for the songs also nominated there, the Academy name the same people
    ('Golden Globes', 1965, 'Circus World', 'Circus World'): ['Q317033', 'Q1973924'],
    ('Golden Globes', 1965, 'Dear Heart', 'Dear Heart'): ['Q185928', 'Q947044', 'Q526861'],
    ('Golden Globes', 1965, 'From Russia with Love', 'From Russia with Love'): ['Q111074', 'Q326299'],
    ('Golden Globes', 1965, 'Sunday in New York', 'Sunday in New York'): ['Q7176071', 'Q5046527'],
    ('Golden Globes', 1965, 'Where Love Has Gone', 'Where Love Has Gone'): ['Q33124', 'Q470040'],
    ('Golden Globes', 1966, 'Cat Ballou', 'Ballad of Cat Ballou'): ['Q369033', 'Q506859'],
    ('Golden Globes', 1966, 'That Funny Feeling', 'That Funny Feeling'): ['Q311267'],
    ('Golden Globes', 1966, 'The Great Race', 'The Sweetheart Tree'): ['Q185928', 'Q363698'],
    ('Golden Globes', 1966, 'The Sandpiper', 'The Shadow of Your Smile'): ['Q975609', 'Q1620897'],
    ('Golden Globes', 1966, 'The Yellow Rolls-Royce', 'Forget Domani'): ['Q288217', 'Q712478'],
    ('Golden Globes', 1967, 'A Man Could Get Killed', 'Strangers in the Night'): ['Q506360', 'Q5082533', 'Q1282980'],
    ('Golden Globes', 1967, 'A Man and a Woman', 'Un Homme et une Femme (A Man and a Woman)'): ['Q223408', 'Q31481'],
    ('Golden Globes', 1967, 'Alfie', 'Alfie'): ['Q212762', 'Q449030'],
    ('Golden Globes', 1967, 'Born Free', 'Born Free'): ['Q111074', 'Q1238931'],
    ('Golden Globes', 1967, 'Georgy Girl', 'Georgy Girl'): ['Q6186001', 'Q1689081'],
    ('Golden Globes', 1992, 'An American Tail: Fievel Goes West', 'Dreams to Dream'): ['Q106221', 'Q706490'],
    ('Golden Globes', 1992, 'Robin Hood: Prince of Thieves', '(Everything I Do) I Do It for You'): ['Q156300', 'Q482907', 'Q547660'],
    ('Golden Globes', 1993, 'The Mambo Kings', 'Beautiful Maria of My Soul'): ['Q7346461', 'Q4794564'],
    # Janet Jackson, Jimmy Jam (James Harris III) and Terry Lewis: the Globes and the Academy (the category article
    # gives this song's line to Al Kasha and Joel Hirschhorn, who wrote another song called "Again")
    ('Golden Globes', 1994, 'Poetic Justice', 'Again'): ['Q131324', 'Q20202184', 'Q20202280'],
    ('Golden Globes', 1994, "Beethoven's 2nd", 'The Day I Fall in Love'): ['Q435789', 'Q292399', 'Q16728098'],
    ('Golden Globes', 1994, 'In the Name of the Father', 'You Made Me the Thief of Your Heart'): ['Q834621', 'Q707268', 'Q6793464'],
    ('Golden Globes', 1995, 'Color of Night', 'The Color of the Night'): ['Q1094097', 'Q22111264', 'Q1237569'],
    ('Golden Globes', 1995, 'The Swan Princess', 'Far Longer than Forever'): ['Q6537614', 'Q3703386'],
    ('Golden Globes', 1997, 'One Fine Day', 'For the First Time'): ['Q213869', 'Q22111264', 'Q22111340'],
    ('Golden Globes', 1997, 'That Thing You Do!', 'That Thing You Do!'): ['Q2824007'],
    # the five the Globes name (the Academy's nomination adds two of the band's touring members to the music)
    ('Golden Globes', 2005, 'Shrek 2', 'Accidentally in Love'): ['Q349204', 'Q5214531', 'Q5235343', 'Q1817562', 'Q10467145'],
    ('Golden Globes', 2011, 'Burlesque', 'Bound to You'): ['Q181484', 'Q41594', 'Q7411273'],
    ('Golden Globes', 2011, 'Burlesque', "You Haven't Seen the Last of Me"): ['Q237354'],  # Cher sings it; the Globes credit Diane Warren
    ('Golden Globes', 2014, 'The Hunger Games: Catching Fire', 'Atlas'): ['Q712860', 'Q601617', 'Q822029', 'Q822036'],
    ('Golden Globes', 2024, 'Barbie', "I'm Just Ken"): ['Q425821', 'Q4758985'],
    ('Golden Globes', 2025, 'Emilia Pérez', 'Mi camino'): ['Q15266140', 'Q242914'],
    ('Golden Globes', 2026, 'Wicked: For Good', 'No Place Like Home'): ['Q542484'],
    ('Golden Globes', 2027, 'Behemoth!', 'Your God is Sleeping'): ['Q141669054'],
}
RESULT_FIXES = {
    # 1991 Flaherty Documentary Award: the page marks no winner; BAFTA's records, Wikipedia's article on the television
    # award and the article on its presenter Alexander Frater give it to The Last African Flying Boat (16 Dec 2026)
    ('BAFTA', 1991, 'The Last African Flying Boat'): 'won',
    # 1961 Samuel Goldwyn Award: the page bolds the three foreign-film winners (moved to their own prizes, CATEGORY_MOVES) and
    # lists the Goldwyn winner, Never on Sunday, as a plain line; the Globes' records and Variety (22 March 1961) give it the award
    ('Golden Globes', 1961, 'Pote tin Kyriaki'): 'won',
}
LABEL_FIXES = {
    'Q778772': 'Odd Man Out',      # label "Roman Polanski: Odd Man Out" (15 Dec 2026)
    'Q137393022': 'De Gaulle',
    'Q121220960': 'Cherries',      # label "Cherries (2022 short)", the article's title with its disambiguation (Cannes 2022)
    'Q123372719': 'Outline of Detergency',  # label "Outline Of Detergency", a catalogue's capitals (BAFTA 1961)
    'Q64995791': 'Misterio',       # label "Mystery"; the film's own title, as the festival lists it (Berlin 2013)
}
# Television items whose English label on Wikidata is another work's or a later season's, while the item's IMDb number
# and English Wikipedia article are the programme the page lists (17 Dec 2026): the article's title is used
LABEL_FIXES.update({
    'Q478037': 'The Comeback',    # label "Room and Bored" (a 1962 short); article "The Comeback (TV series)", tt0434672
    'Q797823': 'The Baby Dance',  # label "Baby Blues"; article "The Baby Dance", tt0126802
    'Q17039455': 'Wolf Hall',     # label "Wolf Hall: The Mirror and the Light" (the 2024 second series); article "Wolf Hall (TV series)"
    'Q27988195': 'The Alienist',  # label "The Alienist: Angel of Darkness" (the 2020 second season); article "The Alienist (TV series)"
})
# People whose English label on Wikidata is misspelt, where the English Wikipedia title, IMDb and the award's listing agree (16 Dec 2026)
PERSON_LABEL_FIXES = {
    'Q29564107': 'Billie Eilish',            # label "Billie Eillish"
    'Q536884': 'Saul Bass',                  # label "Saul Basura" (vandalism, seen 19 Dec 2026)
    'Q75718299': 'Ellen Hovde',              # label "Ellen Horde"
    'Q1389642': 'Lau Lauritzen Jr.',         # label "Lau Laritzen Jr."
    'Q1333793': 'Harris Savides',            # label "Haris Savides"
    'Q10327534': 'Maurice Capovilla',        # label "Maurice Capovila"
    'Q126009058': 'Halfdan Ullmann Tøndel',  # label "Halfdan Ullman Tøndel"
}
# Entries whose link lands on a person, a novel, a song, a race or a list. Each was checked by hand (15 Dec 2026):
# (award, ceremony year, title as listed) -> (Wikidata film item or '' when no item exists, film title)
# Wikidata items of films that Wikidata files under another class, so the film check would drop them
FILMS_WIKIDATA_MISFILES = {
    'Q3352070',  # Omnibus, Sam Karmann's 1992 short (Short Film Palme d'Or 1992, Oscar 1993): 'television series' on Wikidata
}

LINK_FIXES = {
    # Films the pages do not link, found by their own search on Wikidata (title, director, year) and confirmed one by one by
    # two independent checks against the item and a second source (21 Dec 2026). The title stays as the page gives it.
    ('BAFTA', 1950, 'Au Carrefour de la Vie (Crossroads of Life)'): ('Q123372513', 'Au Carrefour de la Vie (Crossroads of Life)'),
    ('BAFTA', 1954, 'World without End'): ('Q123373163', 'World without End'),
    ('BAFTA', 1957, 'History of the Cinema'): ('Q123288706', 'History of the Cinema'),
    ('BAFTA', 1966, 'Birds, Bees and Storks'): ('Q123307489', 'Birds, Bees and Storks'),
    ('BAFTA', 1967, 'A River Must Live'): ('Q123289205', 'A River Must Live'),
    ('BAFTA', 1969, 'Genetics and Plant Breeding'): ('Q123306297', 'Genetics and Plant Breeding'),
    ('BAFTA', 1971, 'The Gallery'): ('Q123303831', 'The Gallery'),
    ('BAFTA', 1977, 'The Canadians (Los Canadienses)'): ('Q98245668', 'The Canadians (Los Canadienses)'),
    ('BAFTA', 1977, 'Energy in Perspective'): ('Q123305833', 'Energy in Perspective'),
    ('BAFTA', 1984, 'Paddington Goes to the Movies'): ('Q123302896', 'Paddington Goes to the Movies'),
    ('BAFTA', 1998, 'Transit'): ('Q3511927', 'Transit'),
    ('BAFTA', 2003, 'The Dog Who Was a Cat Inside'): ('Q20757269', 'The Dog Who Was a Cat Inside'),
    ('BAFTA', 2004, 'Dear Sweet Emma'): ('Q15804876', 'Dear Sweet Emma'),
    ('BAFTA', 2012, 'Only Sound Remains'): ('Q120306795', 'Only Sound Remains'),
    ('BAFTA', 2013, "I'm Fine Thanks"): ('Q123306975', "I'm Fine Thanks"),
    ('Cannes', 1952, 'Groenland: Vingt mille lieux sur les glaces'): ('Q48749427', 'Groenland: Vingt mille lieux sur les glaces'),
    ('Cannes', 1967, "Le Conquérent de l'inutile"): ('Q3221723', "Le Conquérent de l'inutile"),
    ('Cannes', 1972, 'La dérive'): ('Q3208487', 'La dérive'),
    ('Cannes', 1976, 'Le pont de singe'): ('Q113330458', 'Le pont de singe'),
    ('Cannes', 1980, "Portrait of a '60% Perfect Man': Billy Wilder"): ('Q128694471', "Portrait of a '60% Perfect Man': Billy Wilder"),
    ('Cannes', 1982, 'Bonjour Mr. Lewis'): ('Q60851326', 'Bonjour Mr. Lewis'),
    ('Cannes', 1984, 'Andrei Tarkovsky: A Poet in the Cinema'): ('Q128694468', 'Andrei Tarkovsky: A Poet in the Cinema'),
    ('Cannes', 1992, 'Othello'): ('Q2704454', 'Othello'),
    ('Cannes', 2011, 'The Postman'): ('Q12184682', 'The Postman'),
    ('Cannes', 2019, 'Que sea ley (ŒdO)'): ('Q93616835', 'Que sea ley (ŒdO)'),
    ('Cannes', 2021, 'Les Héroïques (CdO)'): ('Q107550907', 'Les Héroïques (CdO)'),
    ('Cannes', 2023, 'Intrusion'): ('Q130757029', 'Intrusion'),
    ('Cannes', 2026, 'The Fast and the Furious'): ('Q155476', 'The Fast and the Furious'),
    ('Venice', 1937, 'Barbara Radziwillówna'): ('Q4077989', 'Barbara Radziwillówna'),
    ('Venice', 1948, 'Shaped by Danish Hands'): ('Q20757127', 'Shaped by Danish Hands'),
    ('Venice', 1983, 'Farrebique ou Les Quatre Saisons'): ('Q3067000', 'Farrebique ou Les Quatre Saisons'),
    ('Venice', 1983, 'The Happy Bachelors'): ('Q123305074', 'The Happy Bachelors'),
    ('Venice', 1984, 'Chi mi aiuta...?'): ('Q23900080', 'Chi mi aiuta...?'),
    ('Venice', 1993, 'Donersen Islic Cal'): ('Q6085388', 'Donersen Islic Cal'),
    ('Venice', 1996, 'Flaming Fathers'): ('Q3553074', 'Flaming Fathers'),
    ('Venice', 2006, 'El cobrador: In God We Trust'): ('Q142124683', 'El cobrador: In God We Trust'),
    ('Venice', 2008, 'Tutto è musica'): ('Q4000947', 'Tutto è musica'),
    ('Venice', 2009, 'Paraiso'): ('Q62573282', 'Paraiso'),
    ('Venice', 2017, 'La lunga strada del ritorno'): ('Q137573067', 'La lunga strada del ritorno'),
    ('Venice', 2025, 'Pin de fartie'): ('Q137553132', 'Pin de fartie'),
    ('Venice', 2026, 'What Belongs to Others'): ('Q140948666', 'What Belongs to Others'),
    ('Venice', 2026, 'Nino – A Film About Nino Rota'): ('Q142833865', 'Nino – A Film About Nino Rota'),
    ('Berlin', 1977, 'Ortsfremd ... wohnhaft vormals Mainzerlandstraße'): ('Q106716213', 'Ortsfremd ... wohnhaft vormals Mainzerlandstraße'),
    ('Berlin', 1983, 'War and Peace'): ('Q106717378', 'War and Peace'),
    ('Berlin', 1989, 'Solovky Power (Власть Соловецкая. Свидетельства и документы)'): ('Q24937492', 'Solovky Power (Власть Соловецкая. Свидетельства и документы)'),
    ('Berlin', 2011, 'Asshole'): ('Q5520783', 'Asshole'),
    ('Berlin', 2012, "L'âge atomique"): ('Q16010132', "L'âge atomique"),
    ('Berlin', 2016, 'Weekends'): ('Q26899433', 'Weekends'),
    ('Berlin', 2017, 'Revolution of Sound: Tangerine Dream'): ('Q37850667', 'Revolution of Sound: Tangerine Dream'),
    ('Berlin', 2018, 'Shut Up and Play the Piano'): ('Q56487366', 'Shut Up and Play the Piano'),
    ('Berlin', 2026, 'Our Secret'): ('Q138381624', 'Our Secret'),
    ('Golden Globes', 1974, 'The Second Gun'): ('Q138835548', 'The Second Gun'),
    ('Golden Globes', 1974, 'Time to Run'): ('Q20004237', 'Time to Run'),
    ('BAFTA', 1967, 'Goal! The World Cup'): ('Q122640126', 'Goal! The World Cup'),
    ('BAFTA', 1974, 'Tchou Tchou'): ('Q59277683', 'Tchou Tchou'),
    ('BAFTA', 1982, 'The Sweater'): ('Q1810316', 'The Sweater'),
    ('BAFTA', 1983, "Some of Your Bits Ain't Nice"): ('Q140316883', "Some of Your Bits Ain't Nice"),
    ('Cannes', 1958, "La Joconde: Histoire d'une obsession"): ('Q15968269', "La Joconde: Histoire d'une obsession"),
    ('Cannes', 1963, 'In wechselndem Gefälle'): ('Q131905668', 'In wechselndem Gefälle'),
    ('Cannes', 1975, "Je t'aime, tu danses"): ('Q18214980', "Je t'aime, tu danses"),
    ('Cannes', 1977, 'Dearest Executioners'): ('Q582095', 'Dearest Executioners'),
    ('Cannes', 1977, 'Moi Tintin'): ('Q3319173', 'Moi Tintin'),
    ('Cannes', 1993, 'Foreboding'): ('Q4376740', 'Foreboding'),
    ('Cannes', 1997, '...Is It the Design on the Wrapper?'): ('Q107485220', '...Is It the Design on the Wrapper?'),
    ('Cannes', 2005, 'Darshan: The Embrace'): ('Q56311450', 'Darshan: The Embrace'),
    ('Cannes', 2023, 'Strangers by Night'): ('Q117842396', 'Strangers by Night'),
    ('Cannes', 2026, 'Marvelous Mornings'): ('Q139567204', 'Marvelous Mornings'),
    ('Venice', 1936, 'Polesie'): ('Q106463205', 'Polesie'),
    ('Venice', 1955, 'Mãos Sangrentas'): ('Q10334660', 'Mãos Sangrentas'),
    ('Venice', 1968, 'Kierion'): ('Q3196464', 'Kierion'),
    ('Venice', 1969, "L'indiscret"): ('Q3204148', "L'indiscret"),
    ('Venice', 1971, 'Dead Aim'): ('Q1339710', 'Dead Aim'),
    ('Venice', 1972, 'The Two Seasons of Life'): ('Q112595341', 'The Two Seasons of Life'),
    ('Venice', 1983, 'The Crazy Years of the Twist'): ('Q3232716', 'The Crazy Years of the Twist'),
    ('Venice', 2003, 'Neft'): ('Q12843235', 'Neft'),
    ('Venice', 2006, 'Have You Another Apple?'): ('Q14755629', 'Have You Another Apple?'),
    ('Venice', 2017, 'Gros Chagrin'): ('Q86333626', 'Gros Chagrin'),
    ('Venice', 2025, 'Without Kelly'): ('Q142532836', 'Without Kelly'),
    ('Berlin', 1971, 'In continuo'): ('Q123287626', 'In continuo'),
    ('Berlin', 1985, 'Niemanns Zeit – Ein deutscher Heimatfilm'): ('Q142126034', 'Niemanns Zeit – Ein deutscher Heimatfilm'),
    ('Berlin', 2020, 'Surge'): ('Q85804297', 'Surge'),
    ('Berlin', 2021, 'Rock Bottom Riser'): ('Q105466074', 'Rock Bottom Riser'),
    ('Berlin', 2021, 'A Balance'): ('Q109358467', 'A Balance'),
    ('Berlin', 2023, 'My Worst Enemy'): ('Q126102463', 'My Worst Enemy'),
    ('Berlin', 2025, 'Canone effimero'): ('Q134571199', 'Canone effimero'),
    ('Berlin', 2026, 'Sometimes, I Imagine Them All at a Party'): ('Q139710156', 'Sometimes, I Imagine Them All at a Party'),
    ('Berlin', 2026, 'Bucks Harbor'): ('Q138405212', 'Bucks Harbor'),
    ('Berlin', 2026, 'Lali'): ('Q138480866', 'Lali'),
    # Venice, misspelt on the English pages; the Biennale's archive and Italian Wikipedia's pages for the 70th and 78th editions
    ('Venice', 2013, 'The Voice of Berliguer'): ('', 'The Voice of Berlinguer'),
    ('Venice', 2021, 'Deandré#Deandré Storio di un Impiegato'): ('Q110455466', 'DeAndré#DeAndré – Storia di un impiegato'),
    # 1985 documentary: the page links the whole Up series; the title lookup found Up (1984), a short by Mike Hoover.
    # BAFTA's records name the winner 28 Up (16 Dec 2026). Two titles misspelt on the page, as BAFTA's records spell them.
    ('BAFTA', 1985, 'Up'): ('Q30929352', '28 Up'),
    ('BAFTA', 1985, 'Afghanistan Reports: Allah Against the Sunships'): ('', 'Afghanistan Reports: Allah Against the Gunships'),
    ('BAFTA', 1985, 'South Bank Show: Allan Bennett'): ('', 'South Bank Show: Alan Bennett'),
    # misspelt on the 20th and 68th BAFTA pages; bafta.org nominations 340742 ("Matador", Kevin Billington's documentary of
    # 1966) and 352615 ("Monkey Love Experiments"; IMDb tt3484826, a short of 2014 by Ainslie Henderson and Cam Fraser) (21 Dec 2026)
    ('BAFTA', 1967, 'Matadar'): ('', 'Matador'),
    ('BAFTA', 2015, 'Money Love Experiments'): ('', 'Monkey Love Experiments'),
    # Karen Watson's short of 1988: the film's own Wikipedia article, the Close-Up Film Centre's library and IMDb
    # (tt0215690) call it "Daddy's Little Bit of Dresden China"; bafta.org nomination 351453 "...Piece Of Dresden China" (note)
    ('BAFTA', 1989, "Daddie's Little Piece of Dresden China"): ('Q5207940', "Daddy's Little Bit of Dresden China"),
    # the winner lines link the series and then name the programme, which has its own item (BAFTA: "This Week: Death On
    # The Rock", "First Tuesday: Four Hours In My Lai")
    ('BAFTA', 1989, 'This Week'): ('Q5247615', 'Death on the Rock'),
    ('BAFTA', 1990, 'First Tuesday'): ('Q8565076', 'Four Hours in My Lai'),
    # Cannes 1993, Short Film Palme d'Or: the page links the feature of 2003; the prize went to the third short of the
    # series, Somewhere in California (Q3700710, tt0106584), as on the line-up row (LINK_FIXES_OTHER; 20 Dec 2026)
    ('Cannes', 1993, 'Coffee and Cigarettes'): ('Q3700710', None),
    # (21 Dec 2026, CONFLICTS 94) films the page lists without a link, each checked against the festival's own list and the
    # item's director: Whale Valley (Guðmundur Arnar Guðmundsson; Q20756579, tt2865272), I Give You a Star (Fyodor Khitruk,
    # 1974; Q4155160, tt0260840; Russian Wikipedia names the 1975 prize), Twists and Turns (Garri Bardin, 1987; Q4128968,
    # tt0242336; French label 'Fioritures', the festival's synopsis title), Traumland der Sehnsucht (Wolfgang Müller-Sehn,
    # 1961, 93 minutes; Q106716858; filmportal.de node 21179)
    ('Cannes', 2013, 'Hvalfjordur'): ('Q20756579', None),
    ('Cannes', 1975, 'Daryu tebe zvezdu'): ('Q4155160', None),
    ('Cannes', 1988, 'Vykrutasy'): ('Q4128968', None),
    ('Berlin', 1961, 'Dreamland of Desire'): ('Q106716858', None),
    # (21 Dec 2026, release checks; CONFLICTS 95) links to the wrong film, each checked on Wikidata: the page links a namesake
    # (Goya, 2022, Pablo Orta; Let My People Go: The Story of Israel, 1965, Marshall Flaum; Verder dan de maan, 2003) or a later
    # version (The Titan, the 1950 American re-edit of Oertel's film). Emmer's Goya (1950) and the 1962 BAFTA 'Let My People Go'
    # have no Wikidata item. The Cruel Sea / Bas ya Bahar (Q6743856): Khaled Al Siddiq, Kuwait, 1972
    ('Berlin', 1951, 'Goya'): ('', None),
    ('BAFTA', 1962, 'Let My People Go'): ('', None),
    ('Venice', 1972, 'Sea of Silence'): ('Q6743856', None),
    ('Venice', 1938, 'Michelangelo'): ('Q3856423', None),  # Curt Oertel's first version, as on the line-up row (CONFLICTS 92)
    # prize rows of 1934 and 1938 that took their IDs from the same-titled line-up row: the item checked (director and year
    # agree with the Biennale's archive)
    ('Venice', 1934, 'Dood water'): ('Q1908601', None),
    ('Venice', 1938, 'Geniusz sceny'): ('Q11699587', 'Geniusz sceny'),
    # BAFTA 1953: the page misspells 'Fishermen of Negombo' (BAFTA's own list), which the additions file had added again
    ('BAFTA', 1953, 'Fisherman of Negombo'): ('', 'Fishermen of Negombo'),
    ('Golden Globes', 1950, 'Richard Todd'): ('Q1521238', 'The Hasty Heart'),
    ('Golden Globes', 1950, 'Juano Hernandez'): ('Q278127', 'Intruder in the Dust'),
    ('Golden Globes', 1950, 'Mercedes McCambridge'): ('Q817159', "All the King's Men"),
    ('Golden Globes', 1950, 'Ruth Roman'): ('Q244865', 'Champion'),
    ('Golden Globes', 1962, 'The Good Soldier Schweik'): ('Q1198423', 'The Good Soldier Schweik'),  # 1960, Axel von Ambesser, West Germany
    ('BAFTA', 1952, "Mother's Day"): ('Q123287604', "Mother's Day"),  # 1948 short by James Broughton
    ('BAFTA', 1952, 'The Isle Of Man TT 1950'): ('', 'The Isle Of Man TT 1950'),
    ('BAFTA', 1953, 'The Pickwick Papers'): ('Q7757045', 'The Pickwick Papers'),  # 1952, Noel Langley
    ('BAFTA', 1953, 'Le Mans 1952'): ('', 'Le Mans 1952'),
    ('BAFTA', 2008, 'The Stronger'): ('', 'The Stronger'),  # 2007 short by Lia Williams, from Strindberg's play
    ('Cannes', 1976, 'Orlando furioso'): ('', 'Orlando furioso'),  # Luca Ronconi; cinema version of his RAI series, no Wikidata item
    ('Cannes', 2002, 'Ten Minutes Older'): ('Q3983379', 'Ten Minutes Older: The Trumpet'),  # Lee, Kaurismäki, Chen Kaige, Jarmusch...
    ('Venice', 2002, 'Ten Minutes Older'): ('Q10859095', 'Ten Minutes Older: The Cello'),  # Figgis, Bertolucci, Menzel, Szabó, Denis...
    ('Cannes', 2006, 'Ángel Tavira'): ('Q1768103', 'The Violin'),
    ('Venice', 1937, 'Kōjō no Tsuki'): ('Q15402097', 'Kōjō no Tsuki'),  # 1937 film by Keisuke Sasaki
    ('Venice', 1980, 'Al-ayyam al-tawila'): ('Q4831878', 'The Long Days'),
    ('Venice', 1993, 'Fermière à Montfaucon'): ('Q16028447', 'Fermière à Montfaucon'),  # Éric Rohmer, 1967
    ('Venice', 1993, 'The Hollow Men'): ('', 'The Hollow Men'),
    ('Venice', 1997, 'Wesley Snipes'): ('Q1616030', 'One Night Stand'),
    ('Venice', 1997, 'Robin Tunney'): ('Q962680', 'Niagara, Niagara'),
    ('Venice', 2000, 'Claudio Fava'): ('Q165183', 'One Hundred Steps'),
    ('Venice', 2001, 'Tuesday'): ('', 'Tuesday'),  # Geoff Dunbar's animated short, not David Wiesner's book
    ('Venice', 2009, "The Man's Woman and Other Stories"): ('', "The Man's Woman and Other Stories"),  # Amit Dutta
    ('Venice', 2009, 'Faces of Seoul'): ('', 'Faces of Seoul'),  # Gina Kim
    ('Venice', 2009, 'Haibin Du'): ('', '1428'),
    ('Berlin', 2012, 'Dollhouse'): ('Q140719159', 'Dollhouse'),  # Kirsten Sheridan's film, in English Wikipedia as Dollhouse (film); the item has no numbers (data/found-ids.csv)
    # titles misspelt on the ceremony pages, checked against BAFTA's own results pages and the makers' catalogues (15 Dec 2026)
    ('BAFTA', 1971, 'Espollo'): ('Q123288416', 'Espolio'),  # Sidney Goldsmith, National Film Board of Canada, 1970
    ('BAFTA', 1965, 'And Glaadly Would He Learn'): ('', 'And Gladly Would He Learn'),
    ('BAFTA', 1951, 'The True Fact of Japan - This Modern Age'): ('', 'The True Face of Japan - This Modern Age'),  # BAFTA's pages; Canadian Film Weekly Year Book
    ('BAFTA', 2007, 'Kissing, Ticking and Being Bored'): ('', 'Kissing, Tickling and Being Bored'),
    # Cosgrove Hall's series, nominated after the 1983 film (BAFTA's page: "The Wind In The Willows (Series)", "...: Winter Sports")
    **{('BAFTA', y, 'The Wind in the Willows'): ('Q7775078', 'The Wind in the Willows') for y in (1985, 1986, 1987, 1988)},
    ('Venice', 1942, 'Noi vivi, Addio Kira!'): ('Q3344956', 'We the Living'),  # the link goes to the novel's section on the film
    # the 1956 short, linked to the 1950 film's article; BAFTA's records: "Gerald McBoing Boing On Planet Moo" (16 Dec 2026)
    ('BAFTA', 1957, 'Gerald McBoing! Boing! on Planet Moo'): ('Q1509949', 'Gerald McBoing! Boing! on Planet Moo'),
    ('Cannes', 2011, 'Cross-Country'): ('Q12115004', 'Cross-Country'),  # the link redirects to Maryna Vroda's article; the film's item is labelled Cross
    ('Venice', 1938, 'Der Bienenstaat'): ('Q16089573', 'Der Bienenstaat'),
    # Venice 1942: the page writes 'I funerali (István Horty)'; the Biennale's archive lists the Hungarian newsreel (Magyar
    # Világhíradó, Magyar Film Iroda) on István Horthy's life and death under its Biennale title (asac.labiennale.org/attivita/cinema/1659)
    ('Venice', 1942, 'I funerali'): ('', 'Vita e morte di Stefano Horty'),  # Ufa Kulturfilm, 1937/38, Ulrich K. T. Schulz (filmportal; the Biennale's archive spells it 'Der Bienenstadt')
}
# Editions the English Wikipedia has no page for: every row comes from data/venice-additions.csv (the Biennale's archive).
# 1974 (11-20 October, after the festival of 1973 was called off) was left out of the festival's own count of editions, as
# 1946 was; 1975 is the 34th. Dates and programmes: Italian Wikipedia's pages of the two editions and the archive (22 Dec 2026).
EDITIONS_WITHOUT_PAGE = {('Venice', '1974'): 'Venice International Film Festival (1974)',
                         ('Venice', '1975'): '34th Venice International Film Festival'}
VENICE_NO_COMPETITION = {1969: 'Invited Films', 1970: 'Invited Films', 1971: 'Selected Films'}
# a festival listing that marks a series: "(series)", "(7 episodes)", "(episodes 1-5)"; "(Screen One episode 5)" is a single TV film and stays
SERIES_MARK = re.compile(r'\((?:[^()]*\bseries|\d+ episodes|episodes? [\d–\-, and]+)\)', re.I)
# Films that Wikidata files under another class (unfinished film project, television series, film duology): shown as films, kept
# Television works Wikidata files under a class the television test does not reach (looked up one by one from the
# dropped file of the television rows): kept as television rows
TV_ANYWAY = {'Q131324617'}  # MobLand (Golden Globes 2026, 2027): the item has no class statement; it carries an IMDb and a TMDB TV-series number
# A season of an anthology series nominated under its own title ("American Horror Story: Coven"): Wikidata classes the
# item as a season, which is not a programme, and most seasons have no IMDb or TMDB number of their own. The row keeps
# the title the page gives and takes the IDs of the series the season is part of: season item -> series item, each
# read from the season's "part of the series" statement on Wikidata (17 Dec 2026), none typed from memory.
TV_SEASONS = {
    'Q129397': 'Q53922',  # American Horror Story: Asylum -> American Horror Story
    'Q7478205': 'Q53922',  # American Horror Story: Coven -> American Horror Story
    'Q16004491': 'Q53922',  # American Horror Story: Freak Show -> American Horror Story
    'Q19361457': 'Q53922',  # American Horror Story: Hotel -> American Horror Story
    'Q106188426': 'Q130325444',  # Dahmer – Monster: The Jeffrey Dahmer Story -> Monster
    'Q123694195': 'Q25207414',  # Feud: Capote Vs. The Swans -> Feud
    'Q86661226': 'Q18209262',  # Impeachment: American Crime Story -> American Crime Story
    'Q131459650': 'Q130325444',  # Monster: The Ed Gein Story -> Monster
    'Q118132027': 'Q130325444',  # Monsters: The Lyle and Erik Menendez Story -> Monster
    'Q3933846': 'Q629439',  # Return to Cranford -> Cranford
    'Q43201310': 'Q18209262',  # The Assassination of Gianni Versace: American Crime Story -> American Crime Story
    'Q23057840': 'Q18209262',  # The People v. O. J. Simpson: American Crime Story -> American Crime Story
    'Q112155447': 'Q7847400',  # True Detective, season 4 -> True Detective
}
# Links on television rows that land on something that is not the programme: the novel or play it was made from, the
# person or the band it is about, a list of episodes, an album of the same name, an everyday term. The row is kept
# under the title the page gives, without IDs (never matched by title); found in the dropped file, 17 Dec 2026.
TV_UNLINK = {
    'Bob Hope television specials', 'Frank Sinatra: A Man and His Music', 'My Name is Barbra', 'List of The Waltons episodes',
    'Wheels (novel)', 'The Shadow Box', 'Samuel Mudd', 'Right to Die', 'Echoes in the Darkness', 'Sarah, Plain and Tall',
    'List of Columbo episodes', 'Breathing Lessons', 'The Return of the Native', 'Buffalo Girls', 'The Tempest', 'The Temptations',
    'Sleeper Cell', 'List of Prime Suspect (UK TV series) episodes',
    'Make Room for Granddaddy',  # Golden Globes 1971: the 1970-71 series; the link redirects to The Danny Thomas Show (1953-1964), and Wikidata has no item for the sequel (searched 17 Dec 2026)
    'Heimat (film series)', 'Heimat_(film_series)',  # Venice 2004 showed Heimat 3; the link is the article on all three series, whose IMDb number is the first one's (1984)
}
# A link on a row outside main that lands on another work of the same title, where Wikidata has an item for the right
# one: (scope, award, year, title as listed) -> (item, None). The scope-keyed twin of LINK_FIXES.
LINK_FIXES_OTHER = {
    # (21 Dec 2026, CONFLICTS 94) the short-film line-up rows of the prize-winners linked on their main rows; the 1988
    # page title is the festival's Cyrillic ВЫКРУТАСЫ read as Latin letters
    # (21 Dec 2026, CONFLICTS 95) Herşeye Rağmen (Orhan Oğuz, 1987) is not Q63686494 (A pesar de todo, 2019); no item
    ('independent', 'Cannes', 1988, 'Herseye Ragmen'): ('', None),
    ('shorts', 'Cannes', 1975, 'Daryu tebe zvezdu'): ('Q4155160', None),
    ('shorts', 'Cannes', 1988, 'Bukpytacy'): ('Q4128968', 'Vykrutasy'),
    ('shorts', 'Cannes', 2021, 'All the Crows in the World'): ('Q108003239', None),
    ('shorts', 'Berlin', 2022, 'Sunday Morning'): ('Q110946268', None),
    # series shown in a film section, which the page does not link or links to the wrong item; each item checked on
    # Wikidata (director, country, year) on 19 Dec 2026. Heimat 3: the page links the article on the whole trilogy
    ('main', 'Venice', 2004, 'Heimat 3: A Chronicle of Endings and Beginning'): ('Q478145', 'Heimat 3: A Chronicle of Endings and Beginnings'),
    ('main', 'Berlin', 2024, 'Dostoyevsky'): ('Q124022794', None),  # Damiano and Fabio D'Innocenzo, Italy
    ('main', 'Berlin', 2024, 'Zeit Verbrechen'): ('Q124305820', None),  # Mariko Minoguchi, Jan Bonny and others
    ('main', 'Berlin', 2025, 'The Narrow Road to the Deep North'): ('Q123677299', None),  # Justin Kurzel, Australia
    ('main', 'Berlin', 2025, "Other People's Money"): ('Q131948140', None),  # Die Affäre Cum-Ex
    # Venice 2009, Critics' Week: the page does not link Tehroun and the build's search misses it (the page writes the director
    # "Nader T. Homayoun"). Q56357915: film, 2009, director Nader Takmil Homayoun, tt1499937 (IMDb: Tehran, 2009, with Ali Abdali
    # and Sara Bahrami), TMDB 210131; found by its own search (title, director, year), checked on 19 Dec 2026. Both rows: the line-up and the audience award
    ('parallel', 'Venice', 2009, 'Tehroun'): ('Q56357915', None),
    # Cannes 1993, short films: the page links the feature of 2003; the short in competition was the third of the
    # series, Somewhere in California (Q3700710, tt0106584), as the Festival's own list names it
    ('shorts', 'Cannes', 1993, 'Coffee and Cigarettes III'): ('Q3700710', None),
    # Cannes Classics 2018: the page links the article on the whole series; it and the Festival's own list both name
    # the first film, Andrei Bolkonsky (Q10548680, tt0059884)
    ('classics', 'Cannes', 2018, 'War and Peace Part I'): ('Q10548680', None),
    # Venice 1996, Finestra sulle Immagini: the title search took an item without an IMDb number; the Biennale's
    # archive led to Pascale Ferran's film of 1995 (Q3205049, tt0118233), found by title, director and year
    ('sidebar', 'Venice', 1996, 'The Age of Possibilities'): ('Q3205049', None),
    # the page links the 1949 film; the nomination (Perry King) is for the 1983 television film, which the Globes' own
    # list names "The Hasty Heart (1983)". Q23900397: television film, 1983, tt0085650 (read from Wikidata, 17 Dec 2026)
    ('television', 'Golden Globes', 1984, 'The Hasty Heart'): ('Q23900397', None),
    # the page links the 1990-91 series; the nomination (Kyle MacLachlan, limited series) is for the 2017 series, which
    # the Globes' own list names "Twin Peaks, The Return". Q23971551: tt4093826, TMDB TV 342451 (IMDb and TMDB both
    # have it as "Twin Peaks", 2017; read 18 Dec 2026)
    ('television', 'Golden Globes', 2018, 'Twin Peaks'): ('Q23971551', 'Twin Peaks'),
    # the link is the article on every Jackie Gleason Show since 1952, whose item and IMDb number are the 1952 series';
    # the 1962-66 programme has an IMDb entry of its own (tt0055682) and no Wikidata item (searched 18 Dec 2026): no IDs
    ('television', 'Golden Globes', 1964, 'Jackie Gleason: American Scene Magazine'): ('', None),
    # Berlin 2006, Teddy jury award: the page links "Combat (film)", the article of a 1927 American film (Q52790154,
    # tt0017768); the prize went to Patrick Carpentier's short of 2006 (the Berlinale's programme archive lists it in the
    # Forum that year, 57 minutes), which has no Wikidata item (searched by title, director and year, 19 Dec 2026): no IDs
    ('independent', 'Berlin', 2006, 'Combat'): ('', None),
    # the third series of The Kingdom, shown in 2022: IMDb keeps it under the 1994 series' number (1994-2022), so the
    # item stays; only the title is the one listed
    ('television', 'Venice', 2022, 'The Kingdom Exodus'): ('Q1331994', 'The Kingdom Exodus'),
    # Berlin 2017, Berlinale Special Series: the page does not link these two series; items checked on Wikidata (television
    # series, 2017, creator and country) on 21 Dec 2026
    ('television', 'Berlin', 2017, 'Below the Surface'): ('Q29108232', None),  # Gidseltagningen, Kasper Barfoed, Denmark; tt5180734, TMDB TV 71302
    ('television', 'Berlin', 2017, 'Black Spot'): ('Q30742469', None),  # Zone blanche, Mathieu Missoffe, France/Belgium; tt6519410, TMDB TV 70613
}
# The `sources` column of the additions files names the working batch a tool wrote the row in ("..., forum fill: URL");
# the tools find their rows by it. The public file names the archive instead.
ARCHIVE_NAME = {'Berlin': "the Berlinale's programme archive", 'Cannes': "the Festival de Cannes' own list",
                'Venice': "the Biennale's archive (ASAC)"}


def public_sources(award, sources):
    out = re.sub(r', [a-z0-9-]+ fill: ', ': ', sources)
    if out != sources and out.startswith("The festival's own archive: ") and award in ARCHIVE_NAME:
        out = ARCHIVE_NAME[award] + out[len("The festival's own archive"):]
    return out


# Items for rows of the pages that have no link, found when the same film was met on the festival's own list and
# searched on Wikidata by title, director and year (data/found-items.csv): (scope, award, year, title as the page
# lists it) -> (item, the note for the row)
FOUND_ITEMS = {}
_found_fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'found-items.csv')
if os.path.exists(_found_fn):
    with open(_found_fn, newline='', encoding='utf-8') as _f:
        for _m in csv.DictReader(_f):
            FOUND_ITEMS[(_m['scope'], _m['award'], int(_m['ceremony_year']), _m['film'])] = (_m['wikidata'], _m['note'])

# Rows outside main that the reader takes wrongly from the page: (scope, award, year, title as read) ->
# [(text the row's detail contains, the title, the detail's start to replace, its replacement)]
READ_FIXES_OTHER = {
    # a stray bracket of a broken link on the page
    ('shorts', 'Cannes', 2008, 'Megatron]'): [('Megatron]', 'Megatron', 'Megatron]', 'Megatron')],
    # Venice 2005, Corto Cortissimo: three school films the page lists as "Nature - Machini", "Nature - Al buio" and
    # "Nature - Consuelo"; the reader took "Nature" for the title of all three. The Biennale's archive has them as
    # "Nature: Manichini", "Nature: Al buio" and "Nature: Consuelo" (asac.labiennale.org/attivita/cinema/236 to 238)
    ('shorts', 'Venice', 2005, 'Nature'): [('[Machini;', 'Nature: Manichini', '| Nature ||', '| Nature - Machini ||'), ('[Al buio;', 'Nature: Al buio', '| Nature ||', '| Nature - Al buio ||'),
                                           ('[Consuelo;', 'Nature: Consuelo', '| Nature ||', '| Nature - Consuelo ||')],
    # Berlin 2001 Retrospective: the page writes "Die Nibelungen" and links the article's section on the second part
    # (the first part, Siegfried, is the next line)
    ('classics', 'Berlin', 2001, 'Die Nibelungen'): [('Die Nibelungen', 'Die Nibelungen: Kriemhilds Rache', '', '')],
    # a disambiguation suffix or a remark of the page inside the title (the detail keeps the line as the page has it)
    ('sidebar', 'Cannes', 2005, 'Conscience (film)'): [('Conscience (film)', 'Conscience', '', '')],
    ('shorts', 'Berlin', 2019, 'Red Rubber Boots (out of competition)'): [('Red Rubber Boots', 'Red Rubber Boots', '', '')],
    ('shorts', 'Berlin', 2019, 'The Station (out of competition)'): [('The Station', 'The Station', '', '')],
}

# TMDB numbers of rows outside main that Wikidata's item gives for another form of the work: (scope, award, year, title
# as listed) -> the columns to write instead.
ID_FIXES_OTHER = {
    # The Kingdom Exodus (2022) is the third series of The Kingdom. IMDb files it under the series' number (tt0108906,
    # "1994-2022") and TMDB as season 3, "Exodus", of its series 4267 (read 19 Dec 2026). The item's TMDB film number,
    # 22137, is TMDB's entry for the 1994 release as one film of 4 h 35 min: not this row's work. Wikidata has 4267
    # deprecated on the series' item and current on the item of Exodus alone, so the build does not read it
    ('television', 'Venice', 2022, 'The Kingdom Exodus'): {'tmdb': '', 'tmdb_tv': '4267'},
}
# People links on rows outside main that Wikipedia redirects to another person's article: left out of the row's people
WRONG_PERSON_LINKS = {
    'Karin Brandauer',  # redirects to Klaus Maria Brandauer, her husband (Venice 1986, Erdsegen)
    # The line-ups of the classics and parallel sections link many directors who have no article: the link then
    # lands on a namesake or on a relative (each read on Wikidata, 17 Dec 2026)
    'Kang Cheng',        # Cannes 2006, The 14 Amazons (director Cheng Kang): redirects to Ida Kahn, a physician born in 1873
    'Janos Xantus',      # Cannes 1984: redirects to John Xantus, the naturalist (1825-1894)
    'Alberto Graça',     # Cannes 1981, Memorias do Medo: the article is a Portuguese sailor (1918-1961)
    'Henrik Stangerup',  # Cannes 1970: redirects to Helle Stangerup, the writer
    'Muriel Coulin',     # Cannes 2001, Souffle: redirects to the sisters' joint article, whose item is Delphine Coulin's
    'Samantha Fuller',   # Venice 2013, A Fuller Life: redirects to Samuel Fuller, her father and the film's subject
    'Rick Barnes',       # Venice 2016, David Lynch: The Art Life: the article is the basketball coach
    'Jon Lindstrom',     # Cannes 1984, Sista leken (Jon Lindström): the article is the American actor
}
# People links that land on another person: the person the row means (19 Dec 2026 for the rows outside main; main rows
# too since 20 Dec 2026: Five Stars, Berlin 2017 Panorama).
PERSON_LINK_FIXES = {
    # Berlin 1959, Paradise and Fire Oven (OCIC Award, Youth Film Award): the page links "Victor Herbert", the composer
    # (Q1275145); the film is Herbert Viktor's, as the page's own line-up and the Berlinale's archive name him
    'Victor Herbert': 'Q95868053',
    # Berlin 2017 and 2019 (Panorama and Heiner Carow Prize, Five Stars and Beauty and Decay): the link "Annekatrin Hendel" redirects to
    # Paul Gratzik, the subject of one of her films; she directed both (Wikidata's director of Q72993658: Q566038)
    'Annekatrin Hendel': 'Q566038',
}
# A film of a classics or parallel section is not taken from its link when the link's item names directors and the
# row names none of them (see process). These links were looked at and are the film the row means all the same:
# (scope, award, year, item) -> why the names differ
LINK_CONFIRMED = {
    # sidebar rows whose item names a director the line does not: a link (Venice 1999) and a film found by title (Berlin 1959)
    ('sidebar', 'Venice', 1999, 'Q15121267'): "Wisconsin Death Trip (United Kingdom, 1999, as on the page): the page writes the director James Marsh as 'James Trip'",
    ('sidebar', 'Berlin', 1959, 'Q123287618'): "Power Among Men (1958, the United Nations film): the item credits Thorold Dickinson, who supervised it; the page names its three directors",
    ('parallel', 'Cannes', 2003, 'Q901145'): "Interstella 5555: the item credits Leiji Matsumoto, who supervised it; the page names Kazuhisa Takenouchi",
    ('parallel', 'Cannes', 2009, 'Q85773600'): "Karaoke: the item's description names Chris Chong Chan Fui, Malaysia, 2009, as the page does; its director statement names the co-writer",
    ('parallel', 'Cannes', 2014, 'Q16604373'): "When Animals Dream: the page misspells Jonas Alexander Arnby",
    ('parallel', 'Venice', 2003, 'Q6928504'): "Mr. Butterfly (Nabi, South Korea, 2003, as on the page): the item credits the director as Marc Kim; the page writes Kim Hyeon-Seong",
    ('classics', 'Cannes', 2016, 'Q23641316'): "Santi-Vina (1954): the item credits Rattana Pestonji, its producer and cameraman; the page names Thavi Na Bangchang",
    ('classics', 'Venice', 1989, 'Q1151392'): "Kid Auto Races at Venice (1914), in the tribute to Chaplin: the page's director column names Chaplin; Henry Lehrman directed",
    ('classics', 'Berlin', 1980, 'Q315896'): "People on Sunday, in the Billy Wilder retrospective: the page's director column names Wilder, who wrote it",
    ('classics', 'Berlin', 2002, 'Q901203'): "Magical Mystery Tour: the page's director column says The Beatles",
}
# A line of a classics or parallel line-up that the page gets wrong, where the festival's own list and a second
# source say what was shown: (award, year, section, title as listed, a name on the line) -> (title, item), or
# (None, None) where the row keeps its title and takes no item
LINEUP_FIXES = {
    # Cannes 2023: "Return to Reason" in Cannes Classics was the new programme of four restored Man Ray films with
    # music by Sqürl (the festival's own page of the film, 1h10; Variety and IndieWire on its premiere); the page
    # links the first of the four, the short of 1923, alone
    ('Cannes', 2023, 'Cannes Classics', 'Return to Reason', 'Man Ray'): (None, None),
    # Berlin 1983, retrospective "Exile. Six Actors from Germany": the page lets the title cell of Renoir's The Diary
    # of a Chambermaid run over the next line, which names Richard Oswald. The Berlinale's programme archive has
    # Oswald's The Lovable Cheat (1949, with Curt Bois, one of the six) there; filmportal's Curt Bois page names
    # the film among his American parts. Q3222629: 1949, directed by Richard Oswald (read from Wikidata)
    ('Berlin', 1983, 'Retrospective', 'The Diary of a Chambermaid', 'Richard Oswald'): ('The Lovable Cheat', 'Q3222629'),
    # Berlin 1989: the page repeats the English title of the line above (Inquest, Siodmak's Voruntersuchung) for
    # "Zwei blaue Jungen" by Alwin Neuß; the Berlinale's programme archive lists it under its German title.
    # Q15855869: 1917, directed by Alwin Neuß (read from Wikidata; title and director are the page's own)
    ('Berlin', 1989, 'Retrospective', 'Inquest', 'Alwin Neuß'): ('Zwei blaue Jungen', 'Q15855869'),
}
FILM_ANYWAY = {'Q473579', 'Q2257521', 'Q3035888', 'Q828806', 'Q7024871', 'Q29401253', 'Q7714459', 'Q137393022'}
SCORE_PAGE = re.compile(r'\((?:\d{4} )?(?:soundtrack|album|score|film score|musical score|original soundtrack)\)$', re.I)


def film_in(t):
    """First italic film reference in a line: (link target or None, display title)."""
    m = FILM_LINK.search(t)
    if m:
        target = m.group(1).split('#')[0].strip()
        if target in WRONG_REDIRECTS or SCORE_PAGE.search(target):
            target = None  # the link lands on a different film, or on the film's soundtrack or album: look the film up by title instead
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


def link_once(rows, text, more=()):
    """A page links a person at the first mention only: a second nomination that year ("Meryl Streep – It's Complicated",
    after "[[Meryl Streep]] – Julie & Julia") names them in plain text. A row with no people whose line begins with the
    exact name a person link on the same page shows takes that person; "A and B – Film" each part."""
    known = {r2 for r in rows for r2 in r['people']} | set(more)  # more: people the page links in rows of another list (read, not changed)
    shown = {}
    for m in LINK.finditer(clean(text)):
        target = m.group(1).split('#')[0].strip()
        if target in known:
            shown.setdefault(plain(m.group(2) if m.group(2) is not None else m.group(1)), set()).add(target)
    for r in rows:
        if r['people'] or ' – ' not in r['detail']:
            continue
        head = r['detail'].split(' – ', 1)[0]
        if norm_title(head) in (norm_title(r['title']), norm_title(r.get('link', ''))):  # "Tootsie – Dorothy Pearl, ...": the film first
            continue
        parts = [p.strip() for p in re.split(r',\s*(?:and\s+)?|\s+and\s+|\s+&\s+', head) if p.strip()]
        hits = [shown[p] for p in parts if p in shown]
        if parts and len(hits) == len(parts) and all(len(h) == 1 for h in hits):
            r['people'] = [next(iter(h)) for h in hits]


def first_link_is_film(t):
    t = templates_to_text(clean(t))
    fl = FILM_LINK.search(t)
    al = LINK.search(t)
    return fl is not None and al is not None and fl.start(1) == al.start(1)


# ---------- Oscars / Golden Globes ----------
EXC_AG = re.compile(r'televis|series|presenter|performer|ceremony|box office|critic|reception|rating|memoriam|^notes?$|'
                    r'reference|see also|external|rule|background|broadcast|controvers|podcast|telecast|viewer|eligib|venue|'
                    r'host|category change|multiple|breakdown|gallery|bibliograph|overview|statistic|record|trivia|scientific|technical|'
                    r'sawyer|governors|thalberg|hersholt|humanitarian|demille|cecil|carol burnett|jur(y|ies)|footnote|'
                    r'nomination process|voting|snub|ratings|production|sources|further reading|in memoriam', re.I)
INC_AG = re.compile(r'winner|nominee|nominat|award|film|honorary|special|best |picture|actor|actress|director', re.I)


PERSON_CATEGORY = re.compile(r'actor|actress|newcomer|promising|director|screenplay|writer|cinematograph|composer|score|editing|design|costume|make|sound|effects|animator', re.I)
ITALIC_PERSON_IN_FILM = re.compile(r"''\s*(\[\[[^\]]+\]\]|[^'\[\]{}]+?)\s+in\s+(\[\[[^\]]+\]\]|[^'\[\]{}]+?)\s*''")


def italic_person_to_film(line):
    """Early BAFTA pages italicise the whole entry, person and film: ''[[Dirk Bogarde]] in [[The Servant]]''.
    Only the film should be italic, so the person is not read as the film."""
    if re.match(r"^\s*(?:'''(?!')\s*)?\[\[[^\]]+\]\]''\s*[–-]\s*\[\[", line):  # starts with the person, not an italic title
        line = re.sub(r"(\]\])''\s*([–-])\s*(\[\[[^\]]+\]\])''", r"\1 \2 ''\3''", line, count=1)  # [[Person]]'' – [[Film]]'' (italics misplaced on some 1968-1994 pages)
    return ITALIC_PERSON_IN_FILM.sub(lambda m: f"{m.group(1)} in ''{m.group(2)}''", line, count=1)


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
                content = cell.split('|', 1)[1].strip() if ('|' in cell and '[[' not in cell.split('|', 1)[0]) else cell.strip()
                if content.startswith("'''") and (FILM_LINK.search(content) or FILM_LINK.search(italic_person_to_film(content))):
                    entries.append((cat, 1, content))  # winner written in the cell itself, above the nominee bullets
            continue
        if re.match(r'\{\{\s*Award category', s, re.I):
            cat = category_of(s)
            continue
        m = re.match(r'^(\*+)\s*(.*)$', s)
        if m:
            entries.append((cat, len(m.group(1)), m.group(2)))
            continue
        if s.startswith("'''") and (FILM_LINK.search(s) or FILM_LINK.search(italic_person_to_film(s)) or re.match(r"'''\s*''", s)):
            entries.append((cat, 1, s))  # winner written as a bold line above the nominee bullets (linked, or a bold italic title)
            continue
        if re.fullmatch(r"'''[^']{2,120}'''", s) and not s.startswith("''''"):
            cat = category_of(s)
            continue
        if award in ('BAFTA', 'Golden Globes') and re.fullmatch(r"''(\[\[[^\]]+\]\]|[^'\[\]]+)''", re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', s).strip()):
            entries.append((cat, 0, s))  # a plain italic title line, neither bold nor bulleted: kept only if alone in its category
    alone = collections.Counter(c for c, _, _ in entries)
    plain_alone = {c for c, d, _ in entries if d == 0 and alone[c] == 1}
    entries = [(c, d or 1, line) for c, d, line in entries if d or alone[c] == 1]
    nested = {}
    for c, d, _ in entries:
        if d >= 2:
            nested[c] = True
    if winners_only:  # a "Winners" heading over lists that still mark the winner (bold, or nominees nested below)
        bolds = {bool(re.match(r"\s*'''", line)) for _, _, line in entries}
        if len(bolds) == 2 or len({d for _, d, _ in entries}) > 1:
            winners_only = False
    if award == 'BAFTA':
        # one winner for two or three films, written as lines joined by <br/> inside one bold line
        # ('''[[Dustin Hoffman]] – ''[[John and Mary]]''<br/>[[Dustin Hoffman]] – ''[[Midnight Cowboy]]''''', 1965-1971):
        # or as ''' and ''''' before the second film alone ('''[[Katharine Hepburn]] – ''[[Guess Who's Coming to Dinner]]'' as
        # Christina Drayton''' and '''''[[The Lion in Winter]]'' as Eleanor''', 1969): a line for each film, each keeping the
        # bold and the person; only when the first part starts with a person, every other part starts with the same person
        # or with the film, and every part names a film
        split = []
        for c, d, line in entries:
            parts = re.split(r"<br\s*/?>|'''\s+and\s+(?=''''')", line)
            head = re.match(r"\s*'*\s*(\[\[([^\]|]+)[^\]]*\]\])", parts[0])
            if (len(parts) > 1 and head and not FILM_LINK.match(parts[0].strip()) and all(FILM_LINK.search(p) for p in parts)
                    and all(re.match(r"\s*'*\s*\[\[" + re.escape(head.group(2)) + r"[\]|]", p) or FILM_LINK.match(p.strip()) for p in parts[1:])):
                bold = "'''" if line.lstrip().startswith("'''") else ''
                for i, p in enumerate(parts):
                    p = p.strip()
                    if i and FILM_LINK.match(p):
                        p = head.group(1) + ' – ' + re.sub(r"^'''(?=''\s*\[\[)", '', p)
                    split.append((c, d, (bold if i else '') + p))
            else:
                split.append((c, d, line))
        entries = split
    bold_cats = {c for c, _, line in entries if re.match(r"\s*'''", line)}
    bold_cats &= {c for c, _, line in entries if not re.match(r"\s*'''", line)}  # a bold winner above plain entries
    rows = []
    for c, d, line in entries:
        if award == 'BAFTA' and PERSON_CATEGORY.search(c[0]):
            line = italic_person_to_film(line)
        if film_first and not first_link_is_film(line):
            continue
        if award == 'Golden Globes' and re.search(r'score', c[0], re.I) and not FILM_LINK.search(line):
            line = re.sub(r'"\s*(\[\[[^\]]+\]\])\s*"', r"''\1''", line, count=1)  # 1960s score lines: "[[El Cid (film)|El Cid]]" – [[Miklós Rózsa]]
        line = re.sub(r"^(\s*'*\s*)\{\{lang\|[^|{}]+\|([^{}|]+)\}\}", r"\1''\2''", line)  # a title written as {{lang|es|Adiós}} without italics
        target, title = film_in(line)
        if not title:
            continue
        bold = bool(re.match(r"\s*'''", line))
        # under a "Special" or "Honorary" heading every entry is a winner, unless the page marks its winner in bold above
        # the others (BAFTA's Special Award of 1953-1957: one winner, the rest nominees, as BAFTA's records give them)
        won = winners_only or (special and c not in bold_cats) or '‡' in line or bold or (d == 1 and nested.get(c, False)) or c in plain_alone
        rows.append({'category': c[0], 'category_label': c[1], 'result': 'won' if won else 'nominated',
                     'link': target, 'title': title, 'detail': plain(line)[:300], 'people': people_in(line)})
        if award == 'BAFTA':
            # one person for two or three films on one line (''[[Bugsy Malone]]'' / ''[[Taxi Driver]]''): a row for each film,
            # as BAFTA's own pages list them ("Bugsy Malone/Taxi Driver")
            m = FILM_LINK.search(line)
            while m:
                sep = MORE_FILMS.match(line, m.end())
                m = FILM_LINK.match(line, sep.end()) if sep else None
                if m:
                    t2 = m.group(1).split('#')[0].strip()
                    rows.append(dict(rows[-1], link=None if t2 in WRONG_REDIRECTS else t2,
                                     title=plain(m.group(2) if m.group(2) is not None else m.group(1))))
    return rows


# The Golden Globes' television categories (scope television, 17 Dec 2026). The pages name them in a dozen ways: a
# link to the category's article under a short label ("Actor", "Drama"), the label alone under a group header
# ("Best Performance in a Television Series – Drama" over "Actor" and "Actress", 1983-1985), a spelled-out label with
# no link (1992-2000), and in 1982 the links of the film categories copied over the television table. The reader
# below writes each header cell of a television table as a link to the category's article, worked out from the
# cell's own label and the group header above it, so that every year takes its category name from the same article
# as the years that link it (as the film categories do), and no television row can take a film category's name.
# The cell's own label and its group decide, not the link it carries: the 1993 page links "Comedy or Musical Series"
# in the actress column to the drama article.
# Before 1970 the Globes had one award for a series and one each for an actor and an actress, with no drama and
# comedy halves (the Globes' own list: "Television Series", "Actor In A Television Series", 1962-1969); the pages
# link those years to the drama articles, or in 1964 to the comedy ones. They keep a name without the half.
GLOBES_TV_ARTICLE = {  # (what, half) -> the article as the pages link it
    ('series', 'drama'): 'Best Television Series – Drama', ('series', 'comedy'): 'Best Television Series – Musical or Comedy',
    ('actor', 'drama'): 'Best Actor – Television Series Drama', ('actor', 'comedy'): 'Best Actor – Television Series Musical or Comedy',
    ('actress', 'drama'): 'Best Actress – Television Series Drama', ('actress', 'comedy'): 'Best Actress – Television Series Musical or Comedy',
    ('film', ''): 'Best Miniseries or Television Film', ('actor film', ''): 'Best Actor – Miniseries or Television Film',
    ('actress film', ''): 'Best Actress – Miniseries or Television Film',
    ('supporting actor', ''): 'Best Supporting Actor – Series, Miniseries or Television Film',
    ('supporting actress', ''): 'Best Supporting Actress – Series, Miniseries or Television Film',
}
GLOBES_TV_PLAIN = {'series': 'Best Television Series', 'actor': 'Best Actor – Television Series', 'actress': 'Best Actress – Television Series'}
# The 80th ceremony (2023) gave two supporting awards to actors and two to actresses: one for a television series and
# one for a limited series, anthology series or television film (the Globes' own list has four prizes; the page has
# two group headers, each over "Supporting Actor" and "Supporting Actress"). Before and after there is one per sex.
GLOBES_TV_SUPPORTING = {
    ('supporting actor', 'series'): 'Best Supporting Actor – Television Series',
    ('supporting actress', 'series'): 'Best Supporting Actress – Television Series',
    ('supporting actor', 'film'): 'Best Supporting Actor – Limited Series, Anthology Series or Television Film',
    ('supporting actress', 'film'): 'Best Supporting Actress – Limited Series, Anthology Series or Television Film',
}


def globes_tv_supporting_half(group):
    """'film' or 'series' when the group header over the supporting awards names only the long forms or only the
    series; '' when it names both or neither (one award for all of television). A limited series, an anthology
    series and a miniseries are long forms: "series" counts only where it stands without one of those words."""
    g = group.lower()
    long_form = bool(re.search(r'limited|anthology|mini-?series|motion picture|television (?:film|movie)|made for television', g))
    series = 'series' in re.sub(r'(?:limited|anthology|mini)[ -]?series', '', g)
    if long_form and series:
        return ''
    return 'film' if long_form else 'series' if series else ''


GLOBES_TV_NOT_A_CATEGORY = re.compile(r'^(title|nominations?|wins?|network|series|film|program(me)?s?|awards?|)$', re.I)  # the tables that count nominations
GLOBES_TV_LONGFORM = r'mini-?series|limited|television (?:film|movie)|tv (?:film|movie)|made for television'


def globes_tv_kind(label, group=''):
    """(what, half) of a television category header, from its label and the group header above it; what is '' for a
    category outside the regular set (Best Variety Series, Best TV Producer/Director, stand-up comedy)."""
    own, grp = label.lower(), group.lower()
    if re.search(r'stand-?up|variety|producer|special\b|news', own + ' | ' + grp):
        return '', ''

    def half(t):
        d, c = bool(re.search(r'drama', t)), bool(re.search(r'musical|comedy', t))
        return 'drama' if d and not c else 'comedy' if c and not d else ''
    person = 'actress' if re.search(r'actress|female', own) else 'actor' if re.search(r'actor|\bmale\b', own) else ''
    if not person and re.search(r'lead (actor|actress)', grp):  # "Drama Series" under "Best Lead Actor in a Television Series" (1993, 1996)
        person = 'actress' if 'actress' in grp else 'actor'
    if not person and not re.search(r'series|show|program|drama|comedy|musical|' + GLOBES_TV_LONGFORM, own):
        return '', ''  # a label that names neither a performer nor a programme
    if person:
        if re.search(r'supporting', own) or (re.search(r'supporting', grp) and not re.search(r'series|' + GLOBES_TV_LONGFORM, own)):
            return 'supporting ' + person, ''
        if re.search(GLOBES_TV_LONGFORM, own) or (re.search(GLOBES_TV_LONGFORM, grp) and not re.search(r'series', own)):
            return person + ' film', ''
        return person, half(own) or half(grp)
    if re.search(GLOBES_TV_LONGFORM, own):
        return 'film', ''
    return 'series', half(own) or half(grp)


def globes_unlink_networks(body):
    """The network or service in brackets after a programme ("(PBS)", "(HBO Max)") without its link: it is neither the
    work nor one of the people, and a line that links it would not be given the person it names in plain text."""
    body = clean(body).replace('&ndash;', '–').replace('&mdash;', '—').replace('&nbsp;', ' ').replace('&amp;', '&')
    return re.sub(r"\(\s*\[\[(?:[^\]|]+\|)?([^\]|]+)\]\]\s*\)", r'(\1)', body)


def globes_tv_body(body, year, notes=None):
    """The television section of a Golden Globes page, ready for the award-grid reader: every category header of a
    table as a link to its category's article (see above); a winner typed as a header cell (1963) as a cell; the
    "Only winners announced" line taken out. notes, when given, receives (label, group, link, written as) for the
    cells whose link was replaced or that had none."""
    out, group = [], ''
    # the italics inside the link instead of around it ([[The Rat Pack (film)|''The Rat Pack'']], 1999): around it
    body = re.sub(r"\[\[([^\]|]+)\|''([^'\]|]+)''\]\]", r"''[[\1|\2]]''", globes_unlink_networks(body))
    lines = body.split('\n')
    for i, ln in enumerate(lines):
        x = ln.strip()
        if re.fullmatch(r"''Only winners announced\.?''", x, re.I):
            continue
        if x.startswith('{|'):
            group = ''
        if x.startswith('!') and x[1:].lstrip().startswith("'''") and FILM_LINK.search(x):
            out.append('|' + x[1:])  # a winner typed as a header cell ("! [[Rod Serling]] - [[The Twilight Zone]]" in bold, 1963)
            continue
        if not x.startswith('!'):
            out.append(ln)
            continue
        nxt = next((l.strip() for l in lines[i + 1:] if l.strip() and not l.strip().startswith('|-')), '')
        cells = []
        for cell in re.split(r'!!', x[1:]):
            head = cell.split('|', 1)[0]
            attrs, content = cell.split('|', 1) if ('|' in cell and '[[' not in head and '{{' not in head) else ('', cell)
            put = lambda c: (attrs + '|' if attrs else '') + c
            label = plain(content)
            if 'colspan' in attrs and nxt.startswith('!') and not LINK.search(content):
                group = label  # a header over the headers of the next row
                cells.append(cell)
                continue
            linked = next((m.group(1).strip() for t, _ in LINK.findall(content) for m in [re.match(r'Golden Globe Awards? for (.+)$', t.strip())] if m), '')
            what, half = globes_tv_kind(label, group)
            if year < 1970:  # no drama and comedy halves for the performers; for a series only where the label itself says so (1963, 1964)
                half = globes_tv_kind(label)[1] if what == 'series' else '' if what in ('actor', 'actress') else half
            written = None
            split = what.startswith('supporting') and re.search(r'supporting', group, re.I) and globes_tv_supporting_half(group)
            if split:  # two supporting awards per sex, one for series and one for the long forms (2023 only)
                written = GLOBES_TV_SUPPORTING[(what, split)]
                cells.append(put(f'[[={written}|{label}]]'))
            elif GLOBES_TV_NOT_A_CATEGORY.match(label) or not what:
                if linked and not re.search(r'televis|stand-?up|series', linked, re.I):
                    cells.append(put(label))  # a film category's link on a television header outside the regular set
                    written = label
                else:
                    cells.append(cell)
            elif year < 1970 and what in GLOBES_TV_PLAIN and not half:
                written = GLOBES_TV_PLAIN[what]
                cells.append(put(f'[[={written}|{label}]]'))
            else:
                art = GLOBES_TV_ARTICLE.get((what, half))
                if art is None and linked and re.search(r'televis|series', linked, re.I):
                    cells.append(cell)  # 1970 on, a label and group that say neither drama nor comedy ("Actor"): the television link decides
                elif art is None:
                    written = GLOBES_TV_PLAIN[what]
                    cells.append(put(f'[[={written}|{label}]]'))
                else:
                    if what == 'film' and re.search(r'Limited or Anthology', linked):
                        art = linked  # the article's later name, linked from 2020 on
                    written = art
                    cells.append(put(f'[[Golden Globe Award for {art}|{label}]]'))
            if notes is not None and written is not None and linked != written:
                notes.append((label, group, linked, written))
        out.append('!' + '!!'.join(cells))
    return '\n'.join(out)


# ---------- Cannes ----------
INC_SEL =re.compile(r'competition|un certain regard|official selection|premiere|special screening|midnight|feature|gala|opening|closing|cinema for the climate|'
                     r'faithful|newcomers|omnibus film|documentary films|comedy films|animated films', re.I)  # the last six: the 2020 "Cannes 2020" label selection, which had no competition
EXC_SEL = re.compile(r'short|classic|cin[ée]fondation|plage|beach|immersive|critic|fortnight|quinzaine|acid|jur(y|ies)|award|prize|palme|'
                     r'cam[ée]ra|parallel|tribute|homage|hommage|restored|retrospect|junior|ecumenical|fipresci|queer|[œo]e?il|'
                     r'march[ée]|market|poster|controvers|ukraine|reference|note|external|independent|see also|ocic|program', re.I)
INC_AW = re.compile(r'award|prize|palmar', re.I)
EXC_AW = re.compile(r'cin[ée]fondation|independent|fipresci|ecumenical|ocic|queer|critic|fortnight|quinzaine|acid|[œo]e?il|'
                    r'immersive|chalais|soundtrack|palm dog|chopard|cst|vulcain|technical|special mention|reference|note|external|'
                    r'see also|youth|junior|golden eye|cannes classics|jur(y|ies)|other|honorary|commission', re.I)


CANNES_JURY_ELSEWHERE = re.compile(r'^(Gary Cooper Award|Best Evocation of a World-Shattering Epic|Prix du jeune cinéma)$')


# Venice and Berlin: the same page layout as Cannes, with their own section names
INC_SEL_VB = re.compile(r'competition|main selection|official selection|orizzonti|horizons|special screening|venezia|'
                        r'berlinale special|encounters|perspectives|panorama|gala|opening|closing', re.I)
EXC_SEL_VB = re.compile(r'short|classic|immersive|virtual|\bvr\b|biennale college|final cut|critic|independent|venice days|giornate|'
                        r'series|generation|forum|homage|retrospect|kino|talents|culinary|native|jur(y|ies)|award|prize|'
                        r'reference|note|external|see also|controvers|tribute|restored|market|documentar|\btv\b|officina|italian|risguardi', re.I)
INC_AW_VB = re.compile(r'award|prize|palmar', re.I)
EXC_AW_VB = re.compile(r'independent|collateral|parallel|jur(y|ies)|honorary|lifetime|career|camera$|classic|immersive|virtual|'
                       r'final cut|series|generation|panorama|forum|teddy|critic|venice days|giornate|reference|note|external', re.I)
OK_AW_VB = re.compile(r'main competition|in competition|competition$|venezia|official|orizzonti|horizons|lion of the future|'
                      r'laurentii?s|debut|first feature|encounters|perspectives|documentary award|special awards?$|major awards?$|short|blue angel', re.I)


EXC_SUBSECTION = re.compile(r"short|classic|restor|about cinema|on cinema|\bseries\b|immersive|virtual|\bvr\b|sic@sic|women.s tales|"
                            r"lux (?:prize|award)|retrospect|generation|forum|critic|independent|venice days|giornate", re.I)
# not tributes: a tribute inside the selection can hold an official special screening (Max Rose, Cannes 2013)
SKIPPED_SUB = []  # (sub-section header, title) of rows left out by an in-table header, written to the dropped file
SKIPPED_SHORT = []  # (path, title) of rows left out because the page marks them "(short)"; counted in the skipped-sections file
# the same rows as SKIPPED_SUB, read as rows: (path, sub-section header, row). parse_page takes those of a sub-section
# that data/sections.csv gives to a scope that is built (the "Series" header inside an Out of Competition table)
SKIPPED_SUB_ROWS = []
SKIPPED_SHORT_ROWS = []  # (path, row) of the rows in SKIPPED_SHORT, read for scope shorts when it is built


def selection_category(name):
    """A stable name for a selection section: "In Competition (Venezia 80)" -> "In Competition"."""
    n = re.sub(r'\s*\([^)]*\)', '', name).strip()
    low = n.lower()
    if re.fullmatch(r'(main |official )?(competition|selection)s?|in[- ]competition( films?)?|films? in competition|main (film )?competition|international competition|feature films? competition', low):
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
    skip = False
    for ch in chunks:
        ch = ch.split('|}')[0]
        lines = [ln.strip() for ln in ch.split('\n') if ln.strip()]
        full_width = (len(lines) == 1 and '||' not in lines[0] and re.match(r'^\|\s*colspan\s*=\s*"?[3-9]"?[^|]*\|', lines[0])
                      and re.search(r"'''", lines[0]) and not re.search(r"''\[\[|\[\[[^\]]*\]\]''", lines[0]))
        if full_width or (lines and all(ln.startswith('!') for ln in lines) and any('colspan' in ln for ln in lines)):
            # a header row inside the table ("! colspan=4 | Short films") starts a sub-section: one that is out of
            # scope as a section of its own is out of scope here too; the rows keep the table's category
            head = plain(lines[-1].rsplit('|', 1)[-1]).strip(" '")
            skip = head if EXC_SUBSECTION.search(head) else False
            continue
        if skip:
            t = film_in(ch)[1] or first_cell_title(ch)[1]
            if t:
                SKIPPED_SUB.append((path, skip, t, plain(ch)[:200]))
                target, title = film_in(ch)
                people_src = ch
                if not title:
                    target, title, people_src = first_cell_title(ch)
                SKIPPED_SUB_ROWS.append((path, skip, {'category': cat, 'category_label': cat, 'result': 'selected', 'link': target, 'title': title,
                                                      'detail': plain(ch)[:300], 'people': people_in(people_src)}))
            continue
        if re.search(r'\((?:short|short film)\)', ch, re.I):
            SKIPPED_SHORT.append((path, film_in(ch)[1] or first_cell_title(ch)[1] or ''))
            target, title = film_in(ch)
            people_src = ch
            if not title:
                target, title, people_src = first_cell_title(ch)
            if title:
                SKIPPED_SHORT_ROWS.append((path, {'category': cat, 'category_label': cat, 'result': 'selected', 'link': target, 'title': title,
                                                  'detail': plain(ch)[:300], 'people': people_in(people_src)}))
            continue  # a short film, marked so on the page: out of main
        target, title = film_in(ch)
        people_src = ch
        if not title and '{|' in b:
            target, title, people_src = first_cell_title(ch)
        if title:
            rows.append({'category': cat, 'category_label': cat, 'result': 'selected', 'link': target, 'title': title,
                         'detail': plain(ch)[:300], 'people': people_in(people_src)})
    return rows


def first_cell_title(ch):
    """A table row whose title cell has no italics ({{lang|fr|[[La Bouche de Jean-Pierre]]}}, or plain text):
    the title is the first non-empty cell. Returns (link target or None, title, the row without that cell)."""
    lines = ch.strip('\n').split('\n')
    for i, ln in enumerate(lines):
        if not ln.lstrip().startswith('|') or ln.lstrip().startswith(('|}', '|+')):
            continue
        cells = re.split(r'\|\|', ln.lstrip()[1:])
        c = cells[0]
        if '=' in c.split('[[')[0].split('{{')[0] and '|' in c:
            c = c.split('|', 1)[1]  # cell attributes: colspan="2" | title
        c = c.strip()
        if not c:
            continue
        m = re.search(r'\[\[([^\]|]+)(?:\|([^\]]*))?\]\]', c)
        title = plain(m.group(2) if m and m.group(2) else (m.group(1) if m else c))
        if len(title) < 2 or re.match(r'^(rowspan|colspan|style|scope|data-)', title, re.I):
            return None, None, ch
        target = m.group(1).split('#')[0].strip() if m else None
        rest = '\n'.join(lines[:i] + [lines[i].replace(ln.lstrip()[1:].split('||')[0], '', 1)] + lines[i + 1:])
        return target, title, rest
    return None, None, ch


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


def more_films(t):
    """The films after the first on a prize line, joined to it by "and", "/" or a comma: one prize for two films
    (Isabelle Adjani for ''Quartet'' and ''Possession'', Cannes 1981)."""
    out = []
    m = FILM_LINK.search(t)
    while m:
        sep = MORE_FILMS.match(t, m.end())
        m = FILM_LINK.match(t, sep.end()) if sep else None
        if m:
            target = m.group(1).split('#')[0].strip()
            out.append((None if target in WRONG_REDIRECTS or SCORE_PAGE.search(target) else target,
                        plain(m.group(2) if m.group(2) is not None else m.group(1))))
    return out


def parse_cannes_awards(body, path, grouped=False):
    """grouped: a bullet naming a prize with no film ("* Volpi Cup") heads the nested bullets below it."""
    rows = []
    prize = None
    unlabelled = False  # the last top bullet was a film with no prize label (the section is the prize)
    mention = None  # (category, label, depth) of a mention whose films are on the deeper bullets below it
    lines = []
    for ln in clean(body).split('\n'):
        # two films with their directors on one line: "'''Jury Prize''': ''A'' by X & ''B'' by Y" (Cannes 1963, 1980)
        m2 = re.match(r"^(\s*\*+\s*(?:'''[^']+'''\s*:\s*)?)(.*?''[^']+''.*?\bby\b.*?)\s+(?:&|and)\s+(''[^']+''.*?\bby\b.*)$", ln)
        if m2 and not re.search(r"''\s*(?:&|and)\s*''", ln):
            lines += [m2.group(1) + m2.group(2), m2.group(1) + m2.group(3)]
        else:
            lines.append(ln)
    for ln in lines:
        if re.match(r'^\[\[[^\]|]+(?:\|[^\]]*)?\]\]\s*:', ln) and not re.match(r'^\[\[(?:File|Image|Category):', ln, re.I):
            ln = '* ' + ln  # a prize line that lost its bullet (Venice 1989: [[Volpi Cup for Best Actress]]: ...)
        m = re.match(r'^\s*(\*+)\s*(.*)$', ln)
        if not m:
            continue
        d, content = len(m.group(1)), m.group(2)
        # a linked title wrapped only in a language template, without italics: {{lang|fr|[[La Haine]]}} (Cannes 1995 Best
        # Director, 1999 Caméra d'Or)
        content = re.sub(r"(?<!')\{\{lang\|[^|{}]+\|(\[\[[^\]{}]+\]\])\}\}(?!')", r"''\1''", content)
        # and an unlinked one before "by" its director: {{lang|hu|Szél}} by Marcell Iványi (Cannes 1996, 1997, 1999 shorts)
        content = re.sub(r"(^|:\s*)\{\{lang\|[^|{}]+\|([^{}\[\]|']+)\}\}(?=\s+by\b)", r"\1''\2''", content)
        head, rest = split_colon(content)
        if head is not None and re.fullmatch(r"\s*'''[^']+'''''\s*", head) and not rest.lstrip().startswith("''"):
            head, rest = head.rstrip()[:-2], "''" + rest.lstrip()  # '''Special Mention''''': Film'' (Cannes 2022 shorts)
        if head is not None and head.rstrip().endswith("''") and not head.lstrip().startswith("''"):
            rest = "''" + rest.lstrip()  # misplaced italics: [[Prize]]'': [[Film]]''
        if head is not None and d == 1:
            unlabelled = False
            prize = plain(head)
            target, title = film_in(rest)
            m2 = None if title else re.match(r"\s*\[\[([^\]|]+)(?:\|([^\]]+))?\]\]\s+by\s", rest)
            if m2:  # a film linked without italics, then "by" its director (Venice 2002 Oasis, Berlin 1958-1959 documentaries)
                target, title = m2.group(1).split('#')[0].strip(), plain(m2.group(2) or m2.group(1))
            if title:
                rows.append({'category': prize, 'category_label': prize, 'result': 'won', 'link': target, 'title': title,
                             'detail': plain(content)[:300], 'people': people_in(content)})
                for t2, title2 in more_films(rest):
                    rows.append(dict(rows[-1], link=t2, title=title2))
            continue
        if d >= 2 and not prize and unlabelled and head is not None and re.fullmatch(r"\s*'''[^']+'''\s*", head):
            # ** '''Special Mention''' under a winner line with no prize label: the section's jury mention
            # (Caméra d'Or 1990-2024, Un Certain Regard 2000)
            target, title = film_in(content)
            cat = re.sub(r'\bmention\b', 'Mention', plain(head).strip())
            cat = cat[:1].upper() + cat[1:]
            if title:
                rows.append({'category': cat, 'category_label': plain(head).strip(), 'result': 'won', 'link': target,
                             'title': title, 'detail': plain(content)[:300], 'people': people_in(content)})
            else:  # the mentioned films on the bullets below it (Caméra d'Or 1989, 1991, 2004; Short Film Palme 1989)
                mention = (cat, plain(head).strip(), d)
            continue
        if mention and d > mention[2] and head is None:
            target, title = film_in(content)
            if title:
                rows.append({'category': mention[0], 'category_label': mention[1], 'result': 'won', 'link': target,
                             'title': title, 'detail': plain(content)[:300], 'people': people_in(content)})
            continue
        mention = None
        if d >= 2 and prize:
            target, title = film_in(content)
            if title and head is not None and re.fullmatch(r"\s*'''[^']*mention[^']*'''\s*", head, re.I):
                # ** '''Special Mention''': a film under a prize is the jury's mention, not a second winner (Berlin 2021 Encounters)
                cat = re.sub(r'\bmention\b', 'Mention', plain(head).strip())
                cat = cat[:1].upper() + cat[1:]
                rows.append({'category': cat, 'category_label': plain(head).strip(), 'result': 'won', 'link': target, 'title': title,
                             'detail': plain(content)[:300], 'people': people_in(content)})
                continue
            if not title and head is not None and not plain(rest) and re.fullmatch(r"\s*'''[^']*mention[^']*'''\s*", head, re.I):
                # ** '''Special Mention''': alone, its films on the next bullets of the same depth (Cannes 2014 shorts)
                cat = re.sub(r'\bmention\b', 'Mention', plain(head).strip())
                mention = (cat[:1].upper() + cat[1:], plain(head).strip(), d - 1)
                continue
            if title and grouped:
                pre = re.split(r"''", templates_to_text(clean(content)), maxsplit=1)[0]
                label = plain(pre)
                ok = '[[' not in pre and 2 < len(label) < 50 and label.lower() != prize.lower() and not re.search(r'\b(for|by|in|to|of)$', label)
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
            unlabelled = bool(title and head is None)
            if grouped and not title and 2 < len(plain(content)) < 60:
                prize = plain(content)
                continue
            if title and path:
                rows.append({'category': path[-1], 'category_label': path[-1], 'result': 'won', 'link': target,
                             'title': title, 'detail': plain(content)[:300], 'people': people_in(content)})
    return rows


def labelled_blocks(body):
    """The prizes a section holds under labels of their own, where its heading does not name one prize: (label, the
    lines that belong to it). A label is a line that is bold and nothing else ("'''[[FIPRESCI|FIPRESCI Prize]]'''",
    Cannes 1946), with the lines up to the next such line, or the bold label that opens a top-level bullet
    ("* '''C.I.C.A.E. Jury Prize''': ...", Berlin 2013), with the deeper bullets below it."""
    out, cur = [], None
    for ln in clean(body).split('\n'):
        m = re.fullmatch(r"\s*'''([^']+)'''\s*:?\s*", ln)
        if m and plain(m.group(1)):
            cur = [plain(m.group(1)), [], 'line']
            out.append(cur)
            continue
        # the label may be bold in pieces: '''Tagesspiegel''' '''Readers'''' (Berlin 2026)
        m = re.match(r"\s*\*(?!\*)\s*((?:'''[^']*''''?\s*)+):", ln)
        if m and plain(m.group(1)):
            cur = [plain(m.group(1)), [ln], 'bullet']
            out.append(cur)
            continue
        if cur is None:
            continue
        if cur[2] == 'line' or ln.lstrip().startswith('**'):
            cur[1].append(ln)  # under a bold line: everything up to the next label; under a bullet: its deeper bullets
        elif ln.strip():
            cur = None  # a top-level line without a label ends the labelled bullet
    return [(label, '\n'.join(lines)) for label, lines, _ in out if any(x.strip() for x in lines)]


IMMERSIVE_LABEL = re.compile(r'\b(?:VR|XR)\b|virtual reality|immersive', re.I)
COLON_IN_TITLE = '\ua789'  # stands for a colon inside an unlinked italic title while the prize reader splits label and film


def split_top(t, sep):
    """t parted at sep where it is not inside a link or a template."""
    out, depth, cur, i = [], 0, '', 0
    while i < len(t):
        two = t[i:i + 2]
        if two in ('[[', '{{'):
            depth += 1; cur += two; i += 2; continue
        if two in (']]', '}}'):
            depth -= 1; cur += two; i += 2; continue
        if t[i] == sep and depth == 0:
            out.append(cur); cur = ''
        else:
            cur += t[i]
        i += 1
    return out + [cur]


def outside_prize_lines(body):
    """The lines of a prize section outside main, with the ways such sections are written that the prize reader does
    not expect made regular. The reader itself is left as it is, since the main rows depend on it. Each case is on
    the pages (17 Dec 2026):
    - a title inside a link-to-another-language template: ''{{ill|Four Minus Three|de|Vier minus drei}}'' (Berlin 2026)
    - italics that open after the label's colon was typed: '''Competition''''': [[Tótem]]'' (Berlin 2023, Venice 2014)
    - the colon inside the bold: '''Honorable Mention:''' (Venice 1992)
    - film and director joined by a colon: ''[[Head-On]]'': [[Fatih Akın]] (Berlin 2004)
    - a title, linked or not, without italics before "by": [[Miral]] by [[Julian Schnabel]] (Venice 2010)
    - a colon inside an unlinked title: ''El Pepe: Una Vida Suprema'' (Venice 2018); put back by the caller
    - a label alone on a bullet with its films on the next bullets of the same depth (Cannes 2011, Venice 1958):
      those bullets go one level deeper, as everywhere else
    - the shown name of such a template: {{ill|Malou (1981 film)|de|3=Malou (Film)|lt=Malou}} is Malou (Cannes 1981)
    - a label that is a link and then bold: [[Männer (magazine)|Männer Magazine]] '''Readers' Jury Award''' (Berlin
      2016), which the reader took for misplaced italics
    - an unlinked title in a language template and no italics, before "by": {{lang|fr|Les aveux de l'innocent}} by
      (Cannes 1996; the reader's own rule for this stops at an apostrophe)
    - several films of one prize on one line, each with its director, parted by semicolons (Berlin 1999, the Teddy
      jury's award to five films): one line each, so that each film keeps its own people
    - two or more titles of one prize joined by "&", "and", "/" or a comma, linked or not: ''The Mail'' & ''The
      Ferry'' by ... (Cannes 1996), ... for ''[[The Hand of God]]'' and ''[[The King of Laughter]]'' on a deeper
      bullet (Venice 2021), where the reader takes the first only: one line each, with the words before and after."""
    out, deepen = [], None
    lines = []
    for ln in clean(body).split('\n'):
        m = re.match(r'(\s*\*+\s*)(.*)$', ln)
        if not m:
            lines.append(ln)
            continue
        t = m.group(2).replace("{{'}}", "'")
        t = re.sub(r"\{\{\s*(?:ill|interlanguage link(?: multi)?)\s*\|([^|{}]+)((?:\|[^{}]*)?)\}\}",
                   lambda x: (re.search(r'\|\s*lt\s*=\s*([^|{}]+)', x.group(2)) or x).group(1).strip(), t, flags=re.I)
        t = re.sub(r"(?<!')\{\{\s*lang\s*\|[^|{}]+\|([^{}\[\]|]+)\}\}(?=\s+by\b)", r"''\1''", t, flags=re.I)
        head, rest = split_colon(t)
        if head is not None and re.fullmatch(r"\s*(?:\[\[[^\]]*\]\]\s*)+'''.+'''\s*", head):
            t = "'''" + plain(head) + "''':" + rest
            head, rest = split_colon(t)
        label, said = (head + ':', rest) if head is not None and "''" not in head.replace("'''", '') else ('', t)
        pieces = [p for p in split_top(said, ';') if p.strip()]
        if len(pieces) > 1 and all(film_in(p)[1] for p in pieces):
            lines += [m.group(1) + label + ' ' + p.strip() for p in pieces]
            continue
        item = r"(?<!')''(?!')(?:\[\[[^\]]+\]\]|(?:[^'\[\]{}]|'(?!'))+)''(?!')"
        m2 = re.search(rf"{item}(?:\s*(?:,\s*and\b|,|/|&|\band\b)\s*{item})+", said)
        if m2:
            lines += [m.group(1) + label + ' ' + said[:m2.start()].lstrip() + x + said[m2.end():] for x in re.findall(item, m2.group(0))]
            continue
        lines.append(m.group(1) + t)
    for ln in lines:
        m = re.match(r'(\s*)(\*+)(\s*)(.*)$', ln)
        if not m:
            # films named in a sentence instead of a list: Shared by ''[[Little Vera]]'' and ''[[High Hopes]]'' (Venice 1988)
            films = [] if re.match(r'\s*(\[\[(?:File|Image):|\{\||\||!)', ln, re.I) else [x.group(0) for x in FILM_LINK.finditer(ln)]
            out += [f'* {f}\'\'' for f in films] or [ln]
            continue
        stars, t = m.group(2), m.group(4)
        t = re.sub(r"^((?:'''[^']+''')\s*)''\s*:\s*(?!'')", r"\1: ''", t)
        t = re.sub(r"^'''([^']+?)\s*:\s*'''", r"'''\1''':", t)
        t = re.sub(r"^(''\[\[[^\]]+\]\]'')\s*:\s*", r'\1 by ', t)
        head, rest = split_colon(t)
        label, said = (head + ':', rest) if head is not None and re.fullmatch(r"\s*(?:'''[^']*'''\s*|\[\[[^\]]*\]\]\s*)+", head) else ('', t)
        if "''" not in said.replace("'''", ''):
            # no italics after the label: "[[Title]] by ..." or "Title by ..." names the film first
            said = re.sub(r"^(\s*)(\[\[[^\]]+\]\]|[^\[\]{}:]{2,80}?)(\s+by\s)", r"\1''\2''\3", said, count=1)
        # (a single apostrophe may be part of the title: ''Voyage of Time: Life's Journey'', Venice 2016)
        said = re.sub(r"(?<!')''(?!')((?:[^'\[\]{}\n|:]|'(?!'))*?):((?:[^'\[\]{}\n|]|'(?!'))*?)''(?!')",
                      lambda x: "''" + x.group(1) + COLON_IN_TITLE + x.group(2).replace(':', COLON_IN_TITLE) + "''", said)
        t = label + said
        d = len(stars)
        label_only = bool(re.fullmatch(r"\s*'''[^']+'''\s*:?\s*", t))
        if deepen is not None and d == deepen and not label_only and split_colon(t)[0] is None:
            stars += '*'
        elif deepen is not None:
            deepen = None  # a deeper bullet, a shallower one or another label: the label has its films where they belong
        if label_only and t.rstrip().endswith(':'):
            deepen = d
        out.append(m.group(1) + stars + m.group(3) + t)
    return '\n'.join(out)


# a mention or a special award, as a label ("Special Mention", "Honorable Mention", "Special award", "Special Prize",
# "Commendation") and inside a heading ("Cinema for UNICEF mention", "Special Pasinetti Award")
QUALIFIER = re.compile(r'(?i)(?:(?:special|honou?rable)\s+(?:mentions?|award|prize|commendation)|mentions?|commendation)\b')
QUALIFIER_IN_HEADING = re.compile(r'(?i)\b(?:((?:special|honou?rable)\s+)?(mentions?|commendation)|special)\b')


def independent_category(section, label, heading, detail='', title=''):
    """The category of a prize outside main: never a bare name main may use ("Special Mention", "Best Film", "In
    Competition"), always the section's one name across years, alone when the line gives no label of its own (the
    heading is the prize), else followed by what the page adds, in this order: what the heading says beyond the
    prize's name ("Panorama Audience Award – Documentaries"), the label the reader gave the row, and a label that
    opens the line itself where the reader kept the one above it ("1st Place: ..."): "FIPRESCI Prize", "FIPRESCI
    Prize – Special Mention", "Teddy Award – Best Feature Film", "Panorama Audience Award – Documentaries – 2nd
    Place". The page's wording stays in category_label; data/category-names.csv (lines with the scope) joins the
    spellings of one prize."""
    bare = lambda t: re.sub(r'\W+', '', t).casefold()

    def tidy(t):
        t = re.sub(r'\bmentions?\b', 'Mention', t.strip(), flags=re.I).replace('’', "'").replace('Honourable', 'Honorable')
        # one casing: "1st place", "Best Italian film", "Special award" as the other years write them
        return re.sub(r"(?<![\w'])(?!(?:a|an|and|as|at|by|for|from|in|is|of|on|or|the|to|with|de|del|della|des|di|du|e|en|et|il|la|le|non|è)\b)([a-z])(?=[a-z]+\b)",
                      lambda m: m.group(1).upper(), t)

    def beyond(t):
        # a label without the prize's own name: nothing when it is that name, or the start or the end of it
        # ("Tagesspiegel Readers'", "Audience Award" of the Panorama Audience Award)
        t = tidy(t)
        if t.casefold().startswith(section.casefold() + ' '):
            t = t[len(section):].strip(' :–-')  # "NETPAC Award Best Asian Film", "Panorama Audience Award – Documentaries"
        if not bare(t) or bare(t) == bare(section) or (len(bare(t)) >= 8 and (bare(section).startswith(bare(t)) or bare(section).endswith(bare(t)))):
            return ''
        return t
    parts = []  # (text, where it was read: 'heading', 'label' or 'line')

    def add(t, src, others=()):
        t = beyond(t)
        if t and all(bare(t) not in bare(x) for x, _ in parts) and all(bare(x) not in bare(t) for x in others):
            parts.append((t, src))
    # the heading adds something after a dash: "Panorama Audience Award – Documentaries", not "Youth Film Award
    # (Jugendfilmpreis)" or "Lanterna Magica (CGS) Award"
    m = re.match(re.escape(section) + r'\s*[–—-]\s*(.+)$', heading, re.I)
    if m:
        add(m.group(1), 'heading')
    # ... or when it says the prize is a mention or a special award of that jury, however the jury is spelled there
    # ("OCIC Award - Honorable Mention", "Special Pasinetti Award", "Francesco Pasinetti Special Prize", "Cinema for
    # UNICEF Commendation", Venice 1995-2016): without it the mention was written as the prize itself
    m = QUALIFIER_IN_HEADING.search(heading)
    if m and not QUALIFIER_IN_HEADING.search(section):
        q = m.group(0) if m.group(2) else 'Special Prize' if re.search(r'\bprize\b', heading, re.I) else 'Special Award'
        add(re.sub(r'(?i)mentions\b', 'Mention', q), 'heading')
    if bare(label) != bare(heading):
        for t in re.split(r'\s+[–—]\s+', label):
            add(t, 'label')
    m = re.match(r'([^:]{2,40}):\s', detail)
    if m and not title.startswith(m.group(1)) and not re.search(r'\b(by|for)\b', m.group(1)):
        add(m.group(1), 'line', [label])
    # A mention or a special award is a prize of the jury, not of the prize it is listed under. The label a line
    # opens with (a "Special award" bullet under the "Best Actress" bullet, Venice 2009; under "French Film", Cannes
    # 2000, for a Spanish film) replaces the label above it, as the prize reader does for "Special Mention"; and a
    # mention read from a label replaces one read from the heading ("Honorable Mention" under the heading "OCIC
    # Special Award", Venice 1996). What a heading adds after its dash ("Documentaries") stays.
    is_q = lambda t: bool(QUALIFIER.match(t))
    if parts and is_q(parts[-1][0]) and parts[-1][1] != 'heading':
        last = parts[-1]
        parts = [p for p in parts[:-1] if not (is_q(p[0]) or (last[1] == 'line' and p[1] == 'label'))] + [last]
    return ' – '.join([section] + [t for t, _ in parts])


def unread_entries(body, read=(), titles=()):
    """The entries of a prize section that the prize reader made no row of: (kind, the line). 'person': the line
    links someone or something and no film (a prize to a person or a body: held back for the rows of scope person,
    never written with an empty film); 'film not read': the line names a film in italics and the reader made no
    row of it (a way of writing the line it does not know: to be looked at); 'no film read': anything else with
    text (a name or a title in plain text). read, titles: the detail and the title of every row the reader made
    of the section; a line is read when a row has its text, or part of it (a line the reader parts in two), and
    every title the line has in italics is a row's. A bullet that only heads the bullets below it is not an entry."""
    out = []
    lines = [ln for ln in clean(body).split('\n') if re.match(r'\s*\*', ln)]
    depth = lambda ln: len(re.match(r'\s*(\*+)', ln).group(1))
    for i, ln in enumerate(lines):
        content = re.match(r'\s*\*+\s*(.*)$', ln).group(1)
        text = plain(content)[:300]
        # the titles the line has in italics: after its label, and not an original title in brackets, a name after
        # "by" or a second italic run after the title
        said0 = templates_to_text(split_colon(content)[1]).replace("'''", '')
        italic = [plain(x.group(1)) for x in re.finditer(r"(?<!')''(?!')((?:[^'\n]|'(?!'))+)''(?!')", said0)
                  if not re.search(r"(?:\(|\bby|'')\s*$", said0[:x.start()])]
        if (text in read or any(len(d) > 5 and d in text for d in read)) and all(any(t in x for t in titles) for x in italic):
            continue
        head, rest = split_colon(content)
        said = plain(rest if head is not None else content)
        heads_others = i + 1 < len(lines) and depth(lines[i + 1]) > depth(ln)
        if not said or (heads_others and (head is None or not said)):
            continue
        if re.fullmatch(r'(?i)(not awarded|no award|none|n/a|not assigned)\W*', said):
            continue
        named = film_in(content)[1] or re.search(r"\{\{lang\|[^|{}]+\|", content)
        if named and heads_others:
            continue  # (a film that heads deeper bullets and gave no row: the reader's label line, "* ''Prize''")
        out.append(('film not read' if named else 'person' if people_in(rest if head is not None else content) else 'no film read',
                    plain(content)[:300]))
    return out


# ---------- the sections the readers above leave out ----------
# data/sections.csv says what each heading the main rules reject is: a scope and the section's one name across years,
# or "not data" (presenters, jurors, statistics, references, market events), so that nothing is left out unseen.
# Who runs a section decides its scope, and that comes from this file, never from the Wikipedia heading alone.
NOT_DATA = 'not data'
SECTION_COLS = ('award', 'pattern', 'from_year', 'to_year', 'scope', 'section', 'category_prefix', 'awarded_by',
                'awarded_by_source', 'on_own_list', 'split_with_main', 'note', 'row_note')
SECTION_RULES = {}  # award -> the lines of data/sections.csv for it, in the file's order; filled on first use


def section_rules():
    if SECTION_RULES:
        return SECTION_RULES
    fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'sections.csv')
    SECTION_RULES['*'] = []
    if not os.path.exists(fn):
        return SECTION_RULES
    with open(fn, encoding='utf-8', newline='') as f:
        for n, m in enumerate(csv.DictReader(f), 2):
            where = f'data/sections.csv line {n}'
            if m.get('scope') not in SCOPES + (NOT_DATA,):
                sys.exit(f'{where}: scope {m.get("scope")!r} is not one of {", ".join(SCOPES)} or "{NOT_DATA}"')
            # main: a heading the rules leave out whose rows are in main all the same, by another route (an additions file)
            if (m['scope'] in (NOT_DATA, 'main')) != (not m['section']):
                sys.exit(f'{where}: a scope needs a section name; "{NOT_DATA}" and main take none')
            try:
                m['re'] = re.compile(m['pattern'], re.I)
            except re.error as e:
                sys.exit(f'{where}: pattern {m["pattern"]!r}: {e}')
            m['from'], m['to'] = int(m['from_year'] or 0), int(m['to_year'] or 9999)
            m['line'] = n
            if m['pattern']:  # a line without a pattern matches no heading: it is there for the lookup on award + section
                SECTION_RULES.setdefault(m['award'], []).append(m)
    return SECTION_RULES


def scope_of(award, year, heading_path):
    """What a section the main rules leave out is, from data/sections.csv: (scope, section, the file's line).
    scope is one of SCOPES, or 'not data', or '' when no line matches (unmapped: logged, never guessed).
    A line matches when its pattern (a regular expression, case ignored) is found in the heading path joined with
    ' > ' and the year is within from_year..to_year (blank = open). The first matching line of the award wins, so the
    file's order is the precedence: the jurors, references and other 'not data' headings first, then person,
    independent, parallel, television and podcast, shorts, classics, sidebar, and within one scope the specific
    heading before the general one. A pattern that must hold for the last heading only ends in $."""
    joined = ' > '.join(heading_path)
    for m in section_rules().get(award, ()):
        if m['from'] <= int(year) <= m['to'] and m['re'].search(joined):
            return m['scope'], m['section'], m
    return '', '', None


def entries_estimate(body):
    """Roughly how many entries a section that is not read holds: its list lines, and its table rows that are not
    headers and hold no list. An estimate for the skipped-sections file, nothing else."""
    b = clean(body)
    n = sum(1 for ln in b.split('\n') if ln.lstrip().startswith('*'))
    for ch in re.split(r'\n\s*\|-[^\n]*', b)[1:]:
        lines = [ln.strip() for ln in ch.split('|}')[0].split('\n') if ln.strip()]
        if any(ln.startswith('|') for ln in lines) and not any(ln.startswith('*') for ln in lines):
            n += 1
    if not n:  # no list and no table: lines that open with a name or a title ('''[[Bing Crosby]]''', one to a line)
        n = sum(1 for ln in b.split('\n') if re.match(r"\s*(?:'{2,5}\s*)?\[\[", ln))
    return n


def write_skipped_sections(fn, skipped, log):
    """<OUT>-skipped-sections.csv: every section, in-table sub-section and "(short)" row the main rules left out, with
    what data/sections.csv makes of it, and in rows_read the rows a built scope read from it (0 where the scope
    is not built or not asked for)."""
    out = []
    for s in skipped:
        scope, section, m = scope_of(s['award'], s['year'], s['path'])
        kind = 'unmapped' if not scope else NOT_DATA if scope == NOT_DATA else 'scope'
        reason = 'left out by ' + s['by']
        if m:
            reason += f"; data/sections.csv line {m['line']}: {m['pattern']}"
        out.append({'award': s['award'], 'year': s['year'], 'page': s['page'], 'heading_path': ' > '.join(s['path']), 'entries': s['entries'],
                    'classification': kind, 'scope': scope if kind == 'scope' else '', 'section': section, 'reason': reason,
                    'rows_read': s.get('rows', 0)})
    with open(fn, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['award', 'year', 'page', 'heading_path', 'entries', 'classification', 'scope', 'section', 'reason', 'rows_read'])
        w.writeheader()
        w.writerows(out)
    for award in sorted({r['award'] for r in out}):
        c, e = collections.Counter(), collections.Counter()
        for r in out:
            if r['award'] == award:
                k = r['scope'] or r['classification']
                c[k] += 1
                e[k] += r['entries']
        log(f'sections left out, {award}: ' + ', '.join(f'{k} {c[k]} ({e[k]} entries)' for k in list(SCOPES) + [NOT_DATA, 'unmapped'] if c[k]))
    used = {r['reason'].split('line ')[1].split(':')[0] for r in out if 'sections.csv line' in r['reason']} | PRIZE_LINES_USED
    idle = [f"{m['line']} ({m['award']}: {m['pattern']})" for ms in section_rules().values() for m in ms if str(m['line']) not in used]
    if idle:
        log(f'data/sections.csv: {len(idle)} lines matched no heading: {"; ".join(idle[:60])}')
    return out


# ---------- classics and parallel sections: line-ups read by column ----------
# The line-ups of the sections outside main (a festival's classics and retrospectives; the sections another body runs
# beside it) are written in more ways than the reader of the official selection knows: tables whose title, original
# title, director and country sit in columns that move (a year first, a restorer last), cells that span rows (one
# director over five films) or both title columns, headers inside the table, lists with a bold line between their
# parts, lists under a person's name. They are read by position here: the header row says what a column is.
SHORTS_HEAD = re.compile(r"\bshorts?\b|short[- ]films?|courts? m[ée]trages?|sic@sic|women.s tales", re.I)
SHORT_MARK = re.compile(r'\((?:[^()]*\bshorts?(?: films?)?|[^()]*short film|court[- ]m[ée]trage)\)', re.I)
TV_MARK = re.compile(r'\((?:TV|television)[^()]*series[^()]*\)', re.I)
# a running time under an hour beside a title (the pages give one for the short and medium-length films of a list
# and none for its features: Directors' Fortnight 2001), and a part of an anthology film shown on its own
# ("(segment: L'avventura di un soldato)"): short films too, left out with the others
RUNNING_TIME = re.compile(r'\((\d{1,3})\s*min(?:utes)?\.?\)', re.I)
SEGMENT_MARK = re.compile(r'\(segment\b[^()]*\)', re.I)


def marked_short(said):
    m = RUNNING_TIME.search(said)
    return bool(SHORT_MARK.search(said) or SEGMENT_MARK.search(said) or (m and int(m.group(1)) < 60))


def short_note(said, sub=''):
    """The sentence a row's note carries when the page marks the film as a short or gives it a running time under an
    hour. Such a film is a row of the section that showed it (18 Dec 2026): what a section shows is what the file
    records, whatever its length, and the note says what the page says so that a reader can draw their own line."""
    m, seg = RUNNING_TIME.search(said), SEGMENT_MARK.search(said)
    if seg:
        return (f'The page lists a part of an anthology film shown on its own: "{seg.group(0).strip("()")}". The row is the part that was '
                'shown; IDs, where the row has any, are those of the whole film.')
    if m and int(m.group(1)) < 60:
        return (f'Short or medium-length film: the page gives a running time of {int(m.group(1))} minutes. It is a row of the section that '
                'showed it; this file draws no line between short and feature films inside a section.')
    if SHORT_MARK.search(said):
        return 'The page marks this entry as a short film. It is a row of the section that showed it, like the features beside it.'
    if sub:
        return (f'Listed under the heading "{sub}" inside the section: a short film. It is a row of the section that showed it, like the '
                'features beside it.')
    return ''
# what a page writes after a title that is not part of it: the film's year, the prize it may compete for (Caméra
# d'Or, Queer Palm, L'Œil d'or), opening and closing films, short, documentary, a running time
TITLE_MARK = re.compile(r"\s*\((?:(?:18[89]\d|19\d\d|20\d\d)(?:[ ,][^()]*)?|CdO|QP|[ŒO]E?dO|[^()]*\b(?:opening|closing)\b[^()]*|"
                        r"[^()]*\bshorts?(?: films?)?|doc\.?|documentary|\d+\s*min\.?[^()]*)\)\s*$", re.I)
ILL = re.compile(r"\{\{\s*(?:ill|interlanguage link(?: multi)?)\s*\|([^|{}]+)((?:\|[^{}]*)?)\}\}", re.I)


def _ill_text(m):
    lt = re.search(r'\|\s*lt\s*=\s*([^|{}]+)', m.group(2))
    return lt.group(1).strip() if lt else re.sub(r'\s*\([^()]*\)\s*$', '', m.group(1).strip())


def lineup_text(t):
    """A cell or a list line with the templates that wrap a title or a name taken off: a film with no English
    article ({{ill|Chapeau Claque|de|...}}: its shown name, and no link), a language wrapper, a sort key."""
    t = ILL.sub(_ill_text, t)
    t = re.sub(r"\{\{\s*sort\s*\|[^|{}]*\|((?:\[\[[^\]]*\]\]|[^{}])*)\}\}", r'\1', t, flags=re.I)
    t = re.sub(r"\{\{\s*lang(?:-[a-z]+)?\s*\|[^|{}\[\]]*\|((?:\[\[[^\]]*\]\]|[^|{}])*)(?:\|[^{}]*)?\}\}", r'\1', t, flags=re.I)
    t = re.sub(r"\{\{\s*(?:efn|refn|sfn)[^{}]*\}\}", '', t, flags=re.I)
    return t.replace("{{'}}", "'")


def _split_cells(line, sep):
    """line parted at sep ("||" or "!!") where it is not inside a link or a template."""
    out, depth, i, cur = [], 0, 0, ''
    while i < len(line):
        two = line[i:i + 2]
        if two in ('[[', '{{'):
            depth += 1; cur += two; i += 2; continue
        if two in (']]', '}}'):
            depth -= 1; cur += two; i += 2; continue
        if two == sep and depth <= 0:
            out.append(cur); cur = ''; i += 2; continue
        cur += line[i]; i += 1
    return out + [cur]


def _cell_attr(c):
    """(attributes, content) of a cell: 'colspan="2" | title'."""
    depth = 0
    for i, ch in enumerate(c):
        two = c[i:i + 2]
        if two in ('[[', '{{'):
            depth += 1
        elif two in (']]', '}}'):
            depth -= 1
        elif ch == '|' and depth <= 0:
            if re.search(r'(?:rowspan|colspan|style|scope|align|class|width|data-[a-z-]+)\s*=', c[:i], re.I):
                return c[:i], c[i + 1:]
            break
    return '', c


def table_grid(t):
    """The rows of one wikitable, each a list of cells in column order with the cells that span rows repeated on
    the rows they cover: (kind 'h' or 'd', wikitext, columns spanned, taken from a row above)."""
    rows, pending = [], {}
    for ch in re.split(r'\n\s*\|-[^\n]*', t):
        ch = ch.split('\n|}')[0]
        cells = []
        for ln in ch.split('\n'):
            x = ln.strip()
            if not x or x.startswith(('{|', '|+', '|}')):
                continue
            if x.startswith('!'):
                cells += [('h',) + _cell_attr(c2) for c in _split_cells(x[1:], '!!') for c2 in _split_cells(c, '||')]
            elif x.startswith('|'):
                cells += [('d',) + _cell_attr(c) for c in _split_cells(x[1:], '||')]
            elif cells:
                cells[-1] = cells[-1][:2] + (cells[-1][2] + '\n' + x,)
        if not cells:
            continue
        row, col, later, it = [], 0, {}, iter(cells)
        cur = next(it, None)
        while cur is not None or col in pending:
            if col in pending:
                left, cell = pending[col]
                row.append(cell[:3] + (True,))
                if left > 1:
                    later[col] = (left - 1, cell)
                col += cell[2]
                continue
            kind, attr, txt = cur
            m = re.search(r'colspan\s*=\s*"?(\d+)', attr, re.I)
            span = int(m.group(1)) if m else 1
            m = re.search(r'rowspan\s*=\s*"?(\d+)', attr, re.I)
            down = int(m.group(1)) if m else 1
            cell = (kind, txt.strip(), span)
            row.append(cell + (False,))
            if down > 1:
                later[col] = (down - 1, cell)
            col += span
            cur = next(it, None)
        for c, (left, cell) in sorted(pending.items()):
            if c >= col:  # a spanning cell in the last columns
                row.append(cell[:3] + (True,))
                if left > 1:
                    later[c] = (left - 1, cell)
        pending = later
        rows.append(row)
    return rows


def title_cell(c):
    """What a title cell, or the part of a list line before "by", says: (link target or None, title, what stands
    beside the title as plain text, the film's year when the cell gives one). The title is the first run in italics
    (bold taken off: a winner is written bold), or the cell's text without the marks pages put after a title. A link
    to a section of another article (a director's article, the film a segment is part of) is not the film's."""
    c = lineup_text(c)
    c = re.sub(r'\s*<small>\s*(\([^<]*\))\s*:\s*</small>\s*', r': <small>\1</small> ', c, flags=re.I)  # a mark between a title and its second part
    small = re.findall(r'<small>(.*?)</small>', c, re.S | re.I) + re.findall(r'\{\{\s*small\s*\|([^{}]*)\}\}', c, re.I)
    c = re.sub(r'<small>.*?</small>|\{\{\s*small\s*\|[^{}]*\}\}|<br\s*/?>', ' ', c, flags=re.S | re.I)
    c = c.replace("'''", '')
    c = re.sub(r"\[\[([^\]|]+)\|''([^\]]+?)''\]\]", r"''[[\1|\2]]''", c)  # [[Pusher (1996 film)|''Pusher'']]
    m = re.search(r"''(.+?)''(?!')", c, re.S)
    if m:
        inner, beside = m.group(1), c[:m.start()] + ' ' + c[m.end():]
    else:
        inner, beside = c, ''
    lk = None
    for x in LINK.finditer(inner if LINK.search(inner) else c):
        if not re.match(r'(?i)\s*(file|image|category):', x.group(1)):
            lk = x
            break
    title, orig = plain(inner), ''
    if m and lk:
        # the original title inside the italics, in brackets after the linked title, or the other way round:
        # ''[[Alone or with Others]] (Seul ou avec d'autres)'', ''Sziget a szárazföldön ([[The Lady from Constantinople]])''
        shown = plain(lk.group(0))
        x = re.fullmatch(re.escape(shown) + r'\s*\((.+)\)', title) or re.fullmatch(r'(.+?)\s*\(' + re.escape(shown) + r'\)', title)
        if x and not TITLE_MARK.search(title):
            title, orig = shown, x.group(1).strip()
    while TITLE_MARK.search(title) and title[:TITLE_MARK.search(title).start()].strip():
        mk = TITLE_MARK.search(title)
        beside = title[mk.start():] + ' ' + beside
        title = title[:mk.start()].strip()
    target = None
    if lk and '#' not in lk.group(1):
        target = lk.group(1).strip()
        if target in WRONG_REDIRECTS or SCORE_PAGE.search(target):
            target = None
    beside = ' '.join(plain(x) for x in [beside] + [f'({plain(x).strip("()")})' for x in small] if plain(x))
    y = re.search(r'\((?:[^()\d]*\b)?((?:18|19|20)\d\d)\b', beside)
    return target, title, beside, y.group(1) if y else '', orig


def _role(h):
    h = h.lower()
    if 'year' in h:
        return 'year'
    if 'director' in h:
        return 'dir'
    if 'countr' in h or h.startswith('production') or 'nation' in h:
        return 'country'
    if 'original' in h or 'italian title' in h:
        return 'orig'
    if 'title' in h or h in ('film', 'films'):
        return 'title'
    return 'other'


def lineup_entries(body):
    """The entries of a line-up section, in the page's order. Each: title, link (or None), orig (the original title,
    when the page gives one), people (the links of the director cell, or of what follows "by"), year (the film's,
    when given), beside (what the page writes after the title), sub (the header inside the table, the bold line
    or the person's name the entry stands under), intro (the sentence before its table), cells (the row as plain
    text). And the lines that look like entries and were not read: ('unread', text)."""
    out = []
    b = clean(body)
    b = re.sub(r'\[\[(?:File|Image):(?:[^\[\]]|\[\[[^\]]*\]\])*\]\]', '', b, flags=re.I)
    pos, sub, intro = 0, '', ''
    parts = []
    for m in re.finditer(r'\{\|.*?\n\|\}', b, re.S):
        parts += [('text', b[pos:m.start()]), ('table', m.group(0))]
        pos = m.end()
    parts.append(('text', b[pos:]))
    for kind, t in parts:
        if kind == 'table':
            cols, sub = None, ''
            for row in table_grid(t):
                if all(c[0] == 'h' for c in row):
                    if len(row) == 1 or (len(row) <= 2 and row[0][2] >= 3):
                        sub = plain(lineup_text(row[0][1])).replace(']]', '').strip(" '")
                        continue
                    cols = [r for c in row for r in [_role(plain(c[1]))] * c[2]]
                    continue
                if len(row) == 1 and row[0][2] >= 3:
                    if "'''" in row[0][1] and not LINK.search(row[0][1]):
                        sub = plain(row[0][1])
                        continue
                vals = [(c[1], i) for i, c in enumerate(row) for _ in range(c[2])]
                roles = cols if cols and len(cols) >= len(vals) else ['title', 'orig', 'dir', 'country', 'other', 'other', 'other']
                got = {}
                for (txt, i), role in zip(vals, roles):
                    got.setdefault(role, (txt, i))
                tc, oc = got.get('title'), got.get('orig')
                if tc and oc and tc[1] == oc[1]:
                    oc = None  # one cell over both title columns: the film has one title
                if (tc is None or not plain(lineup_text(tc[0]))) and oc:
                    tc, oc = oc, None
                if tc is None or not plain(lineup_text(tc[0])):
                    if any(plain(x) for x, _ in vals):
                        out.append(('unread', plain(' | '.join(x for x, _ in vals))[:300]))
                    continue
                link, title, beside, year, orig = title_cell(tc[0])
                if oc:
                    link2, orig, beside2, year2, _ = title_cell(oc[0])
                    link, year = link or link2, year or year2
                    beside = ' '.join(x for x in (beside, beside2) if x)
                if 'year' in got and re.search(r'(?:18|19|20)\d\d', plain(got['year'][0])):
                    year = re.search(r'(?:18|19|20)\d\d', plain(got['year'][0])).group(0)
                if not title:
                    out.append(('unread', plain(' | '.join(x for x, _ in vals))[:300]))
                    continue
                d = lineup_text(got['dir'][0]) if 'dir' in got else ''
                seen, cells = set(), []
                for txt, i in vals:
                    if i not in seen and i not in (tc[1], oc[1] if oc else -1):
                        cells.append(plain(lineup_text(txt)))
                    seen.add(i)
                out.append({'title': title, 'link': link, 'orig': orig if norm_title(orig) != norm_title(title) else '',
                            'people': people_in(d), 'year': year, 'beside': beside, 'sub': sub, 'intro': intro, 'cells': cells,
                            'by': plain(d)})
            intro, sub = '', ''
            continue
        lines = t.split('\n')
        depth = lambda ln: len(re.match(r'\s*[:;]*\s*(\*+)', ln).group(1))
        is_bullet = lambda ln: bool(re.match(r'\s*[:;]*\s*\*', ln))
        over = ''  # a first-level bullet that names no film and heads deeper bullets (a person, an evening)
        for i, ln in enumerate(lines):
            x = ln.strip()
            if not x or x.startswith(('{{', '}}', '<', '__')):
                continue
            m = re.fullmatch(r"[:;]*\s*'''(.+?)'''\s*:?", x) or re.fullmatch(r";\s*([^'{}\[\]]{3,80})", x)
            if m and plain(m.group(1)):
                sub, over = plain(m.group(1)), ''
                continue
            if not is_bullet(x):
                if len(plain(x)) > 20:
                    intro = plain(x)
                continue
            dpt = depth(x)
            content = lineup_text(re.sub(r'^\s*[:;]*\s*\*+\s*', '', x))
            nxt = next((l2 for l2 in lines[i + 1:] if l2.strip()), '')
            heads = is_bullet(nxt) and depth(nxt) > dpt
            if dpt == 1:
                over = ''
            bym = re.search(r"\s+by\s+|,\s*directed by\s+", LINK.sub(lambda q: 'x' * len(q.group(0)), content))
            first, rest = (content[:bym.start()], content[bym.end():]) if bym else (content, '')
            italic = re.search(r"''.+?''", first)
            if not italic and not (bym and plain(first)):
                if heads and plain(content):
                    over = plain(content)
                elif plain(content):
                    out.append(('unread', plain(content)[:300]))
                continue
            link, title, beside, year, orig = title_cell(first)
            if not title:
                out.append(('unread', plain(content)[:300]))
                continue
            mo = re.search(r"\(\s*''(.+?)''\s*\)", first[italic.end():] if italic else '')
            if mo:
                orig = plain(mo.group(1))
            out.append({'title': title, 'link': link, 'orig': orig, 'people': people_in(rest) if bym else [], 'year': year,
                        'beside': beside, 'sub': ' – '.join(x for x in (sub, over) if x), 'intro': '', 'cells': None,
                        'line': plain(content)[:300], 'by': plain(rest) if bym else ''})
    return out




# Where the pages file other juries' prizes under a parallel section's heading beside the section's own (the Venice
# pages: FEDIC, Fedeora, Lanterna Magica and the like under "Venice Days" and the Critics' Week), a prize is read as
# the section's only when data/sections.csv has a line for it.
PRIZES_LISTED = {('Venice', 'parallel')}
# A prize line under a section's heading that is an honour to a person: among the rows of scope person already
PERSON_PRIZE_HERE = re.compile(r"carrosse d.or|golden coach", re.I)
# Tables a page puts in a classics section that the festival's own list files elsewhere:
# (award, year, section) -> (what the sentence before the table says, the name it takes in the skipped-sections file, why)
LINEUP_ELSEWHERE = {
    # Berlin 1982: the page lists 15 East German children's films under "Retrospective and Homage"; the Berlinale's
    # programme archive has all 15 in the Kinderfilmfest of that year and none in the Retrospective
    ('Berlin', 1982, 'Retrospective'): (r"children.s films", "East German Children's Films",
                                        "the Berlinale's own archive, which has them under Kinderfilmfest, not the Retrospective: a sidebar programme, not built yet"),
}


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
    if max_venice:  # editions outside the official count: the wartime ones, later declared void, and 1946
        for page in ('8th Venice International Film Festival (void)', '9th Venice International Film Festival (void)',
                     '10th Venice International Film Festival (void)', '7th Venice International Film Festival (1946)'):
            yield 'Venice', page, None
    for n in range(1, max_berlin + 1):
        yield 'Berlin', f'{ordinal(n)} Berlin International Film Festival', 1950 + n


def parse_page(award, text, skipped=None, year=None, held=None):
    """The rows of a page: the main rows, and the rows of the other scopes that are built (ENABLED) from the sections
    the main rules leave out. skipped, when given, receives every section, in-table sub-section and "(short)" row
    those rules leave out (path, the rule that left it out, an estimate of its entries, the rows read from it for
    another scope); the Oscars' are not kept. year: the year held, which data/sections.csv needs to say what a
    section is (without it nothing outside main is read). held, when given, receives the entries of a section read
    for another scope that did not become a row (an award to a person with no film, a line no film was read from)."""
    rows = []
    series = []  # rows of scope television read from under a "Series" header inside a main table, added at the end
    done = [0]

    def left_out(path, by, body=None, entries=None, also=True):
        rec = {'path': list(path), 'by': by, 'entries': entries_estimate(body) if entries is None else entries, 'rows': 0}
        if skipped is not None and award != 'Oscars':
            skipped.append(rec)
        if also and body is not None:
            independent(path, body, rec)
            globes_other(path, body, rec)
            festival_series(path, body, rec)
            own_sections(path, body, rec)
        return rec

    def selection(body, path):
        # parse_cannes_selection, and a count of what it left out inside the section: by an in-table header, or marked "(short)"
        n_sub, n_short, n_rows = len(SKIPPED_SUB), len(SKIPPED_SHORT), len(SKIPPED_SUB_ROWS)
        n_srows = len(SKIPPED_SHORT_ROWS)
        out = parse_cannes_selection(body, path)
        for head, n in collections.Counter(x[1] for x in SKIPPED_SUB[n_sub:]).items():
            rec = left_out(list(path) + [head], 'EXC_SUBSECTION (a header inside the table)', entries=n)
            # a "Series" header inside the table of one of the festival's own sections: the series under it are rows
            # of scope television when data/sections.csv says so and that scope is built. The main rows of the table
            # are what they were: these rows were left out of them before and still are.
            sc, section, _ = scope_of(award, year, list(path) + [head]) if year is not None else ('', '', None)
            if sc == 'television' and sc in ENABLED:
                for p, h, r in SKIPPED_SUB_ROWS[n_rows:]:
                    if h == head:
                        series.append(dict(r, section=' > '.join(list(p) + [h]), scope=sc, scope_section=section,
                                           category=section, category_label=h))
                        rec['rows'] += 1
            # a "Short films" header inside a main table (Venice's Orizzonti, Out of Competition): the films under it
            # are rows of scope shorts (or sidebar) when data/sections.csv says so and that scope is built (18 Dec 2026)
            if sc in ('shorts', 'sidebar') and sc in ENABLED:
                for p, h, r in SKIPPED_SUB_ROWS[n_rows:]:
                    if h == head:
                        series.append(dict(r, section=' > '.join(list(p) + [h]), scope=sc, scope_section=section,
                                           category=section, category_label=h, lineup=True))
                        rec['rows'] += 1
        if len(SKIPPED_SHORT) > n_short:
            rec = left_out(list(path) + ['(short)'], 'the "(short)" mark on the row', entries=len(SKIPPED_SHORT) - n_short)
            sc, section, _ = scope_of(award, year, list(path) + ['(short)']) if year is not None else ('', '', None)
            if sc in ('shorts', 'sidebar') and sc in ENABLED:
                for p, r in SKIPPED_SHORT_ROWS[n_srows:]:
                    series.append(dict(r, section=' > '.join(list(p) + ['(short)']), scope=sc, scope_section=section,
                                       category=section, category_label=p[-1], lineup=True))
                    rec['rows'] += 1
        return out

    def stamp():
        # The scope goes on the row here, at parse time, and is never worked out again from the category's name. It
        # is the scope the row's section was read under (PARSING), which is also what kept the section's category
        # links out of the main table: a row cannot be of another scope while its section wrote to CATEGORY_LINKS.
        for r in rows[done[0]:]:
            if r.get('scope', PARSING[0]) != PARSING[0]:
                sys.exit(f"{award}: a row of scope {r['scope']!r} in a section read as {PARSING[0]!r} (set PARSING[0] "
                         f"before reading the section): {r.get('section')} | {r.get('title')}")
            r['scope'] = PARSING[0]
            r.setdefault('scope_section', '')
        done[0] = len(rows)

    def globes_other(path, body, rec):
        # Scopes television and podcast at the Golden Globes (17 Dec 2026): the sections data/sections.csv gives to
        # them, read with the reader of the film categories. PARSING says so while they are read, which keeps their
        # category links out of the table that names the film categories.
        if award != 'Golden Globes' or year is None:
            return
        sc, section, _ = scope_of(award, year, path)
        if sc not in ('television', 'podcast') or sc not in ENABLED:
            return
        stamp()
        PARSING[0] = sc
        b = globes_tv_body(body, year) if sc == 'television' else globes_unlink_networks(body)
        got = parse_ag(b, path, award)
        # A page links a programme at its first mention and writes it in plain italics after that (The Sopranos in the
        # series category, then unlinked in the acting ones; most pages of 2003-2011). An unlinked title takes the link
        # the same section of the same page gives to exactly that title, when it gives one only. This is the page's own
        # way of writing, read as such; it is not a match by title: nothing is taken from the film rows, from another
        # page or another year.
        linked = {}
        for r in got:
            if r['link']:
                linked.setdefault(r['title'], set()).add(r['link'])
        for r in got:
            if not r['link'] and len(linked.get(r['title'], ())) == 1:
                r['link'] = next(iter(linked[r['title']]))
        for r in got:
            r['section'] = ' > '.join(path)
            r['scope'] = sc
            r['scope_section'] = section
            rows.append(r)
        stamp()
        PARSING[0] = 'main'
        rec['rows'] += len(got)
        if held is not None:
            # an entry of a television category that names a person and no programme (Best TV Star: Bob Newhart, 1962)
            # is no row here, since a row of this scope names a work: it waits in the held-back file
            for ln in clean(b).split('\n'):
                m = re.match(r"^\s*\*+\s*('*\s*\[\[.*)$", ln)
                if m and not film_in(m.group(1))[1]:
                    held.append({'path': list(path), 'scope': sc, 'section': section, 'kind': 'person', 'entry': plain(m.group(1))})

    def festival_series(path, body, rec):
        # Scope television at the festivals: a strand of the festival's own for series or television films (Venezia
        # TV, 1984-1986; Berlinale Series), line-up and prize, from the sections data/sections.csv gives to that scope.
        # A line-up row takes the section's name as its category; a prize the heading's, with the label of a prize
        # nested under it ("Berlinale Series Award – Jury Special Mention").
        if award not in ('Cannes', 'Venice', 'Berlin') or year is None or 'television' not in ENABLED:
            return
        sc, section, _ = scope_of(award, year, path)
        if sc != 'television':
            return
        stamp()
        PARSING[0] = sc
        n_sub, n_short, n_rows, n_srows = len(SKIPPED_SUB), len(SKIPPED_SHORT), len(SKIPPED_SUB_ROWS), len(SKIPPED_SHORT_ROWS)
        prize = bool(re.search(r'award|prize', path[-1], re.I))
        got = parse_cannes_awards(body, path, grouped=True) if prize else parse_cannes_selection(body, path)
        del SKIPPED_SUB[n_sub:], SKIPPED_SHORT[n_short:], SKIPPED_SUB_ROWS[n_rows:], SKIPPED_SHORT_ROWS[n_srows:]  # (those lists are the main sections')
        for r in got:
            label = r['category']
            r['category_label'] = label
            if prize:
                r['category'] = path[-1] if norm_title(label) in (norm_title(path[-1]), '') else f'{path[-1]} – {label}'
            else:
                r['category'] = section
            r['section'] = ' > '.join(path)
            r['scope'] = sc
            r['scope_section'] = section
            rows.append(r)
        stamp()
        PARSING[0] = 'main'
        rec['rows'] += len(got)

    def own_sections(path, body, rec):
        # Scopes classics and parallel (17 Dec 2026): a festival's classics, retrospectives and homages, and the
        # sections another body runs beside it, line-up and prizes, from the sections data/sections.csv gives to
        # those scopes. A line-up row takes the section's name as its category and is one film shown; a prize row
        # "<section> – <prize>". Left out and counted in the skipped-sections file: (none now: since 18 Dec 2026 the short-film programmes of
        # parallel sections are rows of their own, "<section> – Short films").
        if award not in ('Cannes', 'Venice', 'Berlin') or year is None:
            return
        sc, section, m = scope_of(award, year, path)
        if sc not in ('classics', 'parallel', 'sidebar', 'shorts') or sc not in ENABLED:
            return
        if any(re.search(r'award|prize|palmar', p, re.I) for p in path):
            return section_prizes(path, body, rec, sc, section, m)
        # a heading under the section's own ("Features", "ACID Trip #1 – Serbia") names a part of it
        child = path[-1] if len(path) > 1 and scope_of(award, year, path[:-1])[1] == section else ''
        elsewhere = LINEUP_ELSEWHERE.get((award, year, section))
        got, shorts, moved = [], collections.Counter(), 0
        for e in lineup_entries(body):
            if isinstance(e, tuple):
                if held is not None:
                    held.append({'path': list(path), 'scope': sc, 'section': section, 'kind': 'no film read', 'entry': e[1]})
                continue
            sub = ' – '.join(x for x in (child, e['sub']) if x)
            if child and e['sub'] and re.search(r'competition', child, re.I) and re.search(r'competition', e['sub'], re.I):
                sub = e['sub']  # "Out of Competition" inside the table under a heading "In competition": the table's word
            if elsewhere and re.search(elsewhere[0], e['intro'], re.I):
                moved += 1
                continue
            said = ' '.join([e['beside'], e.get('line', '')])
            shorts_part = bool(SHORTS_HEAD.search(sub) and not re.search(r'documentar', sub, re.I))
            # the short-film programme or competition of a section another body runs (Critics' Week, Directors'
            # Fortnight, SIC@SIC): a line-up of its own, scope parallel, category "<section> – Short films" (18 Dec
            # 2026). Everything else a section shows is a row of it, short or not
            category = f'{section} – Short films' if shorts_part and sc == 'parallel' else section
            is_short = (shorts_part or marked_short(said)) and sc != 'shorts'  # (in scope shorts every row is one)
            if e['cells'] is not None:
                detail = '| ' + ' || '.join([e['title']] + ([e['orig']] if e['orig'] else []) + [c for c in e['cells'] if c])
            else:
                detail = e['line']
            programme = e['intro'] if section in ('Retrospective', 'Homage') and re.search(
                r'retrospective|homage|tribute|dedicated|honou?r', e['intro'], re.I) and len(e['intro']) < 260 else ''
            beside = '' if e['cells'] is None else e['beside']  # (a list line has it already)
            extras = [x for x in (beside, sub, programme) if x]
            if extras:
                detail += ' [' + '; '.join(extras) + ']'
            r = {'category': category, 'category_label': path[-1], 'result': 'selected', 'link': e['link'], 'title': e['title'],
                 'detail': detail[:500], 'people': e['people'], 'section': ' > '.join(path), 'scope': sc, 'scope_section': section,
                 'lineup': True, 'by_text': e.get('by', '')}
            if is_short:
                r['short_note'] = short_note(said, sub if shorts_part else '')
            for (aw, yr, sect, listed, name), (new_title, item) in LINEUP_FIXES.items():
                if (aw, yr, sect, listed) == (award, year, section, e['title']) and name in detail:
                    r['link'] = None
                    if item:
                        r['add_fix'] = (item, new_title)
            text = ' '.join([e['title'], e['beside'], sub, e.get('line', '')] + (e['cells'] or []))
            if SERIES_MARK.search(text) or TV_MARK.search(text):
                # a series or some of its episodes shown in a film section: a row of that section and a film row,
                # because the programme showed it as a film (18 Dec 2026); the note says what the page says
                mk = SERIES_MARK.search(text) or TV_MARK.search(text)
                r['tv_made'] = mk.group(0)
            elif sub == 'Exhibition' or IMMERSIVE_LABEL.search(text) or section in IMMERSIVE_SECTIONS:
                r['work_type'] = 'immersive'
            got.append(r)
        for scope in dict.fromkeys(r['scope'] for r in got):
            stamp()
            PARSING[0] = scope
            rows.extend(r for r in got if r['scope'] == scope)
        stamp()
        PARSING[0] = 'main'
        rec['rows'] += len(got)
        for head, n in shorts.items():
            left_out(list(path) + [head], 'the short-film programme of a parallel section: read with the short-film line-ups', entries=n, also=False)
        if shorts:
            rec['entries'] = max(rec['entries'] - sum(shorts.values()), 0)
        if moved:
            left_out(list(path) + [elsewhere[1]], elsewhere[2], entries=moved, also=False)
            rec['entries'] = max(rec['entries'] - moved, 0)

    def section_prizes(path, body, rec, sc, section, m):
        # The prizes of a section of scope classics or parallel, read with the festivals' prize reader, one prize
        # (a first-level bullet with what is nested under it) at a time. Where the pages file other juries' prizes
        # under the section's heading as well (PRIZES_LISTED), a prize is the section's own only when
        # data/sections.csv has a line for it (heading > label); the others are counted and not read here.
        prefix = m['category_prefix'] or section
        blocks = [(list(path), [], section, m)]
        cur, under = blocks[0][1], False
        for ln in clean(body).split('\n'):
            b = re.fullmatch(r"\s*'''([^']+)'''\s*:?\s*", ln)
            if b and plain(b.group(1)):
                sib = list(path[:-1]) + [plain(b.group(1))]
                s2, sect2, m2 = scope_of(award, year, sib)
                if s2 == sc and sect2 != section:
                    # another section's prizes typed under this heading (Venice Days inside the Critics' Week's, Venice 2007)
                    cur, under = [], False
                    blocks.append((sib, cur, sect2, m2))
                else:
                    cur.append(f"* '''{plain(b.group(1))}''':")
                    under = True
                continue
            cur.append(re.sub(r'^(\s*)(\*+)', r'\1\2*', ln) if under else ln)
        n_read = 0
        for p, lines, sect, bm in blocks:
            pre = bm['category_prefix'] or sect
            groups = []
            for ln in outside_prize_lines('\n'.join(lines)).split('\n'):
                if re.match(r'\s*\*(?!\*)', ln):
                    groups.append([ln])
                elif groups and re.match(r'\s*\*\*', ln):
                    groups[-1].append(ln)
            got, other, other_labels = [], 0, []
            for g in groups:
                head, _ = split_colon(re.sub(r'^\s*\*\s*', '', g[0]))
                # the prize's name before the colon, bold or not ("France 4 Visionary Award: ..."), never a film in italics
                label = plain(head) if head is not None and 2 < len(plain(head)) < 90 and (
                    re.fullmatch(r"\s*'''.*'''\s*", head) or "''" not in head.replace("'''", '')) else ''
                label = re.sub(r'\s*presented by\b.*$', '', label)
                n_films = sum(1 for ln in g if film_in(ln)[1])
                if PERSON_PRIZE_HERE.search(label):
                    continue  # an honour to a person, among the rows of scope person
                # a partner's prize given inside the section (SACD, Europa Cinemas Label, Canal+…): scope independent,
                # its section the parallel one, when data/sections.csv has a line for it (heading > label) that says so;
                # whose prize it is comes from the organiser's own site (19 Dec 2026)
                m2 = scope_of(award, year, p + [label])[2] if label else None
                partner = (m2 is not None and m2 is not bm and m2['scope'] == 'independent' and m2['section'] == sect
                           and 'independent' in ENABLED)
                if (award, sc) in PRIZES_LISTED and not partner:
                    if not (m2 is not None and m2 is not bm and m2['scope'] == sc and m2['section'] == sect):
                        other += n_films
                        other_labels.append(label or '?')
                        continue
                r_scope = 'independent' if partner else sc
                if m2 is not None and m2 is not bm:
                    PRIZE_LINES_USED.add(str(m2['line']))  # for the log of idle lines in data/sections.csv
                text = '\n'.join(g)
                read = parse_cannes_awards(text, p, grouped=True)
                shown = re.sub(r"^(?:Venice )?(?:International )?Critics.? ?Week\s+(?=\S)", '', label, flags=re.I) if pre.endswith("Critics' Week") else label
                # the parts of one prize, each under a bold label of its own on a nested line ("Best Short", "Best Feature")
                parts = {plain(x.group(1)) for ln in g[1:] for x in [re.match(r"\s*\*\*+\s*'''([^']+)'''\s*:", ln)] if x}
                for r in read:
                    lab = r['category']
                    part = re.match(r'([^:]{2,45}):\s', r['detail'])
                    if label and norm_title(lab) == norm_title(label) and part and part.group(1).strip() in parts:
                        lab = f"{label} – {part.group(1).strip()}"
                    cat = independent_category(pre, shown, pre) if shown else pre + ' – Award'
                    if cat in (pre + ' – Award', pre + ' – Prize'):
                        cat = cat.replace(' – ', ' ')
                    if label and norm_title(lab) != norm_title(label):
                        nested = lab[len(label):].strip(' –-') if lab.startswith(label) else lab
                        if nested:
                            cat += independent_category('', nested, '')
                    cat = re.sub(r'\s+[-—]\s+', ' – ', cat)  # one dash between a prize and its part
                    r.update(category=cat, category_label=lab, section=' > '.join(p), scope=r_scope, scope_section=sect,
                             title=r['title'].replace(COLON_IN_TITLE, ':'), detail=r['detail'].replace(COLON_IN_TITLE, ':'))
                    if sect in IMMERSIVE_SECTIONS:
                        r['work_type'] = 'immersive'
                    if partner:
                        r['parallel_partner'] = True
                    if partner and m2.get('row_note'):
                        r['add_note'] = ' '.join(x for x in (r.get('add_note', ''), m2['row_note']) if x)
                got += read
                if held is not None:
                    for kind, line in unread_entries(text.replace(COLON_IN_TITLE, ':'), {r['detail'] for r in read}, {r['title'] for r in read}):
                        held.append({'path': p, 'scope': sc, 'section': sect, 'kind': kind, 'entry': line.replace(COLON_IN_TITLE, ':')})
            for scope in dict.fromkeys(r['scope'] for r in got):
                stamp()
                PARSING[0] = scope
                rows.extend(r for r in got if r['scope'] == scope)
            stamp()
            PARSING[0] = 'main'
            n_read += len(got)
            if other:
                left_out(p + ["(other juries' prizes)"], "prizes of other juries listed under the section's heading, with no line in data/sections.csv: not read here ("
                         + '; '.join(other_labels)[:300] + ')',
                         entries=other, also=False)
                rec['entries'] = max(rec['entries'] - other, 0)
        rec['rows'] += n_read

    def independent(path, body, rec):
        # Scope independent (17 Dec 2026): the prizes of outside juries and sponsors at the three festivals, read with
        # the festivals' own prize reader from the sections the main rules leave out. What a section is comes from
        # data/sections.csv (scope_of), never from the heading alone; a heading no line matches stays unread, unless
        # it holds several prizes each under its own label (a bold line, or a bullet's bold label), which are then
        # looked up one by one, heading path + label. The rows are appended after the section's main rows, if it has
        # any, are stamped; they carry their scope, and PARSING says so while they are read.
        if 'independent' not in ENABLED or year is None or award not in ('Cannes', 'Venice', 'Berlin'):
            return
        sc, section, _ = scope_of(award, year, path)
        if sc and sc != 'independent':
            return  # another scope's section, or not data: not read here, and its parts are its own
        if sc:
            # a bold line inside the section is either another prize, typed without a heading (Commission Supérieure
            # Technique inside the FIPRESCI section, Cannes 1969): then it is looked up as a heading beside this one;
            # or a part of this prize ("Feature film", "Documentary" in the Panorama Audience Award, Berlin 2024):
            # then it stays, as a label over its bullets
            own, blocks = [], []
            cur = own
            for ln in clean(body).split('\n'):
                m = re.fullmatch(r"\s*'''([^']+)'''\s*:?\s*", ln)
                if m and plain(m.group(1)):
                    sib = list(path[:-1]) + [plain(m.group(1))]
                    s2, sect2, _ = scope_of(award, year, sib)
                    if s2:
                        cur = []
                        blocks.append((sib, cur, s2, sect2))
                    else:
                        cur = own
                        own.append(f"* '''{plain(m.group(1))}''':")
                        cur = ('under', own)
                    continue
                if isinstance(cur, tuple):
                    own.append(re.sub(r'^(\s*)(\*+)', r'\1\2*', ln))
                else:
                    cur.append(ln)
            blocks = [(list(path), '\n'.join(own), sc, section)] + [(p, '\n'.join(b), s2, sect2) for p, b, s2, sect2 in blocks]
        else:
            blocks = [(list(path) + [label], sub) + scope_of(award, year, list(path) + [label])[:2] for label, sub in labelled_blocks(body)]
        for p, b, sc, section in blocks:
            if sc == 'main' and p != list(path):
                # a labelled part that is in main already, by another route: on a line of its own
                sub = left_out(p, 'a prize label inside the section', entries=entries_estimate(b), also=False)
                rec['entries'] = max(rec['entries'] - sub['entries'], 0)
            if sc != 'independent' or CANNES_JURY_ELSEWHERE.match(p[-1]):
                continue  # (the competition jury's prizes filed among the independent ones are main rows already)
            stamp()
            PARSING[0] = 'independent'
            b = outside_prize_lines(b)
            got = parse_cannes_awards(b, p, grouped=True)
            # the italics on the person instead of the film, or on both: ''[[Harmony Korine]]'' for [[Gummo]],
            # ''[[Hou Hsiao-hsien]]'' for ''[[A City of Sadness]]'' (Venice 1989, 1997, 1999). Which of the two is the film only Wikidata says: the row keeps the other link, and
            # the second pass takes it when the italic one turns out to be a person and this one a film
            swaps = {x.group(1).split('#')[0].strip(): (x.group(2).split('#')[0].strip(), plain(x.group(3) or x.group(2)))
                     for x in re.finditer(r"''\[\[([^\]|]+)(?:\|[^\]]*)?\]\]''\s+(?:for|by)\s+(?:'')?\[\[([^\]|]+)(?:\|([^\]]*))?\]\]", b)}
            for r in got:
                if r['link'] in swaps:
                    r['swap'] = swaps[r['link']]
                if IMMERSIVE_LABEL.search(r['category']) or IMMERSIVE_LABEL.search(r['detail'].split(':')[0] if ':' in r['detail'][:40] else ''):
                    r['work_type'] = 'immersive'  # a prize for a VR or XR work (Fanheart3's "XR Fan Experience", Venice 2019 on)
                label = r['category']
                r['category_label'] = label
                r['category'] = independent_category(section, label, p[-1], r['detail'], r['title'])
                own = re.match(r'([^:]{2,40}):\s', r['detail'])
                if own and QUALIFIER.match(own.group(1).strip()) and not QUALIFIER.match(label) and r['category'].endswith(
                        independent_category(section, own.group(1).strip(), p[-1]).split(' – ')[-1]):
                    r['category_label'] = own.group(1).strip()  # the line's own label took the place of the one above it
                r['section'] = ' > '.join(p)
                r['scope'] = 'independent'
                r['scope_section'] = section
                r['title'] = r['title'].replace(COLON_IN_TITLE, ':')
                r['detail'] = r['detail'].replace(COLON_IN_TITLE, ':')
                rows.append(r)
            stamp()
            PARSING[0] = 'main'
            sub = rec if p == list(path) else left_out(p, 'a prize label inside the section', entries=entries_estimate(b), also=False)
            if sub is not rec:
                rec['entries'] = max(rec['entries'] - sub['entries'], 0)
            sub['rows'] += len(got)
            if held is not None:
                for kind, line in unread_entries(b.replace(COLON_IN_TITLE, ':'), {r['detail'] for r in got},
                                                  {r['title'] for r in got} | {r['swap'][1] for r in got if r.get('swap')}):
                    held.append({'path': p, 'scope': 'independent', 'section': section, 'kind': kind, 'entry': line.replace(COLON_IN_TITLE, ':')})

    for sec in sections(text):
        stamp()
        # every section read below is a main section; a branch that reads a section of another scope sets PARSING[0]
        # first, and it lasts for that section only
        PARSING[0] = 'main'
        path = sec['path']
        if not path:
            continue
        if award in ('Oscars', 'Golden Globes', 'BAFTA'):
            if any(EXC_AG.search(p) for p in path) or not any(INC_AG.search(p) for p in path):
                left_out(path, 'EXC_AG' if any(EXC_AG.search(p) for p in path) else 'INC_AG (no award heading)', sec['body'])
                continue
            for r in parse_ag(sec['body'], path, award):
                r['section'] = ' > '.join(path)
                rows.append(r)
        elif award in ('Venice', 'Berlin'):
            joined = ' > '.join(path)
            # the Blue Angel Award (1993-2005) was the International Jury's (the Berlinale's awards archive); the pages of
            # 1997-2002 list it under Independent Awards
            blue = award == 'Berlin' and re.search(r'blue angel', path[-1], re.I)
            # Venice 1948-1952: the International Awards, the main jury's second prizes ("i tre secondi Premi Internazionali a
            # pari merito", the jury's verdict in Bianco e nero, 1952; the Biennale's archive), which the pages put under
            # Independent Awards; the ANICA, Cinecittà and ENIC cups beside them are trade bodies' and stay out
            blue = blue or (award == 'Venice' and re.fullmatch(r'International Awards?', path[-1].strip()))
            if INC_AW_VB.search(joined) and (blue or not EXC_AW_VB.search(joined)) and (len(path) == 1 or blue or OK_AW_VB.search(path[-1])):
                for r in parse_cannes_awards(sec['body'], path, grouped=True):
                    r['section'] = joined
                    rows.append(r)
            elif ((INC_SEL_VB.search(path[-1]) or (award == 'Venice' and re.search(r'official selections?$', path[0], re.I)))
                  and not any(EXC_SEL_VB.search(p) for p in path)):
                for r in selection(sec['body'], path):
                    r['section'] = joined
                    rows.append(r)
            else:
                left_out(path, ('EXC_AW_VB' if not blue and EXC_AW_VB.search(joined) else 'OK_AW_VB (not a heading of the main prizes)') if INC_AW_VB.search(joined)
                         else 'EXC_SEL_VB' if any(EXC_SEL_VB.search(p) for p in path) else 'INC_SEL_VB (no award or selection heading)', sec['body'])
        else:
            joined = ' > '.join(path)
            if INC_AW.search(joined) and not EXC_AW.search(joined) and not re.search(r'^jur', path[0], re.I):
                for r in parse_cannes_awards(sec['body'], path, grouped=True):
                    r['section'] = joined
                    rows.append(r)
            elif re.search(r'other awards|young cinema award', path[-1], re.I):
                # prizes the competition jury gave that the pages file among the independent awards: the festival's own
                # list has them, and so do the trade papers (Jet and the Pittsburgh Post-Gazette, 1961; Variety, 1963) and
                # TF1's broadcast of the 1979 prize list read for Françoise Sagan's jury (INA)
                kept = 0
                for r in parse_cannes_awards(sec['body'], path, grouped=True):
                    if CANNES_JURY_ELSEWHERE.match(r['category']):
                        r['section'] = joined
                        rows.append(r)
                        kept += 1
                rest = entries_estimate(sec['body']) - kept
                if rest > 0:
                    rec = left_out(path, 'EXC_AW (all but the competition jury\'s prizes filed here)', entries=rest, also=False)
                    independent(path, sec['body'], rec)
            elif INC_SEL.search(path[-1]) and not any(EXC_SEL.search(p) for p in path):
                for r in selection(sec['body'], path):
                    r['section'] = joined
                    rows.append(r)
            else:
                left_out(path, 'EXC_AW' if INC_AW.search(joined) else 'EXC_SEL' if any(EXC_SEL.search(p) for p in path)
                         else 'INC_SEL (no award or selection heading)', sec['body'])
    stamp()
    PARSING[0] = 'main'
    rows += series  # (stamped already: each carries its scope and is no row of a main section)
    if award in ('Cannes', 'Venice', 'Berlin'):
        for r in rows:
            if r['scope'] != 'main':
                continue  # the 1946 names and the "Short Film" prefix are rules for the main prizes
            if award == 'Cannes' and r['category'] == 'Official awards' and r['title'] in CANNES_1946:
                r['category'], r['category_label'] = CANNES_1946[r['title']]
            r['category'] = short_category(r)
    return rows


# Cannes 1946: the page lists the short-film and documentary winners without their prizes; the prize names are the
# festival's own (festival-cannes.com, retrospective 1946, palmarès), Berlin a feature-length documentary (Pozner 2017)
CANNES_1946 = {
    'Vánoční sen': ('Short Film Grand Prix (Fiction)', 'Grand Prix International du film à scénario - court métrage'),
    'Zvírátka a petrovstí': ('Best Animation Design', 'Grand Prix International du dessin animé'),
    'Molodost nashey strany': ('Short Film Grand Prix (Newsreel)', "Grand Prix International du film d'actualité - court métrage"),
    'Les mines de sel de Wieliczka': ('Short Film Grand Prix (Educational Film)', 'Grand Prix International du film pédagogique - court métrage'),
    'La cité des abeilles': ('Short Film Grand Prix (Scientific Film)', 'Grand Prix International du film scientifique - court métrage'),
    'Épaves': ('International Committee for the Diffusion of Arts and Letters Prize', 'Prix du Comité International pour la diffusion des Arts et des Lettres'),
    'Fall of Berlin – 1945': ('Best Documentary', 'Grand Prix International du documentaire'),
}


def short_category(r):
    """Short-film prizes are in scope (since 16 Dec 2026). A short-film section names its prizes as the features' are named
    ("Jury Prize", "Special Mention", "Golden Bear"): such a name takes "Short Film" in front, so the two stay apart.
    Berlin's documentary and short-film section of 1956-1964 keeps its documentary prizes as they are."""
    cat = r['category']
    if (r.get('result') == 'won' and re.search(r'short', r.get('section', ''), re.I) and not re.search(r'short', cat, re.I)
            and not (re.search(r'documentar', cat, re.I) and re.search(r'documentar', r.get('section', ''), re.I))):
        return 'Short Film ' + cat
    m = re.fullmatch(r'(.*?)\s*\((?:short film|short)\)', cat, re.I)  # "Silver Bear Extraordinary Jury Prize (Short film)"
    if m:
        return 'Short Film ' + m.group(1)
    return cat


def resolve(links, log, cache):
    """Wikipedia link target -> (article title, Wikidata QID). Cached in CACHE_DIR/links.json."""
    fn = os.path.join(cache, 'links.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    out = {l: tuple(known[l]) for l in links if l in known}
    links = sorted(l for l in links if l not in known)
    log(f'links: {len(out)} cached, {len(links)} to look up')
    if OFFLINE[0] and links:
        # a link with no article is not kept in the cache, so every build asks for it again (129 of them on
        # 17 Dec 2026); offline they stay what they were, unresolved
        log(f'offline: {len(links)} links not in the cache left unresolved')
        links = []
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
    keep(known, fn)
    return out


# some Wikidata English labels keep the Wikipedia article's qualifier: "Faust (2011 film)", "War and Peace (film series)", "SZA (singer)"
LABEL_QUALIFIER = re.compile(r'\s+\((?:\d{4} )?(?:[a-z]+ )?(?:film|film series|movie|miniseries|documentary|singer|producer|actor|actress|director|'
                             r'filmmaker|screenwriter|composer|cinematographer|musician|editor|writer)\)$')


def unqualified(cache_entries):
    for e in cache_entries.values():
        if e.get('label'):
            e['label'] = LABEL_QUALIFIER.sub('', e['label'])
    return cache_entries


# Films that Wikidata gives two IMDb IDs: the entry for the film the awards saw (checked 16 Dec 2026). The build logs any
# other film with several IMDb IDs, so that it can be checked and added here.
IMDB_PREFERRED = {
    'Q29581088': 'tt1661815',  # Căutare (Ionuț Pițurescu, 2010 short; IMDb title Quest); tt1826823 shows no entry on IMDb (19 Dec 2026)
    'Q629580': 'tt0001593',    # Enoch Arden (D. W. Griffith, 1911): Part I; tt0001594 is Part II, released separately in the same week
    'Q941279': 'tt0026564',    # La Kermesse héroïque (Venice 1936); tt0026577 is the German-language version, Die klugen Frauen
    'Q2144746': 'tt0037981',   # La perla, the Spanish-language version (Mexico, 12 Sep 1947; Venice 1947); tt5115690 is the English one of 1948
    'Q18162289': 'tt0216086',  # Play Safe (1978 short); tt0272780 is a duplicate entry without credits
    'Q647130': 'tt2007993',    # Warriors of the Rainbow: Seediq Bale; tt4164468 is its second part
    'Q114874089': 'tt21378968',  # Trenque Lauquen; IMDb's search finds no title for tt21378970
    'Q131840192': 'tt35499036',  # Timestamp; IMDb's search finds no title for tt35500333
}


def wikidata(qids, log, cache, need_tv=()):
    """Wikidata item -> IMDb ID, TMDB movie ID (P4947), TMDB TV-series ID (P4983, key tmdb_tv), English label and
    whether it is a film or a television programme. Cached in CACHE_DIR/wikidata.json.
    need_tv: the items a television row outside main names. An item cached before the tmdb_tv key existed is asked
    for that one value and nothing else in its entry is replaced, so a lookup made for a television row can never
    change what a main row reads; every other cached item is left as it is, with or without the key."""
    fn = os.path.join(cache, 'wikidata.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    fresh = lambda q: q in known and (known[q].get('film') or 'tv' in known[q])  # items cached before the tv flag existed are looked up again unless they are films
    no_key = sorted(q for q in qids if q and q in need_tv and fresh(q) and 'tmdb_tv' not in known[q])
    if no_key and OFFLINE[0]:
        log(f'offline: {len(no_key)} television items cached without a TMDB TV-series number left without one')
        no_key = []
    for i in range(0, len(no_key), 250):
        batch = no_key[i:i + 250]
        query = ('SELECT ?item ?tmdbtv WHERE { VALUES ?item {' + ' '.join('wd:' + q for q in batch) + '} ?item wdt:P4983 ?tmdbtv }')
        r = get('https://query.wikidata.org/sparql', data=urllib.parse.urlencode({'query': query}).encode(),
                accept='application/sparql-results+json', gap=1.5)
        for q in batch:
            known[q]['tmdb_tv'] = ''
        for b in r['results']['bindings']:
            q = b['item']['value'].rsplit('/', 1)[1]
            known[q]['tmdb_tv'] = known[q]['tmdb_tv'] or b['tmdbtv']['value']
        log(f'wikidata, TMDB TV-series number only {i + len(batch)}/{len(no_key)}')
    if no_key:
        keep(known, fn)
    out = {q: known[q] for q in qids if fresh(q)}
    qids = sorted(q for q in qids if q and not fresh(q))
    log(f'wikidata: {len(out)} cached, {len(qids)} to look up')
    for i in range(0, len(qids), 250):
        batch = qids[i:i + 250]
        query = ('SELECT ?item ?imdb ?tmdb ?tmdbtv ?label ?isFilm ?isTV WHERE { VALUES ?item {' + ' '.join('wd:' + q for q in batch) + '} '
                 'OPTIONAL { ?item wdt:P345 ?imdb } OPTIONAL { ?item wdt:P4947 ?tmdb } OPTIONAL { ?item wdt:P4983 ?tmdbtv } '
                 'OPTIONAL { ?item rdfs:label ?label FILTER(LANG(?label) = "en") } '
                 'BIND(EXISTS { ?item wdt:P31/wdt:P279* wd:Q11424 } AS ?isFilm) '
                 'BIND(EXISTS { ?item wdt:P31/wdt:P279* wd:Q15416 } AS ?isTV) }')
        r = get('https://query.wikidata.org/sparql', data=urllib.parse.urlencode({'query': query}).encode(),
                accept='application/sparql-results+json', gap=1.5)
        for b in r['results']['bindings']:
            q = b['item']['value'].rsplit('/', 1)[1]
            e = out.setdefault(q, {'imdb': '', 'tmdb': '', 'label': '', 'film': False, 'tv': False, 'tmdb_tv': ''})
            v = b.get('imdb', {}).get('value', '')
            if v.startswith('tt') and e['imdb'] and v != e['imdb'] and q not in IMDB_PREFERRED:
                log(f'wikidata: {q} has several IMDb IDs ({e["imdb"]}, {v}): check which one the award saw, add it to IMDB_PREFERRED')
            if v.startswith('tt') and not e['imdb']:
                e['imdb'] = v
            if b.get('tmdb') and not e['tmdb']:
                e['tmdb'] = b['tmdb']['value']
            if b.get('tmdbtv') and not e['tmdb_tv']:
                e['tmdb_tv'] = b['tmdbtv']['value']
            if b.get('label') and not e['label']:
                e['label'] = b['label']['value']
            if b.get('isFilm', {}).get('value') == 'true':
                e['film'] = True
            if b.get('isTV', {}).get('value') == 'true':
                e['tv'] = True
        log(f'wikidata {i + len(batch)}/{len(qids)}')
    known.update(out)
    keep(known, fn)
    for q, tt in IMDB_PREFERRED.items():
        if q in out:
            out[q] = dict(out[q], imdb=tt)
    return out


def wikidata_people(qids, log, cache):
    """Wikidata QID -> {'imdb': nm ID, 'tmdb': TMDB person ID, 'label': name, 'person': bool}. Cached in CACHE_DIR/people.json."""
    fn = os.path.join(cache, 'people.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    # a person cached without a name is looked up again: Wikidata now keeps many names only as the "mul" label (the
    # same in every language), which the first lookups did not read
    known = {q: e for q, e in known.items() if 'tmdb' in e and (e['label'] or not e['person'] or e.get('mul'))}
    out = {q: known[q] for q in qids if q in known}
    qids = sorted(q for q in qids if q and q not in known)
    log(f'people: {len(out)} cached, {len(qids)} to look up')
    for i in range(0, len(qids), 250):
        batch = qids[i:i + 250]
        query = ('SELECT ?item ?imdb ?tmdb ?label ?mul ?isHuman WHERE { VALUES ?item {' + ' '.join('wd:' + q for q in batch) + '} '
                 'OPTIONAL { ?item wdt:P345 ?imdb } OPTIONAL { ?item wdt:P4985 ?tmdb } '
                 'OPTIONAL { ?item rdfs:label ?label FILTER(LANG(?label) = "en") } '
                 'OPTIONAL { ?item rdfs:label ?mul FILTER(LANG(?mul) = "mul") } '
                 'BIND(EXISTS { ?item wdt:P31 wd:Q5 } AS ?isHuman) }')
        r = get('https://query.wikidata.org/sparql', data=urllib.parse.urlencode({'query': query}).encode(),
                accept='application/sparql-results+json', gap=1.5)
        for q in batch:
            out[q] = {'imdb': '', 'tmdb': '', 'label': '', 'person': False, 'mul': True}
        for b in r['results']['bindings']:
            e = out[b['item']['value'].rsplit('/', 1)[1]]
            v = b.get('imdb', {}).get('value', '')
            if v.startswith('nm') and not e['imdb']:
                e['imdb'] = v
            if b.get('tmdb') and not e['tmdb']:
                e['tmdb'] = b['tmdb']['value']
            if b.get('label') and not e['label']:
                e['label'] = b['label']['value']
            if b.get('mul') and not e.get('mul_label'):
                e['mul_label'] = b['mul']['value']
            if b.get('isHuman', {}).get('value') == 'true':
                e['person'] = True
        for q in batch:
            e = out[q]
            if not e['label'] and e.get('mul_label'):
                e['label'] = e['mul_label']
            e.pop('mul_label', None)
        log(f'people {i + len(batch)}/{len(qids)}')
        known.update(out)
        keep(known, fn)
    for q, label in PERSON_LABEL_FIXES.items():
        if q in out:
            out[q] = dict(out[q], label=label)
    return out


# Wikidata property for the people a craft category credits (Golden Globes and BAFTA); festivals use the director,
# or for a craft prize the role FESTIVAL_CRAFT names
CRAFT_PROPS = [(r'\bedit', 'P1040'), (r'production design|art direction', 'P2554'), (r'make-?up|hair', 'P4805'),
               (r'cinematograph', 'P344'), (r'\bscore\b|\bmusic\b|soundtrack', 'P86'), (r'costume', 'P2515'),
               (r'screenplay|writ', 'P58'), (r'\bdirect', 'P57')]


FESTIVAL_CRAFT = [(r'\bedit', 'P1040'), (r'production design|art direction|set design|scenograph', 'P2554'), (r'make-?up|hair', 'P4805'),
                  (r'cinematograph|photograph|camera', 'P344'), (r'\bscore\b|\bmusic\b|soundtrack|compos', 'P86'), (r'costume', 'P2515'),
                  (r'screenplay|script|writ', 'P58')]


def festival_craft(r):
    """A festival prize for a craft ("Best Cinematography: Ossos for Emmanuel Machuel") or for direction: the matching Wikidata role."""
    if r['award'] not in ('Cannes', 'Venice', 'Berlin') or r['result'] != 'won':
        return None
    head = r['detail'].split(':', 1)[0] if ':' in r['detail'] else ''
    for pat, prop in FESTIVAL_CRAFT:
        if re.search(pat, head, re.I) or re.search(pat, r['category'], re.I):
            return prop
    if re.search(r'\bdirector\b', head, re.I) or re.search(r'\bdirector\b', r['category'], re.I):
        return 'P57'  # "Best Director: Joel Coen for Barton Fink": no "by" on the line
    return None


ACTING = re.compile(r'\bact(?:or|ress)\b|new star|newcomer|performance', re.I)
FESTIVAL_ACTING = re.compile(r'\bact(?:or|ress)\b|performance|interpretation|volpi', re.I)  # not Cannes 2020's "The Newcomers" (directors)


def craft_prop(r):
    festival = r['award'] in ('Cannes', 'Venice', 'Berlin')
    if not r['nominees'] and (FESTIVAL_ACTING.search(r['category']) and r['result'] == 'won' if festival else ACTING.search(r['category'])):
        return 'P161'  # an acting prize naming its actor without a link: the film's cast
    if r['award'] in ('Cannes', 'Venice', 'Berlin'):
        if re.search(r"ensemble des acteurs|entire .*cast|collective|whole cast", r.get('category_label', '') + ' ' + r['detail'], re.I):
            return None  # a prize to the whole cast names no one (Cannes 1955 A Big Family, 2000 The Wedding)
        return festival_craft(r) or 'P57'
    if r['award'] in ('BAFTA', 'Golden Globes') and not re.search(r'song|television|series|musical or comedy|film\b.*music', r['category'], re.I):
        for pat, prop in CRAFT_PROPS:
            if re.search(pat, r['category'], re.I):
                return prop
    return None


def add_unlinked_directors(final, log, cache):
    """Rows that name their people in plain text (no link) and have none: take the people from the film's Wikidata item
    when one of that person's names, in any language, is written on the line. Festivals: the director (P57). Golden
    Globes and BAFTA craft categories: the matching role (editor, production designer, make-up artist, cinematographer,
    composer, costume designer, writer, director). A festival prize row needs the name after "by", so an acting prize
    ("Best Actress: X for Film by Director") never gets the director. Cached in CACHE_DIR/directors.json."""
    def more_named(r):  # "Oliver Stone and Zachary Sklar – JFK" with Oliver Stone linked: more names than people
        line = re.split(r'\bas\b', r['detail'])[0]
        return len(re.findall(r',\s|\sand\s|\s&\s', line)) >= len(r['nominees'].split('|'))
    had = {id(r) for r in final if r['nominees']}
    todo = [(r, craft_prop(r)) for r in final if r['wikidata'] and (not r['nominees'] or more_named(r))]
    todo = [(r, prop) for r, prop in todo if prop and (id(r) not in had or prop not in ('P161', 'P57') or
                                                         (prop == 'P57' and r['award'] in ('Golden Globes', 'BAFTA')))]
    # a festival craft prize whose person Wikidata does not credit in that role: the director rule as before
    todo += [(r, 'P57') for r, prop in todo if prop not in ('P57', 'P161') and r['award'] in ('Cannes', 'Venice', 'Berlin') and id(r) not in had]
    fn = os.path.join(cache, 'directors.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    ck = lambda q, prop: q if prop == 'P57' else f'{q}|{prop}'  # director entries keep their old keys
    for prop in sorted({p for _, p in todo}):
        qids = sorted({r['wikidata'] for r, p in todo if p == prop and ck(r['wikidata'], p) not in known})
        for i in range(0, len(qids), 100):
            batch = qids[i:i + 100]
            q = ('SELECT ?film ?d ?n WHERE { VALUES ?film {' + ' '.join('wd:' + x for x in batch) + '} '
                 '?film wdt:' + prop + ' ?d . ?d wdt:P31 wd:Q5 . ?d rdfs:label|skos:altLabel ?n }')
            for x in batch:
                known[ck(x, prop)] = {}
            for b in sparql(q):
                known[ck(b['film']['value'].rsplit('/', 1)[1], prop)].setdefault(b['d']['value'].rsplit('/', 1)[1], []).append(b['n']['value'])
            log(f'credits {prop} {i + len(batch)}/{len(qids)}')
    keep(known, fn)
    hits, seen_as = {}, {}
    for r, prop in todo:
        festival_prize = r['award'] in ('Cannes', 'Venice', 'Berlin') and r['result'] == 'won'
        if prop == 'P161':  # an actor: the names before the film ("Emmanuel Schotté for Humanité", "Kirk Calloway – Cinderella Liberty")
            text = r['detail'].split(':', 1)[1] if festival_prize and ':' in r['detail'] else r['detail']
            text = re.split(r'\sfor\s' if festival_prize else r'\s[–-]\s', text)[0]
        elif festival_prize and prop == festival_craft(r):  # a craft or director prize: the whole line after the prize's name
            text = r['detail'].split(':', 1)[1] if ':' in r['detail'] else r['detail']
        else:
            text = r['detail'] if not festival_prize else (r['detail'].rsplit(' by ', 1)[1] if ' by ' in r['detail'] else '')
        t = norm_title(text)
        cands = known.get(ck(r['wikidata'], prop), {})
        for d, names in cands.items():
            full = [n for n in names if len(n.split()) >= 2] or names  # a bare surname alias ("Zucker") is not enough; a one-name person is
            m = [n for n in full if len(norm_title(n)) >= 6 and norm_title(n) in t]
            if m:
                hits.setdefault((id(r), prop), []).append(d)
                seen_as[((id(r), prop), d)] = max(m, key=len)
        if (id(r), prop) in hits:  # "Paolo and Vittorio Taviani": a co-credit whose given name and surname are both on the line
            for d, names in cands.items():
                if d not in hits[(id(r), prop)] and any(len(n.split()) >= 2 and len(norm_title(n.split()[0])) >= 3 and norm_title(n.split()[0]) in t
                                                and norm_title(n.split()[-1]) in t for n in names):
                    hits[(id(r), prop)].append(d)
                    seen_as.setdefault(((id(r), prop), d), d)
    pwd = unqualified(wikidata_people({d for ds in hits.values() for d in ds}, log, cache))
    n = collections.Counter()
    added = set()
    for r, prop in todo:
        if r['nominees'] and (id(r) not in had or id(r) in added):  # found through the craft role already
            continue
        ds = [d for d in hits.get((id(r), prop), []) if pwd.get(d, {}).get('person')]
        if id(r) in had:  # people the line names besides those linked: added after them, never a name the row has
            have = {norm_title(x) for x in r['nominees'].split('|')}
            ds = [d for d in ds if d not in r['nominee_wikidata'].split('|') and norm_title(pwd[d]['label'] or '') not in have]
        # the name as written must share a word with the person's own name: an alias such as a band name ("Son Lux"
        # for Ryan Lott) or a pen name credits someone else, or more than the person
        words = lambda x: {norm_title(w) for w in re.split(r'[\s.\-]+', x or '') if len(norm_title(w)) >= 3}
        same = lambda w, lab: (norm_title(w) == norm_title(lab) or bool(words(w) & words(lab))
                               or difflib.SequenceMatcher(None, norm_title(w.split()[-1]), norm_title(lab.split()[-1])).ratio() >= 0.75)  # Belikov / Bielikov
        ds = [d for d in ds if not pwd[d]['label'] or seen_as.get(((id(r), prop), d)) == d or same(seen_as.get(((id(r), prop), d)), pwd[d]['label'])]
        if ds:
            join = lambda old, new: '|'.join(([old] if old else []) + new)
            r['nominees'] = join(r['nominees'], [pwd[d]['label'] or seen_as.get(((id(r), prop), d)) or d for d in ds])  # no English label: the name as written
            r['nominee_imdb'] = join(r['nominee_imdb'], [pwd[d]['imdb'] or '?' for d in ds])
            r['nominee_tmdb'] = join(r['nominee_tmdb'], [pwd[d]['tmdb'] or '?' for d in ds])
            r['nominee_wikidata'] = join(r['nominee_wikidata'], ds)
            added.add(id(r))
            n[r['award'] + (' (more people)' if id(r) in had else '')] += 1
    log(f'people named without a link, taken from Wikidata: {dict(n)} of {len(todo)} rows without people')


LANGS = ('en fr it de es pt nl sv da nb fi pl cs hu ro tr ru el he ar fa ja zh ko hi sr hr bg uk ca').split()


def directors_of(qids, log, cache):
    """Film item -> {director item: that person's names, in every language}, from Wikidata; kept in
    CACHE_DIR/directors.json, the table add_unlinked_directors fills and reads (same keys, same content)."""
    fn = os.path.join(cache, 'directors.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    todo = sorted(q for q in qids if q not in known)
    for i in range(0, len(todo), 100):
        batch = todo[i:i + 100]
        q = ('SELECT ?film ?d ?n WHERE { VALUES ?film {' + ' '.join('wd:' + x for x in batch) + '} '
             '?film wdt:P57 ?d . ?d wdt:P31 wd:Q5 . ?d rdfs:label|skos:altLabel ?n }')
        got = {x: {} for x in batch}
        for b in sparql(q):
            got[b['film']['value'].rsplit('/', 1)[1]].setdefault(b['d']['value'].rsplit('/', 1)[1], []).append(b['n']['value'])
        known.update(got)
        log(f'directors of films found by title {i + len(batch)}/{len(todo)}')
    if todo:
        keep(known, fn)
    return {q: known.get(q, {}) for q in qids}


# ---------- names on a row against the names of a Wikidata item ----------
NOT_A_NAME = {'unknown', 'anonymous', 'various', 'collective', 'film', 'directors'}


def name_words(t):
    """The words of a name or of a line of names, lower case, without accents and without what stands in brackets."""
    t = unicodedata.normalize('NFKD', re.sub(r'\([^()]*\)', ' ', t or '')).casefold()
    return [w for w in re.split(r'[^a-z0-9]+', ''.join(ch for ch in t if not unicodedata.combining(ch))) if w]


def names_agree(said, people):
    """Whether a line names one of these people ({item: names in every language}): one of its words is the surname
    of a name, or any word of it but the first (two people who share a first name do not agree), the same or nearly
    (Bodansky and Bodanzky, Laundenbach and Laudenbach), or a whole name is written on it."""
    words = [w for w in name_words(said) if len(w) >= 4 and w not in NOT_A_NAME]
    whole = norm_title(said)
    for names in people.values():
        for n in names:
            if len(norm_title(n)) > 4 and norm_title(n) in whole:
                return True  # the whole name as written (Graham Foy: a surname too short to count on its own)
            ws = name_words(n)
            for a in (ws if len(ws) == 1 else ws[1:]):
                # a near spelling counts for the surname only: a middle name nearly matching a first name made Mario
                # Daidone agree with Rebecca Maria Hall (Venice 1936; 21 Dec 2026)
                near = a == ws[-1]
                if len(a) >= 4 and any(a == w or (near and min(len(a), len(w)) >= 5 and difflib.SequenceMatcher(None, a, w).ratio() >= 0.8) for w in words):
                    return True
    return False


def tv_flags(qids, log, cache):
    """Film items cached before an entry said whether the item is a television work as well (a television film, a
    miniseries): asks Wikidata for that and for TMDB's TV-series number and adds the two keys to the cached entry;
    nothing else in an entry is replaced. Returns whether anything was added."""
    fn = os.path.join(cache, 'wikidata.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    todo = sorted(q for q in qids if q in known and known[q].get('film') and 'tv' not in known[q])
    if not todo:
        return False
    if OFFLINE[0]:
        log(f'offline: {len(todo)} films of the classics and parallel sections not asked whether they are television works')
        return False
    for i in range(0, len(todo), 250):
        batch = todo[i:i + 250]
        query = ('SELECT ?item ?tmdbtv ?isTV WHERE { VALUES ?item {' + ' '.join('wd:' + q for q in batch) + '} '
                 'OPTIONAL { ?item wdt:P4983 ?tmdbtv } BIND(EXISTS { ?item wdt:P31/wdt:P279* wd:Q15416 } AS ?isTV) }')
        r = get('https://query.wikidata.org/sparql', data=urllib.parse.urlencode({'query': query}).encode(),
                accept='application/sparql-results+json', gap=1.5)
        got = {}
        for b in r['results']['bindings']:
            e = got.setdefault(b['item']['value'].rsplit('/', 1)[1], {'tv': False, 'tmdb_tv': ''})
            e['tv'] = e['tv'] or b.get('isTV', {}).get('value') == 'true'
            e['tmdb_tv'] = e['tmdb_tv'] or b.get('tmdbtv', {}).get('value', '')
        for q in batch:
            if q in got:
                known[q]['tv'] = got[q]['tv']
                known[q].setdefault('tmdb_tv', got[q]['tmdb_tv'])
        log(f'wikidata, television work or not {i + len(batch)}/{len(todo)}')
        keep(known, fn)
    return True


def film_lengths(qids, log, cache):
    """Wikidata item -> {'short': is it classed as a short film, 'minutes': its running times in minutes}, for the films
    of the classics and parallel sections: a short that a page does not mark stays a row of its section, and its note
    says what Wikidata says of its length. Cached in CACHE_DIR/film-lengths.json, a file of its own, so that nothing a
    main row reads can change."""
    fn = os.path.join(cache, 'film-lengths.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    todo = sorted(q for q in qids if q and q not in known)
    if todo and OFFLINE[0]:
        log(f'offline: {len(todo)} films of the classics and parallel sections not asked for their length')
        todo = []
    for i in range(0, len(todo), 200):
        batch = todo[i:i + 200]
        query = ('SELECT ?item ?isShort ?sec WHERE { VALUES ?item {' + ' '.join('wd:' + q for q in batch) + '} '
                 'BIND(EXISTS { ?item wdt:P31/wdt:P279* wd:Q24862 } AS ?isShort) '
                 'OPTIONAL { ?item p:P2047/psn:P2047/wikibase:quantityAmount ?sec } }')
        r = get('https://query.wikidata.org/sparql', data=urllib.parse.urlencode({'query': query}).encode(),
                accept='application/sparql-results+json', gap=1.5)
        got = {q: {'short': False, 'minutes': []} for q in batch}
        for b in r['results']['bindings']:
            e = got[b['item']['value'].rsplit('/', 1)[1]]
            e['short'] = e['short'] or b.get('isShort', {}).get('value') == 'true'
            if b.get('sec'):
                m = round(float(b['sec']['value']) / 60)
                if m and m not in e['minutes']:
                    e['minutes'].append(m)
        for e in got.values():
            e['minutes'].sort()
        known.update(got)
        log(f'wikidata, film lengths {i + len(batch)}/{len(todo)}')
        keep(known, fn)
    return {q: known[q] for q in qids if q in known}


def norm_title(t):
    return ''.join(ch for ch in unicodedata.normalize('NFKD', t or '').casefold() if ch.isalnum())


def alt_titles(title, detail):
    """The title as listed, plus the original title when the entry is a table row (the cell after the title)."""
    out = [title]
    if '|' in detail and 'colspan' not in detail.split(title)[0]:
        cells = [c.strip(" '") for c in re.split(r'\|+', detail) if c.strip() and '=' not in c]
        for i, c in enumerate(cells[:-1]):
            if norm_title(c) == norm_title(title) and 1 < len(cells[i + 1]) < 90:
                out.append(cells[i + 1])
                break
    return [t for t in dict.fromkeys(out) if len(norm_title(t)) > 1]


ARTICLES = re.compile(r"^(?:the|a|an|el|la|los|las|le|les|l'|il|lo|gli|i|der|die|das|o|os|as|un|una|uno|une|ein|eine)\s*(?<=['\s])", re.I)


def strip_article(t):
    return ARTICLES.sub('', (t or '').strip())


def sparql(query, gap=1.5):
    r = get('https://query.wikidata.org/sparql', data=urllib.parse.urlencode({'query': query}).encode(),
            accept='application/sparql-results+json', gap=gap)
    return r['results']['bindings']


_RULES = []


def lookup_rules():
    """A checksum of the code that searches for an unlinked film. It is part of what --no-reask compares, so an answer
    found by other rules (another list of languages, another way to pick) is not kept: the film is searched again."""
    if not _RULES:
        try:
            src = ''.join(inspect.getsource(f) for f in (resolve_unlinked, norm_title, strip_article, sparql))
        except Exception:
            src = str(time.time())  # the source cannot be read: nothing on record matches, everything is searched
        _RULES.append(hashlib.sha1((src + ' '.join(LANGS) + ARTICLES.pattern).encode('utf-8')).hexdigest())
    return _RULES[0]


def resolve_unlinked(items, log, cache):
    """items: key -> {'year', 'titles', 'people' (Wikidata QIDs), 'detail'}. Returns key -> film QID.
    Cached in CACHE_DIR/unlinked.json ('' = looked up, nothing safe found)."""
    fn = os.path.join(cache, 'unlinked.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    # unlinked-asked.json: what each film's title search last rested on, as two checksums, written by every build that
    # searches. --no-reask leaves a recent film's search alone only while both are what they were (see below)
    afn = os.path.join(cache, 'unlinked-asked.json')
    asked_with = json.load(open(afn)) if os.path.exists(afn) else {}
    sha = lambda x: hashlib.sha1(json.dumps(x, ensure_ascii=False).encode('utf-8')).hexdigest()
    # 1. the film's own side: the rules of the search, its year, its titles, the people linked on its line, the line
    mark = lambda v: sha([lookup_rules(), int(v['year']), v['titles'], sorted(v['people']), v['detail']])
    # films of the last two years often get a Wikidata item after the festival: look those up again when none was found
    newest = {}
    # (the award from the item: the key of a main row is "award|year|title", that of another scope "scope:award|year|title")
    award_of = lambda k, v: v.get('award') or k.split('|')[0]
    for k, v in items.items():
        newest[award_of(k, v)] = max(newest.get(award_of(k, v), 0), int(v['year']))
    todo = {k: v for k, v in items.items() if k not in known or (known[k] == '' and int(v['year']) >= newest[award_of(k, v)] - 1)}
    log(f'unlinked films: {len(items) - len(todo)} cached, {len(todo)} to look up')
    if OFFLINE[0]:
        # the recent films looked up before with nothing found keep that answer; one never looked up still raises below
        again = [k for k in todo if k in known]
        if again:
            log(f'offline: {len(again)} recent unlinked films not looked up again')
        todo = {k: v for k, v in todo.items() if k not in known}
    year_ok = lambda years, y: not years or any(y - 3 <= x <= y + 1 for x in years)
    found = {}
    # 1. films directed or written by a person linked on the line, with a matching title in any language
    people = sorted({p for v in todo.values() for p in v['people']})
    by_person = {}
    for i in range(0, len(people), 40):
        batch = people[i:i + 40]
        q = ('SELECT ?p ?film ?l ?d WHERE { VALUES ?p {' + ' '.join('wd:' + x for x in batch) + '} '
             '?film wdt:P57|wdt:P58 ?p . ?film wdt:P31/wdt:P279* wd:Q11424 . ?film rdfs:label|skos:altLabel ?l . '
             'OPTIONAL { ?film wdt:P577 ?d } }')
        for b in sparql(q):
            f = by_person.setdefault(b['p']['value'].rsplit('/', 1)[1], {}).setdefault(
                b['film']['value'].rsplit('/', 1)[1], {'labels': set(), 'years': set(), 'raw': set()})
            f['labels'].add(norm_title(b['l']['value']))
            f['raw'].add(b['l']['value'])
            if b.get('d') and b['d']['value'][:4].isdigit():
                f['years'].add(int(b['d']['value'][:4]))
        log(f'unlinked: films of linked people {i + len(batch)}/{len(people)}')
    for k, v in todo.items():
        want = {norm_title(t) for t in v['titles']}
        c = {f for p in v['people'] for f, e in by_person.get(p, {}).items() if want & e['labels'] and year_ok(e['years'], v['year'])}
        if not c:  # the same title with or without a leading article ("El color escondido" / "Color escondido"), same person
            want = {norm_title(strip_article(t)) for t in v['titles']}
            c = {f for p in v['people'] for f, e in by_person.get(p, {}).items()
                 if want & {norm_title(strip_article(x)) for x in e['raw']} and year_ok(e['years'], v['year'])}
        if len(c) == 1:
            found[k] = c.pop()
    log(f'unlinked: {len(found)} matched through a linked person')
    # 2. the rest: exact title in any language, checked against year and director
    rest = {k: v for k, v in todo.items() if k not in found}
    titles = sorted({t for v in rest.values() for t in v['titles']})
    # The candidates below are pooled by title without case or accents, so a film's answer rests on every spelling
    # of its titles that this search asks for, its own and those other films bring ("Éden" for "Eden").
    # 2. the other side of a film's search: those spellings, as a checksum
    spell = {}
    for t in titles:
        spell.setdefault(norm_title(t), set()).add(t)
    pool = lambda v: sorted({t for own in v['titles'] for t in spell.get(norm_title(own), ())})
    skipped = set()
    if NO_REASK[0] and not OFFLINE[0]:
        # --no-reask: a recent film searched before with nothing found is not searched by title again while both
        # checksums are what they were at that search: the same rules, the same line, the same spellings in the pool.
        # The search would then send the same questions and, unless Wikidata has changed, get the same answers. The
        # films searched now are asked for with every spelling of their pool, those of the films left alone included,
        # so each gets the candidates a build without the flag collects. (Step 1 above is never skipped: it is quick.)
        before = [k for k in rest if k in known]
        skipped = {k for k in before if asked_with.get(k) == [mark(rest[k]), sha(pool(rest[k]))]}
        if before:
            log(f'--no-reask: {len(skipped)} recent unlinked films not searched by title again'
                + (f'; {len(before) - len(skipped)} searched again (their line or the spellings searched with them changed, '
                   'or their last search is not on record)' if len(before) > len(skipped) else ''))
        titles = sorted({t for k, v in rest.items() if k not in skipped for t in pool(v)})
    cand = {}
    failed_titles = set()
    for i in range(0, len(titles), 40):
        batch = titles[i:i + 40]
        vals = ' '.join(json.dumps(t, ensure_ascii=False) + '@' + l for t in batch for l in LANGS)
        q = ('SELECT ?t ?film ?d ?dirLabel WHERE { VALUES ?t {' + vals + '} ?film rdfs:label|skos:altLabel ?t . '
             '?film wdt:P31/wdt:P279* wd:Q11424 . OPTIONAL { ?film wdt:P577 ?d } '
             'OPTIONAL { ?film wdt:P57 ?dir . ?dir rdfs:label ?dirLabel FILTER(LANG(?dirLabel) = "en") } }')
        try:
            res = sparql(q)
        except RuntimeError:
            res = []
            failed_titles.update(norm_title(t) for t in batch)  # not "nothing found": try again next build
        for b in res:
            f = cand.setdefault(norm_title(b['t']['value']), {}).setdefault(
                b['film']['value'].rsplit('/', 1)[1], {'years': set(), 'dirs': set()})
            if b.get('d') and b['d']['value'][:4].isdigit():
                f['years'].add(int(b['d']['value'][:4]))
            if b.get('dirLabel'):
                f['dirs'].add(norm_title(b['dirLabel']['value']))
        if (i // 40) % 5 == 0:
            log(f'unlinked: title search {i + len(batch)}/{len(titles)}')
    second = 0
    for k, v in rest.items():
        if k in skipped:
            continue
        c = {}
        for t in v['titles']:
            c.update(cand.get(norm_title(t), {}))
        det = norm_title(v['detail'])
        named = len(det) > max((len(norm_title(t)) for t in v['titles']), default=0) + 6  # the entry names someone besides the film
        ok = {f: e for f, e in c.items() if e['years'] and year_ok(e['years'], v['year'])}
        strong = [f for f, e in ok.items() if any(d and d in det for d in e['dirs'])]
        weak = [f for f, e in ok.items() if not e['dirs'] or not named]
        pick = strong[0] if len(strong) == 1 else (weak[0] if not strong and len(weak) == 1 and len(ok) == 1 else '')
        if not pick and len(ok) == 1 and len(c) == 1:
            # the only film of that title anywhere in Wikidata, released within two years before the ceremony year:
            # a line naming an actor or a country (not a director) does not make it doubtful
            f, e = next(iter(ok.items()))
            if any(v['year'] - 2 <= x <= v['year'] for x in e['years']) and max(len(t.split()) for t in v['titles']) >= 3:
                pick = f
        if pick:
            found[k] = pick
            second += 1
    log(f'unlinked: {second} matched by title, year and director; {len(todo) - len(found)} left without an ID')
    for k in todo:
        if k in skipped:
            continue  # (its answer and its record stay as they are)
        if k not in found and any(norm_title(t) in failed_titles for t in todo[k]['titles']):
            continue
        known[k] = found.get(k, '')
        asked_with[k] = [mark(todo[k]), sha(pool(todo[k]))]
    keep(known, fn)
    if len(todo) > len(skipped):
        keep(asked_with, afn)
    return {k: known[k] for k in items if known.get(k)}


SISTER_LANGS = {'Cannes': ('fr', 'it', 'de'), 'Venice': ('it', 'fr', 'de'), 'Berlin': ('de', 'fr', 'it'),
                'BAFTA': ('fr',), 'Golden Globes': ()}


def resolve_sisters(items, log, cache):
    """For films still without an ID: read the same ceremony's article in other-language Wikipedias,
    take every film it links to, and match by title (any language). items: key -> {'award', 'page', 'year', 'titles'}.
    Caches: sisters.json (page -> lang -> Wikidata items linked), sister_films.json (item -> labels, years; null = not a film)."""
    fn, ffn = os.path.join(cache, 'sisters.json'), os.path.join(cache, 'sister_films.json')
    sis = json.load(open(fn)) if os.path.exists(fn) else {}
    films = json.load(open(ffn)) if os.path.exists(ffn) else {}
    pages = sorted({(v['award'], v['page']) for v in items.values()})
    need = [pg for a, pg in pages if pg not in sis]
    for i in range(0, len(need), 50):  # the article's name in the other languages
        batch = need[i:i + 50]
        got, cont = {pg: {} for pg in batch}, {}
        while True:
            r = wp(action='query', titles='|'.join(batch), prop='langlinks', lllimit=500, redirects=1, **cont)
            q = r.get('query', {})
            back = {x['to']: x['from'] for x in q.get('redirects', [])}
            for pg in q.get('pages', []):
                for ll in pg.get('langlinks', []):
                    got.setdefault(back.get(pg['title'], pg['title']), {})[ll['lang']] = ll['title']
            cont = r.get('continue', {})
            if not cont:
                break
        for pg in batch:
            sis[pg] = {'_titles': got.get(pg, {})}
    done = 0
    for a, pg in pages:  # every article each language's page links to, as Wikidata items
        for lang in SISTER_LANGS.get(a, ()):
            title = sis[pg]['_titles'].get(lang)
            if not title or lang in sis[pg]:
                continue
            qids, cont = set(), {}
            while True:
                r = wp_lang(lang, action='query', generator='links', titles=title, gplnamespace=0, gpllimit=500,
                            prop='pageprops', ppprop='wikibase_item', redirects=1, **cont)
                for x in r.get('query', {}).get('pages', []):
                    if x.get('pageprops', {}).get('wikibase_item'):
                        qids.add(x['pageprops']['wikibase_item'])
                cont = r.get('continue', {})
                if not cont:
                    break
            sis[pg][lang] = sorted(qids)
            done += 1
            if done % 40 == 0:
                log(f'sister pages read: {done}')
                keep(sis, fn)
    keep(sis, fn)
    allq = sorted({q for a, pg in pages for lang in SISTER_LANGS.get(a, ()) for q in sis[pg].get(lang, []) if q not in films})
    log(f'sister pages: {len(allq)} linked items to check')
    for i in range(0, len(allq), 200):
        batch = allq[i:i + 200]
        for q in batch:
            films[q] = None
        qs = ('SELECT ?film ?l ?d WHERE { VALUES ?film {' + ' '.join('wd:' + x for x in batch) + '} '
              '?film wdt:P31/wdt:P279* wd:Q11424 . ?film rdfs:label|skos:altLabel ?l . OPTIONAL { ?film wdt:P577 ?d } }')
        for b in sparql(qs):
            q = b['film']['value'].rsplit('/', 1)[1]
            e = films[q] or {'labels': [], 'years': []}
            n = norm_title(b['l']['value'])
            if n not in e['labels']:
                e['labels'].append(n)
            if b.get('d') and b['d']['value'][:4].isdigit() and int(b['d']['value'][:4]) not in e['years']:
                e['years'].append(int(b['d']['value'][:4]))
            films[q] = e
        if (i // 200) % 10 == 0:
            log(f'sister pages: checked {i + len(batch)}/{len(allq)} items')
            keep(films, ffn)
    keep(films, ffn)
    out = {}
    for k, v in items.items():
        want = {norm_title(t) for t in v['titles']}
        linked = {q for lang in SISTER_LANGS.get(v['award'], ()) for q in sis[v['page']].get(lang, [])}
        c = [q for q in linked if films.get(q) and want & set(films[q]['labels'])
             and (not films[q]['years'] or any(v['year'] - 4 <= y <= v['year'] + 1 for y in films[q]['years']))]
        if len(c) == 1:
            out[k] = c[0]
    log(f'sister pages: {len(out)} of {len(items)} films matched')
    return out


# data/category-names.csv: one name per prize within an award. Wikipedia spells a prize several ways over the years
# (14 spellings of Venice's Luigi De Laurentiis award) and names section prizes bare ("Best Film" in Venice's Orizzonti
# list); `category` takes the name in this table, `category_label` keeps the page's wording. First matching line wins:
# award, label (any case: the category so far, or the page's own wording), the section heading containing `section`,
# the year within from_year..to_year. An optional scope column says which rows a line is for (empty: main, which
# every line written before the column is); a row only ever takes a name from the lines of its own scope.
_NAMES = None


def category_name(award, label, section, year, as_listed='', scope='main'):
    global _NAMES
    if _NAMES is None:
        fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'category-names.csv')
        _NAMES = list(csv.DictReader(open(fn, encoding='utf-8'))) if os.path.exists(fn) else []
    for m in _NAMES:
        if ((m.get('scope') or 'main') == scope
                and m['award'] == award and m['category_label'].casefold() in (label.casefold(), as_listed.casefold())
                and m['section'].casefold() in section.casefold()
                and (not m['from_year'] or year >= int(m['from_year'])) and (not m['to_year'] or year <= int(m['to_year']))):
            return m['category']
    return label


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out_csv, cache = sys.argv[1], sys.argv[2]
    args = sys.argv[3:]
    def opt(name, default):
        return int(args[args.index(name) + 1]) if name in args else default
    OFFLINE[0] = '--offline' in args
    NO_REASK[0] = '--no-reask' in args
    lookup_rules()  # now, while the file on disk is still the code that is running
    scopes = args[args.index('--scopes') + 1] if '--scopes' in args else 'main'
    wanted = set(SCOPES) if scopes == 'all' else {x.strip() for x in scopes.split(',') if x.strip()}
    if not wanted or wanted - set(SCOPES):
        sys.exit(f'--scopes: main, all, or a comma-separated list of {", ".join(SCOPES)} (got {scopes!r})')
    ENABLED.clear()
    ENABLED.update(wanted | {'main'})  # the other scopes are added to main, never built without it
    selftest = '--selftest-scope' in args  # not in the usage text: see selftest_rows
    check_scope_moves()
    if selftest:
        ENABLED.update(SCOPES)
    max_o, max_g, max_c = opt('--oscars', 98), opt('--globes', 84), opt('--cannes', 2026)
    all_jobs = list(jobs(max_o, max_g, max_c, opt('--bafta', 79), opt('--venice', 83), opt('--berlin', 76)))
    os.makedirs(cache, exist_ok=True)
    log = lambda m: print(time.strftime('%H:%M:%S'), m, flush=True)
    if ENABLED != {'main'}:
        log(f'scopes asked for: {", ".join(s for s in SCOPES if s in ENABLED)}; built so far: main, independent, person, television, podcast, classics, parallel, sidebar, shorts')
    if OFFLINE[0]:
        log('offline: building from the cache alone')
    # rows: the main rows, as before the scope column. others: the rows of every other scope, kept in a list of their
    # own from the moment they are parsed, so that nothing below that reads `rows` (the page of a year, the label of a
    # category, the years the additions are admitted to) can see one of them.
    rows, others, missing, sub_dropped = [], [], [], []
    skipped = []  # the sections the main rules leave out, for <OUT>-skipped-sections.csv
    held = []  # entries of sections read for another scope that did not become a row, for <OUT>-held-back.csv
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
        n_sub = len(SKIPPED_SUB)
        n_skip = len(skipped)
        n_held = len(held)
        page_rows = parse_page(award, text, skipped, int(year), held)
        for h in held[n_held:]:
            h.update(award=award, year=int(year), page=page)
        for s in skipped[n_skip:]:
            s.update(award=award, year=int(year), page=page)
        if selftest:
            page_rows += selftest_parsed(award, int(year), page_rows)
        # what follows on this page (the people linked once, the Golden Globes rule of 1955-60) is worked out from the
        # page's main rows alone and changes those alone, whatever else the page gave
        main_page = [r for r in page_rows if r['scope'] == 'main']
        if award in ('Oscars', 'Golden Globes', 'BAFTA'):
            link_once(main_page, text)
            # the same for the page's television and podcast rows, among themselves: a list of their own, so the
            # people a television row links are never lent to a film row
            # (they may read the people the film rows link: an actor linked once, in the film categories)
            for sc in ('television', 'podcast'):
                link_once([r for r in page_rows if r['scope'] == sc], text, more={p for r in main_page for p in r['people']})
        for i in range(n_sub, len(SKIPPED_SUB)):
            sp, head, t, det = SKIPPED_SUB[i]
            sub_dropped.append({'award': award, 'ceremony_year': year, 'category': ' > '.join(sp), 'result': 'selected', 'title': t,
                                'link': '', 'wikidata': '', 'wikidata_label': f'sub-section out of scope: {head}', 'detail': det, 'scope': 'main'})
        if award == 'Golden Globes' and 1955 <= int(year) <= 1960:
            # In these years the Globes honoured every foreign-language film they listed (their own data marks all as
            # winners; the Wikipedia page for 1960 lists them unmarked), so a foreign-language group with no winner is all winners.
            groups = {}
            for r in main_page:
                if re.search(r'foreign|non-english', r['category'], re.I) and not re.search(r'english-language foreign', r['category'], re.I):
                    groups.setdefault(r['category'], []).append(r)
            for g in groups.values():
                if not any(r['result'] == 'won' for r in g):
                    for r in g:
                        r['result'] = 'won'
        for r in page_rows:
            r.update(award=award, ceremony=page, ceremony_year=year)
            (rows if r['scope'] == 'main' else others).append(r)
        if k % 20 == 0:
            log(f'{k} pages, {len(rows)} rows ({page})')
    # what was left out, what data/sections.csv calls it and how many rows a built scope read from it
    write_skipped_sections(out_csv.replace('.csv', '-skipped-sections.csv'), skipped, log)
    # <OUT>-held-back.csv: what a section read for another scope names without a film. A prize to a person goes to
    # scope person, whose rows come from the reviewed list data/people-awards.csv and not from the pages: the entry
    # waits here until it is in that list, and is never written as a row with an empty film.
    # Kinds: person (the line links someone and no film), film not read (a film in italics the reader made no row
    # of), no film read (plain text). Written here, and again after the second pass with the entries whose italic
    # link turned out to be a person.
    def write_held():
        with open(out_csv.replace('.csv', '-held-back.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=['award', 'year', 'page', 'heading_path', 'scope', 'section', 'kind', 'entry'])
            w.writeheader()
            w.writerows({**{k: h[k] for k in ('award', 'year', 'page', 'scope', 'section', 'kind', 'entry')}, 'heading_path': ' > '.join(h['path'])} for h in held)
        if held:
            c = collections.Counter((h['award'], h['kind']) for h in held)
            log(f'held back (no row): {len(held)}: ' + ', '.join(f'{a} {k} {n}' for (a, k), n in sorted(c.items())))
    write_held()
    if '--sections-only' in args:
        return
    if selftest:
        selftest_links(log)
        others += selftest_other_pages(rows)
    # Venice editions the English pages cover thinly (1932: prizes only; 1946: French and Italian films only; 1970: one film
    # missing). data/venice-additions.csv holds the films and prizes confirmed by at least two independent sources
    # (other-language Wikipedias, the Biennale's own archive at asac.labiennale.org, the prizes), and the short-film prizes the
    # pages leave out, from the Biennale's archive; the sources are in its `sources` column.
    # data/golden-globes-additions.csv: New Star of the Year nominations of 1959-1967, which the ceremony pages give
    # without the film (or leave out); the film from the Globes' own records, confirmed by the film's cast on Wikidata.
    # data/bafta-additions.csv: nominations BAFTA's own results pages list (archived copies) that the ceremony pages leave out,
    # confirmed by Wikipedia's page for the category; its people columns hold the nominees, as BAFTA names them.
    # data/cannes-additions.csv: prizes the festival's own list gives that the English pages leave out (with the period's
    # press where it was found: 1949 music and set design, 1946 Peace Prize).
    # data/berlin-additions.csv: prizes the Berlinale's own awards archive gives that the English pages leave out (mostly the
    # short-film prizes of 1965-2002, the first-feature and documentary awards before the pages list them, the Blue Angel
    # Award of 2003-2005, the audience prizes of 1951 and 1956).
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
    for award, fn, names, qids in (('Venice', 'venice-additions.csv', 'directors', 'director_wikidata'),
                                   ('BAFTA', 'bafta-additions.csv', 'people', 'people_wikidata'),
                                   ('Golden Globes', 'golden-globes-additions.csv', 'people', 'people_wikidata'),
                                   ('Cannes', 'cannes-additions.csv', 'people', 'people_wikidata'),
                                   ('Berlin', 'berlin-additions.csv', 'people', 'people_wikidata')):
        va = os.path.join(here, fn)
        # a main row is added to the years whose page gave main rows, and labelled from those rows: counted over the
        # main rows only, so that a page read for another scope as well admits and labels the same main additions
        pages = {str(r['ceremony_year']): r['ceremony'] for r in rows if r['award'] == award}
        for (aw, y), name in EDITIONS_WITHOUT_PAGE.items():
            if aw == award:
                pages.setdefault(y, name)
        # a row of another scope: the page of its own scope's rows that year, else the main page (never the other way
        # round: a main addition under the name of a parallel section's page was possible until 17 Dec 2026)
        other_pages = {}
        for r in others:
            if r['award'] == award:
                other_pages[(r['scope'], str(r['ceremony_year']))] = r['ceremony']
        if not os.path.exists(va):
            continue
        # the label an added row carries: what the page calls the category that year, else the award's own name for it
        page_label = {}
        for r in rows + others:
            if r['award'] == award:
                page_label.setdefault((r['scope'], str(r['ceremony_year']), r['category']), collections.Counter())[r['category_label']] += 1
        for m in csv.DictReader(open(va, encoding='utf-8')):
            # optional columns scope and section (a file without them holds main rows): a row of another scope is
            # read only when that scope is built
            sc = (m.get('scope') or 'main').strip()
            if sc not in SCOPES:
                sys.exit(f'{fn}: unknown scope {sc!r} ({m["ceremony_year"]}, {m["category"]}, {m["film"]})')
            if sc not in ENABLED:
                continue
            page = pages.get(m['ceremony_year']) if sc == 'main' else other_pages.get((sc, m['ceremony_year']), pages.get(m['ceremony_year']))
            if page is None:
                continue
            seen = page_label.get((sc, m['ceremony_year'], m['category']))
            label = seen.most_common(1)[0][0] if seen else (m.get('category_as_listed') or m['category'])
            who = m[names].replace('|', ', ')
            (rows if sc == 'main' else others).append({'award': award, 'ceremony': page, 'ceremony_year': int(m['ceremony_year']),
                         'category': m['category'], 'category_label': label, 'result': m['result'], 'link': '',
                         'title': m['film'], 'section': 'Added from other sources',
                         'detail': f"{m['film']}{f' ({who})' if who else ''}; sources: {m['sources'] if sc == 'main' and (award, m['ceremony_year']) not in EDITIONS_WITHOUT_PAGE else public_sources(award, m['sources'])}",
                         'people': [], 'people_q': [q for q in m[qids].split('|') if q], 'manual': True,
                         'people_listed': [x.strip() for x in m[names].split('|')],
                         'scope': sc, 'scope_section': (m.get('section') or '').strip(),
                         # optional column note: what the row's note says of an added row (its source, how its IDs were found)
                         'add_note': (m.get('note') or '').strip(),
                         # the item for this row only (a fix keyed on the title would also catch the film's other rows that year)
                         # (a row outside main keeps the title the file gives it, as the Venice rows do)
                         'add_fix': (m['wikidata'], m['film'] if award == 'Venice' or sc != 'main' else None) if m['wikidata'] else None,
                         **({'work_type': 'immersive'} if (m.get('section') or '').strip() in IMMERSIVE_SECTIONS else {})})
    if 'person' in ENABLED:
        others += people_awards_rows(rows, log)
    for r in others:
        for has, title, old, new in READ_FIXES_OTHER.get((r['scope'], r['award'], int(r['ceremony_year']), r['title']), []):
            if has in r['detail']:
                r['title'] = title
                r['detail'] = (new + r['detail'][len(old):]) if r['detail'].startswith(old) else r['detail']
                break
        # Berlin 2023-2026: the pages list the Forum Expanded works inside the Forum's table, marked at the end of the
        # line "[Forum Expanded]" (or "[Forum Expanded Exhibition(s)]"); in the other years, and in the Berlinale's
        # archive, they are a section of their own
        if r['award'] == 'Berlin' and r.get('scope_section') == 'Forum' and r['category'] == 'Forum' \
                and re.search(r'\[[^\[\]]*Forum Expanded[^\[\]]*\]\s*$', r['detail']):
            r['scope_section'] = r['category'] = 'Forum Expanded'
            if r.get('category_label') == 'Forum':
                r['category_label'] = 'Forum Expanded'
        # Berlin 2017 and 2019: the pages list the prizes of the Generation 14plus International Jury under the heading
        # "Generation KPlus"; the Berlinale's own awards list has them as prizes of Generation 14plus
        if r['award'] == 'Berlin' and r.get('scope_section') == 'Generation Kplus' and r['category'].startswith('Generation Kplus – ') \
                and 'Generation 14plus International Jury' in r['category']:
            r['scope_section'] = 'Generation 14plus'
            r['category'] = 'Generation 14plus – ' + r['category'][len('Generation Kplus – '):]
            if r.get('category_label', '').startswith('Generation Kplus – '):
                r['category_label'] = 'Generation 14plus – ' + r['category_label'][len('Generation Kplus – '):]
    log(f'parsed: {len(rows) + len(others)} rows; missing pages: {missing}')
    main_rows, other_rows = rows, others
    stray = sorted({str(r['scope']) for r in other_rows if r['scope'] not in ENABLED} | {str(r['scope']) for r in main_rows if r['scope'] != 'main'})
    if stray:
        sys.exit(f'rows parsed for a scope that is not built or not known, or in the wrong list: {stray}')
    # What the first pass is given, as a checksum: the main rows as parsed and the table that names their categories.
    # Both are settled before any pass runs, where the check after the second pass cannot see a change; the same build
    # with other scopes enabled (or --selftest-scope) must log the same two values as a main-only build.
    log(f'first pass input: {len(main_rows)} main rows {fingerprint(main_rows)}; category links {fingerprint(CATEGORY_LINKS)}')
    # first pass: the main rows, with nothing of the other scopes in sight
    final, dropped, dropped_rows, first = process(main_rows, log, cache)
    frozen = fingerprint(final)
    n_main = len(final)
    if selftest:
        for r in other_rows:  # the rows made up at parse time carried a main category's name until here
            if 'selftest_category' in r:
                r['category'] = r['category_label'] = r.pop('selftest_category')
        log(f'selftest: {len(other_rows)} rows made up at parse time')
        other_rows += selftest_rows(main_rows, final, log, other_rows)
    other_rows += [r for r in first['moved'] if r['scope'] in ENABLED]
    for r in other_rows:
        # a series listed under a "Series" header inside the table of a section that is not one of the festival's own
        # series strands that year (The Idol, Cannes 2023, under Out of Competition): a film row of that section, as
        # series_copy does for the series the main pass leaves out (19 Dec 2026)
        host = (r.get('scope_section') or '')[:-len(' – Series')] if (r.get('scope_section') or '').endswith(' – Series') else ''
        if r['scope'] == 'television' and r['award'] in ('Cannes', 'Venice', 'Berlin') and host and r['result'] == 'selected' \
                and int(r['ceremony_year']) not in SERIES_STRANDS.get((r['award'], host), ()):
            mk = SERIES_MARK.search(r['detail'] or '') or TV_MARK.search(r['detail'] or '')
            r.update(scope='main', scope_section='', category=host, series_film=True, tv_made=mk.group(0) if mk else 'series')
    if other_rows:
        # second pass: it is handed a read-only view of the first pass's table of linked films and nothing else
        log(f'second pass: {len(other_rows)} rows outside main')
        more, dropped2, dropped_rows2, second = process(other_rows, log, cache, first=types.MappingProxyType(
            {'known_award': types.MappingProxyType(first['known_award'])}), selftest=selftest)
        if len(final) != n_main or fingerprint(final) != frozen:
            sys.exit('the second pass changed main rows: nothing written')
        final = final + more
        if second['held']:
            held += second['held']
            write_held()
        for t, n in dropped2.items():
            dropped[t] = dropped.get(t, 0) + n
        dropped_rows = dropped_rows + dropped_rows2
        log(f'second pass: {len(more)} rows; the {n_main} main rows are as the first pass left them')
        if selftest:
            at_parse = collections.Counter((r['category'], r['scope'], r['work_type']) for r in more if r['category'].startswith('Selftest at parse'))
            log(f'selftest rows made up at parse time, as written: {sorted(at_parse.items())}')
            for cat, want in SELFTEST_EXPECT.items():
                got = [r for r in more if r['category'] == cat]
                if len(got) != 1 or any(got[0][c] != v for c, v in want.items()) or got[0]['matched_by'] != 'link':
                    sys.exit(f'selftest: {cat}: expected one row with {want}, got '
                             + str([{c: r[c] for c in list(want) + ['matched_by']} for r in got]))
                log(f'selftest: {cat}: took {want} from the first pass, with its numbers')
            for r in more:
                if r['category'].startswith('Selftest at parse'):
                    continue
                log('selftest row: ' + ' | '.join(f'{c}={r[c]}' for c in ('award', 'ceremony_year', 'category', 'scope', 'work_type', 'film',
                                                                         'matched_by', 'wikidata', 'imdb', 'nominees')))
    check_rows(final)
    dedup = final
    order = {a: i for i, a in enumerate(('Oscars', 'Golden Globes', 'BAFTA', 'Cannes', 'Venice', 'Berlin'))}
    # a stable sort on a key without the scope: the main rows keep the order they have among themselves in a main-only build
    dedup.sort(key=lambda r: (order[r['award']], r['ceremony_year'], r['ceremony'], r['section'], r['category']))
    with open(out_csv, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(dedup[0].keys()))
        w.writeheader()
        w.writerows(dedup)
    with open(out_csv.replace('.csv', '-dropped.csv'), 'w', newline='') as f:  # rows left out because the link is not a film, for review
        w = csv.DictWriter(f, fieldnames=['award', 'ceremony_year', 'category', 'result', 'title', 'link', 'wikidata', 'wikidata_label', 'detail', 'scope'])
        w.writeheader()
        w.writerows(dropped_rows + sub_dropped)
    top = sorted(dropped.items(), key=lambda x: -x[1])[:40]
    log(f'wrote {len(dedup)} rows to {out_csv}; dropped non-film links: {sum(dropped.values())} e.g. {top}')


# Honours to a person or a body with no film named (scope person): the fellowships, career and honorary awards, the
# sponsors' trophies, and the nominees of the honours that have them (BAFTA's Rising Star, the Globes' World Film
# Favorites). They come from one reviewed list, data/people-awards.csv (award, ceremony_year, category, section,
# result, person, person_wikidata, is_body, detail, sources), one line per recipient per honour, made from the
# award's own list with a second source per line where one was found; the ceremony pages give these honours in too
# many layouts to read (the Globes' DeMille pages alone have six), so no page is parsed for them. Rising Star comes
# from the list as well, though its table cell is regular enough for a reader.
# A row of this scope names no film: film and the film's IDs are empty, work_type is no_work, and the recipient is
# in nominees with the three ID columns ("?" for an ID that is not known), as on every other row. A person takes
# the name Wikidata gives (the same person is spelled one way in the whole file) and the IMDb and TMDB numbers the
# people lookup has; a body (is_body = yes: a studio, a school, a company) is written under the name the list gives
# it, with its item and no IMDb or TMDB number, since those columns hold people's numbers; a name without an item is
# written as listed. A duo the list gives as one name with the duo's item (data/people-groups.csv) is one row
# with its members. A line that names a film is not a row of this scope and is not in the list.
PEOPLE_AWARDS_COLS = ('award', 'ceremony_year', 'category', 'section', 'result', 'person', 'person_wikidata', 'is_body', 'detail', 'sources')


def people_awards_rows(main_rows, log):
    """data/people-awards.csv as rows for the second pass. main_rows is read for the name of each year's page only."""
    fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'people-awards.csv')
    if not os.path.exists(fn):
        return []
    pages = {}
    for r in main_rows:
        pages.setdefault((r['award'], str(r['ceremony_year'])), r['ceremony'])
    section_rules()
    sections = set()  # the honours data/sections.csv knows, with or without a heading pattern
    with open(os.path.join(os.path.dirname(fn), 'sections.csv'), encoding='utf-8', newline='') as f:
        for m in csv.DictReader(f):
            if m['section']:
                sections.add((m['award'], m['section']))
    out, seen, no_page = [], set(), collections.Counter()
    with open(fn, encoding='utf-8', newline='') as f:
        rd = csv.DictReader(f)
        if tuple(rd.fieldnames) != PEOPLE_AWARDS_COLS:
            sys.exit(f'data/people-awards.csv: columns {rd.fieldnames}, expected {list(PEOPLE_AWARDS_COLS)}')
        for n, m in enumerate(rd, 2):
            where = f"data/people-awards.csv line {n} ({m['award']} {m['ceremony_year']}, {m['category']}, {m['person']})"
            m = {k: (v or '').strip() for k, v in m.items()}
            if not (m['award'] and m['ceremony_year'].isdigit() and m['category'] and m['section'] and m['person']):
                sys.exit(f'{where}: award, year, category, section and person are all needed')
            if m['result'] not in ('won', 'nominated'):
                sys.exit(f'{where}: result is won or nominated, not {m["result"]!r}')
            if m['is_body'] not in ('', 'yes') or not re.fullmatch(r'(Q\d+)?', m['person_wikidata']):
                sys.exit(f'{where}: is_body is yes or empty, person_wikidata one item or empty')
            if (m['award'], m['section']) not in sections:
                sys.exit(f'{where}: the section {m["section"]!r} is not in data/sections.csv for {m["award"]}')
            k = (m['award'], m['ceremony_year'], m['category'], m['person'])
            if k in seen:
                sys.exit(f'{where}: listed twice')
            seen.add(k)
            page = pages.get((m['award'], m['ceremony_year']))
            if page is None:  # a year this build was not asked for (--globes 80), or one with no page
                no_page[(m['award'], m['ceremony_year'])] += 1
                continue
            single = bool(re.search(r'single source', m['sources'], re.I))
            out.append({'award': m['award'], 'ceremony': page, 'ceremony_year': int(m['ceremony_year']),
                        'category': m['category'], 'category_label': m['category'], 'result': m['result'], 'link': '', 'title': '',
                        'section': 'Added from other sources', 'detail': m['detail'], 'people': [], 'people_q': [], 'manual': True,
                        'scope': 'person', 'scope_section': m['section'],
                        'honour': (m['person'], m['person_wikidata'], m['is_body'] == 'yes'),
                        # what the public file's source column says of the row (merge_sources.py)
                        'listed_in': 'people-awards' + (' single source' if single else '')})
    if no_page:
        log(f'people-awards.csv: {sum(no_page.values())} lines of years without a page in this build left out: {sorted(no_page)}')
    log(f'people-awards.csv: {len(out)} rows of scope person')
    return out


def honoured(r, pwd, groups, log):
    """The recipient of a row of data/people-awards.csv as (names, IMDb numbers, TMDB numbers, items)."""
    name, q, body = r['honour']
    where = f"people-awards.csv, {r['award']} {r['ceremony_year']}, {r['category']}, {name}"
    if not q:
        return [name], ['?'], ['?'], ['?']
    pe = pwd.get(q)
    if pe is None:
        sys.exit(f'{where}: {q} was not looked up')
    if body:
        if pe['person']:
            sys.exit(f'{where}: is_body is yes, and {q} is a human on Wikidata')
        return [name], ['?'], ['?'], [q]
    if pe['person']:
        label = LABEL_QUALIFIER.sub('', pe['label'] or name)
        if label != name:
            log(f'people-awards.csv: {name} is written {label}, as Wikidata names {q} ({r["award"]} {r["ceremony_year"]})')
        return [label], [pe['imdb'] or '?'], [pe['tmdb'] or '?'], [q]
    members = [mq for mq in groups.get(q, [])]
    if members and all(pwd.get(mq, {}).get('person') and pwd[mq]['label'] for mq in members):
        log(f'people-awards.csv: {name} ({q}) written as its members ({r["award"]} {r["ceremony_year"]})')
        return ([LABEL_QUALIFIER.sub('', pwd[mq]['label']) for mq in members], [pwd[mq]['imdb'] or '?' for mq in members],
                [pwd[mq]['tmdb'] or '?' for mq in members], members)
    sys.exit(f'{where}: {q} is not a human on Wikidata, is not marked is_body and is not a duo of data/people-groups.csv')


def fingerprint(rows):
    """A checksum of rows (or of a table), to show afterwards that nothing touched them."""
    return hashlib.sha1(json.dumps(rows, sort_keys=True, ensure_ascii=False, default=sorted).encode('utf-8')).hexdigest()


def split_with_main():
    """(award, category) pairs that main shares with another scope on purpose (the frozen main rows hold a few honours
    and Informativa films whose siblings are elsewhere). From data/sections.csv, column split_with_main."""
    fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'sections.csv')
    out = set()
    if os.path.exists(fn):
        for n, m in enumerate(csv.DictReader(open(fn, encoding='utf-8', newline='')), 2):
            # One convention for the column (17 Dec 2026): empty, or the category name the main rows and this
            # line's rows share, spelled as the `category` column of the dataset spells it. It is the category and
            # not the section because the two can differ (section "FIPRESCI Prize", category "FIPRESCI Prize – Forum").
            # "yes" is not a value here: the other yes/no column of the file, on_own_list, is about something else.
            v = (m.get('split_with_main') or '').strip()
            if v.lower() in ('yes', 'y', 'no', 'n', 'true', 'false', '1', '0'):
                sys.exit(f'data/sections.csv line {n}: split_with_main takes the shared category name, not {v!r}')
            if v:
                out.add((m['award'], v))
    return out


def check_rows(rows):
    """What must hold for every row before the file is written; the build stops on the first kind of break."""
    split = split_with_main()
    bad, cats = [], {}
    for r in rows:
        where = f"{r['award']} {r['ceremony_year']} | {r['category']} | {r['film'] or r['nominees']}"
        if r['scope'] not in SCOPES:
            bad.append(f'scope {r["scope"]!r} is not one of the list: {where}')
        # a row without a film is an award to a person, and says so twice
        if len({r['film'] == '', r['scope'] == 'person', r['work_type'] == 'no_work'}) != 1:
            bad.append(f'film empty, scope person and work_type no_work must go together ({r["scope"]}, {r["work_type"]}): {where}')
        if r['scope'] == 'person' and (not r['nominees'] or any(r[c] for c in ('imdb', 'tmdb', 'wikidata', 'wikipedia', 'tmdb_tv'))
                                       or len({len(r[c].split('|')) for c in ('nominees', 'nominee_imdb', 'nominee_tmdb', 'nominee_wikidata')}) != 1):
            bad.append(f'a row of scope person names its recipient, with the three ID columns aligned, and no film ID: {where}')
        if r['tmdb_tv'] and r['work_type'] != 'tv' and r['scope'] not in LINEUP_SCOPES + ('main',):
            # (in a film section a work made for television is a film row and keeps its television number: see tv_made)
            bad.append(f'tmdb_tv on a row that is not tv: {where}')
        cats.setdefault((r['award'], r['category']), set()).add(r['scope'])
    for (award, cat), ss in sorted(cats.items()):
        if len(ss) > 1 and (award, cat) not in split:
            bad.append(f'category in two scopes of one award ({", ".join(sorted(ss))}): {award} | {cat}')
    if bad:
        sys.exit(f'{len(bad)} rows break the rules of the scope columns; nothing written. The first:\n  ' + '\n  '.join(bad[:40]))


# Scopes whose films may take the IDs of the same title linked elsewhere at the same award that year (KNOWN_SCOPES),
# and those that may also be looked up on Wikidata by title, year and director when the page does not link them
# (TITLE_LOOKUP_SCOPES). A television programme, a podcast, an immersive work, a film shown again as a classic, a
# short of a short-film line-up and a person are never matched by title: the same title there is usually another
# work (17 Dec 2026). An outside jury's prize takes its film from its own link, or from a row of the same award and
# year that links the same title (the film was in one of the festival's sections), and is never searched for.
TITLE_LOOKUP_SCOPES = ('sidebar', 'parallel')
KNOWN_SCOPES = TITLE_LOOKUP_SCOPES + ('independent',)
WORK_OF_SCOPE = {'person': 'no_work', 'television': 'tv', 'podcast': 'podcast'}


def label_outside(label, listed):
    """The film's name on a row outside main: Wikidata's English label, without a year in brackets that the label
    carries and the page's title does not ("Californie (2024)")."""
    if label and re.fullmatch(re.escape(listed) + r'\s+\((?:18|19|20)\d\d\)', label):
        return listed
    return label


def e_is_work(e):
    return bool(e.get('film') or e.get('tv'))


def tv_made_note(r, q, e):
    """The note of a film row for a work made for television that a film section showed."""
    out = ['Made for television, shown in a film programme'
           + (f" ({r.get('scope_section')})" if r.get('scope_section') else '') + ', so the row is a film row (work_type film).']
    if r.get('tv_made'):
        out.append(f'The page says: "{r["tv_made"].strip("()")}".')
    if q and e.get('tv'):
        out.append(f'Wikidata classes the item ({q}, https://www.wikidata.org/wiki/{q}) as a television work'
                   + (' and as a film.' if e.get('film') else ' only, not as a film.'))
    if e.get('imdb'):
        out.append(f"IMDb: {e['imdb']} (https://www.imdb.com/title/{e['imdb']}/); IMDb keeps films, television films, series and "
                   'episodes in one numbering, so this may be the number of the television form.')
    if e.get('tmdb'):
        out.append(f"TMDB lists it as a film: {e['tmdb']} (https://www.themoviedb.org/movie/{e['tmdb']}), in the column tmdb.")
    else:
        out.append('TMDB has no film entry on Wikidata for it, so the column tmdb is empty.')
    if e.get('tmdb_tv'):
        out.append(f"TMDB also lists it as television: {e['tmdb_tv']} (https://www.themoviedb.org/tv/{e['tmdb_tv']}), in the column tmdb_tv.")
    return ' '.join(out)


def work_type_of(r):
    """Kind of work on a row outside main: by rule, not by Wikidata's class. The scope decides for person, television
    and podcast rows; elsewhere the reader may say tv (a series in a parallel section) or immersive; else film."""
    return WORK_OF_SCOPE.get(r['scope']) or r.get('work_type') or 'film'


def title_lookup(r):
    return r['scope'] in TITLE_LOOKUP_SCOPES and work_type_of(r) == 'film' and bool(r['title'])


def takes_known(r):
    # not a line-up row of a classics or parallel section: the same title elsewhere at the award that year can be
    # another film (Mountain, Venice 2015: one in Orizzonti, another in the Critics' Week)
    return r['scope'] in KNOWN_SCOPES and work_type_of(r) == 'film' and bool(r['title']) and not r.get('lineup')


def selftest_parsed(award, year, page_rows):
    """--selftest-scope, at parse time: made-up rows of other scopes among a page's rows, before anything is worked out
    from the page (the people linked once, the Golden Globes rule of 1955-60, the pages and labels of the additions).
    Each would change a main row if that step could see it. They carry a main category's name up to the second pass,
    where they take the name in selftest_category."""
    out = []
    def clone(r, scope, tag, **more):
        d = copy.deepcopy(r)  # its own lists: a shared one would be the very leak this looks for
        d.update(scope=scope, scope_section='Selftest', selftest_category=f'Selftest at parse {tag}', **more)
        out.append(d)
    # a row with linked people, twice more on the page
    with_people = next((r for r in page_rows if r.get('people')), None)
    if with_people is not None and award in ('Golden Globes', 'BAFTA'):
        clone(with_people, 'sidebar', 'people')
        clone(with_people, 'television', 'people tv')
    # a winner in every foreign-language group of the Golden Globes of 1955-60: seen by the rule, it would stop the
    # group's main rows from being marked as winners
    if award == 'Golden Globes' and 1955 <= year <= 1960:
        seen = set()
        for r in page_rows:
            if re.search(r'foreign|non-english', r['category'], re.I) and r['category'] not in seen:
                seen.add(r['category'])
                clone(r, 'parallel', 'foreign', result='won')
    return out


def selftest_other_pages(main_rows):
    """--selftest-scope: for every award and year, one row of another scope from a page of another name, with a main
    category's name and a label of its own. Seen by the additions, it would rename their ceremony or their label
    (the Cannes 1946 additions took such a page's name until 17 Dec 2026)."""
    out, seen = [], set()
    for r in main_rows:
        k = (r['award'], str(r['ceremony_year']))
        if k not in seen and r['award'] != 'Oscars':
            seen.add(k)
            out.append({'award': r['award'], 'ceremony': 'Selftest other page', 'ceremony_year': r['ceremony_year'], 'category': r['category'],
                        'category_label': 'Selftest label', 'result': 'selected', 'link': '', 'title': r['title'], 'section': 'Selftest',
                        'detail': r['title'], 'people': [], 'scope': 'classics', 'scope_section': 'Selftest',
                        'selftest_category': 'Selftest at parse other page'})
    return out


def selftest_links(log):
    """--selftest-scope: a category header read under another scope must leave the main table of category links alone."""
    before = fingerprint(CATEGORY_LINKS)
    name = next(iter(sorted(CATEGORY_LINKS)))
    PARSING[0] = 'television'
    category_of(f'[[Golden Globe Award for {name}|{name}]] [[BAFTA Award for {name}]]')
    category_of('[[Golden Globe Award for Selftest category]]')
    PARSING[0] = 'main'
    if fingerprint(CATEGORY_LINKS) != before or 'Selftest category' not in CATEGORY_LINKS_OTHER.get('television', {}):
        sys.exit('selftest: a header read under another scope changed the main category links')
    log(f'selftest: headers read as television left the main category links alone ({sorted(CATEGORY_LINKS_OTHER["television"])})')


SELFTEST_EXPECT = {}  # category of a made-up row -> the columns it must come out with (checked in main())


def selftest_rows(main_rows, final, log, other_rows=()):
    """--selftest-scope: made-up rows of every other scope for the second pass, modelled on main rows so that each one
    would change or copy a main row if the passes were not kept apart. Nothing is looked up for them. The output is a
    test file: its main rows must equal a main-only build (check_main.py), and the made-up rows are logged."""
    raw = {}
    for r in main_rows:
        raw.setdefault((r['award'], str(r['ceremony_year']), r['title']), r)
    norm = lambda t: re.sub(r'[^0-9a-z]+', ' ', t.lower()).strip()  # as merge_sources.py compares titles
    with_id = {(int(f['ceremony_year']) + d, norm(f['film'])) for f in final if f['imdb'] for d in (-1, 0, 1)}

    def pick(what, test):
        for f in final:
            r = raw.get((f['award'], str(f['ceremony_year']), f['film_as_listed']))
            if r is not None and f['award'] != 'Oscars' and not r.get('manual') and f['film'] == r['title'] and test(f, r):
                log(f"selftest: {what}: {f['award']} {f['ceremony_year']} | {f['category']} | {f['film']} | {f['wikidata']} {f['imdb']}")
                return f, r
        sys.exit(f'selftest: no main row to model on ({what})')
    # T: a main film with no link, matched by title; L: a main film with a link; M: a main film with no ID that no
    # other row could lend one to (so only a made-up row could)
    T = pick('unlinked main film matched by title', lambda f, r: f['matched_by'] == 'title' and f['imdb'] and not r['link'])
    L = pick('linked main film', lambda f, r: f['matched_by'] == 'link' and f['imdb'] and r['link'])
    linked_outside = {o['link'] for o in other_rows if o.get('link')}  # (the rows read from the pages for a built scope)
    # B: another linked main film of a festival, whose item no row of the second pass links, made up or read: the row modelled on it has only its
    # title, takes the film from the first pass's table, and must come out with that film's IMDb number and name
    B = pick('linked main film no row of the second pass links', lambda f, r: f['matched_by'] == 'link' and f['imdb'] and f['tmdb'] and r['link']
             and f['award'] in ('Cannes', 'Venice', 'Berlin') and f['wikidata'] != L[0]['wikidata'] and f['film'] != L[0]['film']
             and r['link'] not in linked_outside)
    SELFTEST_EXPECT['Selftest independent borrower of main'] = {c: B[0][c] for c in ('wikidata', 'imdb', 'tmdb', 'film')}
    M = pick('main film without an ID', lambda f, r: not f['wikidata'] and not f['imdb'] and not r['link'] and len(norm(f['film'])) > 3
             and (int(f['ceremony_year']), norm(f['film'])) not in with_id)
    person = next(q for f in final for q in f['nominee_wikidata'].split('|')[:1] if q.startswith('Q'))

    def row(model, scope, tag='', **more):
        r = model[1]
        d = {'award': r['award'], 'ceremony': r['ceremony'], 'ceremony_year': r['ceremony_year'], 'category': f'Selftest {scope}{tag}',
             'category_label': f'Selftest {scope}{tag}', 'result': 'selected', 'link': '', 'title': r['title'], 'section': 'Selftest',
             'detail': r['title'], 'people': [], 'scope': scope, 'scope_section': 'Selftest'}
        d.update(more)
        return d
    return [
        row(T, 'television'),   # the title of a main film of the same award and year: no title match, no ID, work_type tv
        row(T, 'podcast'),
        row(T, 'person', title='', detail='made-up honour', result='won', people_q=[person], manual=True),  # no film
        row(L, 'independent', manual=True),  # not linked: takes the IDs of the main film linked that year (reads the first pass)
        row(B, 'independent', ' borrower of main'),  # the same, and nothing else in this pass asks Wikidata for the film
        row(L, 'parallel'),     # not linked: a lookup key of its own scope (logged, not sent), then as the row above (a prize row; a line-up row would not)
        row(L, 'sidebar', link=L[1]['link']),  # linked: the IDs through its own link
        row(L, 'classics'),     # not linked: no ID, here or in merge_sources.py
        row(L, 'shorts'),
        row(L, 'sidebar', ' immersive', work_type='immersive'),
        row(T, 'sidebar', ' borrower', manual=True),  # not linked here or in main: the film main found by its title, read from the first pass
        # the linked film's IDs under the title of the main film without an ID: that main row must stay without one
        row(M, 'sidebar', ' lender', manual=True, add_fix=(L[0]['wikidata'], M[1]['title'])),
    ]


# The two passes (17 Dec 2026). The main rows are the dataset as it was before the scope column: adding the other
# scopes must not change one of them. Several steps below let one row decide something for another row of the same
# title, year or page (one lookup per award, year and title, with the people of every such row; the IDs of a film
# linked elsewhere that year; the name a category takes from the articles linked under it; the hand-made tables keyed
# on award, year and title; the removal of repeated rows), so a television programme named like a film could change
# the film's row. Instead of guarding each step, the whole of this function runs twice. main() calls it first with
# the main rows only: no row of another scope exists in that call, and what it returns is checksummed. The second call
# gets the other rows, builds every table afresh from them, and is handed one thing from the first pass, read-only:
# the table of films linked that year at each award. Lookups in the second pass use a key that starts with the scope, so they
# neither read nor overwrite the main rows' entries in cache/unlinked.json; the hand-made tables are empty there.
# Afterwards main() checks the checksum of the main rows again and refuses to write if it changed.
# Before the passes the same holds by construction: main() keeps the rows of the other scopes in a list of their own
# from the moment a page is parsed, so the steps worked out per page and for the additions read main rows only, and
# parse_page gives a row the scope its section was read under, which is what keeps that section's category links out
# of the main table. The log line "first pass input" is the checksum of what the first pass receives; it is the same
# for --scopes main, for any other --scopes and for --selftest-scope, which makes up rows at parse time as well.
def process(rows, log, cache, first=None, selftest=False):
    """Rows as parsed -> finished rows, for the main rows (first is None) or for the rows of the other scopes (first:
    what the main pass lends). Returns the rows, the counts and the list of rows left out, and what it lends."""
    main_pass = first is None
    # what the first pass lends, under a name of its own (a variable called `first` is reused further down for the
    # first names of a duo's members, which emptied this table for every row after one, 17 Dec 2026)
    lent_known = {} if main_pass else first['known_award']
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
    only_main = lambda table: table if main_pass else type(table)()
    row_drops, category_moves, result_fixes, link_fixes = (only_main(t) for t in (ROW_DROPS, CATEGORY_MOVES, RESULT_FIXES, LINK_FIXES))
    people_fixes, song_people, group_link_skip = (only_main(t) for t in (PEOPLE_FIXES, SONG_PEOPLE, GROUP_LINK_SKIP))
    category_links = only_main(CATEGORY_LINKS)
    moved_out = []
    # one name per prize across years: pages link the category article under the title it had then (Golden Globe Award
    # for Best Actor - Motion Picture Drama, now ...Best Actor in a Motion Picture - Drama); follow the redirect and name
    # the category after the article's current title. category_label keeps the page's wording.
    # (the main categories only: the other scopes' categories are named just below)
    cres = resolve({l for ls in category_links.values() for l in ls if CATEGORY_ARTICLE.match(l)}, log, cache)
    current = CATEGORY_CURRENT if main_pass else {}
    for canon, ls in category_links.items():
        for prefix, award in (('Golden Globe', 'Golden Globes'), ('BAFTA', 'BAFTA')):
            titles = {cres[l][0] for l in ls if l.startswith(prefix) and l in cres}
            names = {CATEGORY_ARTICLE.match(x).group(1) for x in titles if CATEGORY_ARTICLE.match(x)}
            if len(names) == 1 and names != {canon}:
                current[(award, canon)] = names.pop()
    if not main_pass:
        # the other scopes, each from the articles its own sections link (CATEGORY_LINKS_OTHER): a television
        # category takes the current title of its article as a film category does, in a table keyed on the scope
        others_links = {sc: ls for sc, ls in CATEGORY_LINKS_OTHER.items() if sc in {r['scope'] for r in rows}}
        cres = resolve({l for by in others_links.values() for ls in by.values() for l in ls if CATEGORY_ARTICLE.match(l)}, log, cache)
        for sc, by in others_links.items():
            for canon, ls in by.items():
                titles = {cres[l][0] for l in ls if l.startswith('Golden Globe') and l in cres}
                names = {CATEGORY_ARTICLE.match(x).group(1) for x in titles if CATEGORY_ARTICLE.match(x)}
                if len(names) == 1 and names != {canon}:
                    current[(sc, 'Golden Globes', canon)] = names.pop()
    for r in rows:
        r['category'] = current.get((r['award'], r['category']) if main_pass else (r['scope'], r['award'], r['category']), r['category'])
    log(f'category names taken from the current article title: {len(current)}')
    if not main_pass:
        for r in rows:
            if r['link'] in TV_UNLINK and work_type_of(r) == 'tv':
                r['link'] = None  # the link is not the programme: the row stays, under its title, without IDs
            if (work_type_of(r) == 'tv' or not lineup_like(r)) and any(p in WRONG_PERSON_LINKS for p in r['people']):  # (those two scopes: further down)
                r['people'] = [p for p in r['people'] if p not in WRONG_PERSON_LINKS]
    res = resolve({r['link'] for r in rows if r['link']}, log, cache)
    # the items television rows name: asked for TMDB's TV-series number as well (see wikidata)
    tv_items = set() if main_pass else {res[r['link']][1] for r in rows if r['link'] and res.get(r['link'], (None, None))[1] and (work_type_of(r) == 'tv' or r.get('tv_made'))} \
        | {r['add_fix'][0] for r in rows if r.get('add_fix') and r['add_fix'][0] and work_type_of(r) == 'tv'}
    other_fixed = set() if main_pass else {v[0] for k, v in LINK_FIXES_OTHER.items() if v[0] and any(
        (r['scope'], r['award'], int(r['ceremony_year']), r['title']) == k for r in rows)}
    tv_items |= {v[0] for k, v in LINK_FIXES_OTHER.items() if v[0] in other_fixed and k[0] in ('television', 'main')}  # (main: the series shown in a film section)
    tv_items |= {TV_SEASONS[q] for q in tv_items if q in TV_SEASONS}
    wd = unqualified(wikidata({v[1] for v in res.values()} | (tv_items if not main_pass else set()), log, cache, need_tv=tv_items))
    if main_pass and 'television' in ENABLED:
        # the television programmes BAFTA honoured in its film categories (main rows, work_type tv): their TV-series
        # number too, when the television scope is built. Only that one value is added to the cache entry of each.
        bafta_tv = {v[1] for r in rows if r['award'] == 'BAFTA' and r['link'] for v in [res.get(r['link'], (None, None))]
                    if v[1] and wd.get(v[1], {}).get('tv') and not wd[v[1]].get('film')}
        wd.update(unqualified(wikidata(bafta_tv, log, cache, need_tv=bafta_tv)))
    for q in FILMS_WIKIDATA_MISFILES:
        if q in wd:
            wd[q]['film'] = True
    if not main_pass:
        # italics on the person instead of the film (see the reader of the independent prizes): where the italic
        # link is not a film and the plain link after "for" or "by" is one, the row is the film's, and the italic
        # link goes with its people
        swap = [r for r in rows if r.get('swap') and res.get(r['link'], (None, None))[1] and not wd.get(res[r['link']][1], {}).get('film')]
        res2 = resolve({r['swap'][0] for r in swap}, log, cache)
        wd.update(unqualified(wikidata({v[1] for v in res2.values()}, log, cache)))
        for r in swap:
            q2 = res2.get(r['swap'][0], (None, None))[1]
            if q2 and wd.get(q2, {}).get('film'):
                log(f"italics on the person, not the film: {r['award']} {r['ceremony_year']} | {r['link']} -> {r['swap'][0]}")
                r['people'] = [r['link']] + [p for p in r['people'] if p not in (r['link'], r['swap'][0])]
                r['link'], r['title'] = r['swap']
                res[r['link']] = res2[r['link']]
    pres = resolve({p for r in rows for p in r['people']}, log, cache)
    fixed_people = {res[r['link']][1] for r in rows if r['link'] and (r['award'], int(r['ceremony_year']), r['title']) in link_fixes and res.get(r['link'], (None, None))[1]}
    # data/bafta-people.csv: the people BAFTA's own results pages name that the ceremony page does not, identified on
    # Wikidata (by the film's credits, an award statement on the person for the film, the person's credits for the film
    # on TMDB or in ACMI's catalogue (17 Dec 2026), or the only person of that name
    # with a fitting occupation, confirmed by a further source: their English Wikipedia article, IMDb, TMDB, ACMI or
    # ČSFD, as the sources column says); added to the row beside the page's own people (16 Dec 2026; before, only to
    # rows that named nobody)
    bafta_people = {}
    bp = os.path.join(here, 'bafta-people.csv')
    if os.path.exists(bp):
        for m in csv.DictReader(open(bp, encoding='utf-8')):
            bafta_people[(int(m['ceremony_year']), m['category'], m['wikidata'] or m['film'])] = [q for q in m['people_wikidata'].split('|') if q]
    # data/people-groups.csv: duos and trios a page links as one name (Coen brothers, Kander and Ebb, Pasek and Paul) and
    # their members on Wikidata; a link to one of them stands for its members. Bands are not in it: a band is credited
    # as a whole on the page, while the award names some of its members (checked one by one)
    groups = {}
    gp = os.path.join(here, 'people-groups.csv')
    if os.path.exists(gp):
        for m in csv.DictReader(open(gp, encoding='utf-8')):
            groups[m['group_wikidata']] = [q for q in m['members_wikidata'].split('|') if q]
    not_films = set() if main_pass else {res[r['link']][1] for r in rows if r['link'] and res.get(r['link'], (None, None))[1]
                                         and not wd.get(res[r['link']][1], {}).get('film')}  # (a person in italics? asked below)
    pwd = unqualified(wikidata_people({v[1] for v in pres.values() if v[1]} | fixed_people | not_films | {q for r in rows for q in r.get('people_q', [])}
                          | {r['honour'][1] for r in rows if r.get('honour') and r['honour'][1]}
                          | {q for qs in bafta_people.values() for q in qs} | {q for qs in people_fixes.values() for q in qs} | {q for qs in song_people.values() for q in qs}
                          | {q for qs in groups.values() for q in qs}, log, cache))
    unlisted = sorted({(pres[p][1], pwd[pres[p][1]]['label']) for r in rows for p in r['people'] if pres.get(p, (0, 0))[1] in pwd
                       and not pwd[pres[p][1]]['person'] and pres[p][1] not in groups
                       and re.search(r' and | & |brothers|sisters', pwd[pres[p][1]]['label'] or '', re.I)})
    if unlisted:
        log('people links to a group not in people-groups.csv (check: a duo goes in; a band is checked row by row): '
            + '; '.join(f'{q} {l}' for q, l in unlisted))
    # a member item that another person item of the same name may duplicate (Severin Fiala, 16 Dec 2026: the duo's item
    # pointed to an empty copy, not the one the films credit)
    by_label = collections.defaultdict(set)
    for q, e in pwd.items():
        if e['person'] and e['label']:
            by_label[e['label']].add(q)
    twins = sorted((mq, pwd[mq]['label']) for ms in groups.values() for mq in ms if mq in pwd and len(by_label[pwd[mq]['label']]) > 1)
    if twins:
        log('people-groups.csv members whose name another person item has (check for a duplicate item): '
            + '; '.join(f'{q} {l} (also {", ".join(sorted(by_label[l] - {q}))})' for q, l in twins))
    link_rejected = []
    lengths = {}  # classics and parallel films: what Wikidata says of their length (film_lengths)
    if not main_pass and not selftest:
        # A film of a classics or parallel section is taken from its link only while the link's item and the row
        # agree on who made it. The pages link many titles that have no article of their own, and the link then
        # lands on another film of that name (Revanche, 1984, on the Austrian film of 2008; Fatherland, 1993, on
        # a film of 2026): when the item names directors, and the row names someone and none of them (no director
        # of the item is linked on it, and no name of one is written on it, by surname or by any word but a first
        # name, spelling variants allowed), the row stays under the title the page gives and the link is not used.
        # A row that names nobody is left as it is, and so is a link in LINK_CONFIRMED.
        own = [r for r in rows if lineup_like(r) and r['link'] and res.get(r['link'], (None, None))[1]
               and wd.get(res[r['link']][1], {}).get('film')]
        credits = directors_of({res[r['link']][1] for r in own}, log, cache)
        for r in own:
            q = res[r['link']][1]
            ds = credits.get(q, {})
            if not ds or any((sc, r['award'], int(r['ceremony_year']), q) in LINK_CONFIRMED
                             for sc in {r['scope'], 'parallel' if r.get('parallel_partner') else r['scope']}):
                continue
            by = re.search(r'\bby\s+(.+)$', r['detail'].split(r['title'], 1)[-1] if r['title'] in r['detail'] else '')  # (after the title: not "presented by")
            said = r.get('by_text', '') if r.get('lineup') else by.group(1) if by else ''
            linked = {pres[p][1] for p in r['people'] if pres.get(p, (0, 0))[1]} if r.get('lineup') or by else set()
            if not (linked or [w for w in name_words(said) if len(w) >= 4 and w not in NOT_A_NAME]):
                continue
            if linked & set(ds) or names_agree(said, ds):
                continue
            link_rejected.append({'award': r['award'], 'ceremony_year': r['ceremony_year'], 'category': r['category'], 'result': r['result'],
                                  'title': r['title'], 'link': r['link'], 'wikidata': q,
                                  'wikidata_label': 'row kept, link not used; the item names other directors: ' + ', '.join(sorted({ns[0] for ns in ds.values() if ns})),
                                  'detail': r['detail'], 'scope': r['scope']})
            r['link'] = None
        log(f'classics and parallel: {len(link_rejected)} film links not used, the item names other directors than the row: '
            + '; '.join(f"{x['award']} {x['ceremony_year']} {x['title']} ({x['wikidata']})" for x in link_rejected))
        # the films of these sections cached before an entry said whether the item is a television work as well
        if tv_flags({res[r['link']][1] for r in own if r['link']}, log, cache):
            wd.update(unqualified(wikidata({res[r['link']][1] for r in own if r['link']}, log, cache)))
        lengths.update(film_lengths({res[r['link']][1] for r in own if r['link']}
                                    | {r['add_fix'][0] for r in rows if r.get('add_fix') and r['add_fix'][0] and lineup_like(r)}
                                    | {v[0] for v in FOUND_ITEMS.values()}, log, cache))
    # the lookup key of a main row is what it always was, so cache/unlinked.json keeps answering; a row of another
    # scope has the scope in front, and its lookups can neither hit nor overwrite a main entry
    key = (lambda r: f"{r['award']}|{r['ceremony_year']}|{r['title']}") if main_pass else \
          (lambda r: f"{r['scope']}:{r['award']}|{r['ceremony_year']}|{r['title']}")
    items = {}
    for r in rows:
        lq = res.get(r['link'], (None, None))[1] if r['link'] else None
        if r['award'] == 'Oscars' or r.get('manual') or (lq and wd.get(lq, {}).get('film')):
            continue  # a link to a film needs no lookup; one to a play, novel or album does
        if not (main_pass or title_lookup(r)):
            continue  # television, podcast, immersive, classics, shorts and person rows are never looked up by title
        it = items.setdefault(key(r), {'year': r['ceremony_year'], 'titles': [], 'people': set(), 'detail': '',
                                       'award': r['award'], 'page': r['ceremony']})
        it['titles'] = list(dict.fromkeys(it['titles'] + alt_titles(r['title'], r['detail'])))
        it['detail'] += ' ' + r['detail']
        it['people'] |= {pres[p][1] for p in r['people'] if pres.get(p, (0, 0))[1] and pwd.get(pres[p][1], {}).get('person')}
    if selftest and not main_pass:
        log(f'selftest: lookup keys of the second pass, not sent: {sorted(items)}')  # a made-up row asks Wikidata nothing
        extra = {}
    else:
        extra = resolve_unlinked(items, log, cache)
        extra.update(resolve_sisters({k: v for k, v in items.items() if k not in extra}, log, cache))
    if not main_pass and extra:
        # A film of a parallel section found by its title keeps the ID only when the director agrees: a director of
        # the item is linked on the row, or one of that director's names is written on its line. The lookup also
        # accepts the only film of a title and year whose item names no director; outside main that is not enough
        strict = {}
        for r in rows:
            if r['scope'] in ('parallel', 'sidebar') and extra.get(key(r)):  # sidebar since 19 Dec 2026 (Adam, La Cinef 2019)
                strict.setdefault(key(r), []).append(r)
        credits = directors_of({extra[k] for k in strict}, log, cache)
        unsure = []
        for k, rs in strict.items():
            ds = credits.get(extra[k], {})
            names = {norm_title(n) for ns in ds.values() for n in ns if len(norm_title(n)) > 4}
            linked = {pres[p][1] for r in rs for p in r['people'] if pres.get(p, (0, 0))[1]}
            if rs[0]['scope'] == 'sidebar':
                # a sidebar film: refused only when the item names a director and the line names another (Hole, La
                # Cinef 2023; Catching Birds, Generation 2023); an item without a director is kept, as the lookup found it
                if ds and (rs[0]['scope'], rs[0]['award'], int(rs[0]['ceremony_year']), extra[k]) not in LINK_CONFIRMED \
                        and not (linked & set(ds) or any(names_agree(r['detail'].split('; sources:')[0], ds) for r in rs)):
                    unsure.append(f"{k} ({extra[k]})")
                    del extra[k]
            elif not (linked & set(ds) or any(n in norm_title(r['detail']) for r in rs for n in names)):
                unsure.append(f"{k} ({extra[k]})")
                del extra[k]
        log(f'parallel and sidebar films found by title: {len(strict) - len(unsure)} kept; {len(unsure)} left without an ID '
            f'(parallel: no director on the item, or another spelling; sidebar: the item names another director): {"; ".join(unsure)}')
    if not main_pass and not selftest:
        # The people of a classics or parallel row. A linked name that lands on a namesake: when the row's film
        # credits a director of exactly that name (the same words, in any order) who is another item than the one
        # the link lands on, the film's director is the person meant (Christian Wagner, Waller's Last Trip: the
        # link is a footballer's article). And the links in WRONG_PERSON_LINKS are left out.
        own = [r for r in rows if lineup_like(r)]
        film_of = lambda r: (res[r['link']][1] if r['link'] and res.get(r['link'], (None, None))[1] and wd.get(res[r['link']][1], {}).get('film')
                             else extra.get(key(r)))
        credits = directors_of({q for q in map(film_of, own) if q}, log, cache)
        meant = []
        for r in own:
            ds = credits.get(film_of(r) or '', {})
            linked = {p: pres[p][1] for p in r['people'] if pres.get(p, (0, 0))[1]}
            for p, pq in linked.items():
                want = sorted(name_words(p))
                d = None if pq in ds else next((d for d, names in ds.items() if d not in linked.values()
                                                and any(sorted(name_words(n)) == want for n in names)), None)
                if d:
                    r['people'] = [x for x in r['people'] if x != p]
                    r['people_q'] = list(r.get('people_q', [])) + [d]
                    meant.append(f"{r['award']} {r['ceremony_year']} {r['title']}: {p} ({pq}) -> {d}")
            r['people'] = [p for p in r['people'] if p not in WRONG_PERSON_LINKS]
        if meant:
            log(f"classics and parallel: {len(meant)} linked names that land on a namesake, replaced by the film's director of that name: " + '; '.join(meant))
            pwd.update(unqualified(wikidata_people({q for r in own for q in r.get('people_q', [])}, log, cache)))
    if not selftest:
        moved = []
        for r in rows:
            for p in [p for p in r['people'] if p in PERSON_LINK_FIXES]:
                r['people'] = [x for x in r['people'] if x != p]
                if PERSON_LINK_FIXES[p] not in r.get('people_q', []):
                    r['people_q'] = list(r.get('people_q', [])) + [PERSON_LINK_FIXES[p]]
                moved.append(f"{r['award']} {r['ceremony_year']} {r['title']}: {p} -> {PERSON_LINK_FIXES[p]}")
        if moved:
            log(f"person links replaced by the person meant (PERSON_LINK_FIXES), {'main' if main_pass else 'outside main'}: {len(moved)}: " + '; '.join(moved))
            pwd.update(unqualified(wikidata_people(set(PERSON_LINK_FIXES.values()), log, cache)))
    tkey = lambda r: (re.sub(r'\W+', '', r['title'].casefold()), r['ceremony_year'])
    # the second pass: the films its rows will take from the first pass's table (below) are items this pass's own
    # links never asked Wikidata for; without them such a row had the item and no IMDb or TMDB number (17 Dec 2026)
    lent = {lent_known[(r['award'],) + tkey(r)][1] for r in rows if takes_known(r) and (r['award'],) + tkey(r) in lent_known}
    wd.update(unqualified(wikidata(set(extra.values()) | {v[0] for v in link_fixes.values() if v[0]} | {r['add_fix'][0] for r in rows if r.get('add_fix')} | other_fixed | lent
                                      | (set() if main_pass else {v[0] for k, v in FOUND_ITEMS.items() if any(k == (r['scope'], r['award'], int(r['ceremony_year']), r['title']) for r in rows)}),
                                      log, cache, need_tv=tv_items)))
    for q in FILM_ANYWAY | (set() if main_pass else FILMS_WIKIDATA_MISFILES):
        if q in wd:
            wd[q]['film'] = True
    # a film the same year's ceremonies link properly elsewhere (A Majority of One has a film link at the Oscars)
    known = {}
    # the same per award: what the second pass may read (a row outside main takes a film from its own award and
    # year only), and what it builds for its own rows
    known_award = {}
    # the films a classics or parallel section's line-up links: read by that section's own prize rows only
    known_lineup = {}
    for r in rows:
        if not main_pass and lineup_like(r):
            if r.get('lineup') and r['link'] and res.get(r['link'], (None, None))[1] and wd.get(res[r['link']][1], {}).get('film'):
                known_lineup.setdefault((r['award'], r.get('scope_section', '')) + tkey(r), res[r['link']])
            continue  # (and none of these rows lends to a row of another scope)
        if (main_pass or takes_known(r)) and r['link'] and res.get(r['link'], (None, None))[1] and wd.get(res[r['link']][1], {}).get('film'):
            known.setdefault(tkey(r), res[r['link']])
            known_award.setdefault((r['award'],) + tkey(r), res[r['link']])
    final, dropped, dropped_rows = [], {}, list(link_rejected)
    held_back = []

    def series_copy(r):
        # A series the main pass leaves out of one of the festival's own sections (marked "(series)" or "(6 episodes)"
        # on the page, or linked to an item Wikidata classes as television and not as a film): the main rows stay
        # without it, as before, and a copy goes to the second pass as a row of scope television, section "<the
        # section it was shown in> – Series", category the same. Only a line-up row: a prize row would carry a main
        # prize's name into another scope, and stays in the dropped file alone.
        if r['result'] != 'selected' or r.get('manual'):
            return
        host = category_name(r['award'], r['category'], r.get('section', ''), int(r['ceremony_year']), r['category_label'], 'main')
        if r['award'] == 'Venice' and host == 'In Competition':
            host = VENICE_NO_COMPETITION.get(int(r['ceremony_year']), host)
        host = re.sub(r'^Out of Competition - ', '', host)  # "Out of Competition - Berlinale Special" (2020) is the Berlinale Special
        name = host + ' – Series'
        yr = int(r['ceremony_year'])
        if (r['award'], host) in SERIES_STRANDS and yr in SERIES_STRANDS[(r['award'], host)]:
            moved_out.append(dict(copy.deepcopy(r), scope='television', scope_section=name, category=name, category_label=r['category_label']))
        else:
            # no series strand of the festival's own that year: the series was shown in a film programme, so it is a
            # row of that section (scope main), work_type film, with the television numbers in tmdb_tv and a note
            # (decided 18 Dec 2026; checked against the festivals' own lists, 19 Dec 2026)
            mk = SERIES_MARK.search(r['detail'] or '') or TV_MARK.search(r['detail'] or '')
            moved_out.append(dict(copy.deepcopy(r), scope='main', scope_section='', category=host, series_film=True,
                                  tv_made=mk.group(0) if mk else ''))

    def same_title_film(r):
        # outside main: the same title linked at the same award that year, in the row's own pass, else in the
        # main rows (read, never written)
        tk = tkey(r)
        ak = (r['award'],) + tk
        kn = known.get(tk) if main_pass else (known_award.get(ak) or lent_known.get(ak)) if takes_known(r) else None
        if not main_pass and lineup_like(r) and not r.get('lineup'):
            # a prize of a classics or parallel section: the film its own line-up links that year; for a parallel
            # section, else as above
            own = known_lineup.get((r['award'], r.get('scope_section', '')) + tk)
            return (own, True) if own else (kn if r['scope'] != 'classics' else None, False)
        return kn, False

    # A line-up row outside main without a link (a film on a festival's own list, a sidebar entry) takes the film of
    # the same title linked elsewhere at the festival that year only when that film's director is named on its line:
    # two films of one title in one year are common (Honey, Berlin 2010: the Golden Bear winner and a 12-minute
    # work of the Forum Expanded)
    def unlinked_lineup(r):
        return not main_pass and not selftest and r['result'] == 'selected' and lineup_like(r) and not (r['link'] and wd.get(res.get(r['link'], (None, None))[1], {}).get('film'))
    title_credits = {} if main_pass or selftest else directors_of({kn[1] for r in rows if unlinked_lineup(r) and not wd.get(extra.get(key(r)) or '', {}).get('film')
                                                       for kn, own in [same_title_film(r)] if kn and not own and kn[1]}, log, cache)
    refused = []
    found_used = set()

    for r in rows:
        wt = 'film' if main_pass else work_type_of(r)  # a main row: film, or tv by Wikidata's class (tv_kept below), as before
        art, q = res.get(r['link'], (None, None)) if r['link'] else (None, None)
        by_title = False
        if not (q and wd.get(q, {}).get('film')) and extra.get(key(r)) and wd.get(extra[key(r)], {}).get('film'):
            art, q, by_title = None, extra[key(r)], True
        elif not (q and wd.get(q, {}).get('film')):
            kn, own = same_title_film(r)
            if kn and not own and unlinked_lineup(r):
                ds = title_credits.get(kn[1], {})
                linked = {pres[p][1] for p in r['people'] if pres.get(p, (0, 0))[1]} | set(r.get('people_q', []))
                if not (linked & set(ds) or names_agree(r['detail'].split('; sources:')[0], ds)):
                    refused.append(f"{r['award']} {r['ceremony_year']} {r.get('scope_section', '')}: {r['title']} ({kn[1]})")
                    kn = None
            if kn:
                art, q = kn
                if not main_pass and r.get('add_note') and 'so the row has no IDs' in r['add_note']:
                    # an added row whose own search found nothing: say where its IDs come from instead
                    r['add_note'] = (re.sub(r'(, so the row has no IDs)(?=[.:])', '', r['add_note'], count=1)
                                     .replace('No Wikidata item was found by its title, director and year.',
                                              'Its own search on Wikidata (title, director and year) found no item.')
                                     + ' Its IDs are those of the same film as the English Wikipedia page links it elsewhere at the festival that year.')
        fix = r.get('add_fix') or (None if r.get('manual') else link_fixes.get((r['award'], int(r['ceremony_year']), r['title'])))
        if not fix and not main_pass and not r.get('manual'):
            fix = LINK_FIXES_OTHER.get((r['scope'], r['award'], int(r['ceremony_year']), r['title']))
            found = FOUND_ITEMS.get((r['scope'], r['award'], int(r['ceremony_year']), r['title']))
            if not fix and found and not q and wd.get(found[0], {}).get('film'):  # only a row the page leaves without a link (or with a red link)
                fix = (found[0], r['title'])
                r['found_note'] = found[1]
                found_used.add((r['scope'], r['award'], int(r['ceremony_year']), r['title']))
        linked_person = None
        if fix:
            pe = pwd.get(q) if q else None
            if pe and pe.get('person'):  # the link was the winner: keep them as the nominee
                linked_person = (pe['label'] or r['title'], pe['imdb'] or '?', pe['tmdb'] or '?', q)
            art, q, by_title = None, fix[0] or None, False
        if not main_pass and wt == 'podcast' and q and (pwd.get(q, {}).get('person') or e_is_work(wd.get(q, {}))):
            # a podcast whose link lands on its host's article, or on a film or programme: no ID from it
            log(f"podcast link that is not the podcast: {r['award']} {r['ceremony_year']} | {r['title']} -> {r['link']} ({q})")
            art, q = None, None
        season = not main_pass and wt == 'tv' and q in TV_SEASONS
        if season:
            art, q = None, TV_SEASONS[q]  # the series the season is part of gives the IDs; the title stays the season's
        e = wd.get(q, {}) if q else {}
        if not main_pass and wt == 'film' and r['award'] in ('Cannes', 'Venice', 'Berlin') and SERIES_MARK.search(r['detail']) \
                and not lineup_like(r) and not r.get('series_film'):
            wt = 'tv'  # outside main a series shown at a festival is a row, marked as television (not in a film section: see tv_made)
        if main_pass and r['award'] in ('Cannes', 'Venice', 'Berlin') and SERIES_MARK.search(r['detail']):
            # a series shown at a festival (festival series are left out by choice), even when Wikidata calls it a film or has no item
            series_copy(r)
            dropped[r['title']] = dropped.get(r['title'], 0) + 1
            dropped_rows.append({'award': r['award'], 'ceremony_year': r['ceremony_year'], 'category': r['category'], 'result': r['result'],
                                 'title': r['title'], 'link': r['link'], 'wikidata': q or '', 'wikidata_label': 'series (listing)', 'detail': r['detail'], 'scope': r['scope']})
            continue
        drop = row_drops.get((r['award'], int(r['ceremony_year']), r['title'], r['category'])) or row_drops.get((r['award'], int(r['ceremony_year']), r['title']))
        if not main_pass:
            drop = OUTSIDE_DROPS.get((r['scope'], r['award'], int(r['ceremony_year']), r['title'], r['category']))
        mv = main_pass and (SCOPE_MOVES.get((r['award'], int(r['ceremony_year']), r['title'], r['category'])) or SCOPE_MOVES.get((r['award'], int(r['ceremony_year']), r['title'])))
        if mv:
            # a row of another scope listed in a main section: left out here, and a copy kept for the second pass
            # (drop is set: check_scope_moves made sure the key is in ROW_DROPS)
            moved_out.append(dict(copy.deepcopy(r), scope=mv[0], scope_section=mv[1], category=mv[2]))
        if drop:
            dropped[r['title']] = dropped.get(r['title'], 0) + 1
            dropped_rows.append({'award': r['award'], 'ceremony_year': r['ceremony_year'], 'category': r['category'], 'result': r['result'],
                                 'title': r['title'], 'link': r['link'], 'wikidata': q or '',
                                 'wikidata_label': drop, 'detail': r['detail'], 'scope': r['scope']})
            continue
        tv_kept = main_pass and r['award'] == 'BAFTA' and bool(q) and not e.get('film') and e.get('tv')  # BAFTA honoured TV programmes in its film-section categories: kept and marked
        if not main_pass and wt == 'tv' and q and not (e.get('film') or e.get('tv') or q in TV_ANYWAY):
            # a television row whose link is neither a film nor a television programme on Wikidata (a network, a
            # person, a book, a franchise): no row, and a line in the dropped file to check
            dropped[r['title']] = dropped.get(r['title'], 0) + 1
            dropped_rows.append({'award': r['award'], 'ceremony_year': r['ceremony_year'], 'category': r['category'], 'result': r['result'],
                                 'title': r['title'], 'link': r['link'], 'wikidata': q, 'wikidata_label': 'not a television work: ' + e.get('label', ''),
                                 'detail': r['detail'], 'scope': r['scope']})
            continue
        if main_pass and r['award'] in ('Cannes', 'Venice', 'Berlin') and r['link'] and q and not e.get('film') and e.get('tv') and not tv_kept:
            series_copy(r)  # (dropped just below, as before)
        own_section = not main_pass and (lineup_like(r) or bool(r.get('series_film')))
        # a work made for television shown in a film section (a television film, a series, an episode): a film row
        # of that section, because that is how the programme showed it (18 Dec 2026). The film numbers come first
        # (imdb, tmdb), TMDB's television number goes to tmdb_tv, and the note says how the databases class it
        # Not, among a festival's own classics, a link to an item that is a television work only when the page says
        # nothing of a series: such a link is often the programme an entry belongs to or a namesake, not what was
        # shown (an episode linked to its anthology series, a film linked to an earlier series of the same name).
        # That row keeps the page's title, takes no IDs, and its note says what the link was
        tv_unsure = own_section and r['scope'] == 'classics' and wt == 'film' and bool(q and e.get('tv') and not e.get('film')) \
            and not r.get('tv_made') and not fix
        tv_made = own_section and wt == 'film' and not tv_unsure and (bool(r.get('tv_made')) or bool(q and e.get('tv')))
        unsure_note = (f"The page links this entry to a television work, \"{e.get('label') or r['link']}\" ({q}, "
                       f'https://www.wikidata.org/wiki/{q}), which Wikidata does not class as a film. Whether that item is the work that '
                       'was shown, the series it belongs to or a namesake was not settled, so the row keeps the title the page gives and '
                       'takes no IDs from the link.') if tv_unsure else ''
        length_note = ''
        if own_section and q and not tv_unsure and not r.get('short_note') and not r.get('add_note'):
            ln = lengths.get(q, {})
            mins = ln.get('minutes') or []
            if ln.get('short') or (mins and max(mins) < 60):
                length_note = ('The page does not mark it, but ' + ('Wikidata classes this film as a short film' if ln.get('short') else 'this is a short or medium-length film')
                               + (f" (running time on Wikidata: {', '.join(str(m) for m in mins)} minutes)" if mins else ' (no running time on Wikidata)')
                               + f', item {q}. It is a row of the section that showed it; this file draws no line between short and '
                               'feature films inside a section.')
        if own_section and r['link'] and q and not e.get('film') and not tv_made and wt == 'film' and not fix and (
                r.get('lineup') or not pwd.get(q, {}).get('person') or re.search(r'\bby\b', r['detail'])):
            # a film of a classics or parallel section whose link lands on something that is not a film (a newsreel
            # series, the novel, the article of its director, a television programme among the classics): the film
            # was shown, or given the prize, all the same. The row stays, under the title the page gives, without
            # IDs, and the link goes to the dropped file to be looked at
            dropped_rows.append({'award': r['award'], 'ceremony_year': r['ceremony_year'], 'category': r['category'], 'result': r['result'],
                                 'title': r['title'], 'link': r['link'], 'wikidata': q, 'wikidata_label': 'row kept without IDs; the link is not a film: ' + (e.get('label') or pwd.get(q, {}).get('label') or ''),
                                 'detail': r['detail'], 'scope': r['scope']})
            art, q, e = None, None, {}
        if r['link'] and q and not e.get('film') and not tv_kept and not tv_made and wt == 'film':  # outside main a row that is tv, a podcast or immersive by rule keeps its link
            if not main_pass and pwd.get(q, {}).get('person') and not re.search(r'\bby\b', r['detail']):
                # the line's italic link is a person and it names no film: an award to a person, for the rows of
                # scope person (Cesare Zavattini, Pietro Bianchi Award, Venice 1979). Not a film linked to the
                # person it is named after (''[[Placido Rizzotto]]'' by Pasquale Scimeca, Venice 2000): that one
                # is a wrong link, and stays in the dropped file
                held_back.append({'award': r['award'], 'year': r['ceremony_year'], 'page': r['ceremony'], 'path': r['section'].split(' > '),
                                  'scope': r['scope'], 'section': r.get('scope_section', ''), 'kind': 'person', 'entry': r['detail']})
            dropped[r['title']] = dropped.get(r['title'], 0) + 1
            dropped_rows.append({'award': r['award'], 'ceremony_year': r['ceremony_year'], 'category': r['category'], 'result': r['result'],
                                 'title': r['title'], 'link': r['link'], 'wikidata': q, 'wikidata_label': e.get('label', ''), 'detail': r['detail'], 'scope': r['scope']})
            continue
        names, nms, tms, pqs = [], [], [], []
        from_group = set()
        for p in r['people']:
            pq = pres.get(p, (None, None))[1]
            pe = pwd.get(pq) if pq else None
            if pe and pe['person'] and pq not in pqs:
                names.append(pe['label'] or p)
                nms.append(pe['imdb'] or '?')
                tms.append(pe['tmdb'] or '?')
                pqs.append(pq)
            elif pe and not pe['person'] and pq in groups and (r['award'], int(r['ceremony_year']), r['title'], r['category']) not in group_link_skip:
                # a duo linked as one name: the members the line names ("Joel Coen – Fargo" is Joel alone), or all of
                # them when it names none ("The Pang Brothers", or a song line naming only the song)
                # A member is named by its first name or a short form of it ("Ben" for Benny, "Daniel" for Dan), by a
                # surname no other member has, or by a shared surname when the line gives none of those members' first
                # names ("Zucker-Abrahams-Zucker")
                members = [mq for mq in groups[pq] if pwd.get(mq, {}).get('person') and pwd[mq]['label']]
                words = re.findall(r"[^\W\d_][\w'’]*", r['detail'] or '')
                first = {mq: pwd[mq]['label'].split()[0] for mq in members}
                surname = {mq: pwd[mq]['label'].split()[-1] for mq in members}
                by_first = {mq for mq in members if any(w == first[mq] or (min(len(w), len(first[mq])) >= 3 and
                            (w.startswith(first[mq]) or first[mq].startswith(w))) for w in words)}
                named = [mq for mq in members if mq in by_first or (surname[mq] in words and (
                         list(surname.values()).count(surname[mq]) == 1 or
                         not any(o in by_first for o in members if surname[o] == surname[mq])))]
                for mq in named or members:
                    me = pwd[mq]
                    if mq not in pqs:
                        names.append(me['label']); nms.append(me['imdb'] or '?'); tms.append(me['tmdb'] or '?'); pqs.append(mq)
                        from_group.add(mq)
        for pq in r.get('people_q', []):
            pe = pwd.get(pq)
            if pe and pe['person'] and pq not in pqs:
                # (an item without an English label: the name as the added line gives it, when the line names as many people as it has items)
                listed = r.get('people_listed') or []
                as_listed = listed[r['people_q'].index(pq)] if not main_pass and len(listed) == len(r['people_q']) else ''
                names.append(pe['label'] or as_listed or pq); nms.append(pe['imdb'] or '?'); tms.append(pe['tmdb'] or '?'); pqs.append(pq)
        if linked_person and linked_person[3] not in pqs:
            names.append(linked_person[0]); nms.append(linked_person[1]); tms.append(linked_person[2]); pqs.append(linked_person[3])
        if r.get('honour'):  # a row of data/people-awards.csv: the recipient, a person or a body, and nobody else
            if main_pass or r['scope'] != 'person' or r['title'] or r['link'] or names:
                sys.exit(f"a row of data/people-awards.csv with a film or outside the second pass: {r['award']} {r['ceremony_year']} {r['category']}")
            names, nms, tms, pqs = honoured(r, pwd, groups, log)
        if main_pass and r['award'] == 'Venice' and r['category'] == 'In Competition' and re.search(r'Orizzonti|Horizons', r['section']):
            # 2020: the page puts an "In Competition" heading inside the Orizzonti section (the Biennale's archive: "Orizzonti - Concorso")
            r['category'] = r['category_label'] = 'Orizzonti'
        cat = r['category']
        if main_pass and r['award'] == 'Venice' and cat == 'In Competition':
            # 1969-1971 had no competition and no prizes: the Biennale's archive and Italian Wikipedia call the main
            # section "Film invitati" (1969, 1970) and "Film selezionati" (1971)
            cat = VENICE_NO_COMPETITION.get(int(r['ceremony_year']), cat)
        if main_pass and r['award'] == 'BAFTA' and cat == 'Best Documentary Film':  # BAFTA 1953 and 1955; the Golden Globes' award keeps this name
            cat = 'Best Documentary'
        # a short-film prize named like a feature prize matches on its prefixed name only, or the label ("Prix spécial du
        # Jury") would make it the feature prize again
        shortened = cat.startswith('Short Film ') and not re.search(r'short', r['category_label'], re.I)
        cat = category_name(r['award'], cat, r.get('section', ''), int(r['ceremony_year']), '' if shortened else r['category_label'], r['scope'])
        cat = current.get((r['award'], cat) if main_pass else (r['scope'], r['award'], cat), cat)  # a spelling fixed by the table may name a renamed article
        moved = category_moves.get((r['award'], int(r['ceremony_year']), r['title'], cat)) or category_moves.get((r['award'], int(r['ceremony_year']), r['title']))
        if moved:
            cat = moved[0]
        if main_pass and r['award'] == 'BAFTA':  # the people BAFTA's own list names that the page does not
            for pq in bafta_people.get((int(r['ceremony_year']), cat, q or r['title']), []):
                pe = pwd.get(pq)
                if pe and pe['person'] and pq not in pqs:
                    names.append(pe['label'] or pq); nms.append(pe['imdb'] or '?'); tms.append(pe['tmdb'] or '?'); pqs.append(pq)
        if True:  # a row with no people, or one whose page names only some of them
            song = re.match(r'\s*"([^"]+)"', r['detail'] or '')
            for pq in people_fixes.get((r['award'], int(r['ceremony_year']), r['title'], cat), []) + \
                    (song_people.get((r['award'], int(r['ceremony_year']), r['title'], song.group(1)), []) if song else []):
                pe = pwd.get(pq)
                if pe and pe['person'] and pq not in pqs:
                    names.append(pe['label'] or pq); nms.append(pe['imdb'] or '?'); tms.append(pe['tmdb'] or '?'); pqs.append(pq)
        id_fix = {} if main_pass else ID_FIXES_OTHER.get((r['scope'], r['award'], int(r['ceremony_year']), r['title']), {})
        final.append({'award': r['award'], 'ceremony_year': r['ceremony_year'], 'ceremony': r['ceremony'],
                      'category': cat, 'category_label': moved[1] if moved else VENICE_NO_COMPETITION.get(int(r['ceremony_year'])) if main_pass and r['award'] == 'Venice' and r['category'] == 'In Competition' and int(r['ceremony_year']) in VENICE_NO_COMPETITION else r['category_label'].rstrip('.'),  # a stray full stop on a heading (1973 Globes song)
                      'result': result_fixes.get((r['award'], int(r['ceremony_year']), r['title']), r['result']),
                      'film': (fix[1] if fix and fix[1] is not None else r['title'] if (by_title and not fix) or season or (not main_pass and wt == 'podcast') else LABEL_FIXES.get(q) or (e.get('label') if main_pass else label_outside(e.get('label'), r['title']))) or r['title'], 'film_as_listed': r['title'],
                      'matched_by': r.get('listed_in') or ('manual' if fix else 'title' if by_title else ('link' if q else '')),
                      'work_type': 'tv' if tv_kept else wt, 'wikipedia': art or '', 'wikidata': q or '', 'imdb': e.get('imdb', ''), 'tmdb': id_fix.get('tmdb', e.get('tmdb', '')),
                      'section': r['section'], 'detail': r['detail'],
                      'nominees': '|'.join(LABEL_QUALIFIER.sub('', n) for n in names), 'nominee_imdb': '|'.join(nms), 'nominee_tmdb': '|'.join(tms),
                      'nominee_wikidata': '|'.join(pqs),
                      # scope: the part of the award the row belongs to, on the row since it was parsed. scope_section:
                      # the programme, jury or honour inside the scope (the public file's `section`; the `section`
                      # above is the page's heading path and stays in this file only). tmdb_tv: TMDB's TV-series
                      # number, on tv rows only (not read from Wikidata yet)
                      'scope': r['scope'], 'scope_section': r.get('scope_section', ''),
                      'tmdb_tv': id_fix.get('tmdb_tv', e.get('tmdb_tv', '') if (tv_kept or wt == 'tv' or tv_made) else ''),
                      # what the build itself knows that a reader of the row should be told (joined with data/notes.csv in the merge)
                      'auto_note': ' '.join(x for x in (r.get('add_note', ''), r.get('found_note', ''), tv_made_note(r, q, e) if tv_made else '', unsure_note, r.get('short_note', ''), length_note) if x)})
    if main_pass:
        add_unlinked_directors(final, log, cache)
        # what the second pass may read, completed: the film of every finished main row, under the title the page
        # lists it by, also where the main row found it by its title or through a fix (the page links Dry Season to
        # the season of the year, Venice 2006). Only where the award's main rows of that year agree on one film.
        films = {}
        for f in final:
            if f['wikidata'] and f['work_type'] == 'film' and f['award'] != 'Oscars':
                k = (f['award'], re.sub(r'\W+', '', f['film_as_listed'].casefold()), f['ceremony_year'])
                films.setdefault(k, {})[f['wikidata']] = f['wikipedia'] or None
        for k, found in films.items():
            if len(found) == 1:
                known_award.setdefault(k, next((art, q) for q, art in found.items()))
    elif not selftest:  # people named without a link: for the films only (a made-up row asks Wikidata nothing)
        add_unlinked_directors([r for r in final if r['work_type'] == 'film' or lineup_like(r)], log, cache)
    if not main_pass:
        # A partner's prize read under a parallel section's heading that the page also lists under the prize's own
        # heading (the Lanterna Magica Award to Equilibrium, Venice 2017): one row, the one under its own heading. Same
        # award, year and film, and the two prize names share a word of their own (not award, prize, best...)
        par = {m['section'] for ms in section_rules().values() for m in ms if m['scope'] == 'parallel'}
        plain_words = {'award', 'awards', 'prize', 'prix', 'premio', 'the', 'for', 'best', 'film', 'of', 'di', 'la', 'il', 'de',
                       'special', 'mention', 'menzione', 'speciale', 'to', 'a', 'and', 'in', 'du', 'des', 'le', 'short', 'shorts',
                       'feature', 'films', 'jury', 'italian', 'european', 'international', 'debut', 'first', 'young', 'new',
                       'director', 'actor', 'actress', 'screenplay', 'audience', 'people', 'choice', 'grand'}
        def own_words(cat, sect=''):
            if sect and cat.startswith(sect + ' – '):
                cat = cat[len(sect) + 3:]
            return {w for w in re.findall(r'[a-z0-9]+', unicodedata.normalize('NFKD', cat).encode('ascii', 'ignore').decode().lower())
                    if w not in plain_words and len(w) > 2}
        index = collections.defaultdict(list)
        for r in final:
            if r['scope'] == 'independent' and r['scope_section'] not in par:
                index[(r['award'], r['ceremony_year'], r['wikidata'] or norm_title(r['film_as_listed']))].append(r)
        keep = []
        for r in final:
            if r['scope'] == 'independent' and r['scope_section'] in par:
                mine = own_words(r['category'], r['scope_section'])
                twin = next((o for o in index.get((r['award'], r['ceremony_year'], r['wikidata'] or norm_title(r['film_as_listed'])), [])
                             if mine & own_words(o['category'])), None)
                if twin:
                    log(f"partner's prize under {r['scope_section']} also under its own heading: {r['award']} {r['ceremony_year']} "
                        f"{r['category']} | {r['film_as_listed']} = {twin['category']}: one row kept")
                    continue
            keep.append(r)
        final = keep
    seen, dedup = set(), []
    for r in final:
        # a pass holds main rows only or none, so the scope in the key cannot join or part two main rows; outside
        # main the people are in it too, since two rows of one honour differ in nothing else
        key = (r['award'], r['ceremony'], r['category'], r['wikidata'] or r['film_as_listed'], r['result'], r['detail'], r['scope']) + \
              (() if main_pass else (r['nominees'],))
        if lineup_like(r) and r['result'] == 'selected' and r['wikidata']:
            # one row per film per section per year: a film a page lists twice in one line-up (in two of a
            # retrospective's programmes, or once among the features and once more below) is one row
            key = (r['award'], r['ceremony'], r['category'], r['wikidata'], r['result'], r['scope'])
        if key in seen:
            continue
        seen.add(key)
        dedup.append(r)
    if not main_pass and not FOUND_ITEMS and not selftest:
        log("data/found-items.csv: not found or empty: page rows without a link get no items from it")
    if not main_pass and FOUND_ITEMS and not selftest:
        unused = sorted(f'{k[1]} {k[2]} {k[3]}' for k in FOUND_ITEMS if k not in found_used)
        log(f"found-items.csv: {len(found_used)} of {len(FOUND_ITEMS)} lines used" + (f"; not used (no such row, the row has a link by now, or the item is not a film): {'; '.join(unused)}" if unused else ''))
    if refused:
        log(f"line-up rows not given the film of the same title that year, its director is not on the line: {len(refused)}: {'; '.join(sorted(refused))}")
    return dedup, dropped, dropped_rows, {'known_award': known_award, 'moved': moved_out, 'held': held_back}


if __name__ == '__main__':
    main()
