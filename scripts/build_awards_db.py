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
                                    [--scopes main|all|LIST] [--offline] [--sections-only]
The cache keeps each page's wikitext; delete a page's file to fetch it again
(e.g. after a ceremony, to pick up the winners).

--scopes: which parts of each award to build: main (the default: the film categories, official selections and
prizes described above), all, or a comma-separated list of main, television, podcast, shorts, sidebar, classics,
parallel, independent, person. Every row carries its scope; only main is built so far.
The main rows are built first and on their own, exactly as before the column existed; the rows of the other scopes
are built in a second pass that reads the first and cannot change it (see the note above main()).
--offline: build from the cache alone. Any request to Wikipedia or Wikidata raises instead of being sent. What an
earlier build looked up and did not find (a link with no article, a recent film with no Wikidata item) stays not
found instead of being asked again, and is counted in the log.
--sections-only: read the pages, write OUT-skipped-sections.csv and stop. That file is written by every build: one
line per section, in-table sub-section or "(short)" mark the main rules leave out, with what data/sections.csv makes
of it (a scope and section, "not data", or unmapped). Nothing in it becomes a row yet.
"""
import collections, copy, csv, difflib, hashlib, json, os, re, sys, time, types, unicodedata, urllib.error, urllib.parse, urllib.request

UA = {'User-Agent': 'film-awards-db/0.1 (https://github.com/fluzao/film-awards-db)'}
_last = [0.0]
OFFLINE = [False]  # --offline: every request goes through get(), which then raises instead of fetching
# the parts of an award a row can belong to (the scope column); main is what the build covered before the column existed
SCOPES = ('main', 'television', 'podcast', 'shorts', 'sidebar', 'classics', 'parallel', 'independent', 'person')
ENABLED = {'main'}  # set by --scopes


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
        except (urllib.error.URLError, TimeoutError, ConnectionError):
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
}

# Rows a page lists inside a main section that belong to another scope (an independent jury's prize in the list of
# the festival's own, a film of a side section listed in the competition):
# (award, year, title as listed[, category]) -> (scope, section, category). The main pass leaves such a row out, as it
# did before (most are in ROW_DROPS too, which keeps the reason); when its scope is built, the second pass takes the
# row up again with the scope, section and category given here. Empty until the first scope is enabled.
SCOPE_MOVES = {
}

CATEGORY_MOVES = {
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
    ('Venice', 1940, 'Der Postmeister'): ('Mussolini Cup – Best Foreign Film', 'Mussolini Cup'),
    ('Venice', 1940, 'The Siege of the Alcazar'): ('Mussolini Cup – Best Italian Film', 'Mussolini Cup'),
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
}
# a result the page leaves unmarked or marks wrongly: (award, year, title as listed) -> result
# (award, ceremony year, title as listed, category) -> people's Wikidata items, added to the row's people: for a page that
# misspells or romanises a name differently from Wikidata, or names a person without a link (checked by hand, 16 Dec 2026)
PEOPLE_FIXES = {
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
LABEL_FIXES = {'Q778772': 'Odd Man Out', 'Q137393022': 'De Gaulle'}  # label read "Roman Polanski: Odd Man Out", 15 Dec 2026
# People whose English label on Wikidata is misspelt, where the English Wikipedia title, IMDb and the award's listing agree (16 Dec 2026)
PERSON_LABEL_FIXES = {
    'Q29564107': 'Billie Eilish',            # label "Billie Eillish"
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
    # Venice, misspelt on the English pages; the Biennale's archive and Italian Wikipedia's pages for the 70th and 78th editions
    ('Venice', 2013, 'The Voice of Berliguer'): ('', 'The Voice of Berlinguer'),
    ('Venice', 2021, 'Deandré#Deandré Storio di un Impiegato'): ('', 'DeAndré#DeAndré – Storia di un impiegato'),
    # 1985 documentary: the page links the whole Up series; the title lookup found Up (1984), a short by Mike Hoover.
    # BAFTA's records name the winner 28 Up (16 Dec 2026). Two titles misspelt on the page, as BAFTA's records spell them.
    ('BAFTA', 1985, 'Up'): ('Q30929352', '28 Up'),
    ('BAFTA', 1985, 'Afghanistan Reports: Allah Against the Sunships'): ('', 'Afghanistan Reports: Allah Against the Gunships'),
    ('BAFTA', 1985, 'South Bank Show: Allan Bennett'): ('', 'South Bank Show: Alan Bennett'),
    # the winner lines link the series and then name the programme, which has its own item (BAFTA: "This Week: Death On
    # The Rock", "First Tuesday: Four Hours In My Lai")
    ('BAFTA', 1989, 'This Week'): ('Q5247615', 'Death on the Rock'),
    ('BAFTA', 1990, 'First Tuesday'): ('Q8565076', 'Four Hours in My Lai'),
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
    ('Berlin', 2012, 'Dollhouse'): ('', 'Dollhouse'),  # Kirsten Sheridan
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
    ('Cannes', 2011, 'Cross-Country'): ('', 'Cross-Country'),  # the link redirects to Maryna Vroda's article; no item for the film
}
VENICE_NO_COMPETITION = {1969: 'Invited Films', 1970: 'Invited Films', 1971: 'Selected Films'}
# a festival listing that marks a series: "(series)", "(7 episodes)", "(episodes 1-5)"; "(Screen One episode 5)" is a single TV film and stays
SERIES_MARK = re.compile(r'\((?:[^()]*\bseries|\d+ episodes|episodes? [\d–\-, and]+)\)', re.I)
# Films that Wikidata files under another class (unfinished film project, television series, film duology): shown as films, kept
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


def link_once(rows, text):
    """A page links a person at the first mention only: a second nomination that year ("Meryl Streep – It's Complicated",
    after "[[Meryl Streep]] – Julie & Julia") names them in plain text. A row with no people whose line begins with the
    exact name a person link on the same page shows takes that person; "A and B – Film" each part."""
    known = {r2 for r in rows for r2 in r['people']}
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


# ---------- Cannes ----------
INC_SEL = re.compile(r'competition|un certain regard|official selection|premiere|special screening|midnight|feature|gala|opening|closing|cinema for the climate|'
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
                      r'laurentiis|debut|first feature|encounters|perspectives|documentary award|special awards?$|major awards?$|short|blue angel', re.I)


EXC_SUBSECTION = re.compile(r"short|classic|restor|about cinema|on cinema|\bseries\b|immersive|virtual|\bvr\b|sic@sic|women.s tales|"
                            r"lux (?:prize|award)|retrospect|generation|forum|critic|independent|venice days|giornate", re.I)
# not tributes: a tribute inside the selection can hold an official special screening (Max Rose, Cannes 2013)
SKIPPED_SUB = []  # (sub-section header, title) of rows left out by an in-table header, written to the dropped file
SKIPPED_SHORT = []  # (path, title) of rows left out because the page marks them "(short)"; counted in the skipped-sections file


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
            continue
        if re.search(r'\((?:short|short film)\)', ch, re.I):
            SKIPPED_SHORT.append((path, film_in(ch)[1] or first_cell_title(ch)[1] or ''))
            continue  # a short film, marked so on the page: out of scope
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


# ---------- the sections the readers above leave out ----------
# data/sections.csv says what each heading the main rules reject is: a scope and the section's one name across years,
# or "not data" (presenters, jurors, statistics, references, market events), so that nothing is left out unseen.
# Who runs a section decides its scope, and that comes from this file, never from the Wikipedia heading alone.
NOT_DATA = 'not data'
SECTION_COLS = ('award', 'pattern', 'from_year', 'to_year', 'scope', 'section', 'category_prefix', 'awarded_by',
                'awarded_by_source', 'on_own_list', 'split_with_main', 'note')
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
    what data/sections.csv makes of it. Nothing in it becomes a row yet (17 Dec 2026: the classifier only counts)."""
    out = []
    for s in skipped:
        scope, section, m = scope_of(s['award'], s['year'], s['path'])
        kind = 'unmapped' if not scope else NOT_DATA if scope == NOT_DATA else 'scope'
        reason = 'left out by ' + s['by']
        if m:
            reason += f"; data/sections.csv line {m['line']}: {m['pattern']}"
        out.append({'award': s['award'], 'year': s['year'], 'page': s['page'], 'heading_path': ' > '.join(s['path']), 'entries': s['entries'],
                    'classification': kind, 'scope': scope if kind == 'scope' else '', 'section': section, 'reason': reason})
    with open(fn, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['award', 'year', 'page', 'heading_path', 'entries', 'classification', 'scope', 'section', 'reason'])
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
    used = {r['reason'].split('line ')[1].split(':')[0] for r in out if 'sections.csv line' in r['reason']}
    idle = [f"{m['line']} ({m['award']}: {m['pattern']})" for ms in section_rules().values() for m in ms if str(m['line']) not in used]
    if idle:
        log(f'data/sections.csv: {len(idle)} lines matched no heading: {"; ".join(idle[:60])}')
    return out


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


