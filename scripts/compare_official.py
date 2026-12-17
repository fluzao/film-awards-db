#!/usr/bin/env python3
"""Compare the database with the awards' own lists (from parse_official.py), year by year.

  python3 -I compare_official.py DB_CSV OFFICIAL_CSV [--years-out FILE.csv] [--titles TITLES.json] [--people-out FILE.csv]
                                [--scope main]

--scope: the rows of the database that are compared: one scope, a comma-separated list, or 'all'. The default is main,
the rows the sections kept from the official lists (SKIP, VENICE_SKIP) correspond to. The Golden Globes' television and
podcast nominations (sections "Television" and "Podcasting" of the official file) are compared only when their scope
is asked for: --scope television, --scope podcast.

--titles: a JSON of Wikidata item -> its titles in other languages (the Biennale lists films under their
original or Italian title), added to our titles. Titles also match when one contains the other (6+ letters).

An official film counts as found when, in the same award and year, one of our titles (English,
original or as listed) matches it ignoring case, accents, punctuation, a leading article and a
year in brackets, or, failing that, when its director is credited on exactly one of our films.
Only the sections the database covers are compared (no shorts, classics, student films).

--people-out: the Festival de Cannes' acting, directing and writing prizes whose winner, as the festival names them, shares no
name with anyone on our winning rows of that year. Mostly other romanisations (Vassiliev / Vasilyev); the rest are
people our rows leave out, or a festival naming the director for a writing prize. Each line is a prompt to check.
"""
import argparse, collections, csv, json, re, unicodedata

ART = re.compile(r"^(the|a|an|le|la|les|l'|il|lo|i|gli|el|los|las|der|die|das|un|une|uno|una|o|os|as)\s+", re.I)
SKIP = re.compile(r'short|classic|cin[ée]fondation|cinef|plage|retrospective|tribute|restored|junior|perspectives cin|'
                  r'cin[ée]mas en france|forum|generation|kplus|14plus|homage|kinderfilm|series|talents|lola|expanded|'
                  r'culinary|native|berlinale goes|special gala|'
                  r'fellowship|outstanding british contribution|scholarship|rising star|60 seconds of fame|special award for craft', re.I)  # BAFTA: honours to people
# Venice (the Biennale archive, in Italian): parallel events and side programmes the database does not cover
VENICE_SKIP = re.compile(r'documentar|cortometragg|\bcort[io]\b|ragazzi|sull.arte|retrospettiv|personale|omaggio|ricordo|classici|'
                         r'college|settimana|giornate|animazion|video|underground|resistenza|rassegna|immersive|cinegiornale|'
                         r'passo ridotto|16 ?mm|sic@sic|pre-apertura|carriera|collateral|series|restaur|scientific|educativ|'
                         r'didattic|muto|griffith|telev|eventi|mostra del libro|cinema italiano|tendenze|controcampo|'
                         r'premio|tribute|meticcia|leone|autori|fuoriprogramma|fuori programma|interpreti|spettacolo', re.I)


# letters NFKD does not split into a base letter and an accent (Człowiek z żelaza is CZLOWIEK Z ZELAZA on Cannes's list)
FOLD = str.maketrans({'ł': 'l', 'Ł': 'L', 'ø': 'o', 'Ø': 'O', 'đ': 'd', 'Đ': 'D', 'ß': 'ss', 'æ': 'ae', 'Æ': 'AE',
                      'œ': 'oe', 'Œ': 'OE', 'ı': 'i', 'þ': 'th', 'ð': 'd'})


def norm(t):
    t = ART.sub('', re.sub(r'\s*\((19|20)\d\d\)\s*$', '', (t or '').strip())).replace('&', ' and ')  # Tom & Viv / Tom And Viv
    t = t.translate(FOLD)
    return ''.join(ch for ch in unicodedata.normalize('NFKD', t).casefold() if ch.isalnum() and not unicodedata.combining(ch))


