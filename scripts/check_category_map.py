#!/usr/bin/env python3
"""Check that every row of an awards CSV finds exactly one line in the category map.

data/category-map.csv (award, category, from_year, to_year, group, note) gives each category of each award a group,
so that the same kind of category can be followed across awards and years. A row joins the line with its award and
category whose years hold its ceremony_year (an empty to_year: the category is still given). data/category-groups.csv
(group, family, definition, examples) defines the groups; a group may carry the suffix ' (Other Section)'.

    python3 -I check_category_map.py CSV [--map FILE ...] [--groups FILE] [--show N]

--map may be given more than once (the full file's Oscars have their own map, kept apart from the public one).
Prints how many rows join, the categories with no line or with two lines for a year, lines that no row uses, and
groups that the vocabulary does not define, after a first line that says OK or PROBLEMS. Exit status: 0 when every
row joins exactly one line and every group is defined, 1 otherwise.
"""
import argparse, collections, csv, os, sys

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
SUFFIX = ' (Other Section)'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('csv')
ap.add_argument('--map', action='append', help='map file(s); default data/category-map.csv')
ap.add_argument('--groups', default=os.path.join(HERE, 'category-groups.csv'))
ap.add_argument('--show', type=int, default=20, help='how many problems of each kind to print')
a = ap.parse_args()

lines = []
for fn in a.map or [os.path.join(HERE, 'category-map.csv')]:
    with open(fn, newline='', encoding='utf-8-sig') as f:
        lines += list(csv.DictReader(f))
with open(a.groups, newline='', encoding='utf-8-sig') as f:
    groups = {g['group'] for g in csv.DictReader(f)}

by_cat = collections.defaultdict(list)
for i, m in enumerate(lines):
    by_cat[(m['award'], m['category'])].append((int(m['from_year']), int(m['to_year']) if m['to_year'] else 9999, i))

with open(a.csv, newline='', encoding='utf-8') as f:
    rows = list(csv.DictReader(f))
used, problems = set(), collections.defaultdict(set)
for r in rows:
    y = int(r['ceremony_year'])
    hit = [i for y0, y1, i in by_cat.get((r['award'], r['category']), []) if y0 <= y <= y1]
    used.update(hit)  # a line that matches rows only together with another is not 'unused'
    if len(hit) != 1:
        problems['no line' if not hit else 'two lines'].add((r['award'], r['category'], y))
unused = [m for i, m in enumerate(lines) if i not in used and m['award'] in {r['award'] for r in rows}]
undefined = sorted({m['group'] for m in lines if (m['group'][:-len(SUFFIX)] if m['group'].endswith(SUFFIX) else m['group']) not in groups})

ok = not problems and not undefined
bad = problems['no line'] | problems['two lines']
print(f"{'OK' if ok else 'PROBLEMS'}: {len(rows)} rows; "
      f"{sum(1 for r in rows if (r['award'], r['category'], int(r['ceremony_year'])) not in bad)} join one line; "
      f"no line: {len(problems['no line'])} category-years; two lines: {len(problems['two lines'])}; "
      f"map lines no row uses: {len(unused)}; groups not defined: {len(undefined)}")
for kind in ('no line', 'two lines'):
    for aw, cat, y in sorted(problems[kind])[:a.show]:
        print(f'  {kind}: {aw} | {cat} | {y}')
for m in unused[:a.show]:
    print(f"  unused line: {m['award']} | {m['category']} | {m['from_year']}-{m['to_year']}")
for g in undefined[:a.show]:
    print(f'  group not in the vocabulary: {g}')
sys.exit(0 if ok else 1)
