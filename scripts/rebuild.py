#!/usr/bin/env python3
"""Rebuild and check in one go: the build, the merge, check_main against a reference file and the audit.

    python3 -I scripts/rebuild.py --work DIR --gt gt_films.csv [--oscars oscars.csv]
                                  [--reference-public FILE] [--reference-full FILE]
                                  [--refresh] [--offline] [--scopes all] [--background]
                                  [--globes N] [--bafta N] [--cannes YEAR] [--venice N] [--berlin N] [--latest-oscars N]

Runs, one after the other, with one short line each:
  1. build_awards_db.py           -> DIR/wikipedia.csv
  2. merge_sources.py             -> DIR/public.csv  (every award the build reads, and the gt rows)
  3. merge_sources.py --oscars    -> DIR/full.csv    (only with --oscars: DIR/public.csv plus the Oscars)
  4. check_main.py                   each file against its reference, when one is given; then every row of the
                                     file, main or not, against the reference, as a count and the first differences
  5. audit_db.py                  -> DIR/audit.csv, and what changed in it since the last complete run in DIR
  6. check_category_map.py           every row of each file against data/category-map.csv (the full file also against
                                     --oscars-map): a category or year with no line is shown, the run does not fail
Each step's full output goes to a log in DIR; the files of the last complete run are kept in DIR/previous. Nothing
outside DIR and the cache is written: the released files are copied from DIR by hand, when a release is decided.

The everyday run takes one to two minutes. The merge reads Wikidata's answers from its cache and asks only for what it
has never asked. The build is run with --no-reask: it does not search Wikidata again for the recent films it found
no item for last time, unless their line changed (see build_awards_db.py); everything it has never asked, it asks.
The price: an edit on Wikidata since an answer was cached is not seen until a run with --refresh.
--refresh   the run before a release, and before the first run with a new edition: the build searches again for
            those recent films, the first merge asks Wikidata for everything again, and the second merge reuses what
            the first has just fetched. The build's own caches (the pages, the items of linked films and people) are
            not fetched again: delete a page's file in the cache to read that page anew.
--offline   the build fetches nothing. Most things it has never asked stop it; a film it has never searched by title
            is left without an ID and counted in the build's log ("left without an ID").
--background  start the run detached and return at once; progress is in DIR/rebuild.log, whose last line then holds
            "done" or "FAILED", and the run's exit status is written to DIR/status when it ends.
--globes N ... --latest-oscars N  the latest edition of each award, handed to the build (--latest-oscars as its --oscars).
One run at a time per cache folder and per work folder: a second one stops at once and says which run holds it. The
locks are held until the run and the step it is in have both ended, so a run that was killed keeps them for as long
as its step lives. Needs a system with file locks (macOS, Linux); elsewhere run the steps by hand.
Exit status: 0 when every step ran and check_main said SAME for every reference given; 1 otherwise. With
--background the status only says whether the run was started.
"""
import argparse, collections, csv, os, re, shutil, signal, subprocess, sys, time
try:
    import fcntl
except ImportError:  # no file locks on this system: runs could not be kept apart, and the locks are handed to each step
    sys.exit('rebuild.py needs a system with file locks (macOS, Linux). Run the steps by hand: see "Rebuilding" in the README.')

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
ap.add_argument('--work', required=True, metavar='DIR', help='folder for the files and logs of the run')
ap.add_argument('--gt', help="gt's data-raw/films.csv (Cannes competition films)")
ap.add_argument('--oscars', metavar='FILE', help="DLu/oscar_data's oscars.csv: also write DIR/full.csv")
ap.add_argument('--reference-public', metavar='FILE', help='the file DIR/public.csv is checked against')
ap.add_argument('--reference-full', metavar='FILE', help='the file DIR/full.csv is checked against')
ap.add_argument('--oscars-map', metavar='FILE', help='the category map of the Oscars, for the check of DIR/full.csv against the map')
ap.add_argument('--cache', default=os.path.join(HERE, '..', 'cache'), help='the cache folder (default: cache/ beside scripts/)')
ap.add_argument('--scopes', default='all', help='handed to the build (default: all)')
ap.add_argument('--refresh', action='store_true', help='before a release: the merge asks Wikidata for everything again, the build searches again')
ap.add_argument('--offline', action='store_true', help='the build fetches nothing')
ap.add_argument('--background', action='store_true', help='run detached; progress in DIR/rebuild.log')
ap.add_argument('--show', type=int, default=10, help='how many differences to list (default 10)')
EDITIONS = (('--globes', '--globes'), ('--bafta', '--bafta'), ('--cannes', '--cannes'), ('--venice', '--venice'),
            ('--berlin', '--berlin'), ('--latest-oscars', '--oscars'))