def parse_page(award, text, skipped=None):
    """The main rows of a page. skipped, when given, receives every section, in-table sub-section and "(short)" row
    the rules below leave out (path, the rule that left it out, an estimate of its entries); the Oscars' are not kept."""
    rows = []
    done = [0]

    def left_out(path, by, body=None, entries=None):
        if skipped is not None and award != 'Oscars':
            skipped.append({'path': list(path), 'by': by, 'entries': entries_estimate(body) if entries is None else entries})

    def selection(body, path):
        # parse_cannes_selection, and a count of what it left out inside the section: by an in-table header, or marked "(short)"
        n_sub, n_short = len(SKIPPED_SUB), len(SKIPPED_SHORT)
        out = parse_cannes_selection(body, path)
        for head, n in collections.Counter(x[1] for x in SKIPPED_SUB[n_sub:]).items():
            left_out(list(path) + [head], 'EXC_SUBSECTION (a header inside the table)', entries=n)
        if len(SKIPPED_SHORT) > n_short:
            left_out(list(path) + ['(short)'], 'the "(short)" mark on the row', entries=len(SKIPPED_SHORT) - n_short)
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
                    left_out(path, 'EXC_AW (all but the competition jury\'s prizes filed here)', entries=rest)
            elif INC_SEL.search(path[-1]) and not any(EXC_SEL.search(p) for p in path):
                for r in selection(sec['body'], path):
                    r['section'] = joined
                    rows.append(r)
            else:
                left_out(path, 'EXC_AW' if INC_AW.search(joined) else 'EXC_SEL' if any(EXC_SEL.search(p) for p in path)
                         else 'INC_SEL (no award or selection heading)', sec['body'])
    stamp()
    PARSING[0] = 'main'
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
    json.dump(known, open(fn, 'w'))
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
    'Q941279': 'tt0026564',    # La Kermesse héroïque (Venice 1936); tt0026577 is the German-language version, Die klugen Frauen
    'Q2144746': 'tt0037981',   # La perla, the Spanish-language version (Mexico, 12 Sep 1947; Venice 1947); tt5115690 is the English one of 1948
    'Q18162289': 'tt0216086',  # Play Safe (1978 short); tt0272780 is a duplicate entry without credits
    'Q647130': 'tt2007993',    # Warriors of the Rainbow: Seediq Bale; tt4164468 is its second part
    'Q114874089': 'tt21378968',  # Trenque Lauquen; IMDb's search finds no title for tt21378970
    'Q131840192': 'tt35499036',  # Timestamp; IMDb's search finds no title for tt35500333
}


