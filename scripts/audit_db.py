"""Looks for discontinuities and oddities inside the database itself, with no outside source.

A reader bug usually shows as a break in a pattern: a category that vanishes for some years and comes back,
a year with far fewer rows than its neighbours, a year with winners only between years with nominees, a
category with no winner, a row whose "film" is really a person. Each finding is a prompt to look at the
source page, not a verdict.

    python3 scripts/audit_db.py data/awards-db.csv --out audit.csv

The checks read the main rows (scope == 'main') unless --scope names another scope, a comma-separated list or 'all'.
"""
import unicodedata, argparse
import collections
import csv
import re
import statistics

ap = argparse.ArgumentParser()
ap.add_argument('db')
ap.add_argument('--out', default='audit.csv')
ap.add_argument('--awards', default='Golden Globes,BAFTA,BAFTA TV,BAFTA TV Craft,European Film Awards,César,Cannes,Venice,Berlin,Oscars')
ap.add_argument('--scope', default='main')
ap.add_argument('--cache', default=None, help="the build's cache folder (default: cache/ beside scripts/), for the credits of check 11")
a = ap.parse_args()

# the patterns the checks look for (a category every year, nominees beside winners, one film per section) are those of
# the main rows; a file without the scope column is all main
scopes = None if a.scope == 'all' else {x.strip() for x in a.scope.split(',')}
rows = [r for r in csv.DictReader(open(a.db, encoding='utf-8')) if scopes is None or r.get('scope', 'main') in scopes]
FUTURE_CUTOFF = max(int(r['ceremony_year']) for r in rows if r['result'] == 'won')  # a ceremony with no winner yet is not a finding
awards = [x for x in a.awards.split(',') if any(r['award'] == x for r in rows)]
findings = []


def add(kind, award, year, category, detail):
    findings.append({'check': kind, 'award': award, 'year': year, 'category': category, 'detail': detail})


for aw in awards:
    R = [r for r in rows if r['award'] == aw]
    years = sorted({int(r['ceremony_year']) for r in R})
    yidx = {y: i for i, y in enumerate(years)}

    # 1. a category that disappears and comes back
    by_cat = collections.defaultdict(set)
    for r in R:
        by_cat[r['category']].add(int(r['ceremony_year']))
    for cat, ys in by_cat.items():
        idx = sorted(yidx[y] for y in ys)
        for i, j in zip(idx, idx[1:]):
            if j - i > 1 and j - i <= 12:
                gap = [years[k] for k in range(i + 1, j)]
                add('category gap', aw, f'{gap[0]}-{gap[-1]}' if len(gap) > 1 else gap[0], cat,
                    f'present in {years[i]} and {years[j]}, absent in {len(gap)} ceremony(ies) between')

    # 2. a year with far fewer rows than its neighbours
    per_year = collections.Counter(int(r['ceremony_year']) for r in R)
    for y in years:
        i = yidx[y]
        near = [per_year[years[k]] for k in range(max(0, i - 2), min(len(years), i + 3)) if k != i]
        if len(near) >= 2:
            med = statistics.median(near)
            if med >= 8 and per_year[y] < 0.6 * med:
                add('thin year', aw, y, '', f'{per_year[y]} rows against about {med:.0f} in the years around it')

    # 3 and 4. nominees vs winners inside a category-year (awards with nominees only)
    if aw in ('Golden Globes', 'BAFTA', 'BAFTA TV', 'BAFTA TV Craft', 'Oscars'):
        cy = collections.defaultdict(list)
        for r in R:
            cy[(r['category'], int(r['ceremony_year']))].append(r)
        for (cat, y), rs in cy.items():
            won = sum(1 for r in rs if r['result'] == 'won')
            nom = sum(1 for r in rs if r['result'] == 'nominated')
            if won == 0 and nom and y <= FUTURE_CUTOFF:
                add('no winner', aw, y, cat, f'{nom} nominees, none marked as winner')
            if won > 1 and len(rs) >= 3 and won >= 0.5 * len(rs):
                add('mostly winners', aw, y, cat, f'{won} of {len(rs)} rows marked as winners')
            i = yidx[y]
            if nom == 0 and won >= 1 and 0 < i < len(years) - 1:
                before = cy.get((cat, years[i - 1]), [])
                after = cy.get((cat, years[i + 1]), [])
                if sum(1 for r in before if r['result'] == 'nominated') >= 2 and sum(1 for r in after if r['result'] == 'nominated') >= 2:
                    add('winner only', aw, y, cat, 'nominees listed the year before and after, only the winner here')

    # 5. ID coverage of a year far below the award's norm
    have = collections.Counter(int(r['ceremony_year']) for r in R if r['imdb'])
    for y in years:
        n = per_year[y]
        if n >= 15 and have[y] / n < 0.5:
            add('few IDs', aw, y, '', f'{have[y]} of {n} rows have an IMDb ID')

