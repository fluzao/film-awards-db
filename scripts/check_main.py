#!/usr/bin/env python3
"""Check that the main rows of a new file are an older file, row for row.

The scope column says which part of an award a row belongs to; scope == 'main' is the coverage the dataset had
before the column existed. Adding other scopes must never change those rows: filtered on scope == 'main' and
without the added columns (scope, section, tmdb_tv), the new file has to equal the reference in every column,
with the rows in the same order.

    python3 -I check_main.py NEW_CSV REFERENCE_CSV [--show N]

The reference may be a file from before the three columns (20 columns) or one that has them (its main rows are
then compared the same way), so two builds of the same cache, one with --scopes main and one with --scopes all,
can be compared as well. Prints the row counts per award and scope and the first N differences (default 20).
Exit status: 0 when the main rows are the same, 1 when anything differs.
"""
import argparse, collections, csv, sys

ADDED = ('scope', 'section', 'tmdb_tv')

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('new')
ap.add_argument('reference')
ap.add_argument('--show', type=int, default=20, help='how many differences to print')
a = ap.parse_args()


def read(fn):
    """The file's columns without the added ones, its main rows as tuples of those columns, and every row."""
    with open(fn, newline='', encoding='utf-8') as f:
        rd = csv.DictReader(f)
        rows = list(rd)
        cols = [c for c in rd.fieldnames if c not in ADDED]
    # a file without a scope column is all main
    main = [tuple(r[c] for c in cols) for r in rows if r.get('scope', 'main') == 'main']
    return cols, main, rows


def counts(fn, rows):
    c = collections.Counter((r['award'], r.get('scope', 'main') or '(empty)') for r in rows)
    scopes = sorted({s for _, s in c}, key=lambda s: (s != 'main', s))
    awards = list(dict.fromkeys(r['award'] for r in rows))
    print(f'{fn}: {len(rows)} rows')
    print('  ' + 'award'.ljust(15) + ''.join(s.rjust(13) for s in scopes))
    for aw in awards:
        print('  ' + aw.ljust(15) + ''.join(str(c[aw, s]).rjust(13) for s in scopes))
    print('  ' + 'all'.ljust(15) + ''.join(str(sum(c[aw, s] for aw in awards)).rjust(13) for s in scopes))


ncols, new, new_all = read(a.new)
rcols, ref, ref_all = read(a.reference)
counts(a.new, new_all)
counts(a.reference, ref_all)

bad = 0
empty = sum(1 for r in new_all if 'scope' in r and not r['scope'])
if empty:
    bad += 1
    print(f'DIFFERENT: {empty} rows of {a.new} have an empty scope')
if ncols != rcols:
    bad += 1
    print('DIFFERENT: the columns (without scope, section, tmdb_tv) are not the same')
    print('  new:      ', ', '.join(ncols))
    print('  reference:', ', '.join(rcols))
if len(new) != len(ref):
    bad += 1
    print(f'DIFFERENT: {len(new)} main rows in the new file, {len(ref)} in the reference')
if ncols == rcols:
    diff = [i for i, (x, y) in enumerate(zip(new, ref)) if x != y]
    if diff:
        bad += 1
        print(f'DIFFERENT: {len(diff)} of the first {min(len(new), len(ref))} main rows differ; the first {min(a.show, len(diff))}:')
        for i in diff[:a.show]:
            x, y = new[i], ref[i]
            k = ncols.index
            print(f'  main row {i + 1}: {y[k("award")]} {y[k("ceremony_year")]} | {y[k("category")]} | {y[k("film")]}')
            for c, u, v in zip(ncols, x, y):
                if u != v:
                    print(f'    {c}: new {u!r} / reference {v!r}')
        if len(new) != len(ref):
            # after a row is added or lost every later row differs by position: say which rows are in one file only
            cn, cr = collections.Counter(new), collections.Counter(ref)
            only_new, only_ref = list((cn - cr).elements()), list((cr - cn).elements())
            print(f'  as sets of rows: {len(only_new)} only in the new file, {len(only_ref)} only in the reference')
            for label, rs in (('only new', only_new), ('only reference', only_ref)):
                for x in rs[:a.show]:
                    print(f'    {label}: ' + ' | '.join(x[ncols.index(c)] for c in ('award', 'ceremony_year', 'category', 'result', 'film')))
if bad:
    sys.exit(1)
print(f'SAME: the {len(new)} main rows of {a.new} equal {a.reference} in all {len(ncols)} columns, in the same order')