def wikidata(qids, log, cache):
    fn = os.path.join(cache, 'wikidata.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
    fresh = lambda q: q in known and (known[q].get('film') or 'tv' in known[q])  # items cached before the tv flag existed are looked up again unless they are films
    out = {q: known[q] for q in qids if fresh(q)}
    qids = sorted(q for q in qids if q and not fresh(q))
    log(f'wikidata: {len(out)} cached, {len(qids)} to look up')
    for i in range(0, len(qids), 250):
        batch = qids[i:i + 250]
        query = ('SELECT ?item ?imdb ?tmdb ?label ?isFilm ?isTV WHERE { VALUES ?item {' + ' '.join('wd:' + q for q in batch) + '} '
                 'OPTIONAL { ?item wdt:P345 ?imdb } OPTIONAL { ?item wdt:P4947 ?tmdb } '
                 'OPTIONAL { ?item rdfs:label ?label FILTER(LANG(?label) = "en") } '
                 'BIND(EXISTS { ?item wdt:P31/wdt:P279* wd:Q11424 } AS ?isFilm) '
                 'BIND(EXISTS { ?item wdt:P31/wdt:P279* wd:Q15416 } AS ?isTV) }')
        r = get('https://query.wikidata.org/sparql', data=urllib.parse.urlencode({'query': query}).encode(),
                accept='application/sparql-results+json', gap=1.5)
        for b in r['results']['bindings']:
            q = b['item']['value'].rsplit('/', 1)[1]
            e = out.setdefault(q, {'imdb': '', 'tmdb': '', 'label': '', 'film': False, 'tv': False})
            v = b.get('imdb', {}).get('value', '')
            if v.startswith('tt') and e['imdb'] and v != e['imdb'] and q not in IMDB_PREFERRED:
                log(f'wikidata: {q} has several IMDb IDs ({e["imdb"]}, {v}): check which one the award saw, add it to IMDB_PREFERRED')
            if v.startswith('tt') and not e['imdb']:
                e['imdb'] = v
            if b.get('tmdb') and not e['tmdb']:
                e['tmdb'] = b['tmdb']['value']
            if b.get('label') and not e['label']:
                e['label'] = b['label']['value']
            if b.get('isFilm', {}).get('value') == 'true':
                e['film'] = True
            if b.get('isTV', {}).get('value') == 'true':
                e['tv'] = True
        log(f'wikidata {i + len(batch)}/{len(qids)}')
    known.update(out)
    json.dump(known, open(fn, 'w'))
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
        json.dump(known, open(fn, 'w'))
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
    json.dump(known, open(fn, 'w'))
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


def resolve_unlinked(items, log, cache):
    """items: key -> {'year', 'titles', 'people' (Wikidata QIDs), 'detail'}. Returns key -> film QID.
    Cached in CACHE_DIR/unlinked.json ('' = looked up, nothing safe found)."""
    fn = os.path.join(cache, 'unlinked.json')
    known = json.load(open(fn)) if os.path.exists(fn) else {}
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
        if k not in found and any(norm_title(t) in failed_titles for t in todo[k]['titles']):
            continue
        known[k] = found.get(k, '')
    json.dump(known, open(fn, 'w'))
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
                json.dump(sis, open(fn, 'w'))
    json.dump(sis, open(fn, 'w'))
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
            json.dump(films, open(ffn, 'w'))
    json.dump(films, open(ffn, 'w'))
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
    scopes = args[args.index('--scopes') + 1] if '--scopes' in args else 'main'
    wanted = set(SCOPES) if scopes == 'all' else {x.strip() for x in scopes.split(',') if x.strip()}
    if not wanted or wanted - set(SCOPES):
        sys.exit(f'--scopes: main, all, or a comma-separated list of {", ".join(SCOPES)} (got {scopes!r})')
    ENABLED.clear()
    ENABLED.update(wanted | {'main'})  # the other scopes are added to main, never built without it
    selftest = '--selftest-scope' in args  # not in the usage text: see selftest_rows
    if selftest:
        ENABLED.update(SCOPES)
    max_o, max_g, max_c = opt('--oscars', 98), opt('--globes', 84), opt('--cannes', 2026)
    all_jobs = list(jobs(max_o, max_g, max_c, opt('--bafta', 79), opt('--venice', 83), opt('--berlin', 76)))
    os.makedirs(cache, exist_ok=True)
    log = lambda m: print(time.strftime('%H:%M:%S'), m, flush=True)
    if ENABLED != {'main'}:
        log(f'scopes asked for: {", ".join(s for s in SCOPES if s in ENABLED)}; only main is built so far')
    if OFFLINE[0]:
        log('offline: building from the cache alone')
    # rows: the main rows, as before the scope column. others: the rows of every other scope, kept in a list of their
    # own from the moment they are parsed, so that nothing below that reads `rows` (the page of a year, the label of a
    # category, the years the additions are admitted to) can see one of them.
    rows, others, missing, sub_dropped = [], [], [], []
    skipped = []  # the sections the main rules leave out, for <OUT>-skipped-sections.csv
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
        page_rows = parse_page(award, text, skipped)
        for s in skipped[n_skip:]:
            s.update(award=award, year=int(year), page=page)
        if selftest:
            page_rows += selftest_parsed(award, int(year), page_rows)
        # what follows on this page (the people linked once, the Golden Globes rule of 1955-60) is worked out from the
        # page's main rows alone and changes those alone, whatever else the page gave
        main_page = [r for r in page_rows if r['scope'] == 'main']
        if award in ('Oscars', 'Golden Globes', 'BAFTA'):
            link_once(main_page, text)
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
    # what was left out and what data/sections.csv calls it: written now, a count only, no row comes of it
    write_skipped_sections(out_csv.replace('.csv', '-skipped-sections.csv'), skipped, log)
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
                         'detail': f"{m['film']}{f' ({who})' if who else ''}; sources: {m['sources']}",
                         'people': [], 'people_q': [q for q in m[qids].split('|') if q], 'manual': True,
                         'scope': sc, 'scope_section': (m.get('section') or '').strip(),
                         # the item for this row only (a fix keyed on the title would also catch the film's other rows that year)
                         'add_fix': (m['wikidata'], m['film'] if award == 'Venice' else None) if m['wikidata'] else None})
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
        other_rows += selftest_rows(main_rows, final, log)
    other_rows += [r for r in first['moved'] if r['scope'] in ENABLED]
    if other_rows:
        # second pass: it is handed a read-only view of the first pass's table of linked films and nothing else
        log(f'second pass: {len(other_rows)} rows outside main')
        more, dropped2, dropped_rows2, _ = process(other_rows, log, cache, first=types.MappingProxyType(
            {'known': types.MappingProxyType(first['known'])}), selftest=selftest)
        if len(final) != n_main or fingerprint(final) != frozen:
            sys.exit('the second pass changed main rows: nothing written')
        final = final + more
        for t, n in dropped2.items():
            dropped[t] = dropped.get(t, 0) + n
        dropped_rows = dropped_rows + dropped_rows2
        log(f'second pass: {len(more)} rows; the {n_main} main rows are as the first pass left them')
        if selftest:
            at_parse = collections.Counter((r['category'], r['scope'], r['work_type']) for r in more if r['category'].startswith('Selftest at parse'))
            log(f'selftest rows made up at parse time, as written: {sorted(at_parse.items())}')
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