def norm(t):
    return re.sub(r'\s+', ' ', re.sub(r'[^\w ]', ' ', (t or '').casefold())).strip()


# 9. the same film carrying different IDs (a wrong match shows up as a conflict)
for key_col, other, label in (('wikidata', 'imdb', 'same Wikidata item, different IMDb IDs'),
                              ('imdb', 'wikidata', 'same IMDb ID, different Wikidata items')):
    groups = collections.defaultdict(set)
    where = {}
    for r in rows:
        if r['award'] in awards and r[key_col] and r[other]:
            groups[r[key_col]].add(r[other])
            where.setdefault(r[key_col], r)
    for k, v in groups.items():
        if len(v) > 1:
            r = where[k]
            add('conflicting IDs', r['award'], r['ceremony_year'], r['category'], f'{label}: {k} -> {sorted(v)} ({r["film"]})')
titles = collections.defaultdict(set)
articles = collections.defaultdict(set)
sample = {}
for r in rows:
    if r['award'] in awards and r['imdb'] and r['category'] and r['film']:
        k = (norm(r['film']), int(r['ceremony_year']))
        titles[k].add(r['imdb'])
        if r['wikipedia']:
            articles[k].add(r['wikipedia'])
        sample.setdefault(k, r)
# checked: two films of one name in one year (15 Dec 2026)
TWO_FILMS = {('The Party', 2017)}  # Sally Potter's feature (Berlin) and Andrea Harkin's Irish short (BAFTA)
for (t, y), ids in titles.items():
    # two different Wikipedia articles under one title are two films (Dreams 2025, Limbo): not a conflict
    if (sample[(t, y)]['film'], y) in TWO_FILMS:
        continue
    if len(ids) > 1 and len(t) > 2 and len(articles[(t, y)]) < 2:
        r = sample[(t, y)]
        add('same title, different IDs', r['award'], y, r['category'], f'"{r["film"]}" in {y} has {sorted(ids)} (two films of one name, or a wrong match)')

# 10. nominee counts that break the pattern of the years around them (awards with nominees only)
for aw in ('Golden Globes', 'BAFTA', 'BAFTA TV', 'BAFTA TV Craft', 'Oscars'):
    if aw not in awards:
        continue
    R = [r for r in rows if r['award'] == aw]
    years = sorted({int(r['ceremony_year']) for r in R})
    cnt = collections.defaultdict(collections.Counter)
    for r in R:
        cnt[r['category']][int(r['ceremony_year'])] += 1
    for cat, per in cnt.items():
        ys = sorted(per)
        if len(ys) < 12:
            continue
        for y in ys:
            near = [per[z] for z in ys if z != y and abs(ys.index(z) - ys.index(y)) <= 3]
            if len(near) >= 4:
                med = statistics.median(near)
                if med >= 4 and abs(per[y] - med) >= max(2, 0.4 * med):
                    add('nominee count', aw, y, cat, f'{per[y]} entries, the years around it have about {med:.0f}')

