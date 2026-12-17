#!/usr/bin/env python3
"""Turn the pages saved by fetch_official.py into one CSV of what the awards themselves list.

  python3 -I parse_official.py CACHE_DIR OUT_CSV

Columns: award, year, section, prize, result, title, other_title, people, official_ref.
Golden Globes: the film nominations with an empty section, as before; the television nominations under the section
"Television" and the podcast ones under "Podcasting" (compare_official.py reads those only for their own scope).
Cannes: selection and awards.
Berlin: the programme archive (films and sections) and the awards archive (each jury's prizes).
Venice: the Biennale's archive (ASAC): every section of each edition with its films, and the prizes.
BAFTA: bafta.org's results pages (archived copies): every nomination, winner or nominee, with the names BAFTA gives.
"""
import csv, glob, html, json, os, re, sys

strip = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()


def article_first(t):
    m = re.match(r'^(.*), (The|A|An|Le|La|Les|L\'|Il|El|Los|Las|Das|Der|Die)$', t)
    return f'{m.group(2)} {m.group(1)}'.replace("' ", "'") if m else t


def globes(cache):
    for fn in sorted(glob.glob(os.path.join(cache, 'official', 'globes-*.json'))):
        year = int(re.search(r'(\d{4})\.json$', fn).group(1))
        try:
            data = json.load(open(fn, encoding='utf-8'))
        except ValueError:
            continue
        for aw in data if isinstance(data, list) else []:
            for n in aw.get('nominations', []):
                noms = n.get('nominees') or []
                show = n.get('show') or {}
                film = show if show.get('title') else next((x for x in noms if x.get('type') == 'film'), {})
                link = film.get('link', '')
                # Television and podcast records, under a section of their own. A record is one of them by the
                # award's name or the record's own type, not by where its link points: some film nominations link a
                # /tv-show/ page (The Miracle Worker, 1963) and some television ones a /film/ page (Death of a
                # Salesman, 1986). The rows with an empty section below are exactly what they were before these
                # were read (a television record that used to come out among them still does, and is listed here
                # as well), so the comparison of the film categories does not change.
                kind = ('Podcasting' if n.get('nominee_type') == 'podcast' or re.search(r'podcast', aw.get('award') or '', re.I) else
                        'Television' if n.get('nominee_type') == 'tv-show' or re.search(r'telev|\bTV\b|series|stand-up', aw.get('award') or '', re.I) else '')
                if kind:
                    work = show if show.get('title') else next((x for x in noms if x.get('type') in ('tv-show', 'podcast', 'film')
                                                                or re.search(r'/(tv-show|podcast|film)/', x.get('link') or '')), {})
                    yield {'award': 'Golden Globes', 'year': year, 'section': kind, 'prize': strip(aw.get('award')),
                           'result': 'won' if n.get('winner') else 'nominated',
                           'title': article_first(strip(work.get('title'))), 'other_title': '',
                           'people': '|'.join(strip(x.get('title')) for x in noms if x is not work and x.get('type') == 'person'),
                           'official_ref': work.get('link') or (noms[0].get('link', '') if noms else '')}
                if '/tv-show/' in link or (not film and any(x.get('type') == 'tv-show' for x in noms)):
                    continue
                yield {'award': 'Golden Globes', 'year': year, 'section': '', 'prize': strip(aw.get('award')),
                       'result': 'won' if n.get('winner') else 'nominated',
                       'title': article_first(strip(film.get('title'))), 'other_title': '',
                       'people': '|'.join(strip(x.get('title')) for x in noms if x.get('type') == 'person'),
                       'official_ref': link or (noms[0].get('link', '') if noms else '')}