def fingerprint(rows):
    """A checksum of rows (or of a table), to show afterwards that nothing touched them."""
    return hashlib.sha1(json.dumps(rows, sort_keys=True, ensure_ascii=False, default=sorted).encode('utf-8')).hexdigest()


def split_with_main():
    """(award, category) pairs that main shares with another scope on purpose (the frozen main rows hold a few honours
    and Informativa films whose siblings are elsewhere). From data/sections.csv, column split_with_main: the category
    name shared, or "yes" when it is the line's section name. No such file yet: no exceptions."""
    fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'sections.csv')
    out = set()
    if os.path.exists(fn):
        for m in csv.DictReader(open(fn, encoding='utf-8')):
            v = (m.get('split_with_main') or '').strip()
            if v:
                out.add((m['award'], m.get('section', '') if v.lower() in ('yes', 'y', 'true', '1') else v))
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
        if r['tmdb_tv'] and r['work_type'] != 'tv':
            bad.append(f'tmdb_tv on a row that is not tv: {where}')
        cats.setdefault((r['award'], r['category']), set()).add(r['scope'])
    for (award, cat), ss in sorted(cats.items()):
        if len(ss) > 1 and (award, cat) not in split:
            bad.append(f'category in two scopes of one award ({", ".join(sorted(ss))}): {award} | {cat}')
    if bad:
        sys.exit(f'{len(bad)} rows break the rules of the scope columns; nothing written. The first:\n  ' + '\n  '.join(bad[:40]))