# 11. a person category in which one year has no people while the others do
for aw in awards:
    R = [r for r in rows if r['award'] == aw]
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in R:
        by[r['category']][int(r['ceremony_year'])].append(r)
    for cat, per in by.items():
        allrows = [r for rs in per.values() for r in rs]
        if len(allrows) < 30:
            continue
        share = sum(1 for r in allrows if r['nominees']) / len(allrows)
        if share < 0.8:
            continue
        for y, rs in per.items():
            if len(rs) >= 2 and sum(1 for r in rs if r['nominees']) / len(rs) < 0.5:
                add('people missing', aw, y, cat, f'{sum(1 for r in rs if r["nominees"])} of {len(rs)} rows name people; the category usually does')
            elif len(rs) >= 2 and rs[0]['nominees'] and all(set(p.strip() for p in r['nominee_imdb'].split('|')) <= {'?', ''} for r in rs):
                add('people without IDs', aw, y, cat, f'{len(rs)} rows name people but none has an IMDb ID')

# 6. a "film" that is really a person, or has a person as a prefix
# titles checked and found to be the film's real title (15 Dec 2026)
REAL_TITLES = {"Guillermo del Toro's Pinocchio", "Tim Burton's Corpse Bride", 'Roger Waters: Us + Them', 'Asta Nielsen',
               'Ryuichi Sakamoto | Opus'}
for r in rows:
    if r['award'] not in awards or not r['nominees']:
        continue
    film = r['film']
    if film in REAL_TITLES:
        continue
    ppl = [p.strip() for p in r['nominees'].split('|') if p.strip() and p.strip() != '?']
    for p in ppl:
        if film.casefold() == p.casefold():
            add('film is a person', r['award'], r['ceremony_year'], r['category'], f'film "{film}" equals a credited person')
        elif film.casefold().startswith(p.casefold() + ':') or film.casefold().startswith(p.casefold() + "'s "):
            add('person in title', r['award'], r['ceremony_year'], r['category'], f'film "{film}" starts with credited person "{p}"')

# 7. duplicates
seen = collections.Counter((r['award'], r['ceremony'], r['category'], r['film'], r['nominees'], r['result'], r['detail']) for r in rows)  # two songs from one film are two entries
for k, n in seen.items():
    if n > 1 and k[0] in awards:
        add('duplicate', k[0], k[1][:4], k[2], f'"{k[3]}" appears {n} times')

# 7b. the same film twice in one category with the same people, whatever the detail says (an added row that repeats one
# the page already had under another title)
TWO_ENTRIES = {('BAFTA', '1997', 'Q7705825')}  # two episodes of Testament: The Bible in Animation (Joseph, Moses), as on BAFTA's page
twice = collections.Counter((r['award'], r['ceremony_year'], r['category'], r['wikidata'], r['nominee_wikidata'], r['result']) for r in rows if r['wikidata'])
for k, n in twice.items():
    if n > 1 and k[0] in awards and k[0] != 'Oscars' and 'Song' not in k[2] and (k[0], k[1], k[3]) not in TWO_ENTRIES:
        add('same film twice', k[0], k[1], k[2], f'{k[3]} appears {n} times with the same people')

# 7c. a row with no category (a prize name the reader could not unwrap: {{Lang|fr|[[Palme d'Or]]|italic=no}})
for r in rows:
    if r['award'] in awards and not r['category'].strip():
        add('no category', r['award'], r['ceremony_year'], '', r['film'])

# 7d. two category names within one award that differ only in case, spelling of a name or punctuation: one prize filed
# twice (the fix is a line in data/category-names.csv)
def squash(c):
    c = unicodedata.normalize('NFKD', c).encode('ascii', 'ignore').decode().casefold()
    c = re.sub(r'\b(the|a|an|for|of|award|prize|an outstanding|outstanding)\b', ' ', c)
    return re.sub(r'[^a-z0-9]', '', c).replace('laurentis', 'laurentiis')
names = collections.defaultdict(set)
for r in rows:
    if r['award'] in awards and r['award'] != 'Oscars' and r['result'] != 'selected':  # a section's selection is not its prize
        names[(r['award'], squash(r['category']))].add(r['category'])