def cannes(cache):
    for fn in sorted(glob.glob(os.path.join(cache, 'official', 'cannes-*-*.html'))):
        year, kind = re.search(r'cannes-(\d{4})-(\w+)\.html$', fn).groups()
        if year in ('1948', '1950'):
            continue  # no festival those years: the site answers with the current edition's page
        t = open(fn, encoding='utf-8', errors='replace').read()
        sec = sub = ''
        for m in re.finditer(r'<h2[^>]*>(.*?)</h2>|<h3[^>]*>(.*?)</h3>|<div class="list_item .*?<!-- \.list_item -->', t, re.S):
            s = m.group(0)
            if s.startswith('<h2'):
                sec, sub = strip(s), ''
                continue
            if s.startswith('<h3'):
                sub = strip(s)
                continue
            s = re.sub(r'<picture>.*?</picture>', '', s, flags=re.S)
            film = re.search(r'href="[^"]*(/en/f/[^/"]+)', s)
            title = strip((re.search(r'<p[^>]*>(.*?)</p>', s, re.S) or [0, ''])[1])
            spans = [strip(x) for x in re.findall(r'<span[^>]*>(.*?)</span>', s, re.S)]
            spans = [x for x in spans if x]
            by = next((x[3:] for x in spans if x.startswith('by ')), '')
            forfilm = next((x[4:] for x in spans if x.startswith('for ')), '')
            prize = next((x for x in spans if not x.startswith(('by ', 'for '))), '') if kind == 'awards' else ''
            person = '' if film else title
            yield {'award': 'Cannes', 'year': int(year), 'section': ' – '.join(x for x in (sec, sub) if x), 'prize': prize,
                   'result': 'won' if kind == 'awards' else 'selected',
                   'title': forfilm if person else title, 'other_title': '',
                   'people': person or by, 'official_ref': film.group(1) if film else ''}


def berlin(cache):
    seen = set()
    for fn in sorted(glob.glob(os.path.join(cache, 'official', 'berlin-*-*.html'))):
        if 'berlin-awards-' in fn:
            continue
        t = open(fn, encoding='utf-8', errors='replace').read()
        i = t.find('initial_result:')
        if i < 0:
            continue
        try:
            d = json.loads(t[i + 15:t.find('\n', i)].strip().rstrip(','))
        except ValueError:
            continue
        for it in d.get('items', []):
            if it['id'] in seen:
                continue
            seen.add(it['id'])
            mk = it.get('markup', '')
            g = lambda cls: strip((re.search(r'class="[^"]*' + cls + r'[^"]*"[^>]*>(.*?)</(?:span|h2)>\s*(?:</a>|<span class="film-meta|</div>)', mk, re.S) or [0, ''])[1])
            sec = strip((re.search(r'section-tag[^>]*>(.*?)</span>\s*(?:<span class="film-meta|</div>)', mk, re.S) or [0, ''])[1])
            staff = strip((re.search(r'film-meta staff">(.*?)</span>\s*(?:<span class="film-meta|</div>)', mk, re.S) or [0, ''])[1])
            other = strip((re.search(r'ft__other-title[^>]*>(.*?)</span>', mk, re.S) or [0, ''])[1])
            yield {'award': 'Berlin', 'year': int(it.get('year') or re.search(r'berlin-(\d{4})', fn).group(1)), 'section': re.sub(r'\s*\d{4}$', '', sec), 'prize': '',
                   'result': 'selected', 'title': strip(it.get('titleOriginal')), 'other_title': other,
                   'people': re.sub(r'^by ', '', staff), 'official_ref': it.get('targetPath', '')}



def berlin_awards(cache):
    """The awards archive: per year, each jury's heading, then its prizes; a prize names the film (linked to the
    programme), the director ("by …") and, for a personal prize, the person before the film ("X in:", "X for")."""
    seen = set()
    for fn in sorted(glob.glob(os.path.join(cache, 'official', 'berlin-awards-*-*.html'))):
        year = int(re.search(r'berlin-awards-(\d{4})', fn).group(1))
        t = open(fn, encoding='utf-8', errors='replace').read()
        i = t.find('initial_result:')
        if i < 0:
            continue
        try:
            items = json.loads(t[i + 15:t.find('\n', i)].strip().rstrip(','))['items']
        except (ValueError, KeyError):
            continue
        jury = ''
        for m in re.finditer(r'<h2[^>]*award-list__headline[^>]*>(.*?)</h2>|<div class="award-list__item">(.*?)<!-- award details -->(.*?)</p>', items, re.S):
            if m.group(1) is not None:
                jury = re.sub(r'\s*\d{4}$', '', strip(m.group(1)))
                continue
            prize = strip(re.search(r'award-list__type">(.*?)</strong>', m.group(2), re.S).group(1)) if 'award-list__type' in m.group(2) else ''
            if jury.startswith('All Awards') or prize == 'Please note':
                continue  # a link to the year's PDF; a note on 1970
            d = re.sub(r'.*?<p>', '', m.group(3), count=1, flags=re.S)
            films = [(strip(a), h) for h, a in re.findall(r'<a href="([^"]*)"[^>]*>(.*?)</a>', d, re.S)]
            head = strip(re.split(r'<a ', d, maxsplit=1)[0])
            person = re.sub(r'\s*(?:in|for):?$', '', head).strip()
            person = re.sub(r'(?i)^\(?ex[- ]aequo\)?:?\s*|\s*\(?ex[- ]aequo\)?$', '', person).strip()
            by = '|'.join(strip(x) for x in re.findall(r'<br\s*/?>\s*by ([^<]*)', d))
            for title, href in films or [('', '')]:
                k = (year, jury, prize, title, person)
                if k in seen:
                    continue
                seen.add(k)
                yield {'award': 'Berlin', 'year': year, 'section': jury, 'prize': prize, 'result': 'won', 'title': title,
                       'other_title': '', 'people': person or by, 'official_ref': href}