for mine, _ in EDITIONS:
    ap.add_argument(mine, type=int, metavar='N', help="the award's latest edition, handed to the build")
a = ap.parse_args()
if a.refresh and a.offline:
    ap.error('--refresh and --offline exclude each other')
if a.reference_full and not a.oscars:
    ap.error('--reference-full needs --oscars (the full file is only written with it)')
for name in ('gt', 'oscars', 'reference_public', 'reference_full'):
    if getattr(a, name) and not os.path.isfile(getattr(a, name)):
        ap.error(f"--{name.replace('_', '-')}: no such file: {getattr(a, name)}")
os.makedirs(a.work, exist_ok=True)
os.makedirs(a.cache, exist_ok=True)
W = lambda name: os.path.join(a.work, name)
# one lock on the cache folder (two runs must not write the same caches) and one on the work folder (nor the same files)
LOCKS = [os.path.join(a.cache, 'rebuild.lock')]
if os.path.realpath(a.work) != os.path.realpath(a.cache):
    LOCKS.append(W('rebuild.lock'))


def take_locks():
    """The locks, each held through an open file: this process and every step it starts share them, and they are
    free again only when all of them have ended. Returns the open files' numbers, or stops if another run has one."""
    inherited = os.environ.get('REBUILD_LOCK_FD')
    if inherited:  # the detached run: its starter took the locks and handed them over
        fds = [int(x) for x in inherited.split(',')]
    else:
        fds = []
        for fn in LOCKS:
            fd = os.open(fn, os.O_RDWR | os.O_CREAT, 0o644)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                sys.exit(f'a run is in progress ({os.read(fd, 300).decode(errors="replace").strip() or "no details"}): not started. Lock: {fn}')
            fds.append(fd)
    for fd in fds:
        os.lseek(fd, 0, os.SEEK_SET)
        os.ftruncate(fd, 0)
        os.write(fd, f'process {os.getpid()}, started {time.strftime("%Y-%m-%d %H:%M:%S")}, in {a.work}\n'.encode())
        os.set_inheritable(fd, True)
    return tuple(fds)


LOCK_FDS = take_locks()

if a.background:
    args = [x for x in sys.argv[1:] if x != '--background']
    if os.path.exists(W('status')):
        os.remove(W('status'))
    with open(W('rebuild.log'), 'w') as f:
        p = subprocess.Popen([sys.executable, '-I', os.path.abspath(__file__)] + args, stdout=f, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, start_new_session=True, pass_fds=LOCK_FDS,
                             env=dict(os.environ, REBUILD_LOCK_FD=','.join(map(str, LOCK_FDS)), REBUILD_DETACHED='1'))
    print(f"started (process {p.pid}); progress in {W('rebuild.log')}: its last line will hold 'done' or 'FAILED', and "
          f"{W('status')} the exit status. To stop it: kill {p.pid}")
    sys.exit(0)
os.environ.pop('REBUILD_LOCK_FD', None)
if not os.environ.get('REBUILD_DETACHED'):
    for name in ('status', 'rebuild.log'):  # they describe an earlier --background run, not this one
        if os.path.exists(W(name)):
            os.remove(W(name))

# the last complete run: its logs, audit and files move to DIR/previous, so this run can say what changed. What a run
# that stopped half-way left behind is not a state to compare with: it is cleared and DIR/previous stays as it is
KEPT = ('build.log', 'merge-public.log', 'merge-full.log', 'check-public.log', 'check-full.log', 'audit.log', 'audit.csv',
        'map-public.log', 'map-full.log',
        'wikipedia.csv', 'wikipedia-skipped-sections.csv', 'wikipedia-held-back.csv', 'wikipedia-dropped.csv', 'public.csv', 'full.csv')
COMPLETE, MOVING = W('complete'), W('moving')
if os.path.exists(COMPLETE):
    shutil.rmtree(W('previous'), ignore_errors=True)
    os.makedirs(W('previous'))
    os.replace(COMPLETE, MOVING)
if os.path.exists(MOVING):  # also when a run died in the middle of this move: the rest of the files follow
    os.makedirs(W('previous'), exist_ok=True)
    for name in KEPT:
        if os.path.exists(W(name)):
            os.replace(W(name), os.path.join(W('previous'), name))
    os.remove(MOVING)