NOT_ONE_PRIZE = {('Cannes', frozenset({'Special Award', 'Special Prize'}))}  # Prix exceptionnel and others (1951-1973) / Prix spécial (2024-)
for (aw, _), cs in names.items():
    if len(cs) > 1 and (aw, frozenset(cs)) not in NOT_ONE_PRIZE:
        add('one prize, two names', aw, '', ' / '.join(sorted(cs)), 'differ only in case, spelling or punctuation')

# 7f. the same, looser: a name used in a few years only that matches a longer-lived one once the filler words are set
# aside ("Best Actor - Drama" 1959-1960 / "Best Actor in a Motion Picture – Drama"; "Best Performance by an Actor...";
# "Promoting International Understanding" / "Best Film Promoting..."). Prompts, not proof: check the page and the award's records.
FILLER = r'\b(best|film|films|motion picture|picture|performance by|in|by|a|an|the|for|of|award|prize|role|leading|any|feature|music)\b'
def squash2(c):
    c = unicodedata.normalize('NFKD', c).encode('ascii', 'ignore').decode().casefold().replace('comedy or musical', 'musical or comedy')
    return re.sub(r'[^a-z0-9]', '', re.sub(FILLER, ' ', c))
years_of = collections.defaultdict(set)
for r in rows:
    if r['award'] in awards and r['award'] != 'Oscars' and r['result'] != 'selected':
        years_of[(r['award'], r['category'])].add(r['ceremony_year'])
loose = collections.defaultdict(set)
for (aw, c) in years_of:
    loose[(aw, squash2(c))].add(c)
for (aw, k), cs in loose.items():
    if k and len(cs) > 1 and len({squash(c) for c in cs}) > 1 and (aw, frozenset(cs)) not in NOT_ONE_PRIZE:
        short = min(sorted(cs), key=lambda c: len(years_of[(aw, c)]))  # sorted: a tie must not depend on the order of a set
        if len(years_of[(aw, short)]) <= 3:
            add('one prize, two names?', aw, ', '.join(sorted(years_of[(aw, short)])), ' / '.join(sorted(cs)), 'the same once filler words are set aside')

# 7e. an added row (from data/*-additions.csv) labelled with our category name while the page names the category otherwise
page_labels = collections.defaultdict(set)
for r in rows:
    if '; sources:' not in r['detail']:
        page_labels[(r['award'], r['ceremony_year'], r['category'])].add(r['category_label'])
for r in rows:
    if r['award'] in awards and '; sources:' in r['detail'] and r['category_label'] == r['category']:
        other = page_labels.get((r['award'], r['ceremony_year'], r['category']), set()) - {r['category']}
        if other:
            add('added row, our label', r['award'], r['ceremony_year'], r['category'], f"the page calls it {' / '.join(sorted(other))}")

# 8. odd characters in titles
for r in rows:
    if r['award'] in awards and r['film'] not in REAL_TITLES and re.search(r"[\[\]{}|<>]|''|&amp;|&quot;", r['film']):
        add('markup in title', r['award'], r['ceremony_year'], r['category'], r['film'])

# 8b. a Wikipedia article's qualifier left on a title or a name ("Faust (2011 film)", "SZA (singer)"): some Wikidata
# English labels carry it, and an unpiped link gives it as the name (16 Dec 2026)
QUALIFIER = re.compile(r'\((?:\d{4} )?(?:[a-z]+ )?(?:film|film series|movie|miniseries|tv series|documentary|singer|producer|actor|'
                       r'actress|director|filmmaker|screenwriter|composer|cinematographer|musician|editor|writer|band)\)\s*$', re.I)
for r in rows:
    if r['award'] in awards:
        for t in [r['film']] + r['nominees'].split('|'):
            if QUALIFIER.search(t):
                add('qualifier in name', r['award'], r['ceremony_year'], r['category'], t)

# 8c. one film selected in two sections of the same festival edition (In Competition and Out of Competition, or Un Certain
# Regard): the pages sometimes list a film twice (Venice 1958 At Midnight, 1986 My Case); one of the two is wrong (16 Dec 2026)
SELECTION = re.compile(r'^(in competition|out of competition|un certain regard|orizzonti|official selection|panorama|forum)$', re.I)
secs = collections.defaultdict(set)
for r in rows:
    if r['award'] in ('Cannes', 'Venice', 'Berlin') and r['result'] == 'selected' and SELECTION.match(r['category']):
        secs[(r['award'], r['ceremony_year'], r['wikidata'] or r['film'])].add(r['category'])