def variants(t):
    """A title, the title without a bracketed part, the bracketed part, and each side of a ' / ' or ' - '."""
    t = t or ''
    out = [t, re.sub(r'\s*\([^)]*\)', '', t), *re.findall(r'\(([^)]*)\)', t)]
    for sep in (' / ', ' - ', ': '):
        out += [x for x in t.split(sep) if len(x) > 3] if sep in t else []
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('db'); ap.add_argument('official'); ap.add_argument('--years-out'); ap.add_argument('--titles'); ap.add_argument('--people-out')
    ap.add_argument('--scope', default='main')
    a = ap.parse_args()
    scopes = None if a.scope == 'all' else {x.strip() for x in a.scope.split(',')}
    in_scope = lambda r: scopes is None or r.get('scope', 'main') in scopes  # a file without the scope column is all main
    more = json.load(open(a.titles, encoding='utf-8')) if a.titles else {}
    ours = collections.defaultdict(dict)  # (award, year) -> film key -> {'t': titles, 'won': bool, 'p': people}
    for r in csv.DictReader(open(a.db, encoding='utf-8')):
        if not in_scope(r):
            continue
        k = (r['award'], int(r['ceremony_year']))
        f = ours[k].setdefault(r.get('wikidata') or norm(r['film']), {'t': set(), 'won': False, 'p': set(), 'name': r['film']})
        f['t'] |= {norm(r.get(x)) for x in ('film', 'original_title', 'film_as_listed') if norm(r.get(x))}
        f['t'] |= {norm(t) for t in more.get(r.get('wikidata'), []) if norm(t)}
        f['won'] |= r['result'] == 'won'
        f['p'] |= {norm(p) for p in (r.get('nominees') or '').split('|') if p}
    off = collections.defaultdict(dict)
    # the scope an official row belongs to, where the official file says so
    off_scope = lambda r: {'Television': 'television', 'Podcasting': 'podcast'}.get(r['section'], 'main') if r['award'] == 'Golden Globes' else None
    for r in csv.DictReader(open(a.official, encoding='utf-8')):
        sc = off_scope(r)
        if scopes is not None and (sc not in scopes if sc else 'main' not in scopes and a.scope != 'all'):
            continue
        if sc in ('television', 'podcast'):
            if not norm(r['title']):
                continue
            k = (r['award'], int(r['year']))
            f = off[k].setdefault(norm(r['title']), {'t': set(), 'won': False, 'p': set(), 'name': r['title']})
            f['t'] |= {norm(t) for t in variants(r['title']) if norm(t)}
            f['won'] |= r['result'] == 'won'
            continue
        if SKIP.search(r['section'] + ' ' + r['prize']) or not norm(r['title']) or \
                (r['award'] == 'Venice' and r['result'] != 'won' and VENICE_SKIP.search(r['section'])):
            continue
        k = (r['award'], int(r['year']))
        f = off[k].setdefault(norm(r['title']), {'t': set(), 'won': False, 'p': set(), 'name': r['title']})
        f['t'] |= {norm(t) for t in variants(r['title']) + variants(r['other_title']) if norm(t)}
        f['won'] |= r['result'] == 'won'
        if r['result'] != 'won' or r['award'] != 'Golden Globes':
            f['p'] |= {norm(p) for p in re.split(r'\||,| and | & ', r['people']) if norm(p)}
    out, tot = [], collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    def same(a_, b_):
        return bool(a_ & b_) or any(len(x) >= 6 and len(y) >= 6 and (x in y or y in x) for x in a_ for y in b_)
    for k in sorted(off):
        if k not in ours:
            out.append({'award': k[0], 'year': k[1], 'official_films': len(off[k]), 'found': 0, 'official_winners': 0,
                        'winners_found': 0, 'ours_not_official': 0, 'missing': '(year not in the database)', 'ours_extra': ''})
            continue
        u, used, found, wf, missing = ours[k], set(), 0, 0, []
        for f in off[k].values():
            hit = [x for x, e in u.items() if same(e['t'], f['t'])]
            if not hit and f['p'] and k[0] != 'Golden Globes':
                hit = [x for x, e in u.items() if e['p'] & f['p'] and x not in used]
                hit = hit if len(hit) == 1 else []
            if hit:
                found += 1
                used |= set(hit)
                wf += f['won'] and any(u[x]['won'] for x in hit)
            else:
                missing.append(f['name'])
        nw = sum(1 for f in off[k].values() if f['won'])
        extra = len(set(u) - used)
        out.append({'award': k[0], 'year': k[1], 'official_films': len(off[k]), 'found': found, 'official_winners': nw,
                    'winners_found': wf, 'ours_not_official': extra, 'missing': ' | '.join(missing[:40]),
                    'ours_extra': ' | '.join(u[x]['name'] for x in sorted(set(u) - used))})
        t = tot[k[0]]
        t[0] += len(off[k]); t[1] += found; t[2] += nw; t[3] += wf; t[4] += extra
    for aw, t in tot.items():
        print(f"{aw}: official films {t[0]}, found {t[1]} ({100 * t[1] / max(t[0], 1):.1f}%); official winners {t[2]}, "
              f"found as winners {t[3]} ({100 * t[3] / max(t[2], 1):.1f}%); ours not on the official list {t[4]}")
    if a.people_out:
        words = lambda p: {w for w in re.split(r'[^a-z]+', ''.join(ch for ch in unicodedata.normalize('NFKD', p.translate(FOLD)).casefold()
                                                                    if not unicodedata.combining(ch))) if len(w) >= 3}
        named = collections.defaultdict(set)
        for r in csv.DictReader(open(a.db, encoding='utf-8')):
            if r['result'] == 'won' and in_scope(r):
                for p in (r.get('nominees') or '').split('|'):
                    named[(r['award'], r['ceremony_year'])] |= words(p)
        PERSON = re.compile(r'actor|actress|interpr|director|mise en sc|screenplay|sc[ée]nario|second r|r[ôo]le', re.I)
        rows = []
        for r in csv.DictReader(open(a.official, encoding='utf-8')):
            # Cannes only: its list names the winner; the Biennale's archive names the film's director on every prize
            if r['award'] == 'Cannes' and r['result'] == 'won' and PERSON.search(r['prize']) \
                    and not SKIP.search(r['section'] + ' ' + r['prize']) and not re.search(r'un certain', r['section'], re.I):
                for p in re.split(r'\||,| and | et | e ', r['people']):
                    if words(p) and not words(p) & named[(r['award'], r['year'])]:
                        rows.append({'award': r['award'], 'year': r['year'], 'prize': r['prize'], 'person': p.strip(), 'film': r['title']})
        w = csv.DictWriter(open(a.people_out, 'w', newline='', encoding='utf-8'), ['award', 'year', 'prize', 'person', 'film'])
        w.writeheader(); w.writerows(rows)
        print(f'festival winners named on the official list and on none of our winning rows: {len(rows)} (in {a.people_out})')
    if a.years_out:
        w = csv.DictWriter(open(a.years_out, 'w', newline='', encoding='utf-8'), list(out[0]))
        w.writeheader(); w.writerows(out)


if __name__ == '__main__':
    main()