else:
    for name in KEPT:
        if os.path.exists(W(name)):
            os.remove(W(name))

T0 = time.time()
ok = True


def say(text):
    print(time.strftime('%H:%M:%S'), text, flush=True)


def detail(text):
    print('           ' + text, flush=True)


def took(seconds):
    return f'{int(seconds) // 60} min {int(seconds) % 60:02d} s'


STEP = [None]  # the step that is running
STOP = [None]  # the signal that told this run to stop


def run(label, script, args, log):
    """One step, its output to DIR/<log>: (exit status, the output's lines, '<label>: <time taken>')."""
    t = time.time()
    with open(W(log), 'w') as f:
        STEP[0] = subprocess.Popen([sys.executable, '-I', os.path.join(HERE, script)] + args, stdout=f, stderr=subprocess.STDOUT,
                                   pass_fds=LOCK_FDS)
        status = STEP[0].wait()
        STEP[0] = None
    if STOP[0]:
        finish(1, f'FAILED: stopped during {label} (signal {STOP[0]}) after {took(time.time() - T0)}')
    lines = open(W(log), encoding='utf-8', errors='replace').read().splitlines()
    return status, lines, f'{label}: {took(time.time() - t)}'


def finish(status, text):
    say(text)
    if os.environ.get('REBUILD_DETACHED'):
        with open(W('status'), 'w') as f:
            f.write(f'{status}\n')
    sys.exit(status)


def stopped(signum, frame):
    """Told to stop (kill, a closed terminal): the step that is running is stopped with it, so nothing goes on
    writing to DIR and the cache after this run has gone."""
    STOP[0] = signum
    if STEP[0] is not None:
        STEP[0].terminate()  # run() ends this run as soon as the step has gone
    else:
        finish(1, f'FAILED: stopped (signal {signum}) after {took(time.time() - T0)}')


signal.signal(signal.SIGTERM, stopped)
if hasattr(signal, 'SIGHUP'):
    signal.signal(signal.SIGHUP, stopped)


def stop(head, lines, log):
    say(f'{head}: FAILED, see {W(log)}; its last lines:')
    for x in lines[-5:]:
        detail(x[:300])
    finish(1, f'FAILED after {took(time.time() - T0)}')


# the lines that only count progress, by their shape (a film title may hold "9/11" or "50/50": never by a bare n/m)
PROGRESS = re.compile(r'^(?:prefetched \d+/\d+ pages|resolved \d+/\d+ links|\d+ pages, \d+ rows \(.*\)|wikidata(?:, [^/]*?)? \d+/\d+|'
                      r'people \d+/\d+|credits P\d+ \d+/\d+|directors of films found by title \d+/\d+|'
                      r'unlinked: (?:films of linked people|title search) \d+/\d+|sister pages read: \d+|sister pages: checked \d+/\d+ items|'
                      r'\s*(?:wikidata ids|original titles)(?::| \d+/\d+).*|Wikidata\'s answers: .*|'
                      r'\s*\d+ of them have an item with several TMDB numbers .*)$')  # the last: printed only when fetched


def log_changes(name, new):
    """The lines of a log that the last complete run did not print, and the other way round, without the clock and
    the progress counts: a new warning shows here."""
    old_fn = os.path.join(W('previous'), name)
    if not os.path.exists(old_fn):
        return

    def plain(lines):
        lines = [re.sub(r'^\d\d:\d\d:\d\d ', '', x) for x in lines]
        return collections.Counter(x for x in lines if not PROGRESS.match(x))
    was, now = plain(open(old_fn, encoding='utf-8', errors='replace').read().splitlines()), plain(new)
    gone, came = list((was - now).elements()), list((now - was).elements())
    if not (gone or came):
        detail(f'{name}: the same lines as the last complete run')
        return
    detail(f'{name}: {len(came)} lines new, {len(gone)} gone since the last complete run'
           + (f'; the first {a.show} of each:' if max(len(came), len(gone)) > a.show else ':'))
    for mark, xs in (('+', came), ('-', gone)):
        for x in xs[:a.show]:
            detail(f'  {mark} {x[:220]}')