for (aw, y, f), cs in secs.items():
    if len(cs) > 1:
        add('two sections', aw, y, ' / '.join(sorted(cs)), f)

# 8d. a main-competition prize won by a film selected that year only in another section: a sidebar's own prize filed under
# the competition's name (Cannes 2019, 2025, 2026: Un Certain Regard's "Best Director", "Jury Prize" listed bare) (16 Dec 2026)
MAIN_PRIZE = re.compile(r"^(palme d'or|golden lion|golden bear|grand prix|grand jury prize|jury prize|special jury prize|best director|"
                        r"best actor|best actress|best screenplay|volpi cup.*|silver bear.*|silver lion.*)$", re.I)
sel = collections.defaultdict(set)
for r in rows:
    if r['award'] in ('Cannes', 'Venice', 'Berlin') and r['result'] == 'selected':
        sel[(r['award'], r['ceremony_year'], r['wikidata'] or r['film'])].add(r['category'])
for r in rows:
    if r['award'] in ('Cannes', 'Venice', 'Berlin') and r['result'] == 'won' and MAIN_PRIZE.match(r['category']):
        s = sel.get((r['award'], r['ceremony_year'], r['wikidata'] or r['film']), set())
        if s and 'In Competition' not in s:
            add('prize outside its section', r['award'], r['ceremony_year'], r['category'], f'"{r["film"]}" selected in {" / ".join(sorted(s))}')

# 9. a role read as the film ("as Mrs. Mingott"): the page misplaced the italics around the film
for r in rows:
    if r['award'] in awards and re.match(r'as [A-Z]', r['film']):
        add('role as title', r['award'], r['ceremony_year'], r['category'], f'film "{r["film"]}" ({r["detail"][:80]})')

# 10. one film honoured by the same award at ceremonies years apart: a wrong item, a remake, or an official list that
# names the wrong film (BAFTA's 1963 United Nations Award: Reach for the Sky, a 1956 film, for Reach for Glory). Series
# nominated several years running and films shown again out of competition are expected.
NOT_COMPETITIVE = re.compile(r'honorary|special|fellowship|lifetime|career|tribute|classic|retrospect|scientific|technical|out of competition', re.I)
span = collections.defaultdict(lambda: collections.defaultdict(set))
for r in rows:
    # (a row of scope classics is an old film shown again, a 1950 film in 2020: never a finding here)
    if r.get('scope', 'main') == 'classics':
        continue
    if r['award'] in awards and r['wikidata'] and r.get('work_type', 'film') != 'tv' and not NOT_COMPETITIVE.search(r['category']):
        span[(r['award'], r['wikidata'], r['film'])][int(r['ceremony_year'])].add(r['category'])
for (aw, q, film), ys in span.items():
    y = sorted(ys)
    if y[-1] - y[0] > 2:
        add('years apart', aw, y[0], ' / '.join(sorted({c for v in ys.values() for c in v})), f'"{film}" ({q}) at {", ".join(map(str, y))}')