def venice(cache):
    for fn in sorted(glob.glob(os.path.join(cache, 'official', 'venice', '*.json'))):
        for h in json.load(open(fn, encoding='utf-8')):
            s = h['_source']
            year = int(s['anno'])
            for z in s.get('sezione') or []:
                for o in z.get('elenco_opere') or []:
                    if o.get('tipologia', 'cinema') != 'cinema':
                        continue
                    yield {'award': 'Venice', 'year': year, 'section': strip(z['titolo']), 'prize': '', 'result': 'selected',
                           'title': strip(o['titolo']), 'other_title': '', 'people': '',
                           'official_ref': f"https://asac.labiennale.org/attivita/cinema/{o['id']}"}
            for p in s.get('premi') or []:
                yield {'award': 'Venice', 'year': year, 'section': '', 'prize': strip(p['titolo']), 'result': 'won',
                       'title': strip(p.get('opera')), 'other_title': '',
                       'people': '|'.join(x for x in [strip(p.get('persona'))] + [strip(r['nome_cognome']) for r in p.get('regia_opera') or []] if x),
                       'official_ref': f"https://asac.labiennale.org/attivita/cinema/{p['id_opera']}" if p.get('id_opera') else ''}


def bafta(cache):
    """bafta.org results pages (Wayback copies): one tile per nomination, with its category, Winner/Nominee, a heading
    (the film, or the person in acting categories) and the names under it (the people, or the film)."""
    d = os.path.join(cache, 'official', 'bafta')
    if not os.path.isdir(d):
        return
    for fn in sorted(os.listdir(d)):
        if not fn.endswith('.html'):
            continue
        year = int(fn[:4])
        t = open(os.path.join(d, fn), encoding='utf-8', errors='replace').read()
        for m in re.finditer(r'<article class="tile tile--nomination nomination--(winner|nominee)[^"]*" data-nomination-id="(\d+)">(.*?)</article>', t, re.S):
            body = m.group(3)
            head = re.search(r'nomination__heading[^>]*>(.*?)</h3>', body, re.S)
            names = re.search(r'nomination__nominees[^>]*>(.*?)</div>', body, re.S)
            cat = re.search(r'<div class="visuallyhidden">\s*<span>(.*?)</span>', body, re.S)
            if not head or not cat:
                continue
            lis = re.findall(r'<li>(.*?)</li>', names.group(1), re.S) if names else []
            ppl = [strip(x) for x in lis] if lis else ([strip(names.group(1))] if names and strip(names.group(1)) else [])
            yield {'award': 'BAFTA', 'year': year, 'section': '', 'prize': strip(cat.group(1)),
                   'result': 'won' if m.group(1) == 'winner' else 'nominated', 'title': strip(head.group(1)),
                   'other_title': ' | '.join(ppl), 'people': '|'.join(ppl), 'official_ref': f'bafta.org nomination {m.group(2)}'}


def main():
    cache, out = sys.argv[1], sys.argv[2]
    cols = ['award', 'year', 'section', 'prize', 'result', 'title', 'other_title', 'people', 'official_ref']
    rows = [r for f in (globes, cannes, berlin, berlin_awards, venice, bafta) for r in f(cache)]
    w = csv.DictWriter(open(out, 'w', newline='', encoding='utf-8'), cols)
    w.writeheader()
    w.writerows(rows)
    n = {}
    for r in rows:
        n[r['award']] = n.get(r['award'], 0) + 1
    print(len(rows), n)


if __name__ == '__main__':
    main()