def all_rows(new_fn, ref_fn):
    """Every row of the two files, main or not: how many are in one only, and the first of them."""
    def read(fn):
        with open(fn, newline='', encoding='utf-8') as f:
            rd = csv.reader(f)
            return next(rd), [tuple(r) for r in rd]
    ncols, new = read(new_fn)
    rcols, ref = read(ref_fn)
    if ncols != rcols:
        detail('every row against the reference: the columns differ, not compared')
        return
    cn, cr = collections.Counter(new), collections.Counter(ref)
    only_new, only_ref = list((cn - cr).elements()), list((cr - cn).elements())
    if not (only_new or only_ref):
        detail(f'every row, main or not: the same {len(new)} rows as the reference')
        return
    k = ncols.index
    ident = lambda x: tuple(x[k(c)] for c in ('award', 'ceremony_year', 'category', 'result', 'film') + (('scope', 'section') if 'scope' in ncols else ()))
    pairs = collections.defaultdict(lambda: ([], []))
    for x in only_new:
        pairs[ident(x)][0].append(x)
    for x in only_ref:
        pairs[ident(x)][1].append(x)
    changed = sum(min(len(n), len(r)) for n, r in pairs.values())
    detail(f'every row, main or not: {len(only_new)} rows only in the new file, {len(only_ref)} only in the reference '
           f'({changed} of them the same entry with other values)' + (f'; the first {a.show}:' if len(pairs) > a.show else ':'))
    for key, (n, r) in list(pairs.items())[:a.show]:
        name = ' | '.join(key)
        if n and r:
            diff = [f'{c}: {v!r} -> {u!r}' for c, u, v in zip(ncols, n[0], r[0]) if u != v]
            detail(f'  changed  {name}: ' + '; '.join(d[:160] for d in diff))
        else:
            detail(f"  {'new    ' if n else 'missing'}  {name}")


say(f'rebuild in {a.work}' + (' (--refresh: the merge asks Wikidata for everything again)' if a.refresh else ' (from the caches)'))

# 1. the build
args = [W('wikipedia.csv'), a.cache, '--scopes', a.scopes]
for mine, theirs in EDITIONS:
    if getattr(a, mine[2:].replace('-', '_')) is not None:
        args += [theirs, str(getattr(a, mine[2:].replace('-', '_')))]
if a.offline:
    args.append('--offline')
elif not a.refresh:
    args.append('--no-reask')
status, lines, head = run('build', 'build_awards_db.py', args, 'build.log')
if status or not os.path.exists(W('wikipedia.csv')):
    stop(head, lines, 'build.log')
wrote = next((m for m in (re.search(r'wrote (\d+) rows', x) for x in reversed(lines)) if m), None)
say(f"{head}; {wrote.group(1) if wrote else '?'} rows before the merge")
for x in lines:
    if 'recent unlinked films not' in x:  # the --no-reask line and the --offline line
        detail(re.sub(r'^\d\d:\d\d:\d\d ', '', x)[:220])
log_changes('build.log', lines)

# 2. and 3. the merges
merges = [('public', ['--wikipedia', W('wikipedia.csv')] + (['--gt', a.gt] if a.gt else []), a.reference_public)]
if a.oscars:
    merges.append(('full', ['--base', W('public.csv'), '--oscars', a.oscars], a.reference_full))
refresh_from = time.time()
for name, args, _ in merges:
    args += ['--out', W(f'{name}.csv'), '--cache', a.cache]
    if a.refresh:
        # the second merge keeps what the first fetched: everything older than the start of the first is asked again.
        # Two seconds more, for the whole seconds of the cache's times and the rounding here: nothing can have been
        # fetched in the two seconds before the first merge, because this run held the lock and was in its build
        args += ['--refresh'] + ([f'{(time.time() - refresh_from + 2) / 3600:.4f}'] if name != 'public' else [])
    status, lines, head = run(f'merge ({name})', 'merge_sources.py', args, f'merge-{name}.log')
    if status or not os.path.exists(W(f'{name}.csv')):
        stop(head, lines, f'merge-{name}.log')
    wrote = next((m for m in (re.search(r'^wrote (\d+) rows', x) for x in reversed(lines)) if m), None)
    asked = next((x for x in reversed(lines) if x.startswith("Wikidata's answers")), '')
    say(f"{head}; {wrote.group(1) if wrote else '?'} rows; {asked}")
    # the merge's standing warnings as counts (each is in the log; a new one is listed by log_changes just below, or
    # here when there is no earlier run to compare with)
    unchecked = [f'{before.strip()[:200]}  {x.strip()}' for before, x in zip([''] + lines, lines) if 'not in CONFIRMED_COPIES' in x]
    loose = [x.strip()[:220] for x in lines if x.startswith('a note of scope')]
    first_run = not os.path.exists(os.path.join(W('previous'), f'merge-{name}.log'))
    for what, xs in (('IDs copied by title that are not in CONFIRMED_COPIES', unchecked), ('notes of data/notes.csv that found no row', loose)):
        if xs:
            detail(f"{len(xs)} {what} (in {W(f'merge-{name}.log')})" + (':' if first_run else ''))
            for x in xs[:a.show] if first_run else []:
                detail('  ' + x)
    log_changes(f'merge-{name}.log', lines)