# 11. a row with no people whose line names someone close to, but not exactly, a person Wikidata credits on the film
# (Cannes 1955 "Marcello Balbi" for Marcello Baldi; romanisations such as Khamidhodjaev / Khamidkhodzhaev). Uses the
# credits the build cached (CACHE/directors.json: film -> credited people -> their names), when present.
import difflib, json, os
credits_fn = os.path.join(a.cache or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cache'), 'directors.json')
credits = json.load(open(credits_fn)) if os.path.exists(credits_fn) else {}
by_film = collections.defaultdict(dict)
for k, people in credits.items():
    by_film[k.split('|')[0]].update(people)
for r in rows:
    if r['award'] not in awards or r['nominees'] or not r['wikidata'] or r['wikidata'] not in by_film:
        continue
    words = re.findall(r"[\w'’-]+", r['detail'])
    low = r['detail'].casefold()
    for person, names in by_film[r['wikidata']].items():
        full = [n for n in names if len(n.split()) >= 2]
        if any(n.casefold() in low for n in full):
            continue
        near = [(n, w2) for n in full for w1, w2 in zip(words, words[1:])
                if w1.casefold() == n.split()[0].casefold() and w2.casefold() != n.split()[-1].casefold()
                and difflib.SequenceMatcher(None, w2.casefold(), n.split()[-1].casefold()).ratio() >= 0.75]
        if near:
            add('name near a credit', r['award'], r['ceremony_year'], r['category'],
                f'"{r["film"]}": the line has "{near[0][0].split()[0]} {near[0][1]}", Wikidata credits {near[0][0]} ({person})')
            break

# 12. the line names a longer title that begins with the film's: the link may go to the parent work, the first film of
# a series or another part (BAFTA 1957 "Gerald McBoing! Boing! on Planet Moo" linked to Gerald McBoing-Boing, 1950;
# Up for 28 Up). Song titles in quotes and "Film (Country)" lines are left out.
def words_of(t):
    return re.findall(r'[a-z0-9]+', ''.join(c for c in unicodedata.normalize('NFKD', t.casefold()) if not unicodedata.combining(c)))
import unicodedata
for r in rows:
    if r['award'] not in awards or not r['wikidata'] or r['detail'].lstrip('* ').startswith(('"', '“')):
        continue
    line = re.split(r'\s[–—−•-]\s|\s?&ndash;\s?|\s—\s?|\s−\s?|-\s|\sby\s|:\s|;\s|\s\(|,\s|\sas\s|\sfor\s|\s/\s', r['detail'].lstrip('* '))[0]
    f, l = words_of(r['film']), words_of(line)
    if (len(l) - len(f) >= 2 and l[:len(f)] == f and words_of(r['original_title']) != l
            and l[len(f)] not in ('and', 'or', 'in', 'with', 'from', 'at', 'to')):
        add('longer title on the line', r['award'], r['ceremony_year'], r['category'], f'"{r["film"]}" ({r["wikidata"]}): the line says "{line[:80]}"')

# 13. a winner whose line says the prize was not given (Venice 1985: "Volpi Cup for Best Actress: NOT ASSIGNED", with the
# two actresses the jury preferred named after it). Lines of added rows ("…; sources: …") quote their sources and are skipped.
for r in rows:
    if r['award'] in awards and r['result'] == 'won' and 'sources:' not in r['detail'] and re.search(
            r'(?i)\bnot (?:assigned|awarded|given)\b|\bno award\b|\bnon assegnat|\bwithheld\b', r['detail']):
        add('prize not given', r['award'], r['ceremony_year'], r['category'], f'"{r["film"]}": {r["detail"][:100]}')

# 14. a short-film prize the festival's own list gives that no winner row matches, by title or by a director's surname
# (Cannes 2011 Cross-Country, lost to a link that redirects to its director; 2014 mentions read as Palmes; Berlin's short-film
# prizes of 1965-2002, which the pages leave out). Needs
# private/official.csv (the awards' own lists, parsed); skipped when it is not there.
off_fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'private', 'official.csv')
if os.path.exists(off_fn):
    FOLD = str.maketrans({'ł': 'l', 'Ł': 'L', 'ð': 'd', 'Ð': 'D', 'þ': 'th', 'Þ': 'Th', 'ø': 'o', 'Ø': 'O', 'æ': 'ae', 'Æ': 'Ae', 'ß': 'ss', 'đ': 'd', 'Đ': 'D'})
    def nt(s):
        s = (s or '').translate(FOLD)  # letters NFKD leaves whole (Hvalfjörður, Guðmundsson: CONFLICTS 94)
        s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
        return re.sub(r'[^a-z0-9]', '', s)
    def surnames(s):
        return {nt(p.split()[-1]) for p in re.split(r'[|,]', s or '') if p.strip() and len(nt(p.split()[-1])) > 2}
    won = collections.defaultdict(list)
    for r in rows:
        if r['result'] == 'won':
            won[(r['award'], r['ceremony_year'])].append(r)
    for o in csv.DictReader(open(off_fn, encoding='utf-8')):
        if o['result'] != 'won' or o['award'] not in awards or not re.search(r'(?i)short|court|corto|cortometr', o['section'] + ' ' + o['prize']):
            continue
        if re.search(r'(?i)lungo o cort|controcampo', o['prize']):
            continue  # left out by choice (features; a section not covered)
        if o['award'] == 'Berlin' and not re.match(r'International (Short Film |Documentary and Short Film )?Jury$|Audience vote$', o['section']):
            continue  # the Generation, children's and youth juries' short-film prizes are not covered
        t = {nt(o['title']), nt(o['other_title'])} - {''}
        if not any((t & {nt(r['film']), nt(r['original_title'])}) or (surnames(o['people']) & (surnames(r['nominees']) | surnames(r['detail'][:120])))
                   for r in won[(o['award'], o['year'])]):
            add('short prize not in file', o['award'], o['year'], o['prize'][:60], f'"{o["title"]}" ({o["people"][:40]})')

