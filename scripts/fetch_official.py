#!/usr/bin/env python3
"""Download the awards' own published lists, as raw pages, into CACHE_DIR/official/.

  python3 -I fetch_official.py CACHE_DIR [globes] [cannes] [berlin] [venice] [bafta]

Golden Globes: the site's public JSON, one request per ceremony year (1944 on).
Cannes: the retrospective pages, selection and awards, one pair per year (1946 on).
Berlin: the programme archive, 40 films per page, per year (1951 on), and the awards archive, per year.
Venice: the Biennale's historical archive (ASAC), one edition per request (1932 on): sections, films, prizes.
BAFTA: the results pages of bafta.org, one per ceremony year (1949 on), read from the Internet Archive's Wayback
Machine copies. bafta.org itself refuses automated requests, and it is never asked directly; three seconds between requests.
One request a second; pages already downloaded are skipped. These lists carry no IMDb or
Wikidata IDs: they are used to check the Wikipedia-based rows and to find films it misses.
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

UA = 'film-awards-db/1.0 (open dataset build; python-urllib)'


def fetch(url, path, gap=1.0):
    if os.path.exists(path) and os.path.getsize(path) > 200:
        return open(path, encoding='utf-8', errors='replace').read()
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en'})
            body = urllib.request.urlopen(req, timeout=60).read().decode('utf-8', 'replace')
            open(path, 'w', encoding='utf-8').write(body)
            time.sleep(gap)
            return body
        except urllib.error.HTTPError as e:
            if e.code == 404:
                open(path + '.404', 'w').write(url)
                time.sleep(gap)
                return ''
            time.sleep(10 * (attempt + 1))
        except Exception:
            time.sleep(10 * (attempt + 1))
    print('FAILED', url, flush=True)
    return ''


# no festival in 1948 or 1950 (money); the site answers those years with the current edition
CANNES_NO_FESTIVAL = {1948, 1950}


def main():
    cache = sys.argv[1]
    what = sys.argv[2:] or ['globes', 'cannes', 'berlin', 'venice']
    out = os.path.join(cache, 'official')
    os.makedirs(out, exist_ok=True)
    this_year = time.gmtime().tm_year
    if 'globes' in what:
        for y in range(1944, this_year + 2):
            fetch(f'https://goldenglobes.com/wp-json/awdb/v1/winners-and-nominees?year={y}', f'{out}/globes-{y}.json')
        print('globes done', flush=True)
    if 'cannes' in what:
        for y in range(1946, this_year + 1):
            if y in CANNES_NO_FESTIVAL:
                continue
            for kind in ('selection', 'awards'):
                fetch(f'https://www.festival-cannes.com/en/retrospective/{y}/{kind}/', f'{out}/cannes-{y}-{kind}.html')
        print('cannes done', flush=True)
    if 'berlin' in what:
        for y in range(1951, this_year + 1):
            p, last = 1, 1
            while p <= last:
                t = fetch(f'https://www.berlinale.de/en/archive/programme/programme-archive.html/y={y}/o=asc/p={p}/rp=40',
                          f'{out}/berlin-{y}-{p}.html')
                m = re.search(r'"last":\s*([\d.]+)', t)
                last = int(float(m.group(1))) if m else last
                p += 1
            # the awards archive: every jury's prizes, one page per year (a second page in the busiest years)
            p, last = 1, 1
            while p <= last:
                t = fetch(f'https://www.berlinale.de/en/archive/awards-juries/awards.html/y={y}' + (f'/p={p}' if p > 1 else ''),
                          f'{out}/berlin-awards-{y}-{p}.html')
                m = re.search(r'"last":\s*([\d.]+)', t)
                last = int(float(m.group(1))) if m else last
                p += 1
        print('berlin done', flush=True)
    if 'venice' in what:
        # the archive's annals page lists the editions; the page itself asks the archive's search API for each one
        page = fetch('https://asac.labiennale.org/attivita/cinema/annali', f'{out}/venice-annali.html')
        data = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S).group(1))
        os.makedirs(f'{out}/venice', exist_ok=True)
        for y in sorted(a['key'] for a in data['props']['pageProps']['annali']):
            path = f'{out}/venice/{y}.json'
            if os.path.exists(path):
                continue
            body = json.dumps({'callBody': {'query': {'match': {'anno': str(y)}}}, 'callIndex': 'annali_cinema'}).encode()
            req = urllib.request.Request('https://asac.labiennale.org/api/ricerca-semplice', data=body,
                                         headers={'User-Agent': UA, 'Content-Type': 'application/json'})
            hits = json.load(urllib.request.urlopen(req, timeout=90))['data']['hits']['hits']
            json.dump(hits, open(path, 'w', encoding='utf-8'), ensure_ascii=False)
            time.sleep(1.5)
        print('venice done', flush=True)
    if 'bafta' in what:
        os.makedirs(f'{out}/bafta', exist_ok=True)
        for y in range(1949, this_year + 1):
            path = f'{out}/bafta/{y}.html'
            if os.path.exists(path + '.404'):  # some years were archived only under the address with a slash: ask for the snapshot
                api = 'https://archive.org/wayback/available?url=' + urllib.parse.quote(f'https://www.bafta.org/awards/film/?award-year={y}', safe='')
                snap = json.load(urllib.request.urlopen(urllib.request.Request(api, headers={'User-Agent': UA}), timeout=60))
                snap = snap.get('archived_snapshots', {}).get('closest', {})
                if snap.get('available'):
                    os.remove(path + '.404')
                    fetch(snap['url'].replace('http://', 'https://', 1), path, gap=3.0)
            else:
                fetch(f'https://web.archive.org/web/{this_year}/https://www.bafta.org/awards/film?award-year={y}', path, gap=3.0)
        print('bafta done', flush=True)


if __name__ == '__main__':
    main()
