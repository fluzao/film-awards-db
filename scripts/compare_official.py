#!/usr/bin/env python3
"""Compare the database with the awards' own lists (from parse_official.py), year by year.

  python3 -I compare_official.py DB_CSV OFFICIAL_CSV [--years-out FILE.csv]

An official film counts as found when, in the same award and year, one of our titles (English,
original or as listed) matches it ignoring case, accents, punctuation, a leading article and a
year in brackets, or, failing that, when its director is credited on exactly one of our films.
Only the sections the database covers are compared (no shorts, classics, student films).
"""
import argparse, collections, csv, re, unicodedata

ART = re.compile(r"^(the|a|an|le|la|les|l'|il|lo|i|gli|el|los|las|der|die|das|un|une|uno|una|o|os|as)\s+", re.I)
SKIP = re.compile(r'short|classic|cin[ée]fondation|cinef|plage|retrospective|tribute|restored|junior|perspectives cin|'
                  r'cin[ée]mas en france|forum|generation|kplus|14plus|homage|kinderfilm|series|talents|lola|expanded|'
                  r'culinary|native|berlinale goes|special gala', re.I)


def norm(t):
    t = ART.sub('', re.sub(r'\s*\((19|20)\d\d\)\s*$', '', (t or '').strip()))
    return ''.join(ch for ch in unicodedata.normalize('NFKD', t).casefold() if ch.isalnum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('db'); ap.add_argument('official'); ap.add_argument('--years-out')
    a = ap.parse_args()
    ours = collections.defaultdict(dict)  # (award, year) -> film key -> {'t': titles, 'won': bool, 'p': people}
    for r in csv.DictReader(open(a.db, encoding='utf-8')):
        k = (r['award'], int(r['ceremony_year']))
        f = ours[k].setdefault(r.get('wikidata') or norm(r['film']), {'t': set(), 'won': False, 'p': set()})
        f['t'] |= {norm(r.get(x)) for x in ('film', 'original_title', 'film_as_listed') if norm(r.get(x))}
        f['won'] |= r['result'] == 'won'
        f['p'] |= {norm(p) for p in (r.get('nominees') or '').split('|') if p}
    off = collections.defaultdict(dict)
    for r in csv.DictReader(open(a.official, encoding='utf-8')):
        if SKIP.search(r['section'] + ' ' + r['prize']) or not norm(r['title']):
            continue
        k = (r['award'], int(r['year']))
        f = off[k].setdefault(norm(r['title']), {'t': set(), 'won': False, 'p': set(), 'name': r['title']})
        f['t'] |= {norm(t) for t in (r['title'], r['other_title']) if norm(t)}
        f['won'] |= r['result'] == 'won'
        if r['result'] != 'won' or r['award'] != 'Golden Globes':
            f['p'] |= {norm(p) for p in re.split(r'\||,| and | & ', r['people']) if norm(p)}
    out, tot = [], collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    for k in sorted(off):
        if k not in ours:
            out.append({'award': k[0], 'year': k[1], 'official_films': len(off[k]), 'found': 0, 'official_winners': 0,
                        'winners_found': 0, 'ours_not_official': 0, 'missing': '(year not in the database)'})
            continue
        u, used, found, wf, missing = ours[k], set(), 0, 0, []
        for f in off[k].values():
            hit = [x for x, e in u.items() if e['t'] & f['t']]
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
                    'winners_found': wf, 'ours_not_official': extra, 'missing': ' | '.join(missing[:40])})
        t = tot[k[0]]
        t[0] += len(off[k]); t[1] += found; t[2] += nw; t[3] += wf; t[4] += extra
    for aw, t in tot.items():
        print(f"{aw}: official films {t[0]}, found {t[1]} ({100 * t[1] / max(t[0], 1):.1f}%); official winners {t[2]}, "
              f"found as winners {t[3]} ({100 * t[3] / max(t[2], 1):.1f}%); ours not on the official list {t[4]}")
    if a.years_out:
        w = csv.DictWriter(open(a.years_out, 'w', newline='', encoding='utf-8'), list(out[0]))
        w.writeheader(); w.writerows(out)


if __name__ == '__main__':
    main()