# a person shown by a bare Wikidata ID: an item with no English (or "mul") label (Mark Ronson, 16 Dec 2026)
for r in rows:
    if r['award'] in awards and re.search(r'(^|\|)Q\d+(\||$)', r['nominees']):
        add('name is an ID', r['award'], r['ceremony_year'], r['category'], f'{r["film"]}: {r["nominees"][:80]}')

# 15. data/bafta-people.csv: two rows for one nomination (the second overwrites the first), or a row whose film is not the
# film of the BAFTA nomination it cites (1999 Sound: Hilary and Jackie's team filed under Little Voice, 16 Dec 2026).
# Needs private/official.csv for the second test. Titles BAFTA gives differently (Untouchable, Kajaki) are listed in
# BAFTA_TITLE_OK once checked; a wrong title on BAFTA's own page goes there too, with the case number.
BAFTA_TITLE_OK = {'340872', '350755', '352528',  # Closely Observed Trains, Untouchable, Kajaki: the same films
                  '360076'}  # BAFTA's page says CODA; the nomination is Dune (CONFLICTS 39)
bp_fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'bafta-people.csv')
if 'BAFTA' in awards and os.path.exists(bp_fn):
    bp = list(csv.DictReader(open(bp_fn, encoding='utf-8')))
    for k, n in collections.Counter((b['ceremony_year'], b['category'], b['wikidata'] or b['film']) for b in bp).items():
        if n > 1:
            add('bafta-people key twice', 'BAFTA', k[0], k[1], f'{k[2]}: {n} rows')
    if os.path.exists(off_fn):
        def nt2(s):
            s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
            return re.sub(r'^(the|a|an) ', '', re.sub(r'[^a-z0-9 ]', '', s.replace('&', ' and '))).replace(' ', '')
        bref = {o['official_ref'].replace('bafta.org nomination ', ''): o for o in csv.DictReader(open(off_fn, encoding='utf-8')) if o['award'] == 'BAFTA'}
        ours = collections.defaultdict(set)
        for r in rows:
            if r['award'] == 'BAFTA':
                ours[r['wikidata'] or r['film']] |= {nt2(r['film']), nt2(r['original_title'])} - {''}
        for b in bp:
            for ref in re.findall(r'\d{6}', b['sources'].split('(archived')[0]):
                o = bref.get(ref)
                if not o or ref in BAFTA_TITLE_OK:
                    continue
                theirs = {nt2(t) for t in (o['title'], o['other_title'])} - {''}
                mine = ours.get(b['wikidata'] or b['film'], set()) | {nt2(b['film'])}
                if not theirs & mine and not any(len(x) >= 6 and len(y) >= 6 and (x in y or y in x) for x in theirs for y in mine):
                    add('bafta-people film not the nomination\'s', 'BAFTA', b['ceremony_year'], b['category'], f'{b["film"]} vs "{o["title"]}" ({ref})')