# Scopes whose films may be looked up by title, year and director when the page does not link them, and take the IDs
# of the same title linked elsewhere that year. A television programme, a podcast, an immersive work, a film shown
# again as a classic, a short of a short-film line-up and a person are never matched by title: the same title there
# is usually another work (17 Dec 2026).
TITLE_LOOKUP_SCOPES = ('sidebar', 'parallel', 'independent')
WORK_OF_SCOPE = {'person': 'no_work', 'television': 'tv', 'podcast': 'podcast'}


def work_type_of(r):
    """Kind of work on a row outside main: by rule, not by Wikidata's class. The scope decides for person, television
    and podcast rows; elsewhere the reader may say tv (a series in a parallel section) or immersive; else film."""
    return WORK_OF_SCOPE.get(r['scope']) or r.get('work_type') or 'film'


def title_lookup(r):
    return r['scope'] in TITLE_LOOKUP_SCOPES and work_type_of(r) == 'film' and bool(r['title'])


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


def selftest_rows(main_rows, final, log):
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
        row(L, 'parallel'),     # not linked: a lookup key of its own scope (logged, not sent), then as the row above
        row(L, 'sidebar', link=L[1]['link']),  # linked: the IDs through its own link
        row(L, 'classics'),     # not linked: no ID, here or in merge_sources.py
        row(L, 'shorts'),
        row(L, 'sidebar', ' immersive', work_type='immersive'),
        row(T, 'sidebar', ' borrower', manual=True),  # no ID here; merge_sources.py lends it the main film's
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
# the table of films linked that year. Lookups in the second pass use a key that starts with the scope, so they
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
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
    only_main = lambda table: table if main_pass else type(table)()
    row_drops, category_moves, result_fixes, link_fixes = (only_main(t) for t in (ROW_DROPS, CATEGORY_MOVES, RESULT_FIXES, LINK_FIXES))
    people_fixes, song_people, group_link_skip = (only_main(t) for t in (PEOPLE_FIXES, SONG_PEOPLE, GROUP_LINK_SKIP))
    category_links = only_main(CATEGORY_LINKS)
    moved_out = []
    # one name per prize across years: pages link the category article under the title it had then (Golden Globe Award
    # for Best Actor - Motion Picture Drama, now ...Best Actor in a Motion Picture - Drama); follow the redirect and name
    # the category after the article's current title. category_label keeps the page's wording.
    # (the main categories only: the names the other scopes' categories take are a later step's)
    cres = resolve({l for ls in category_links.values() for l in ls if CATEGORY_ARTICLE.match(l)}, log, cache)
    current = CATEGORY_CURRENT if main_pass else {}
    for canon, ls in category_links.items():
        for prefix, award in (('Golden Globe', 'Golden Globes'), ('BAFTA', 'BAFTA')):
            titles = {cres[l][0] for l in ls if l.startswith(prefix) and l in cres}
            names = {CATEGORY_ARTICLE.match(x).group(1) for x in titles if CATEGORY_ARTICLE.match(x)}
            if len(names) == 1 and names != {canon}:
                current[(award, canon)] = names.pop()
    for r in rows:
        r['category'] = current.get((r['award'], r['category']), r['category'])
    log(f'category names taken from the current article title: {len(current)}')
    res = resolve({r['link'] for r in rows if r['link']}, log, cache)
    wd = unqualified(wikidata({v[1] for v in res.values()}, log, cache))
    for q in FILMS_WIKIDATA_MISFILES:
        if q in wd:
            wd[q]['film'] = True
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
    pwd = unqualified(wikidata_people({v[1] for v in pres.values() if v[1]} | fixed_people | {q for r in rows for q in r.get('people_q', [])}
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
    wd.update(unqualified(wikidata(set(extra.values()) | {v[0] for v in link_fixes.values() if v[0]} | {r['add_fix'][0] for r in rows if r.get('add_fix')}, log, cache)))
    for q in FILM_ANYWAY:
        if q in wd:
            wd[q]['film'] = True
    # a film the same year's ceremonies link properly elsewhere (A Majority of One has a film link at the Oscars)
    known = {}
    for r in rows:
        if (main_pass or title_lookup(r)) and r['link'] and res.get(r['link'], (None, None))[1] and wd.get(res[r['link']][1], {}).get('film'):
            known.setdefault((re.sub(r'\W+', '', r['title'].casefold()), r['ceremony_year']), res[r['link']])
    final, dropped, dropped_rows = [], {}, []
    for r in rows:
        wt = 'film' if main_pass else work_type_of(r)  # a main row: film, or tv by Wikidata's class (tv_kept below), as before
        art, q = res.get(r['link'], (None, None)) if r['link'] else (None, None)
        by_title = False
        if not (q and wd.get(q, {}).get('film')) and extra.get(key(r)) and wd.get(extra[key(r)], {}).get('film'):
            art, q, by_title = None, extra[key(r)], True
        elif not (q and wd.get(q, {}).get('film')):
            tk = (re.sub(r'\W+', '', r['title'].casefold()), r['ceremony_year'])
            # outside main: the same title linked in the row's own pass, else in the main rows (read, never written)
            kn = known.get(tk) if main_pass else (known.get(tk) or first['known'].get(tk)) if title_lookup(r) else None
            if kn:
                art, q = kn
        fix = r.get('add_fix') or (None if r.get('manual') else link_fixes.get((r['award'], int(r['ceremony_year']), r['title'])))
        linked_person = None
        if fix:
            pe = pwd.get(q) if q else None
            if pe and pe.get('person'):  # the link was the winner: keep them as the nominee
                linked_person = (pe['label'] or r['title'], pe['imdb'] or '?', pe['tmdb'] or '?', q)
            art, q, by_title = None, fix[0] or None, False
        e = wd.get(q, {}) if q else {}
        if not main_pass and wt == 'film' and r['award'] in ('Cannes', 'Venice', 'Berlin') and SERIES_MARK.search(r['detail']):
            wt = 'tv'  # outside main a series shown at a festival is a row, marked as television
        if main_pass and r['award'] in ('Cannes', 'Venice', 'Berlin') and SERIES_MARK.search(r['detail']):
            # a series shown at a festival (festival series are left out by choice), even when Wikidata calls it a film or has no item
            dropped[r['title']] = dropped.get(r['title'], 0) + 1
            dropped_rows.append({'award': r['award'], 'ceremony_year': r['ceremony_year'], 'category': r['category'], 'result': r['result'],
                                 'title': r['title'], 'link': r['link'], 'wikidata': q or '', 'wikidata_label': 'series (listing)', 'detail': r['detail'], 'scope': r['scope']})
            continue
        drop = row_drops.get((r['award'], int(r['ceremony_year']), r['title'], r['category'])) or row_drops.get((r['award'], int(r['ceremony_year']), r['title']))
        mv = main_pass and (SCOPE_MOVES.get((r['award'], int(r['ceremony_year']), r['title'], r['category'])) or SCOPE_MOVES.get((r['award'], int(r['ceremony_year']), r['title'])))
        if mv:
            # a row of another scope listed in a main section: left out here, and a copy kept for the second pass
            moved_out.append(dict(copy.deepcopy(r), scope=mv[0], scope_section=mv[1], category=mv[2] or r['category']))
            drop = drop or f'{mv[0]}: {mv[1]}'
        if drop:
            dropped[r['title']] = dropped.get(r['title'], 0) + 1
            dropped_rows.append({'award': r['award'], 'ceremony_year': r['ceremony_year'], 'category': r['category'], 'result': r['result'],
                                 'title': r['title'], 'link': r['link'], 'wikidata': q or '',
                                 'wikidata_label': drop, 'detail': r['detail'], 'scope': r['scope']})
            continue
        tv_kept = main_pass and r['award'] == 'BAFTA' and bool(q) and not e.get('film') and e.get('tv')  # BAFTA honoured TV programmes in its film-section categories: kept and marked
        if r['link'] and q and not e.get('film') and not tv_kept and wt == 'film':  # outside main a row that is tv, a podcast or immersive by rule keeps its link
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
                names.append(pe['label'] or pq); nms.append(pe['imdb'] or '?'); tms.append(pe['tmdb'] or '?'); pqs.append(pq)
        if linked_person and linked_person[3] not in pqs:
            names.append(linked_person[0]); nms.append(linked_person[1]); tms.append(linked_person[2]); pqs.append(linked_person[3])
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
        cat = current.get((r['award'], cat), cat)  # a spelling fixed by the table may name a renamed article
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
        final.append({'award': r['award'], 'ceremony_year': r['ceremony_year'], 'ceremony': r['ceremony'],
                      'category': cat, 'category_label': moved[1] if moved else VENICE_NO_COMPETITION.get(int(r['ceremony_year'])) if main_pass and r['award'] == 'Venice' and r['category'] == 'In Competition' and int(r['ceremony_year']) in VENICE_NO_COMPETITION else r['category_label'].rstrip('.'),  # a stray full stop on a heading (1973 Globes song)
                      'result': result_fixes.get((r['award'], int(r['ceremony_year']), r['title']), r['result']),
                      'film': (fix[1] if fix and fix[1] is not None else r['title'] if by_title and not fix else LABEL_FIXES.get(q) or e.get('label')) or r['title'], 'film_as_listed': r['title'],
                      'matched_by': 'manual' if fix else 'title' if by_title else ('link' if q else ''),
                      'work_type': 'tv' if tv_kept else wt, 'wikipedia': art or '', 'wikidata': q or '', 'imdb': e.get('imdb', ''), 'tmdb': e.get('tmdb', ''),
                      'section': r['section'], 'detail': r['detail'],
                      'nominees': '|'.join(LABEL_QUALIFIER.sub('', n) for n in names), 'nominee_imdb': '|'.join(nms), 'nominee_tmdb': '|'.join(tms),
                      'nominee_wikidata': '|'.join(pqs),
                      # scope: the part of the award the row belongs to, on the row since it was parsed. scope_section:
                      # the programme, jury or honour inside the scope (the public file's `section`; the `section`
                      # above is the page's heading path and stays in this file only). tmdb_tv: TMDB's TV-series
                      # number, on tv rows only (not read from Wikidata yet)
                      'scope': r['scope'], 'scope_section': r.get('scope_section', ''),
                      'tmdb_tv': e.get('tmdb_tv', '') if (tv_kept or wt == 'tv') else ''})
    if main_pass:
        add_unlinked_directors(final, log, cache)
    elif not selftest:  # people named without a link: for the films only (a made-up row asks Wikidata nothing)
        add_unlinked_directors([r for r in final if r['work_type'] == 'film'], log, cache)
    seen, dedup = set(), []
    for r in final:
        # a pass holds main rows only or none, so the scope in the key cannot join or part two main rows; outside
        # main the people are in it too, since two rows of one honour differ in nothing else
        key = (r['award'], r['ceremony'], r['category'], r['wikidata'] or r['film_as_listed'], r['result'], r['detail'], r['scope']) + \
              (() if main_pass else (r['nominees'],))
        if key in seen:
            continue
        seen.add(key)
        dedup.append(r)
    return dedup, dropped, dropped_rows, {'known': known, 'moved': moved_out}


if __name__ == '__main__':
    main()
