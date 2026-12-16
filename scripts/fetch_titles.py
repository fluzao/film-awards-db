"""Titles of the festival films in every language Wikidata has, for compare_official.py --titles.

  python3 -I fetch_titles.py DB_CSV OUT.json [--awards Cannes,Venice,Berlin]

The festivals' own lists name a film by its original title, often romanised (Gisaengchung, Huozhe, Ta'm e guilass);
our file names it in English. For each Wikidata item of the chosen awards this writes its labels and aliases in all
languages, so the comparison can match either. Items already in OUT.json are kept and not fetched again.
"""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request

API = 'https://www.wikidata.org/w/api.php'
UA = 'film-awards-db/1.0 (open dataset; https://github.com/fluzao/film-awards-db)'


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    db, out = sys.argv[1], sys.argv[2]
    awards = set(sys.argv[sys.argv.index('--awards') + 1].split(',')) if '--awards' in sys.argv else {'Cannes', 'Venice', 'Berlin'}
    known = json.load(open(out, encoding='utf-8')) if os.path.exists(out) else {}
    qids = sorted({r['wikidata'] for r in csv.DictReader(open(db, encoding='utf-8'))
                   if r['award'] in awards and r['wikidata'] and r['wikidata'] not in known})
    print(f'{len(known)} known, {len(qids)} to fetch', flush=True)
    for i in range(0, len(qids), 50):
        batch = qids[i:i + 50]
        q = urllib.parse.urlencode({'action': 'wbgetentities', 'ids': '|'.join(batch), 'props': 'labels|aliases', 'format': 'json'})
        req = urllib.request.Request(f'{API}?{q}', headers={'User-Agent': UA})
        for attempt in range(5):
            try:
                data = json.load(urllib.request.urlopen(req, timeout=60))
                break
            except Exception as e:  # rate limit or a dropped connection: wait and retry
                print('retry', e, flush=True)
                time.sleep(10 * (attempt + 1))
        else:
            sys.exit('Wikidata did not answer')
        for qid, ent in data.get('entities', {}).items():
            titles = [v['value'] for v in ent.get('labels', {}).values()]
            titles += [a['value'] for v in ent.get('aliases', {}).values() for a in v]
            known[qid] = list(dict.fromkeys(titles))
        if (i // 50) % 10 == 0:
            print(f'{i + len(batch)}/{len(qids)}', flush=True)
        time.sleep(1)
    json.dump(known, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'wrote {len(known)} items to {out}')


if __name__ == '__main__':
    main()