# 16. a Golden Globe line "Film – A, B and C" naming someone the row's people leave out: a co-writer or co-composer
# written without a link (JFK's Zachary Sklar, Madame Sousatzka's Gerald Gouriet, 17 Dec 2026). Matched by surname, so
# spellings (Franz F. Planer, Bronislau Kaper) pass; so does a co-nominee who shares the surname (Meg Kasdan). Names checked and found to have no Wikidata item are in NO_ITEM
# (CONFLICTS 40). BAFTA is left out: its lines copy BAFTA's own list, whose ~1,100 names without an item are tracked by
# the bafta-people tools.
NO_ITEM = {'Kristin Wilkinson', 'Larry Paxton', 'Andrea Remanda'}
def nn(s):
    return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower())
for r in rows:
    if r['award'] != 'Golden Globes' or r['award'] not in awards or ' – ' not in r['detail']:
        continue
    if r['detail'].startswith('"'):
        continue  # a song line ("Song" – Film): after the dash comes the film, not people (20 Dec 2026)
    film, _, ppl = r['detail'].partition(' – ')
    if nn(film) not in (nn(r['film']), nn(r['original_title'])):
        continue
    ppl = re.sub(r'\(.*?\)|[;:].*', '', ppl)
    last = lambda x: nn(re.sub(r',? (Jr\.?|Sr\.?|II|III)$', '', x.strip()).split()[-1])
    surnames = {nn(w) for x in r['nominees'].split('|') for w in x.split()}  # any word: "Naomi Foner Gyllenhaal"
    for x in (y.strip() for y in re.split(r',| and | & ', ppl)):
        if len(x.split()) >= 2 and x not in NO_ITEM and not re.search(r'"|\d', x) and last(x) not in surnames:
            add('named, not in people', r['award'], r['ceremony_year'], r['category'], f'{r["film"]}: {x}')

# 17. the sections outside main that have a line-up and prizes of their own (scope classics and parallel, read with
# --scope): a prize whose film is not in the section's line-up of that year, by item or by title. The film may be a
# short of the section (the short films' line-ups are not in the file), or the page files another section's prize here
tkey = lambda t: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', t or '').encode('ascii', 'ignore').decode().lower())
shown = collections.defaultdict(set)
for r in rows:
    if r.get('scope') in ('classics', 'parallel') and r['result'] == 'selected':
        shown[(r['award'], r['ceremony_year'], r['section'])] |= {r['wikidata'] or None, tkey(r['film']), tkey(r['original_title']) or None}
for r in rows:
    if r.get('scope') in ('classics', 'parallel') and r['result'] == 'won' and r['award'] in awards:
        have = shown.get((r['award'], r['ceremony_year'], r['section']), set())
        if not ((r['wikidata'] and r['wikidata'] in have) or tkey(r['film']) in have):
            add('prize, film not in the line-up', r['award'], r['ceremony_year'], r['category'], f'"{r["film"]}" is not among the {r["section"]} films of the year')

# 18. one film in two line-ups of one festival in one year, at least one of them a classics or parallel section (read
# with --scope all to see the main sections too): the page may list it twice, or link two films to one item
lineups = collections.defaultdict(set)
for r in rows:
    if r['result'] == 'selected' and r['wikidata'] and r['award'] in awards:
        lineups[(r['award'], r['ceremony_year'], r['wikidata'])].add((r.get('scope', 'main'), r.get('section') or r['category'], r['film']))
for (aw, y, q), where in sorted(lineups.items()):
    if len({(sc, sect) for sc, sect, _ in where}) > 1 and any(sc in ('classics', 'parallel') for sc, _, _ in where):
        add('film in two line-ups', aw, y, ' / '.join(sorted({sect for _, sect, _ in where})), f'"{sorted(where)[0][2]}" ({q})')

with open(a.out, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=['check', 'award', 'year', 'category', 'detail'])
    w.writeheader()
    w.writerows(findings)
c = collections.Counter((x['check'], x['award']) for x in findings)
for (k, aw), n in sorted(c.items()):
    print(f'{k:18} {aw:14} {n}')
print(len(findings), 'findings written to', a.out)
