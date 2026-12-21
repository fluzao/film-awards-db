# Film awards dataset (CSV): Golden Globes, BAFTA, Cannes, Venice and Berlin nominees and winners, with IMDb, TMDB and Wikidata IDs

A dataset in one CSV file covering five major film awards from their first edition to today:

- **Golden Globes** (film categories) and **BAFTA Film Awards**: every nominee and winner.
- **Cannes, Venice and Berlin film festivals**: every film in the official selection, and the winners of the official prizes (Palme d'Or, Golden Lion, Golden Bear and the rest, short-film prizes included).

These nominees, winners and official selections are the core of the dataset: 25,292 rows, marked `main` in the `scope` column. Around them the file holds the other parts of each award, 27,049 rows more, each marked with its own scope: the Golden Globes' television awards, honours given to people, the prizes of independent juries at the festivals, and the festivals' classics sections, parallel sections (Critics' Week, Directors' Fortnight, Forum and others), other sections and short-film line-ups. **For the nominees, winners and official selections alone, keep the rows where `scope` is `main`.** See [Scopes](#scopes).

Each row carries the film's **IMDb, TMDB and Wikidata IDs** and the same three IDs for the **people** (actors, directors, writers), so it can be joined to other film data.

Other open datasets of these awards match on title text. Wikidata itself holds only a handful of nominations per year for most of them. This dataset adds the identifiers.

**Oscars:** the Academy Awards are already well covered by [DLu/oscar_data](https://github.com/DLu/oscar_data), compiled from the Academy's official database and kept up to date, so they are not copied here. The merge script can add DLu's current file in this same format (see [Adding the Oscars](#adding-the-oscars)).

| Award | Ceremonies | Rows | Distinct films | Films that won | Rows with an IMDb ID | Rows naming people |
|---|---|--:|--:|--:|--:|--:|
| Golden Globes | 1st–84th (1944–2027) | 5,505 | 2,675 | 861 | 99.8% | 4,092 |
| BAFTA | 1st–79th (1949–2026) | 6,710 | 2,974 | 920 | 92.3% | 5,836 |
| Cannes | 1946–2026 | 4,880 | 4,058 | 1,016 | 95.4% | 4,706 |
| Venice | 1932–2026 | 4,583 | 3,761 | 956 | 90.3% | 4,201 |
| Berlin | 1st–76th (1951–2026) | 3,614 | 2,883 | 923 | 91.7% | 3,260 |
| **Total** | | **25,292** | | | | |

The table counts the `main` rows. All rows, by award and scope:

| Award | main | television | podcast | person | independent | classics | parallel | sidebar | shorts | All |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Golden Globes | 5,505 | 3,349 | 12 | 206 | | | | | | 9,072 |
| BAFTA | 6,710 | | | 272 | | | | | | 6,982 |
| Cannes | 4,880 | | | 148 | 801 | 875 | 3,040 | 644 | 1,327 | 11,715 |
| Venice | 4,583 | 35 | | 149 | 945 | 780 | 1,071 | 2,254 | 1,079 | 10,896 |
| Berlin | 3,614 | 72 | | 166 | 396 | 2,986 | 3,705 | 2,212 | 525 | 13,676 |
| **Total** | **25,292** | **3,456** | **12** | **941** | **2,142** | **4,641** | **7,816** | **5,110** | **2,931** | **52,341** |

Built 21 December 2026. The 84th Golden Globes (January 2027) have nominations only; the winners will be added after the ceremony.

**Also available on** [Kaggle](https://www.kaggle.com/datasets/piripak/golden-globes-and-cannes-awards-with-imdbtmdb-ids) and [Hugging Face](https://huggingface.co/datasets/piripak/film-awards-db). This repository is the home of the dataset: the code is here, and corrections are welcome as issues.

## Files

- [`data/awards-db.csv`](data/awards-db.csv) — the database, one row per film per category per ceremony (per person instead of per film on the rows of scope `person`).
- [`data/category-names.csv`](data/category-names.csv) — how a prize written several ways is filed under one `category` (Venice's Luigi De Laurentiis award has 15 other spellings across the years; Orizzonti's "Best Film" is the Orizzonti Award for Best Film), with the festival's own name where its archive gives one.
- [`data/by-year.md`](data/by-year.md) — a summary table: per award and year, how many films were nominated or selected, and how many won (`main` rows).
- [`data/sections.csv`](data/sections.csv) — which heading of a Wikipedia page belongs to which scope and section, with notes on the cases that could be read two ways.
- [`data/main-sections.csv`](data/main-sections.csv) — the section of each category of the `main` rows, by years, with notes on the cases that could be read two ways.
- [`data/category-map.csv`](data/category-map.csv) and [`data/category-groups.csv`](data/category-groups.csv) — the category map: each category of each award under a group (`Top Prize`, `Best Director`, `Best Short Film`, `FIPRESCI Prize`…), so that one kind of prize can be followed across awards and years; see [Category map](#category-map).
- [`data/people-awards.csv`](data/people-awards.csv) — the honours to people (scope `person`), reviewed by hand, each line naming its sources.
- [`data/notes.csv`](data/notes.csv) — the footnotes of the `note` column.
- `data/*-additions.csv` — rows the Wikipedia pages lack, added from the awards' own lists and other sources, each line naming where it comes from.
- [`data/found-items.csv`](data/found-items.csv) — Wikidata items for films the pages list without a link, found when the same film was met on a festival's own list.
- [`data/found-ids.csv`](data/found-ids.csv) — IMDb and TMDB numbers found by research for rows whose film has no Wikidata item, or whose item lacks them or gives the wrong one (a later short version, a namesake); each line says in its note how the numbers were checked, and the note is on the row.
- [`scripts/`](scripts/) — the code that builds it (Python 3, standard library only).

## Columns

| Column | Meaning |
|---|---|
| `award` | `Golden Globes`, `BAFTA`, `Cannes`, `Venice` or `Berlin` (`Oscars` too, when merged with DLu's data) |
| `ceremony_year` | Year of the ceremony or festival, not the films' release year |
| `ceremony` | e.g. `83rd Golden Globe Awards`, `2025 Cannes Film Festival` |
| `category` | One name for one category or prize across the years, within each award: Golden Globes and BAFTA take the current title of Wikipedia's article for the category (`Best Actor in a Motion Picture – Drama` also for the years the ceremony called it `Best Performance by an Actor in a Motion Picture – Drama`); festivals give the section (`In Competition`, `Un Certain Regard`, `Orizzonti`, `Panorama`…) or the prize, a section's prizes named with the section (`Orizzonti Award for Best Film`). The same name at two awards does not mean the same prize. This holds for `main`: outside it a prize keeps the name its source gives it that year, so one prize can have several spellings across the years (group by `section` there) |
| `category_label` | The category as it was named that year, as the source wrote it |
| `result` | `won`, `nominated`, or `selected` (shown in a festival section: the official selection, a classics section, a parallel section and so on). An honour to a person is `won` |
| `film` | Title in English (Wikidata's English label, else the title as listed). For a television row, the programme; for a podcast row, the podcast. Empty on `person` rows, which name no work |
| `original_title` | Title in the film's original language, from Wikidata; empty where Wikidata has none |
| `work_type` | What kind of work the row names: `film`; `tv` for a television programme (the rows of scope `television`, and 20 `main` rows for 11 programmes BAFTA honoured in its film-award categories for short animation and documentary in the 1980s and 1990s); `podcast`; `immersive` for a virtual-reality work or installation; `no_work` for an honour to a person. **Filter on `film` for films only.** A work made for television that a festival showed in one of its film sections is `film`, with a `note` saying so |
| `imdb`, `tmdb`, `wikidata` | Identifiers of the film |
| `wikipedia` | English Wikipedia article of the film |
| `nominees`, `nominee_imdb`, `nominee_tmdb`, `nominee_wikidata` | The people credited on the row, with IMDb `nm` IDs, TMDB person IDs and Wikidata items. Several people are separated by `\|`, in the same order in all four columns; `?` marks an unknown ID. See [People](#people). |
| `detail` | The entry as listed, e.g. `Sicario – Denis Villeneuve` or `Best Actor: Wagner Moura for The Secret Agent` |
| `source` | Where the row comes from (see [Sources](#sources)). `English Wikipedia + Wikidata`, with `(film matched by title)` for films identified without a Wikipedia link; `Sources named in detail + Wikidata` for a row that the Wikipedia page lacks and an award's own list has (`data/*-additions.csv`; the sources are named in `detail`); the reviewed list for honours to people; the gt package for 5 Cannes films |
| `note` | A footnote where the data needs one: a known gap, or a place where sources disagree and how it was settled. Outside `main` also how a row that could be read two ways was filed, and how the IDs of an added row were found. Empty for most `main` rows. The hand-written notes live in [`data/notes.csv`](data/notes.csv); the build writes the others |
| `scope` | Which part of the award the row belongs to: `main`, `television`, `podcast`, `person`, `independent`, `classics`, `parallel`, `sidebar` or `shorts` (see [Scopes](#scopes)). Never empty. `main` is the coverage this dataset began with, not "the main competition" |
| `section` | The programme, jury or honour the row belongs to, under one spelling across the years: `Television`, `Directors' Fortnight`, `FIPRESCI Prize`, `Cannes Classics`, `Cecil B. DeMille Award`. On `main` rows: the programme a line-up row was shown in (`In Competition`, `Un Certain Regard`, `Orizzonti`, `Panorama`), and on a prize row the line-up whose films competed for it, so that one filter gives a line-up and its prizes (the Palme d'Or, Golden Lion, Golden Bear and the other main-jury prizes are `In Competition`; the short-film prizes `Short Film Competition`, `In Competition – Short films`, `Berlinale Shorts`); a prize whose jury looks across sections takes its own name (`Caméra d'Or`, `Luigi De Laurentiis Award`, `Best First Feature Award`); the Golden Globes' and BAFTA's film categories are `Film`, except the honours outside their competitive categories, which take their own name (BAFTA's Special Award of 1949–1958, Certificate of Merit, Outstanding British Contribution to Cinema, 60 Seconds of Fame; the Golden Globes' Special Achievement Award and Juvenile Performance). Each main category's section, with the reason where it could be read two ways, is in [`data/main-sections.csv`](data/main-sections.csv). Venice's Critics' Week is `Venice International Critics' Week`. The Berlinale's Generation is under three values, as each year's source names it: `Generation`, `Generation Kplus` and `Generation 14plus` (take all three for the whole section) |
| `tmdb_tv` | TMDB's number for a television series. `tmdb` is always the number of a TMDB film entry and never a series number |

```csv
award,ceremony_year,ceremony,category,category_label,result,film,original_title,work_type,imdb,tmdb,wikidata,wikipedia,nominees,nominee_imdb,nominee_tmdb,nominee_wikidata,detail,source,note,scope,section,tmdb_tv
Golden Globes,2026,83rd Golden Globe Awards,Best Actor in a Motion Picture – Drama,Best Male Actor in a Motion Picture – Drama,won,The Secret Agent,O Agente Secreto,film,tt27847051,1220564,Q132531438,The Secret Agent (2025 film),Wagner Moura,nm0609944,52583,Q922503,Wagner Moura – The Secret Agent as Marcelo Alves / Armando Solimões / Fernando Solimões,English Wikipedia + Wikidata,,main,,
```

Rows of other scopes, shortened to the columns that differ:

```csv
award,ceremony_year,category,result,film,work_type,imdb,tmdb,nominees,scope,section,tmdb_tv
Golden Globes,2015,Best Actor – Miniseries or Television Film,won,Fargo,tv,tt2802850,,Billy Bob Thornton,television,Television,60622
Golden Globes,2015,Cecil B. DeMille Award,won,,no_work,,,George Clooney,person,Cecil B. DeMille Award,
Cannes,2015,Cannes Classics,selected,A Touch of Zen,film,tt0064451,44154,King Hu,classics,Cannes Classics,
Cannes,2015,Cannes Soundtrack Award,won,The Assassin,film,tt3508840,253450,Lim Giong,independent,Cannes Soundtrack Award,
Berlin,2000,Forum,selected,Beau Travail,film,tt0209933,14626,Claire Denis,parallel,Forum,
Venice,2023,Venice Immersive – Achievement Prize,won,Emperor,immersive,,,,sidebar,Venice Immersive,
```

Outside `main`, a line-up row takes the name of its section as its `category` (`Cannes Classics`, `Directors' Fortnight`; the short-film programmes of the parallel sections are `<section> – Short films`), and a prize carries its section or jury in front (`Critics' Week – Grand Prize`, `FIPRESCI Prize – In Competition`), so it cannot be mistaken for a prize of the festival's own jury.

## Scopes

Every row belongs to exactly one scope.

| `scope` | Rows | What it holds | Awards and years | `result` | Rows with an IMDb ID |
|---|--:|---|---|---|--:|
| `main` | 25,292 | The film categories of the Golden Globes and BAFTA; the festivals' official selections and official prizes, short-film prizes included | all five, 1932–2027 | won, nominated, selected | 94.1% |
| `television` | 3,456 | The Golden Globes' television categories (3,349 rows), and the series shown in a festival's own strand for series (107 rows: Venezia TV, Venice's Out of Competition – Series, Berlinale Series, Berlinale Special – Series) | Golden Globes 1956–1957 and 1961–2027 (the television awards of 1958–1960 went to people and are `person` rows); Venice 1984, 1986 and 2021–2026; Berlin 2015–2023 and 2026 | won, nominated, selected | 96.1% |
| `podcast` | 12 | The Golden Globes' Best Podcast award | Golden Globes 2026–2027 | won, nominated | 5 of 12 |
| `person` | 941 | Honours to a person or an organisation that name no film: career awards, fellowships, tributes, the BAFTA Rising Star nominees. An honour a partner gives at a festival (the Trophée Chopard, the Carrosse d'Or, the Pierre Angénieux tribute, the Special Teddy Award) is `person` too, not `independent`. The recipient is in `nominees`; `film` is empty | all five, 1951–2026 | won; nominated for Rising Star, World Film Favorite and four early Cecil B. DeMille nominees | 92.6% (rows whose recipient has an IMDb number) |
| `independent` | 2,142 | Prizes given at a festival by a jury or sponsor that is not the festival's: FIPRESCI, the Ecumenical Jury and SIGNIS, the Queer Palm, the Teddy Award, the Pasinetti Award and about sixty others; also the prizes that partners give inside a parallel section (Label Europa Cinemas, SACD and the like), with `section` naming that section | Cannes 1946–2026, Venice 1950–2026, Berlin 1956–2026 | won | 90.1% |
| `classics` | 4,641 | Old films shown again: Cannes Classics and Cinéma de la Plage; Venice Classics, the Venice retrospectives the pages list (1987, 2004–2011; 1989 as Venezia Risguardi, 2012 as the anniversary programme 80!) and the French retrospective of 1938 from the Biennale's archive; the Berlinale's Retrospective, Homage and Berlinale Classics; with the Venice Classics prizes | Cannes 2004–2026, Venice 1938–2026, Berlin 1977–2026 | selected, won | 82.2% |
| `parallel` | 7,816 | Sections run beside a festival by another organisation, with their line-ups, short-film programmes and own prizes: Critics' Week, Directors' Fortnight and ACID at Cannes; Critics' Week and Giornate degli Autori at Venice; Forum and Forum Expanded at Berlin | Cannes 1962–2026, Venice 1984–2026, Berlin 1971–2026 | selected, won | 56.8% |
| `sidebar` | 5,110 | The festivals' other sections, with their prizes: La Cinef and the Immersive Competition at Cannes; Venice Immersive, Biennale College, the side sections of earlier decades (Informativa, Officina Veneziana, Finestra sulle Immagini, Nuovi Territori and others) and the narrow-gauge film shows of 1934–1936 (`Film a passo ridotto`) at Venice; Generation and Perspektive Deutsches Kino at Berlin | Cannes 1998–2026, Venice 1934–2026, Berlin 1956–2026 | selected, won | 46.0% |
| `shorts` | 2,931 | The festivals' short-film line-ups: the Cannes Short Film Competition, the short films of Venice's competitions of 1934–1942, Corto Cortissimo and the Orizzonti short films at Venice, Berlinale Shorts, and the short films shown out of competition. The short-film *prizes* are in `main` | Cannes 1946–2026, Venice 1934–2026, Berlin 2003–2026 | selected | 14.8% |

Things to know before counting:

- **`main` is defined by history, not by a rule,** so it has a few odd members: 20 rows for 11 television programmes BAFTA honoured in film categories, 26 rows for 25 series that a festival showed in a film section (`work_type` = `film`, the series number in `tmdb_tv`, a `note` on each), three honours to a person that name a film and the two winners of BAFTA's 60 Seconds of Fame (a competition for one-minute films).
- **Counting films across scopes counts some twice.** A film in Critics' Week that won the Caméra d'Or has a `parallel` row and a `main` row; a prize of an independent jury usually goes to a film that also has its selection row; a film shown in two sections of one year has two rows, and the row outside `main` usually carries a `note` naming the other (a `main` row does not). A few works are rows both as a whole and in their parts, as the page and the festival's own list give them (*Dekalog* at Venice 1989, *Subway Stories* at Venice 1997, *11'09"01* at Venice 2002); the parts' notes say so.
- **The year is the year of the screening.** In the classics sections it is not the year of the film: *A Touch of Zen* (1971) is a 2015 row.
- **Who selects the films decides between `parallel` and `sidebar`.** The Berlinale's Forum is `parallel`: Arsenal, which founded it in 1971 as the International Forum of Young Cinema, selects its films, as the Société des réalisateurs de films does for the Directors' Fortnight. The other reading: the Berlinale presents the Forum as one of its own sections, and its archive lists it beside Panorama and Generation. If you follow the festival's own filing, treat `section` = `Forum` and `Forum Expanded` as Berlinale sections.
- **Who gives a prize decides between `parallel` and `independent`.** A parallel section's own prize is `parallel`; a prize a partner gives inside it is `independent`, with the parallel section in `section`. Which is which was settled from the organisers' own sites; a prize whose giver stayed unclear is `independent` with a `note`.
- **Short films are not marked by a column, and not all of them are in scope `shorts`.** `shorts` holds the festivals' own short-film competitions and programmes. The short-film programmes of the parallel sections are `parallel` rows whose `category` ends in `– Short films` (951 rows), La Cinef (`sidebar`) is a selection of student short films, and a short or medium-length film shown inside another section stays a row of that section. About 5,000 rows carry a `note` saying the film is short or giving a running time under 60 minutes, where that is known.
- **Much of the file outside `main` comes from the festivals' own archives,** above all for Berlin, where the English Wikipedia pages list little beyond the competition. Those rows were identified by a search of Wikidata on title, director and year, and many have no IDs. **An empty ID means the film was not identified here, not that IMDb or TMDB lacks it:** the IDs come from Wikidata, most of these films have no item there, and some have one under a title or spelling the search did not match. The share of rows with an IMDb ID in the table above says how far each scope can be joined to other data.

Ready-made filters, with the file read as text (`film` is empty on person rows, and `tmdb` and `tmdb_tv` are identifiers, not numbers):

```python
import pandas as pd
df = pd.read_csv("data/awards-db.csv", dtype=str, keep_default_na=False)
```

| You want | Filter | Rows |
|---|---|--:|
| Nominees, winners and official selections: the dataset's first coverage | `df[df.scope == "main"]` | 25,292 |
| Films only, in every part of the awards | `df[df.work_type == "film"]` | 47,551 |
| Without the independent juries' prizes and the parallel sections | `df[~df.scope.isin(["independent", "parallel"])]` | 42,383 |
| The films in the main competition at Cannes, Venice and Berlin (at Venice in 1934–1942 the competition for the Mussolini Cup) | `df[df.category == "In Competition"]` | 5,396 |
| Films, without the classics sections (retrospectives and restorations) | `df[(df.work_type == "film") & (df.scope != "classics")]` | 42,910 |
| Television programmes | `df[df.work_type == "tv"]` | 3,476 |
| Every row that names a work (drops the honours to people) | `df[df.work_type != "no_work"]` | 51,400 |
| Honours to people | `df[df.scope == "person"]` | 941 |

"Television programmes" is 3,476 and not the 3,456 of the `television` scope, because it also takes the 20 BAFTA rows in `main`. The filter without independent juries and parallel sections is not exactly "what the festival gives itself": the honours partners give to people (scope `person`) stay in. Leaving out `classics` does not leave only new films: a retrospective or tribute inside another section (the Forum, the side sections of earlier decades) stays.

## Category map

[`data/category-map.csv`](data/category-map.csv) puts each category under a group, so that one kind of prize can be followed across awards and name changes: the Palme d'Or, the Golden Lion, the Golden Bear and BAFTA's Best Film are all `Top Prize`. [`data/category-groups.csv`](data/category-groups.csv) defines each group and gives its family (Acting, Craft, Short Film…).

To join, match `award` and `category` exactly and take the line whose `from_year` and `to_year` include the row's `ceremony_year`. An empty `to_year` means the category is still given. Every row joins exactly one line.

When a category fits several groups, the first rule that applies decides: a line-up; a mention; an honour to a person, not for one film; a prize from an outside jury (by who gives it, not the sponsor); a public vote; a cause; the format (short, immersive, television); a limit on eligibility (documentary, animation, first film, foreign film); a craft or a performer; the rank of a prize to a whole film. Anything left is `Special Award`. `Audience Award` is for prizes the award itself presents as the public's choice; how the winner of a regular prize was chosen does not move it: the Golden Bears of 1952–1955 and Venice's prizes of 1932, decided by the audience, keep their own groups (`Top Prize`, `Best Director`…).

A prize of a section that is not the award's principal competition for its kind adds ` (Other Section)` to its group: Un Certain Regard's best director is `Best Director (Other Section)`.

A category whose rank changed has one line per period. Actor and actress stay apart while the award keeps them apart; a prize open to all is `Best Performance`. Only a category the award calls supporting is a supporting group. Two categories can share a group in one year, so count winners by category too. The `note` explains lines that could be read two ways, and gives the other reading.

```python
import pandas as pd
df = pd.read_csv("data/awards-db.csv")
cmap = pd.read_csv("data/category-map.csv")
m = df.merge(cmap, on=["award", "category"], how="left")
m = m[(m.ceremony_year >= m.from_year) & (m.ceremony_year <= m.to_year.fillna(9999))]
m[(m.group == "Best Director") & (m.result == "won")]  # the best-director winners of all five awards
```

The map was made for this dataset: one pass per award, each line checked by a second reader against the awards' own lists, and a check across awards for the same kind of prize filed two ways. The Oscars are not in this map: rows added from DLu's data (see [Adding the Oscars](#adding-the-oscars)) join no line. Two groups, `Other Craft Prize` and `Scientific and Technical Award`, are defined for them.

## People

The people are the ones *linked* on the Wikipedia line for that entry: the nominee for a personal award, the director for a film in a festival selection, the winner for a prize. Nearly all have an IMDb ID (99%), and about 96% a TMDB person ID (98% in `main`). Where the line links a duo's article (the Coen brothers, Kander and Ebb, Pasek and Paul), the row names the members the line names, or all of them when it names none ([`data/people-groups.csv`](data/people-groups.csv)). The writers of Golden Globe songs whose lines name only the song or a duo come from the Golden Globes' own film pages. Songs the Globes credit to a band by its name (U2, The Association) name no people.

- A name written as plain text, without a link, is not picked up; it remains in `detail`. One exception: when a row has no people, a name written on the line is taken from the film's Wikidata item if that item credits the person in the matching role: the director for festival selections and festival prizes for a film (for prizes, the name must follow "by"); the editor, production designer, cinematographer, composer, costume designer, make-up artist, writer or director for the Golden Globes' and BAFTA's craft categories. A festival prize for a craft or for direction ("Best Cinematography: Ossos for Emmanuel Machuel") takes the person in that role the same way. The full name must be written, and a band name or a pen name does not count.
- Best-film categories often have no people, because the ceremony pages list the film alone.
- The character played and the author of the source material ("based on the novel by ...") are left out.
- Tested on the Oscars pages against DLu/oscar_data: 96.9% of the person IDs found this way are official nominees for that film. Most of the rest are genuine credits that are not formally the nominee (the director of a foreign-language film, studio-era producers).
- The 5 Cannes rows from gt have the director's name only, without IDs.
- On `person` rows the recipient is the only content of the row; an organisation honoured the same way (a studio, a film archive) is in `nominees` too.

## What counts

The five awards below are the `main` rows; the other scopes follow under [Outside the main coverage](#outside-the-main-coverage).

- **Golden Globes:**
  - Film categories, nominees and winners. The television categories are in scope `television`.
  - The ceremonies of 1944–1949 and 1955–1956 have winners only, and 1954 has just two nominees. The Golden Globes' own database also lists only winners for those years (the Wikipedia page for 1955 notes one award as "exceptionally preceded by nominations"); no source found explains why. Nominees are present for 1950–1953 and from 1957 on.
  - From 1955 to 1960 the Golden Globes gave the foreign-language film award to every film they listed, so several films win in one category; Variety's report of the 1960 ceremony (16 March 1960) lists all five of that year's films as recipients, although Wikipedia's page for that ceremony marks no winner. From 1961 the award goes to one film in most years: two films share it in 1961, 1965 and 1973, and in 1962 three rows are `won` (the winner and two films given Silver Globes). The rows of 1955–1960 carry a `note`.
  - Also the special awards of the early years where the ceremony page names a film (Samuel Goldwyn Award, Special Achievement Award, New Star of the Year and similar).
  - The Wikipedia ceremony pages of the 1950s and 1960s leave out much of the foreign film, Samuel Goldwyn and New Star of the Year awards, and the original score nominees of 1962–1966 were misread. 127 nominations and awards are added from the Golden Globes' own records (`data/golden-globes-additions.csv`), each checked against Wikipedia's ceremony or category pages, the trade papers of the time (Variety, Boxoffice, Motion Picture Exhibitor) or, for a newcomer, the film's cast on Wikidata; the row's `detail` names the sources. Where these sources disagree (the 1963 Goldwyn award, the 1964 English-language foreign film award) the row keeps the Globes' own result and carries a `note`.
  - Category names are unified where Wikipedia links them to a category article, following renamed articles to their current title; a few early-year headings (e.g. `Best Picture`, `Best Actor in a Leading Role`) are kept as written.
- **Cannes:**
  - *Selected:* the official selection — competition, out of competition, Un Certain Regard, Cannes Premiere, and special and midnight screenings.
  - *Won:* the official prizes — the main competition, Un Certain Regard, the Caméra d'Or and the short-film prizes (the Short Film Palme d'Or and the short-film jury's other prizes; in the early years, prizes for documentary, scientific and educational shorts). Short-film prizes that share a name with a feature prize carry `Short Film` in front (`Short Film Jury Prize`).
  - *Not in `main`:* the short-film competition line-ups (scope `shorts`), La Cinef (`sidebar`), Cannes Classics (`classics`) and the parallel sections Critics' Week, Directors' Fortnight and ACID (`parallel`). A film from them that won the Caméra d'Or has its prize row in `main`.
  - A few prizes the competition jury gave that English Wikipedia files among the independent awards are included, because the festival lists them as its own and the press of the time confirms them: the Gary Cooper Award (1961, 1963), the 1963 prize for the best evocation of a revolutionary epic and the 1979 Young Cinema Award. Jury prizes the English pages leave out or credit to another body come from [`data/cannes-additions.csv`](data/cannes-additions.csv), each line naming its sources: the 1949 music and set-design prizes (the festival's list and the Polish monthly Film's report), the 1981 contemporary cinema prize (the festival's list and l'Unità), the 2001 technical prize to the sound engineer Tu Duu-chih, which English Wikipedia files under the technical commission's prize although that was not given in 2001 (the festival's list, La Libre Belgique, Screen International), Alain Resnais's exceptional jury prize of 2009, the 2000 special mention for the cast of *The Wedding* (the festival's list and Netribution's report), and three 1946 prizes given at the festival by professional bodies: the SACEM's for the score (Georges Auric, *La Symphonie pastorale*), the SACD's for the screenplay (Boris Chirskov, *The Turning Point*), both confirmed by Variety's report from Cannes, and the Association des Auteurs de Films' (Mikhail Romm, *Girl No. 217*). The 1946 Peace Prizes, to *The Last Chance* and to Sergei Yutkevich's short *Molodost nashey strany*, are on the festival's list and included; Valérie Pozner's history of the Soviet delegation at Cannes (*1895*, no. 83, 2017) shows that the prize was created at the Soviets' proposal by the Union nationale des intellectuels français, apart from the jury's prizes. The 1946 short films, listed on the English page without their prizes, carry the festival's prize names. Short-film prizes on the festival's list that the English pages leave out are added from it: the five 1954 prizes, the four 1960 tributes, and the 1992 short-film jury prize, and the 2018 and 2020 Short Film Palmes. The Caméra d'Or's special mentions (1989–2025) are included; each is on the festival's list.
  - There was no festival in 1948 or 1950. In 2020 there was only the "Cannes 2020" label selection, with no feature competition and no prizes for features (the short-film competition was held in October, and its Short Film Palme d'Or is a `main` row): its 56 films are listed under the Festival's own groups (The Faithful, The Newcomers, The First Features, Omnibus Film, Documentary Films, Comedy Films, Animated Films).
- **BAFTA:**
  - The British Academy Film Awards, every category, nominees and winners, plus special awards where the page names a film.
  - The first two ceremonies were both held in 1949.
  - The Wikipedia ceremony pages of the 1950s and early 1960s leave out whole categories (newcomers, documentaries, animated, short and specialised films, the United Nations Award of 1958-1961, the Robert Flaherty Award, the 1964 British cinematography awards, the Certificates of Merit of 1954) and many nominees, and no page lists the publicly voted Lloyds Bank People's Vote of 1994–1996 or the Orange Film of the Year of 1998–2005. 196 of these nominations and awards are added from BAFTA's own results pages, each confirmed by a second source except the 1996 People's Vote: Wikipedia's page for the category, the trade papers of the time (Kinematograph Weekly, Variety, Canadian Film Weekly's year books, read on archive.org), or newspaper reports for the Orange Film of the Year (`data/bafta-additions.csv`; their `detail` names the sources).
  - The people BAFTA's own results pages name and the ceremony page leaves out (producers, sound, effects and make-up teams, the makers of short films) are added when Wikidata identifies them: by the film's credits, by an award statement on the person for that film, by the person's credits for the film on TMDB or in the catalogue of ACMI (Australia's museum of the moving image) as Wikidata links them, or as the only person of that name with a fitting occupation, confirmed by a further source (the person's Wikipedia article, IMDb, TMDB, or the film catalogues of ACMI and ČSFD) (`data/bafta-people.csv`, about 640 nominations; the `sources` column says which way each was identified). About 980 names BAFTA gives have no Wikidata item that can be tied to the film, and are not in the file.
  - Some short animation and documentary winners and nominees of the 1980s and 1990s were television programmes (for example *Henry's Cat*, *SuperTed*, *The Men Who Killed Kennedy*). They are kept, with `work_type` = `tv`.
- **Venice:**
  - *Selected:* the competition, out of competition, Orizzonti (Horizons) and Orizzonti Extra, special screenings, and the official sections of earlier decades as the pages name them.
  - *Won:* the official prizes of the main competition and Orizzonti, and the Lion of the Future, with the jury's lesser awards the Biennale lists (the International Awards of 1948–1952, the second prizes after the Golden Lion; the 1955 medals to new directors; special Lions and mentions). For 1947 the Biennale's own prizes, given beside the international jury's to films and actors of the competition, are included from its list. From 1934 to 1942 the top prize was the Mussolini Cup, given to an Italian and a foreign film: the rows of 1934–1938 have the categories `Best Italian Film`, `Best Foreign Film` and `Best Film`, those of 1939–1942 `Mussolini Cup – Best Film`, `– Best Italian Film` and `– Best Foreign Film`.
  - Short-film prizes are included (Orizzonti's short-film award, the Lion for the best short film (Silver Lion, Corto Cortissimo Lion), the UIP award for the best European short (2002–2008), and the early years' prizes for shorts).
  - *Not in `main`:* the line-ups of short films, including those the pages list inside the Orizzonti and out-of-competition tables (scope `shorts`); Venice Classics and the retrospectives (`classics`); Venice Immersive, Biennale College and the side sections of earlier decades (`sidebar`); Critics' Week and Giornate degli Autori (`parallel`); the collateral awards (`independent`).
  - Includes the wartime editions of 1940–1942, which the Biennale later declared void, and the 1946 edition, which had no jury: a committee of journalists named a best film and commended others (`Journalists' Commendation`).
  - 1932, the first edition, had no competition and no jury: its films are under `Official Selection`, and its prizes came from an audience referendum.
  - English Wikipedia lists only the prizes for 1932 and only the French and Italian films for 1946. Those films, four 1972 films missing from the English page, and prizes the pages lack (among them some of 1937–1942, 1947–1968 and the 1980s), come from [`data/venice-additions.csv`](data/venice-additions.csv): each line names its sources, at least two independent ones (Italian and French Wikipedia, the Biennale's own archive, TCM, Unifrance). The short-film prizes the pages leave out (105, from the documentary and short-film exhibitions of 1947–1968 and the short-film competitions of 1997–2021) come from the Biennale's own archive, the authority on what the Biennale gave; `category_as_listed` keeps the archive's Italian name of each prize. The archive's prizes of those exhibitions that do not say they are for short films (sports, tourism and newsreel films) and the two prizes for "long or short" films that went to features (1952, 1953) are not included.
  - For 1934–1942 the English pages give the prizes and a few films each year. The rest of each line-up, every film the countries sent, comes from the Biennale's archive (`data/venice-additions.csv`): the features as `In Competition`, since every film sent was eligible for a prize (the two the archive marks as shown out of competition are `Out of Competition`); the shorts and medium-length films in scope `shorts`, the narrow-gauge film shows of 1934–1936 in `sidebar` and the French retrospective of 1938 in `classics`. Each row's `note` gives the other reading: a country's entry shown without being judged.
  - 1969–1971 had no competition: the films are under the Festival's own section names, `Invited Films` (1969, 1970) and `Selected Films` (1971).
  - No prizes were given in 1969–1979, and no Golden Lion in 1953 or 1956. There are no rows for 1973–1975, 1977 and 1978, years with no regular edition.
- **Berlin:**
  - *Selected:* the competition, out of competition, Berlinale Special, Encounters, Perspectives and Panorama.
  - *Won:* the official prizes of the main competition (Golden Bear, Silver Bears, the Alfred Bauer Prize, the Blue Angel Award of 1993–2005 and the Piper-Heidsieck New Talent Awards of 2001–2002), Encounters, Perspectives, the first-feature and documentary awards, and the short-film prizes (the Golden and Silver Bears for short films and the short-film jury's other prizes). The festival's awards archive is followed on what was given: prizes it lists that the English pages leave out are added from it (`data/berlin-additions.csv`).
  - *Not in `main`:* the short-film line-ups (scope `shorts`), Forum (`parallel`), Generation and Perspektive Deutsches Kino (`sidebar`), the series strands (`television`), the Retrospective, Homage and Berlinale Classics (`classics`), the honorary awards (`person`) and the independent juries' awards (`independent`).
  - 1951 had a German jury, which gave bears by genre, alongside an audience vote and prizes of the City of Berlin; in 1952–1955 the prizes were decided by audience vote; an international jury returned in 1956, with an audience vote beside it that year.
  - The 1970 festival ended without prizes.

### Outside the main coverage

- **Television and podcast (Golden Globes):** the television categories as the English Wikipedia ceremony pages list them, from the first television awards of 1956, nominees and winners, and the Best Podcast award since 2026. A programme has its IMDb number and, for a series, TMDB's series number in `tmdb_tv`. A season of an anthology series nominated under its own title (*American Horror Story: Coven*) keeps that title and takes the IDs of the series. In 2023 there were two supporting awards for actors and two for actresses, one for series and one for limited series and television films; they are four categories that year. Five categories the pages lack come from the Globes' own records, with the reports of the time where they were found (`data/golden-globes-additions.csv`): Best Television Series – Drama 1963 (The Defenders), Best Television Special 1973 (the Globes' database names it Television Special – Variety or Musical, but the reports of the time say Television Special and its nominees were not variety programmes), the television-film award of 1976 and 1979 (filed under its later name, Best Limited or Anthology Series or Television Film) and Best Television Special – Variety or Musical 1982. Their winners are in the press of the time, except 1982's; most nominees rest on the Globes' list alone, and each row's `note` says so. International News Coverage 1963, which went to the Telstar satellite and names no programme, is a `person` row.
- **Television at the festivals:** `television` only where the festival itself ran a strand for series: Venezia TV (1984 and 1986) and Out of Competition – Series at Venice, Berlinale Series and Berlinale Special – Series at Berlin, `result` = `selected`, except the Berlinale Series Award of 2023 (`won`, two rows). A series a festival showed in a film section (Cannes Premiere, Out of Competition, Berlinale Special) is a row of that section in `main`, `work_type` = `film`, with the series number in `tmdb_tv` and a `note`.
- **Honours to people:** career and honorary awards (Cecil B. DeMille Award, BAFTA Fellowship, Honorary Golden Bear, Golden Lion for Lifetime Achievement, Honorary Palme d'Or), tributes, and awards to newcomers that name no film (BAFTA Rising Star, with its nominees). The list is reviewed by hand in [`data/people-awards.csv`](data/people-awards.csv); each line names its sources, the award's own list first where there is one, and says where sources disagree. Honours a partner gives at a festival (the Trophée Chopard, the Société des réalisateurs de films' Carrosse d'Or, the Pierre Angénieux tribute, the Special Teddy Award) are here too, not among the independent juries' prizes.
- **Independent juries (Cannes, Venice, Berlin):** the prizes the English Wikipedia festival pages list under independent or collateral awards, 65 juries and prizes in all (71 counting each festival's separately), and the partners' prizes inside four parallel sections. Most are read from Wikipedia alone: where a page leaves a jury out for a year, the prize is missing here, Berlin's are thin from 1970 to 2015 (0 to 6 prizes a year, except 1999 and 2006) and in 2018 and 2021, and Venice's in 2003, 2019 and 2020. The prizes that partners give inside the parallel sections were compared with the organisers' own sites (semainedelacritique.com, quinzaine-cineastes.fr, sicvenezia.it, giornatedegliautori.com, and the Biennale's lists of collateral awards) for the years those sites hold (the Critics' Week from 2003, the Directors' Fortnight for 2004 and 2009–2015, Venice's Critics' Week from 2014, the Giornate from 2013, with gaps), and 71 that the pages lack were added from them. [`data/sections.csv`](data/sections.csv) says which heading belongs to which jury.
- **Classics:** the films as the festival pages list them, completed from the festivals' own lists where the pages are short (2,059 rows, most of them the Berlinale's Retrospective, which the English pages do not list for most years). A film's IDs come from the article the page links, and only when that film's director is the one the page names; a film the page lists without a link has no IDs (467 rows), unless the festival's own list led to it ([`data/found-items.csv`](data/found-items.csv)). The rows added from the festivals' lists were searched on Wikidata by title, director and year together. A classics film is never identified by its title alone, because old titles have too many namesakes.
- **Parallel sections:** line-ups, short-film programmes and the sections' own prizes (the Critics' Week Grand Prize, the Giornate's GdA Director's Award and others). The Forum and Forum Expanded come mostly from the Berlinale's archive (3,274 of 3,705 rows); the English pages list the Forum for nine years only (1971, 2011, 2013, 2015, 2022–2026). Where a page lists the Forum Expanded works inside the Forum's table (2023–2025), they are filed under `Forum Expanded` as in the other years. 32 of the archive's Forum and Forum Expanded entries (and 5 of its Retrospective entries) are programmes of several films, exhibitions, a concert or a talk, not single films; they are kept as listed, with a `note`. Critics' Week, Directors' Fortnight and Giornate prizes missing from the pages were added from the organisers' own sites, archived copies included.
- **Sidebars:** the festivals' other sections as the pages and the festivals' own lists give them, with their prizes (the La Cinef prizes, the Generation juries' Crystal Bears, the Venice Immersive awards). Virtual-reality works and installations are `work_type` = `immersive`. The Berlinale's section for children and young people is under its later name `Generation` also for 1982–2006, when it was the Kinderfilmfest, and under `Generation Kplus` and `Generation 14plus` where the source names the two competitions. A sidebar film found by its title is refused when Wikidata's item names another director than the page. Two Venice sections sit in two scopes: Informativa is `sidebar` for 1957–1962 and 1968 but `main` for 1969 and 1971, the years without a competition, and the Venice Spotlight line-up (2025–2026) is `main` with its audience award in `sidebar`.
- **Short-film line-ups:** the competitions and programmes of short films. Few of these films are on Wikidata, so few rows have IDs (14.8%); a row here is never identified by its title alone.
- **A film named without a link** on a row outside `main` takes the IDs of the same film's row at the same festival in the same year when the title is the same and all rows of that title there are one film; a line-up row also needs a person in common (the same person item, or a surname named on both rows), while a prize row does not, because a prize at a festival goes to a film shown there that year (178 rows: a short film's line-up row and its prize row in `main`, an independent jury's prize and the film's row in a parallel section). The row's `note` says which row lent the IDs and why. A line-up row whose title agrees but whose people cannot be compared stays without IDs.
- **Not included:** BAFTA's television awards (a separate ceremony); the film markets and fringe events; sections that only the festivals' archives list and that have not been read yet (among them Venice's virtual-reality programmes of 2017–2021); Venice's retrospectives before 1987 (except the French retrospective of 1938) and of 1988 and 1990–2003.
- **Known gaps inside the years the table gives:** no Forum rows for 1972–1981; no Venice Critics' Week rows for 1995–1996; no Berlinale Shorts for 2006–2007; no Homage for 1997–2006 and 2025–2026, and no Berlin classics rows at all for 2021; no Venice Classics for 2021 and no Venice Classics prizes for 2020 and 2022; ACID from 2015 only, without 2021–2022; no Venice short-film line-ups for 1947, 1951–1996 and 2002; no Berlin `sidebar` rows for 1965–1981 (before that only the Documentary and Short Film Competition of 1956–1964), and no Venice `sidebar` rows for 1937–1942, 1946–1956, 1963, 1965–1967, 1969–1971, 1973–1978, 1983, 1987, 2005–2008 and 2012; no La Cinef prizes for 2020; Generation's prizes for 18 of its years only, the first in 2003; the Cannes Critics' Week's own prizes from 2002 only, the Venice Critics' Week's from 2004, and the Giornate degli Autori's for 2005, 2010 and from 2013.

## Sources

| Rows | Source | Licence |
|---|---|---|
| Golden Globes, BAFTA, and the festivals' selections and prizes; the television and podcast awards, independent juries' prizes, classics, parallel sections, sidebars and short-film line-ups | English Wikipedia ceremony and festival articles | Facts only; article text is CC BY-SA |
| 7,298 Berlin rows outside `main` (`data/berlin-additions.csv`): Forum and Forum Expanded, the Retrospective, Homage and Berlinale Classics, Generation, Perspektive Deutsches Kino, Berlinale Shorts and the series strands, for the years the English pages do not list them | The Berlinale's own archive (berlinale.de, programme pages; each row gives its page) | Facts only |
| 1,725 Venice rows outside `main` (`data/venice-additions.csv`): side sections, short-film line-ups (from 1934), Venice Classics, the 1938 retrospective, and prizes inside the Critics' Week and the Giornate degli Autori | The Biennale's archive ([ASAC](https://asac.labiennale.org/)); sicvenezia.it and giornatedegliautori.com, archived copies included | Facts only |
| 202 Cannes rows outside `main` (`data/cannes-additions.csv`): short-film line-ups, Cannes Classics, La Cinef, and prizes inside the Critics' Week and the Directors' Fortnight | The Festival de Cannes' own list; semainedelacritique.com and quinzaine-cineastes.fr, archived copies and the Critics' Week's own prize lists of 2004–2007 included | Facts only |
| 941 honours to people (`data/people-awards.csv`) | The awards' own lists (BAFTA's results pages, the Golden Globes' records, the Festival de Cannes, the Biennale's archive, the Berlinale's awards archive), Wikipedia, trade papers and newspapers, each line naming its sources | Facts only |
| Which heading of a page belongs to which scope and section (`data/sections.csv`) | Compiled for this dataset | CC0 |
| The section of each `main` category (`data/main-sections.csv`) | Compiled for this dataset from the awards' own lists | CC0 |
| IDs found by research (`data/found-ids.csv`) | Compiled for this dataset; the numbers are IMDb's and TMDB's identifiers, checked against the sources each line names | CC0 |
| The category map and its groups (`data/category-map.csv`, `data/category-groups.csv`) | Compiled for this dataset | CC0 |
| Items for 103 films the pages list without a link (`data/found-items.csv`) | Found on Wikidata by title, director and year when the same film was met on a festival's own list | CC0 |
| 5 Cannes competition films missing from Wikipedia's lists | [gt](https://github.com/rstudio/gt) package, `data-raw/films.csv` | MIT |
| 29 Cannes prizes of 1946–2020 and 2 competition films (1946, 1973) missing from English Wikipedia (`data/cannes-additions.csv`) | The Festival de Cannes' own list, Variety (1946, 1949), Film (Warsaw, 1949), l'Unità, La Libre Belgique, Screen International, Netribution, Cineuropa, Loredana Latil's history of the festival, Valérie Pozner's study of the Soviet delegation of 1946 (*1895*, 2017), French and Russian Wikipedia | Facts only |
| 515 Venice films and prizes missing from English Wikipedia (`data/venice-additions.csv`), 289 of them the line-ups of 1934–1942 | Italian and French Wikipedia, the Biennale's archive ([ASAC](https://asac.labiennale.org/)), Bianco e nero (the juries' verdicts), l'Unità, American Cinema Papers, Dutch newspapers on Delpher, TCM, Unifrance, each line naming two or more; the short-film prizes and the 1934–1942 line-ups from the Biennale's archive | Facts only |
| 212 Berlin prizes of 1951–2026 missing from English Wikipedia (`data/berlin-additions.csv`) | The Berlinale's own awards archive (berlinale.de, Archive > Awards & Juries) | Facts only |
| 127 Golden Globes nominations and awards of 1949–1993 (all but two of them of 1949–1967) missing from the ceremony pages, 9 television awards of 1956–1961, and 23 television rows of 1963–1982 in five categories the ceremony pages lack (`data/golden-globes-additions.csv`) | The Golden Globes' records (goldenglobes.com), Wikipedia, Variety, Boxoffice and Motion Picture Exhibitor (archive.org), Wikidata | Facts only |
| 196 BAFTA nominations and awards of 1951–2008 missing from the ceremony pages (`data/bafta-additions.csv`) | BAFTA's results pages (archived copies at web.archive.org), Wikipedia's category pages, Kinematograph Weekly, Variety and Canadian Film Weekly (archive.org), newspaper reports | Facts only |
| People on about 640 BAFTA nominations that the ceremony pages leave out (`data/bafta-people.csv`) | BAFTA's results pages (archived copies), identified on Wikidata | Facts only |
| 60 duos and trios a page links as one name, and their members (`data/people-groups.csv`) | Wikidata ("has part") | CC0 |
| IMDb, TMDB and Wikidata IDs | [Wikidata](https://www.wikidata.org/) | CC0 |

Films are identified through the Wikipedia article each entry links to, and the IDs come from that article's Wikidata item. In `main`, a link whose Wikidata item is not a film is left out, with two exceptions that carry a `note` or a `work_type` of their own: BAFTA's television programmes, and the series the festivals showed in film sections. The Golden Globes' television awards and the festivals' series strands are rows of scope `television`. Entries whose link lands on the winner, a novel or a song instead of the film were corrected by hand; a few with no film item in Wikidata are kept without IDs.

A film without an English Wikipedia article is looked up on Wikidata directly, by its English or original title in any language, and accepted only when the year fits and the director or another person credited on the entry agrees; the same ceremony's page on French, Italian and German Wikipedia is tried last. These rows say `(film matched by title)` in `source` (about 2,500 rows, about 1,200 of them in `main`). When a prize line names a film without linking it, the row takes the IDs of the same film's other row that year. Outside `main` a line-up row does so only when that film's director is named on its line, and never from another award or another year: two films of one title in one year are common. Rows still without an ID are mostly short films and films that Wikidata does not have.

## Accuracy

Two checks, both reproducible with the scripts. The figures are for the `main` rows; the other scopes follow below.

**Against the Academy's data.** The same Wikipedia reader was run on the Oscars ceremony pages and compared with the Academy's official data. It found 93.8% of nominated films, with 0.2% of its matches wrong, and 98% of winners. Most of the misses were 1940s shorts and documentaries.

**Against the awards' own lists.** `fetch_official.py`, `parse_official.py` and `compare_official.py` download what the Golden Globes, BAFTA (its results pages, read from the Internet Archive's copies because bafta.org refuses scripts), the Festival de Cannes, the Berlinale and the Venice Biennale (its historical archive, ASAC) publish themselves and compare it year by year, matching on titles (these lists carry no IDs; for the festivals the films' titles in other languages are taken from Wikidata, since their lists use original, romanised or Italian titles).

| Award | Official films found here | Official winners marked as winners here |
|---|--:|--:|
| Golden Globes | 98.7% | 99.0% |
| BAFTA (film categories; not honours to people or short films) | 97.6% | 95.2% |
| Cannes (same sections) | 95.5% | 90.3% |
| Berlin (prizes of the covered juries; line-ups not compared, see below) | — | 97.4% |

These are lower bounds, because titles often differ: the festivals list original or transliterated titles, and the Golden Globes' special awards name a person where this dataset lists films. The Berlinale's archive agrees with this dataset's competition line-up almost film for film from 2010 on; for 1982–2007 it also counts short films, and before 1982 it holds mostly the prize winners, so it is not used as a completeness check there.

For Venice the archive also lists the documentary, children's and art-film festivals and the newsreels of earlier decades inside the same country sections, so a share of films found says little; it was used instead to check the prizes and the thin years, which found and fixed missing prizes in 1942, 1980, 1989 and 1991 and the film lists of 1932, 1946 and 1970. From 1958, when the archive's sections become comparable, each year's competition was compared with it and every difference checked in contemporary print (Bianco e nero, l'Unità's festival schedules, Variety): this moved four 1980 films out of the competition, took out five films the English pages list in it by mistake (1956, 1958, 1965, 1986, 1996), added five they leave out (1965, 1986, 1992, 1996), and filed the 2020 Orizzonti competition under Orizzonti. Where the archive itself is wrong (films it lists in competition that were never shown), Wikipedia's lists were kept.

This comparison found and fixed two errors in the first release: the Golden Globes winners of 1992–1999 were missing, and in 1967 and 1980 every nominee was marked as a winner. Against BAFTA's pages it found the British and foreign acting awards and the colour and black-and-white craft awards of 1965–1966 merged into one category each, acting winners of 1965–1971 honoured for two or three films listed with only one, the Special Award nominees of 1953–1957 marked as winners, and the Orange Film of the Year missing; all fixed. The same comparison with the Golden Globes' records found people the pages name in plain text that the parser had dropped: a second nomination the same year, which Wikipedia does not link again (Meryl Streep, Sandra Bullock and Matt Damon in 2010), and co-writers, co-composers and co-editors named beside a linked one (Witness, Green Book, The Favourite, Casino Royale, Amélie); they are now taken from the line when Wikidata credits them on the film in that role. Comparing the people the Festival de Cannes names on its acting, directing and writing prizes with ours found screenwriters and actors the English pages name without an article, and so this dataset had left out (Lost Boundaries 1949, Codine 1963, Mephisto 1981, Voyage to Cythera 1984, Humanité 1999, Nurse Betty 2000); added. Against the Festival de Cannes' list it found prizes the English pages give but this dataset had not read (a second film on one line, as Isabelle Adjani's 1981 award for Quartet and Possession; the 1952 Grand Prix and the 1954 International Prize, listed under the prize; La Haine's 1995 Best Director) and Un Certain Regard prizes of 2019, 2025 and 2026 filed as competition prizes; all fixed. Against the Berlinale's awards archive (added 16 December 2026; until then Berlin's prizes had no second list) it found the short-film prizes of 1965–2002 missing altogether, the Blue Angel Award of 1993–2005 (the International Jury's) filed by the pages under independent awards or left out, first-feature and documentary awards of 2007–2021 not on the pages, the short-film Golden Bears of 2003 and 2005 given to that year's jury-prize winners, and the FIPRESCI prize of 1990 and 2007 listed as the festival's own; all fixed. The Venice first-work prize of 1980–1982 was a Golden Lion (the Biennale's archive and l'Unità's reports), not the Silver Lion the English pages give for 1981–1982. Corrections are welcome as issues or pull requests.

**The other scopes** have no such table yet. What was done: the rows read from the pages for the independent juries, the honours to people, television, the classics and the parallel sections were each compared again with the Wikipedia pages in a separate pass, which found faults that were then fixed. The sidebars, the short-film line-ups and the rows added from the festivals' archives had the build's own checks only (items without a director, running-time disagreements, duplicates). The Golden Globes' television rows were compared with the Globes' own records year by year on 18 December 2026: of 3,378 rows in the records, 3,275 had a row here; 23 rows of five categories the pages lack were added after that comparison. Before the classics sections were filled from the festivals' lists, the search that gives those rows their IDs was tried on 100 Berlin films drawn at random: 85 were found on Wikidata, and none of the 85 was the wrong film when checked against running time, country and year. The same search identified the rows of Forum, Generation and the other sections added from the archives, with a lower yield (about half of the Forum films, far fewer of the short films). There it also made mistakes the trial had not shown, above all a short film matched to the feature of the same title and director; those found were removed and the rule tightened. Three checks before this release found about 260 films listed twice (once from the page, once from the festival's list under another title), about a dozen rows with a namesake's IDs and a few page links that land on another person; they were removed and the rules that let them in were tightened. Expect some of each kind to remain, and please report them. The independent juries' prizes outside the parallel sections rest on English Wikipedia alone and have not been compared with the juries' own lists.

## Adding the Oscars

```bash
curl -L -o oscars.csv https://raw.githubusercontent.com/DLu/oscar_data/main/oscars.csv
python3 -I scripts/merge_sources.py --base data/awards-db.csv --oscars oscars.csv --out all-awards.csv
```

This adds one row per film per Oscar nomination from DLu's current file, with the nominees and their IMDb IDs, and looks up TMDB and Wikidata IDs for the films. DLu's data is under the BSD 2-Clause licence; keep [its notice](https://github.com/DLu/oscar_data/blob/main/LICENSE) if you redistribute the result.

## Rebuilding

```bash
python3 -I scripts/build_awards_db.py wikipedia.csv cache/ --scopes all     # without --scopes all: the main rows only; --globes N --bafta N --cannes YEAR --venice N --berlin N set the latest edition
curl -L -o gt_films.csv https://raw.githubusercontent.com/rstudio/gt/master/data-raw/films.csv
python3 -I scripts/merge_sources.py --wikipedia wikipedia.csv --gt gt_films.csv --out data/awards-db.csv
python3 -I scripts/make_tables.py data/awards-db.csv --table data/by-year.md

# optional: check against the awards' own lists
python3 -I scripts/fetch_official.py cache/
python3 -I scripts/parse_official.py cache/ official.csv
python3 -I scripts/fetch_titles.py data/awards-db.csv titles.json     # the festival films' titles in every language, from Wikidata
python3 -I scripts/compare_official.py data/awards-db.csv official.csv --titles titles.json --years-out by-year-check.csv --people-out people-check.csv
```

The first step reads about 500 Wikipedia pages, including the Oscars pages used for the accuracy check, and resolves about 30,000 links to films and people. It works in batches of 50 with polite delays, so the first run takes roughly 40 minutes for the `main` rows; with `--scopes all` it resolves more links and takes longer. The cache keeps pages and IDs; delete a page's cache file to fetch it again after a ceremony.

The merge keeps what Wikidata answers (original titles; the item and TMDB number of an IMDb ID) in `cache/merge-wikidata.json`, with the time each answer was fetched. Its first run asks about every film and takes about half an hour; after that a run asks only for what it has never asked and takes seconds. `--refresh` asks for everything again, to pick up edits on Wikidata (a new title, a merged item): use it before a release. `--refresh HOURS` keeps the answers of the last HOURS hours.

### After a small change

One command runs the build, the merge, a check of the main rows against a file you trust, the self-audit and a check that every row finds one line of the category map, and prints one line per step:

```bash
python3 -I scripts/rebuild.py --work build/ --gt gt_films.csv --reference-public data/awards-db.csv
python3 -I scripts/rebuild.py --work build/ --gt gt_films.csv --reference-public data/awards-db.csv --refresh    # before a release
```

It writes `build/wikipedia.csv`, `build/public.csv` and `build/audit.csv`, with each step's log beside them, and says what changed since the run before in that folder; nothing in `data/` is touched. From a full cache it takes one to two minutes: the build is run with `--no-reask`, which skips its slowest step, searching Wikidata again for the recent films it found no item for last time (a film whose line changed is still searched). With `--refresh` the build asks again and the merge fetches everything fresh. `--oscars oscars.csv` also writes `build/full.csv` (the file with the Oscars added) and `--background` starts the run detached. `--scopes`, `--globes N`, `--bafta N`, `--cannes YEAR`, `--venice N`, `--berlin N` and `--latest-oscars N` (the build's `--oscars N`) are passed on to the build. One run at a time: a second one on the same cache or the same work folder refuses to start. The runner needs macOS or Linux (it uses file locks); elsewhere, run the steps above by hand. After a new ceremony the map check names any category or year that has no line yet (`python3 -I scripts/check_category_map.py build/public.csv`): add or extend its line in `data/category-map.csv`, and in `data/main-sections.csv` for a main category (the merge prints the main rows it found no section for).

`make_tables.py --library films.json --library-csv mine.csv` also counts, per year, how many of the films are in your own collection, given a JSON list of films with IMDb IDs.

## If you use it

The data is free to use without asking. If it helps your project, a mention with a link to this repository is appreciated: it helps other people find it.

> Film awards dataset, https://github.com/fluzao/film-awards-db

## Licence

- **Code** (`scripts/`): MIT, see [LICENSE](LICENSE).
- **Data** (`data/`): dedicated to the public domain under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), except the 5 rows from gt (MIT, notice in [NOTICE.md](NOTICE.md)).

Award names are trademarks of their owners. This project is not affiliated with the Golden Globes, BAFTA, the Festival de Cannes, La Biennale di Venezia or the Berlinale.