# 4. check_main, and every row against the reference
for name, _, ref in merges:
    if not ref:
        say(f'check_main ({name}): no reference given, not checked')
        continue
    status, lines, head = run(f'check_main ({name})', 'check_main.py', [W(f'{name}.csv'), ref, '--show', str(a.show)], f'check-{name}.log')
    if status and not any(x.startswith('DIFFERENT') for x in lines):
        stop(head, lines, f'check-{name}.log')  # it did not get as far as comparing
    if status:
        ok = False
        say(f'check_main ({name}): DIFFERENT from {ref}:')
        if any(x.startswith('  as sets of rows') for x in lines):
            # a main row added or lost: every later row differs by position, so only the verdicts and the rows that
            # are in one file only are shown
            shown = [x for x in lines if x.startswith('DIFFERENT') or x.startswith('  as sets of rows') or x.startswith('    only ')]
        else:
            shown = [x for x in lines if x.startswith('DIFFERENT') or x.startswith('  main row') or x.startswith('    ')]
        for x in shown[:40]:
            detail(x[:220])
        if len(shown) > 40:
            detail(f"... {len(shown) - 40} more lines in {W(f'check-{name}.log')}")
    else:
        say(f'check_main ({name}): ' + (lines[-1] if lines else '?'))
    try:
        all_rows(W(f'{name}.csv'), ref)
    except Exception as e:  # the count beside check_main's verdict is a help, never a reason to stop
        detail(f'every row against the reference: not compared ({type(e).__name__}: {e})')

# 5. the audit (the main rows of the public file, as audit_db.py reads them by default)
status, lines, head = run('audit', 'audit_db.py', [W('public.csv'), '--out', W('audit.csv'), '--cache', a.cache], 'audit.log')
if status:
    stop(head, lines, 'audit.log')


def found(fn):
    with open(fn, newline='', encoding='utf-8') as f:
        rd = csv.reader(f)
        next(rd, None)
        return collections.Counter(tuple(r) for r in rd)


now = found(W('audit.csv'))
line = f'{head}; {sum(now.values())} findings'
before_fn = os.path.join(W('previous'), 'audit.csv')
if os.path.exists(before_fn):
    was = found(before_fn)
    came, gone = list((now - was).elements()), list((was - now).elements())
    say(line + (', the same as the last complete run' if not (came or gone) else f', {len(came)} new and {len(gone)} gone since the last complete run:'))
    for mark, xs in (('+', came), ('-', gone)):
        for x in xs[:a.show]:
            detail(f'{mark} ' + ' | '.join(x)[:220])
else:
    say(line)

# 6. the category map: every row joins one line (a new category after a ceremony has none until a line is added)
for name, _, _ in merges:
    extra = ['--map', os.path.join(HERE, '..', 'data', 'category-map.csv')] + (['--map', a.oscars_map] if name == 'full' and a.oscars_map else [])
    missing = [x for x in extra[1::2] if not os.path.exists(x)]
    if missing:
        say(f"category map ({name}): not checked, map file not found: {', '.join(missing)}")
        continue
    status, lines, head = run(f'category map ({name})', 'check_category_map.py', [W(f'{name}.csv'), '--show', str(a.show)] + extra, f'map-{name}.log')
    if lines and lines[0].startswith(('OK', 'PROBLEMS')):
        say(f'category map ({name}): ' + lines[0])
    else:
        say(f"category map ({name}): the check failed, see {W(f'map-{name}.log')}")
    for x in lines[1:a.show + 1]:
        detail(x[:220])

with open(COMPLETE, 'w') as f:
    f.write(time.strftime('%Y-%m-%d %H:%M:%S') + '\n')
finish(0 if ok else 1, ('done' if ok else 'FAILED (check_main says DIFFERENT)') + f' in {took(time.time() - T0)}; files and logs in {a.work}')
