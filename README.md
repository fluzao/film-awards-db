# Film awards dataset (CSV): Golden Globes, BAFTA (film, television and games), European Film Awards, César, Cannes, Venice and Berlin nominees and winners, with IMDb, TMDB and Wikidata IDs

**Who won what at the big film awards, in one CSV file.** Nominees and winners of the Golden Globes, BAFTA, the European Film Awards and the César, and the official selections and prizes of Cannes, Venice and Berlin, from 1932 to today: 95,194 rows.

Every film and person that could be identified has its **IMDb, TMDB and Wikidata ID**, so the file joins with ratings, budgets, cast lists or your own film collection without matching titles.

**Three things it can tell you**
- *Emilia Pérez* has the most prizes of any film at these seven awards: 20.
- Seven films won at five of the seven awards: *Cinema Paradiso*, *Cyrano de Bergerac*, *All About My Mother*, *The Artist*, *Amour*, *Anatomy of a Fall* and *Emilia Pérez*.
- Roman Polanski and Paul Thomas Anderson have won best director at five of them, more than anyone else.

**How good is it?** The data comes from the awards' own sites and archives wherever they can be read, and from Wikipedia. Known doubts are written on the row, and every change has its source in the files beside it. 99% of the main film rows have an IMDb ID.

The nominees, winners and official selections are the core of the dataset: 35,039 rows, marked `main` in the `scope` column. Around them the file holds the other parts of each award, 60,155 rows more, each marked with its own scope: the television awards of the Golden Globes and BAFTA, BAFTA's awards for children's programmes, regions and games, honours given to people, the prizes of independent juries at the festivals, and the festivals' classics sections, parallel sections (Critics' Week, Directors' Fortnight, Forum and others), other sections and short-film line-ups. **For the nominees, winners and official selections alone, keep the rows where `scope` is `main`.** See [Scopes](#scopes).

Other open datasets of these awards match on title text. Wikidata itself holds only a handful of nominations per year for most of them. This dataset adds the identifiers.

**Oscars:** the Academy Awards are already well covered by [DLu/oscar_data](https://github.com/DLu/oscar_data), compiled from the Academy's official database and kept up to date, so they are not copied here. The merge script can add DLu's current file in this same format (see [Adding the Oscars](#adding-the-oscars)).

| Award | Ceremonies | Rows | Distinct films | Films that won | Rows with an IMDb ID | Rows naming people |
|---|---|--:|--:|--:|--:|--:|
| Golden Globes | 1st–84th (1944–2027) | 5,539 | 2,695 | 866 | 99.9% | 4,129 |
| BAFTA | 1st–79th (1949–2026) | 6,719 | 2,979 | 919 | 99.4% | 6,140 |
| European Film Awards | 1st–39th (1988–2027) | 2,452 | 1,562 | 395 | 99.9% | 2,452 |
| César | 1st–51st (1976–2026) | 4,764 | 2,038 | 623 | 99.7% | 4,764 |
| Cannes | 1946–2026, and one prize for 1939 | 4,925 | 4,091 | 1,019 | 99.3% | 4,915 |
| Venice | 1932–2026 | 4,908 | 4,036 | 1,050 | 97.8% | 4,860 |
| Berlin | 1st–76th (1951–2026) | 5,732 | 4,938 | 937 | 98.4% | 5,709 |
| **Total** | | **35,039** | | | | |

The table counts the `main` rows. All rows, by award and scope:

| Award | main | television | podcast | person | independent | classics | parallel | sidebar | shorts | branch | All |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Golden Globes | 5,539 | 3,352 | 12 | 209 | | | | | | | 9,112 |
| BAFTA | 6,719 | | | 273 | | | | | | | 6,992 |
| BAFTA TV | | 5,006 | | 175 | | | | | | | 5,181 |
| BAFTA TV Craft | | 2,016 | | 25 | | | | | | | 2,041 |
| BAFTA Children's | | | | 139 | | | | | | 1,905 | 2,044 |
| BAFTA Scotland | | | | 68 | | | | | | 1,270 | 1,338 |
| BAFTA Cymru | | | | 56 | | | | | | 2,951 | 3,007 |
| BAFTA Games | | | | 24 | | | | | | 2,263 | 2,287 |
| BAFTA Interactive | | | | 9 | | | | | | 390 | 399 |
| European Film Awards | 2,452 | 1 | | 139 | 31 | | | | | | 2,623 |
| César | 4,764 | | | 63 | | | | | | | 4,827 |
| Cannes | 4,925 | | | 162 | 1,077 | 979 | 3,940 | 682 | 1,325 | | 13,090 |
| Venice | 4,908 | 67 | | 291 | 2,076 | 3,461 | 1,200 | 8,365 | 1,307 | | 21,675 |
| Berlin | 5,732 | 72 | | 190 | 1,763 | 3,273 | 4,881 | 2,932 | 1,735 | | 20,578 |
| **Total** | **35,039** | **10,514** | **12** | **1,823** | **4,947** | **7,713** | **10,021** | **11,979** | **4,367** | **8,779** | **95,194** |

**New in this release (1 January 2027):**

- **Two new awards.** The European Film Awards (1988–2027, 2,623 rows) and the César (1976–2026, 4,827 rows), nominees and winners, from the two academies' own sites.
- **BAFTA's games awards** (2004–2026) and its Interactive Awards (1998–2005), 2,686 rows from BAFTA's own pages, under scope `branch`.
- 95,194 rows. The columns are the same, and no row is gone. `main` holds seven awards now: for the earlier five, filter on `award` too.

The [changelog](https://github.com/fluzao/film-awards-db/blob/main/CHANGELOG.md) has the details, and what changed in earlier releases.

Released 1 January 2027. The 84th Golden Globes and the 39th European Film Awards (both January 2027) have nominations only; the winners will be added after the ceremonies.

**Also available on** [Kaggle](https://www.kaggle.com/datasets/piripak/golden-globes-and-cannes-awards-with-imdbtmdb-ids) and [Hugging Face](https://huggingface.co/datasets/piripak/film-awards-db). This repository is the home of the dataset: the code is here, and corrections are welcome as issues.

## Files

- [`data/awards-db.csv`](data/awards-db.csv) — the database, one row per film per category per ceremony (per person instead of per film on the rows of scope `person`).
- [`data/category-names.csv`](data/category-names.csv) — how a prize written several ways is filed under one `category` (Venice's Luigi De Laurentiis award has 15 other spellings across the years; Orizzonti's "Best Film" is the Orizzonti Award for Best Film), with the festival's own name where its archive gives one.
- [`data/by-year.md`](data/by-year.md) — a summary table: per award and year, how many films were nominated or selected, and how many won (`main` rows).
- [`data/sections.csv`](data/sections.csv) — which heading of a Wikipedia page belongs to which scope and section, with notes on the cases that could be read two ways.
- [`data/main-sections.csv`](data/main-sections.csv) — the list that gave the `main` rows their section until December 2026, with notes on the cases that could be read two ways; the `section` column is what counts now.
- [`data/category-map.csv`](data/category-map.csv) and [`data/category-groups.csv`](data/category-groups.csv) — the category map: each category of each award under a group (`Top Prize`, `Best Director`, `Best Short Film`, `FIPRESCI Prize`…), so that one kind of prize can be followed across awards and years; see [Category map](#category-map).
- [`data/evidence.csv`](data/evidence.csv) — what the sources say about the rows (every row has at least one): `row_id`, `source`, `reference`, `read_on` (empty where the reading date was not kept), `verdict` (`agrees`, `differs`, `not listed`), `differences`, `independent`.
- [`data/decisions.csv.zip`](data/decisions.csv.zip) — every change since December 2026: the old value, the new one, the reason and the sources (zipped for its size; pandas reads it as it is).
- [`data/rejected.csv`](data/rejected.csv) — what a source has and this file does not, with the reason, or marked `open` where it is not settled.
- The other files in `data/` (`*-additions.csv`, `people-awards.csv`, `notes.csv`, `found-ids.csv` and the like) are the lists of additions and corrections used while the file was still built by script. Their content is in the table now; they are kept for reference and no longer updated.
- [`CHANGELOG.md`](CHANGELOG.md) — what changed in each release.
- [`scripts/`](scripts/) — the code (Python 3, standard library only). `master.py` is the tool that edits, checks and exports the table.

## Columns

| Column | Meaning |
|---|---|
| `row_id` | A permanent number for the row. It is never reused, and a row that is taken out leaves a gap. It joins the rows to `evidence.csv` and `decisions.csv` |
| `award` | `Golden Globes`, `BAFTA` (the film awards), `BAFTA TV`, `BAFTA TV Craft`, `BAFTA Children's`, `BAFTA Scotland`, `BAFTA Cymru`, `BAFTA Games`, `BAFTA Interactive`, `European Film Awards`, `César`, `Cannes`, `Venice` or `Berlin` (`Oscars` too, when merged with DLu's data) |
| `ceremony_year` | Year of the ceremony or festival, not the films' release year |
| `ceremony` | e.g. `83rd Golden Globe Awards`, `2025 Cannes Film Festival` |
| `category` | One name for one category or prize across the years, within each award: Golden Globes and BAFTA's film awards take the current title of Wikipedia's article for the category (`Best Actor in a Motion Picture – Drama` also for the years the ceremony called it `Best Performance by an Actor in a Motion Picture – Drama`); the European Film Awards have one name for a prize whose title changed in small ways (`European Discovery`, without its sponsors); the César keep the French name of each year, so a prize that was renamed has several (the [category map](#category-map) joins them); festivals give the section (`In Competition`, `Un Certain Regard`, `Orizzonti`, `Panorama`…) or the prize, a section's prizes named with the section (`Orizzonti Award for Best Film`). The same name at two awards does not mean the same prize. This holds for `main`: outside it a prize keeps the name its source gives it that year, so one prize can have several spellings across the years (group by `section` there) |
| `category_label` | The category as it was named that year, as the source wrote it |
| `result` | `won`, `nominated`, or `selected` (shown in a festival section: the official selection, a classics section, a parallel section and so on). An honour to a person is `won`, with a few exceptions named under [Scopes](#scopes) |
| `film` | Title in English (Wikidata's English label, else the title as listed). On `César` rows the French title, as the Academy lists it; `original_title` has the original. For a television row, the programme; for a podcast row, the podcast; for a game, the game. Empty on `person` rows and on 163 others that name no work (a television award for a year's work, a prize to a national selection) |
| `original_title` | Title in the film's original language, in its own script or in Latin letters: from Wikidata, or as the festival's own archive or list gives it. The archives sometimes have the English title of a foreign film there. Empty where none was found |
| `work_type` | What kind of work the row names: `film`; `tv` for a television programme (nearly all rows of scope `television`, most of scope `branch`, and 20 `main` rows for 11 programmes BAFTA honoured in its film-award categories for short animation and documentary in the 1980s and 1990s); `podcast`; `immersive` for a virtual-reality work or installation; `game` for a video game and `other` for a website, an app or another work of that kind (both only in scope `branch`); `no_work` for a row that names no work: an honour to a person, a television award for a year's work, or a prize to a national selection. **Filter on `film` for films only.** A work made for television that a festival showed in one of its film sections is `film`, with a `note` saying so |
| `imdb`, `tmdb`, `wikidata` | Identifiers of the film |
| `wikipedia` | English Wikipedia article of the film |
| `nominees`, `nominee_imdb`, `nominee_tmdb`, `nominee_wikidata` | The people credited on the row, with IMDb `nm` IDs, TMDB person IDs and Wikidata items. Several people are separated by `\|`, in the same order in all four columns; `?` marks a person who is credited but whose ID is not known. See [People](#people). |
| `detail` | The entry as listed, e.g. `Sicario – Denis Villeneuve` or `Best Actor: Wagner Moura for The Secret Agent` |
| `source` | Where the row first came from (see [Sources](#sources)): `English Wikipedia + Wikidata`, with `(film matched by title)` for films identified without a Wikipedia link; `Sources named in detail` for a row that the Wikipedia page lacks, with the sources in `detail`; the reviewed list for honours to people; `BAFTA's own list + Wikipedia, Wikidata, TMDB (numbers)` for the television awards, where the entries are BAFTA's and the others served to find the IDs, and `BAFTA's own list + Wikidata, IMDb, TMDB (numbers)` for its branch awards; `europeanfilmawards.eu + Wikidata` and `César Academy's site + Wikidata` for those two awards; the name of a site, archive or journal (`labiennale.org + IMDb`, `Bianco e Nero`) for some rows added from it; the gt package for 4 Cannes films. All the sources read for a row are in `evidence.csv` |
| `note` | A footnote where the data needs one: a known gap, a place where sources disagree and how it was settled, a row that rests on one source, how a row that could be read two ways was filed, how the IDs were found |
| `scope` | Which part of the award the row belongs to: `main`, `television`, `podcast`, `person`, `independent`, `classics`, `parallel`, `sidebar`, `shorts` or `branch` (see [Scopes](#scopes)). Never empty. `main` is the coverage this dataset began with, not "the main competition" |
| `section` | The programme, jury or honour the row belongs to, under one spelling across the years: `Television`, `Directors' Fortnight`, `FIPRESCI Prize`, `Cannes Classics`, `Cecil B. DeMille Award`. On `main` rows: the programme a line-up row was shown in (`In Competition`, `Un Certain Regard`, `Orizzonti`, `Panorama`), and on a prize row the line-up whose films competed for it, so that one filter gives a line-up and its prizes (the Palme d'Or, Golden Lion, Golden Bear and the other main-jury prizes are `In Competition`; the short-film prizes `Short Film Competition`, `In Competition – Short films`, `Berlinale Shorts`); a prize whose jury looks across sections takes its own name (`Caméra d'Or`, `Luigi De Laurentiis Award`, `Best First Feature Award`); the film categories of the Golden Globes, BAFTA, the European Film Awards and the César are `Film`, except the honours outside their competitive categories, which take their own name (BAFTA's Special Award of 1949–1958, Certificate of Merit, Outstanding British Contribution to Cinema, 60 Seconds of Fame; the Golden Globes' Special Achievement Award and Juvenile Performance). The reasons, where a category could be read two ways, are in [`data/main-sections.csv`](data/main-sections.csv), the list used until December 2026; where the two differ, this column counts. Venice's Critics' Week is `Venice International Critics' Week`. The Berlinale's Generation is `Generation` in every year; `category` says `Generation Kplus` or `Generation 14plus` where the source does |
| `tmdb_tv` | TMDB's number for a television series. `tmdb` is always the number of a TMDB film entry and never a series number |

```csv
row_id,award,ceremony_year,ceremony,category,category_label,result,film,original_title,work_type,imdb,tmdb,wikidata,wikipedia,nominees,nominee_imdb,nominee_tmdb,nominee_wikidata,detail,source,note,scope,section,tmdb_tv
20889,Golden Globes,2026,83rd Golden Globe Awards,Best Actor in a Motion Picture – Drama,Best Male Actor in a Motion Picture – Drama,won,The Secret Agent,O Agente Secreto,film,tt27847051,1220564,Q132531438,The Secret Agent (2025 film),Wagner Moura,nm0609944,52583,Q922503,Wagner Moura – The Secret Agent as Marcelo Alves / Armando Solimões / Fernando Solimões,English Wikipedia + Wikidata,,main,Film,
```

Rows of other scopes, shortened to the columns that differ:

```csv
award,ceremony_year,category,result,film,work_type,imdb,tmdb,nominees,scope,section,tmdb_tv
Golden Globes,2015,Best Actor – Miniseries or Television Film,won,Fargo,tv,tt2802850,,Billy Bob Thornton,television,Television,60622
Golden Globes,2015,Cecil B. DeMille Award,won,,no_work,,,George Clooney,person,Cecil B. DeMille Award,
Cannes,2015,Cannes Classics,selected,A Touch of Zen,film,tt0064451,44154,King Hu,classics,Cannes Classics,
Cannes,2015,Cannes Soundtrack Award,won,The Assassin,film,tt3508840,253450,Lim Giong,independent,Cannes Soundtrack Award,
Berlin,2000,Forum,selected,Beau Travail,film,tt0209933,14626,Claire Denis,parallel,Forum,
Venice,2023,Venice Immersive – Achievement Prize,won,Emperor,immersive,tt28498162,1210007,Marion Burger|Ilan Cohen,sidebar,Venice Immersive,
```

Outside `main`, a line-up row takes the name of its section as its `category` (`Cannes Classics`, `Directors' Fortnight`; the short-film programmes of the parallel sections are `<section> – Short films`), and a prize carries its section or jury in front (`Critics' Week – Grand Prize`, `FIPRESCI Prize – In Competition`), so it cannot be mistaken for a prize of the festival's own jury.

## Scopes

Every row belongs to exactly one scope.

| `scope` | Rows | What it holds | Awards and years | `result` | Rows with an IMDb ID |
|---|--:|---|---|---|--:|
| `main` | 35,039 | The film categories of the Golden Globes, BAFTA, the European Film Awards and the César; the festivals' official selections and official prizes, short-film prizes included | all seven, 1932–2027 | won, nominated, selected | 99.2% |
| `television` | 10,514 | BAFTA's television and television craft awards (7,022 rows), the Golden Globes' television categories (3,352 rows), and the series shown in a festival's own strand for series (139 rows: Venice's Il Telefilm, La Televisione Bulgara, Venezia TV and Out of Competition – Series, Berlinale Series, Berlinale Special – Series), and one prize for a series at the European Film Awards of 2019 | BAFTA 1955–2026, craft on its own from 2000; Golden Globes 1956–1957 and 1961–2027 (the television awards of 1958–1960 went to people and are `person` rows); Venice from 1974, with gaps; Berlin 2015–2023 and 2026 | won, nominated, selected | 94.5% |
| `podcast` | 12 | The Golden Globes' Best Podcast award | Golden Globes 2026–2027 | won, nominated | 5 of 12 |
| `person` | 1,823 | Honours to a person or an organisation that name no film: career awards, fellowships, tributes, the BAFTA Rising Star nominees, BAFTA's special television awards. An honour a partner gives at a festival (the Trophée Chopard, the Carrosse d'Or, the Pierre Angénieux tribute, the Special Teddy Award) is `person` too, not `independent`. The recipient is in `nominees`; `film` is empty | all, 1937–2027 | won; nominated for Rising Star, World Film Favorite, four early Cecil B. DeMille nominees, the César for the best producer (1996–1997) and some awards to people, channels and companies in BAFTA's branches | 81.1% (rows whose recipient has an IMDb number) |
| `independent` | 4,947 | Prizes given at a festival by a jury or sponsor that is not the festival's: FIPRESCI, the Ecumenical Jury, OCIC and SIGNIS, the Queer Palm, the Teddy Award, the Pasinetti Award and many others (276 names of juries and prizes, some of them one prize under two names); also the prizes that partners give inside a parallel section (Label Europa Cinemas, SACD and the like), with `section` naming that section; and the LUX Audience Award, which the European Parliament gives with the European Film Academy | Cannes 1946–2026, Venice 1934–2026, Berlin 1954–2026, LUX 2021–2027 | won; a few nominated | 99.4% |
| `classics` | 7,713 | Old films shown again: Cannes Classics and Cinéma de la Plage; Venice Classics, Venice's retrospectives and homages, from the festival's pages and the Biennale's archive; the Berlinale's Retrospective, Homage and Berlinale Classics; with the Venice Classics prizes | Cannes 2000–2026, Venice 1938–2026, Berlin 1977–2026 | selected, won | 92.8% |
| `parallel` | 10,021 | Sections run beside a festival by another organisation, with their line-ups, short-film programmes and own prizes: Critics' Week, Directors' Fortnight, ACID and Perspectives du cinéma français (1973–1991) at Cannes; Critics' Week and Giornate degli Autori at Venice; Forum and Forum Expanded at Berlin | Cannes 1962–2026, Venice 1984–2026, Berlin 1971–2026 | selected, won | 88.9% |
| `sidebar` | 11,979 | The festivals' other sections, with their prizes: La Cinef and the Immersive Competition at Cannes; Venice Immersive, Biennale College, the side sections of earlier decades (Informativa, Officina Veneziana, Finestra sulle Immagini, Nuovi Territori and others) and the narrow-gauge film shows of 1934–1936 (`Film a passo ridotto`) at Venice, with the separate shows of 1947–1968 (`Documentary and Short Film Show`, `Children's Film Show`, `Scientific Film and Art Documentary Show`, `Films on Art Show`, `Newsreel Show` and others) and their prizes; Generation and Perspektive Deutsches Kino at Berlin | Cannes 1998–2026, Venice 1934–2026, Berlin 1956–2026 | selected, won | 68.4% |
| `shorts` | 4,367 | The festivals' short-film line-ups: the Cannes Short Film Competition, the short films shown at Venice from 1932 to 1942, Corto Cortissimo and the Orizzonti short films at Venice, Berlinale Shorts, and the short films shown out of competition. The short-film *prizes* are in `main`, except one of Venice 1949 that only a newspaper of the time names | Cannes 1946–2026, Venice 1932–2026, Berlin 1968–2026 | selected; one won | 75.3% |
| `branch` | 8,779 | BAFTA's awards for children's programmes, its awards in Scotland and Wales, its games awards and the Interactive Awards before them: programmes, films, games, websites and crafts. Their honours to people are `person` | Children's 1996–2022, Scotland and Cymru 1991–2025, Games 2004–2026, Interactive 1998–2005 | won, nominated | 77.5% |

Things to know before counting:

- **`main` is defined by history, not by a rule,** so it has a few odd members: 20 rows for 11 television programmes BAFTA honoured in film categories, 54 rows for series that a festival showed in a film section (`work_type` = `film`, the series number in `tmdb_tv`, a `note` on each), three honours to a person that name a film, three prizes to a national selection (Cannes 1951, 1957, 1961) and the two winners of BAFTA's 60 Seconds of Fame (a competition for one-minute films).
- **Counting films across scopes counts some twice.** A film in Critics' Week that won the Caméra d'Or has a `parallel` row and a `main` row; a prize of an independent jury usually goes to a film that also has its selection row; a film shown in two sections of one year has two rows, and the row outside `main` usually carries a `note` naming the other (a `main` row does not). A few works are rows both as a whole and in their parts, as the page and the festival's own list give them (*Dekalog* at Venice 1989, *Subway Stories* at Venice 1997, *11'09"01* at Venice 2002); the parts' notes say so.
- **The year is the year of the screening.** In the classics sections it is not the year of the film: *A Touch of Zen* (1971) is a 2015 row.
- **Who selects the films decides between `parallel` and `sidebar`.** The Berlinale's Forum is `parallel`: Arsenal, which founded it in 1971 as the International Forum of Young Cinema, selects its films, as the Société des réalisateurs de films does for the Directors' Fortnight. The other reading: the Berlinale presents the Forum as one of its own sections, and its archive lists it beside Panorama and Generation. If you follow the festival's own filing, treat `section` = `Forum` and `Forum Expanded` as Berlinale sections.
- **Who gives a prize decides between `parallel` and `independent`.** A parallel section's own prize is `parallel`; a prize a partner gives inside it is `independent`, with the parallel section in `section`. Which is which was settled from the organisers' own sites; a prize whose giver stayed unclear is `independent` with a `note`.
- **Short films are not marked by a column, and not all of them are in scope `shorts`.** `shorts` holds the festivals' own short-film competitions and programmes. The short-film programmes of the parallel sections are `parallel` rows whose `category` ends in `– Short films` (1,149 rows), La Cinef (`sidebar`) is a selection of student short films, and a short or medium-length film shown inside another section stays a row of that section. About 11,000 rows carry a `note` saying the film is short or giving a running time under 60 minutes, where that is known.
- **Much of the file outside `main` comes from the festivals' own archives,** above all for Berlin and for Venice before 1970, where the English Wikipedia pages list little beyond the competition. Those rows were identified by a search on title, director and year, and some have no IDs. **An empty ID means the film was not identified here, not that IMDb or TMDB lacks it:** what is left was looked for in Wikidata, TMDB and IMDb's data files, and may be there under a title or spelling the search did not match. The share of rows with an IMDb ID in the table above says how far each scope can be joined to other data.
- **Film and television are told apart by `award` and `scope`.** `award == "BAFTA"` is the film awards; add `BAFTA TV` and `BAFTA TV Craft` for television. The awards for children's programmes and those of Scotland and Wales mix both; `work_type` tells them apart, and marks games (`game`). Craft categories were part of the television awards before 2000 and are `BAFTA TV` rows there.

Ready-made filters, with the file read as text (`film` is empty on person rows, and `tmdb` and `tmdb_tv` are identifiers, not numbers):

```python
import pandas as pd
df = pd.read_csv("data/awards-db.csv", dtype=str, keep_default_na=False)
```

| You want | Filter | Rows |
|---|---|--:|
| Nominees, winners and official selections: the dataset's first coverage | `df[df.scope == "main"]` | 35,039 |
| Films only, in every part of the awards | `df[df.work_type == "film"]` | 74,893 |
| Without the independent juries' prizes and the parallel sections | `df[~df.scope.isin(["independent", "parallel"])]` | 80,226 |
| The films in the main competition at Cannes, Venice and Berlin (at Venice in 1934–1942 the competition for the Mussolini Cup) | `df[df.category == "In Competition"]` | 5,390 |
| Films, without the classics sections (retrospectives and restorations) | `df[(df.work_type == "film") & (df.scope != "classics")]` | 67,180 |
| Television programmes | `df[df.work_type == "tv"]` | 14,512 |
| Every row that names a work (drops the honours to people) | `df[df.work_type != "no_work"]` | 93,206 |
| Honours to people | `df[df.scope == "person"]` | 1,823 |

"Television programmes" is 14,511 and not the 10,513 of the `television` scope: it also takes the programmes of BAFTA's branch awards (4,152 rows) and the 20 BAFTA rows in `main`, and leaves out 174 rows of the scope that are films or name no programme (an acting award given for the year's work, for example). The filter without independent juries and parallel sections is not exactly "what the festival gives itself": the honours partners give to people (scope `person`) stay in. Leaving out `classics` does not leave only new films: a retrospective or tribute inside another section (the Forum, the side sections of earlier decades) stays.

## Category map

[`data/category-map.csv`](data/category-map.csv) puts each category under a group, so that one kind of prize can be followed across awards and name changes: the Palme d'Or, the Golden Lion, the Golden Bear, BAFTA's Best Film and the César for Meilleur Film are all `Top Prize`. [`data/category-groups.csv`](data/category-groups.csv) defines each group and gives its family (Acting, Craft, Short Film…).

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
m[(m.group == "Best Director") & (m.result == "won")]  # the best-director winners of all seven film awards
```

The map was made for this dataset: one pass per award, each line read a second time by another reader, and a check across awards for the same kind of prize filed two ways. Television has groups of its own (`Television – Best Director`, `Television – Sound` and so on), so that film and television prizes are not mixed, and so have games (`Games – Best Game`, `Games – Best Music`…) and websites and discs (`Digital – Website, Disc or Interactive Work`). The Oscars are not in this map: rows added from DLu's data (see [Adding the Oscars](#adding-the-oscars)) join no line. Two groups, `Other Craft Prize` and `Scientific and Technical Award`, are defined for them.

## People

`nominees` names everyone the source credits on the line: the nominee for a personal award, the director for a film in a festival selection, the winners of a prize. The names come from the Wikipedia line, the awards' own lists and, for BAFTA, its results pages. In the games awards many nominations name only a studio or a "Development Team": these stand in `detail`, and `nominees` is empty. A `?` in an ID column means that the person is credited but no ID could be tied to them. The Golden Globes' older team nominations are the exception: people the ceremony page names in plain text may still be missing there.

- A band is credited as the award words it: by its name, with the band's own IDs, or by its members where the award lists them. The `note` names the members where they are known.
- Best-film categories often have no people, because the ceremony lists the film alone.
- The character played and the author of the source material ("based on the novel by ...") are left out.
- On `person` rows the recipient is the only content of the row; an organisation honoured the same way (a studio, a film archive) is in `nominees` too.

## What counts

The seven awards below are the `main` rows; the other scopes follow under [Outside the main coverage](#outside-the-main-coverage).

- **Golden Globes:**
  - Film categories, nominees and winners. The television categories are in scope `television`.
  - The ceremonies of 1944–1949 and 1955–1956 have winners only, and 1954 has just two nominees. The Golden Globes' own database also lists only winners for those years (the Wikipedia page for 1955 notes one award as "exceptionally preceded by nominations"); no source found explains why. Nominees are present for 1950–1953 and from 1957 on.
  - From 1955 to 1960 the Golden Globes gave the foreign-language film award to every film they listed, so several films win in one category; Variety's report of the 1960 ceremony (16 March 1960) lists all five of that year's films as recipients, although Wikipedia's page for that ceremony marks no winner. From 1961 the award goes to one film in most years: two films share it in 1961, 1965 and 1973, and in 1962 three rows are `won` (the winner and two films given Silver Globes). The rows of 1955–1960 carry a `note`.
  - Also the special awards of the early years where the ceremony page names a film (Samuel Goldwyn Award, Special Achievement Award, New Star of the Year and similar).
  - The Wikipedia ceremony pages of the 1950s and 1960s leave out much of the foreign film, Samuel Goldwyn and New Star of the Year awards, and the original score nominees of 1962–1966 were misread. The missing nominations and awards are added from the Golden Globes' own records, each checked against Wikipedia's ceremony or category pages, the trade papers of the time (Variety, Boxoffice, Motion Picture Exhibitor) or, for a newcomer, the film's cast on Wikidata; the row's `detail` names the sources. Where these sources disagree (the 1963 Goldwyn award, the 1964 English-language foreign film award) the row keeps the Globes' own result and carries a `note`.
  - Category names are unified where Wikipedia links them to a category article, following renamed articles to their current title; a few early-year headings (e.g. `Best Picture`, `Best Actor in a Leading Role`) are kept as written.
- **Cannes:**
  - *Selected:* the official selection — competition, out of competition, Un Certain Regard, Cannes Premiere, and special and midnight screenings.
  - *Won:* the official prizes — the main competition, Un Certain Regard, the Caméra d'Or and the short-film prizes (the Short Film Palme d'Or and the short-film jury's other prizes; in the early years, prizes for documentary, scientific and educational shorts). Short-film prizes that share a name with a feature prize carry `Short Film` in front (`Short Film Jury Prize`).
  - *Not in `main`:* the short-film competition line-ups (scope `shorts`), La Cinef (`sidebar`), Cannes Classics (`classics`) and the parallel sections Critics' Week, Directors' Fortnight and ACID (`parallel`). A film from them that won the Caméra d'Or has its prize row in `main`.
  - A few prizes the competition jury gave that English Wikipedia files among the independent awards are included, because the festival lists them as its own and the press of the time confirms them: the Gary Cooper Award (1961, 1963), the 1963 prize for the best evocation of a revolutionary epic and the 1979 Young Cinema Award. Jury prizes the English pages leave out or credit to another body are added from other sources: the 1949 music and set-design prizes (the festival's list and the Polish monthly Film's report), the 1981 contemporary cinema prize (the festival's list and l'Unità), the 2001 technical prize to the sound engineer Tu Duu-chih, which English Wikipedia files under the technical commission's prize although that was not given in 2001 (the festival's list, La Libre Belgique, Screen International), Alain Resnais's exceptional jury prize of 2009, the 2000 special mention for the cast of *The Wedding* (the festival's list and Netribution's report), and three 1946 prizes given at the festival by professional bodies: the SACEM's for the score (Georges Auric, *La Symphonie pastorale*), the SACD's for the screenplay (Boris Chirskov, *The Turning Point*), both confirmed by Variety's report from Cannes, and the Association des Auteurs de Films' (Mikhail Romm, *Girl No. 217*). The 1946 Peace Prizes, to *The Last Chance* and to Sergei Yutkevich's short *Molodost nashey strany*, are on the festival's list and included; Valérie Pozner's history of the Soviet delegation at Cannes (*1895*, no. 83, 2017) shows that the prize was created at the Soviets' proposal by the Union nationale des intellectuels français, apart from the jury's prizes. The 1946 short films, listed on the English page without their prizes, carry the festival's prize names. Short-film prizes on the festival's list that the English pages leave out are added from it: the five 1954 prizes, the four 1960 tributes, and the 1992 short-film jury prize, and the 2018 and 2020 Short Film Palmes. The Caméra d'Or's special mentions (1989–2025) are included; each is on the festival's list.
  - The first festival, planned for September 1939, was cancelled. One row stands under 1939: the Palme d'Or a jury gave to *Union Pacific* in 2002 for that edition.
  - There was no festival in 1948 or 1950. In 2020 there was only the "Cannes 2020" label selection, with no feature competition and no prizes for features (the short-film competition was held in October, and its Short Film Palme d'Or is a `main` row): its 56 films are listed under the Festival's own groups (The Faithful, The Newcomers, The First Features, Omnibus Film, Documentary Films, Comedy Films, Animated Films).
- **BAFTA:**
  - The British Academy Film Awards, every category, nominees and winners, plus special awards where the page names a film.
  - The first two ceremonies were both held in 1949.
  - The Wikipedia ceremony pages of the 1950s and early 1960s leave out whole categories (newcomers, documentaries, animated, short and specialised films, the United Nations Award of 1958-1961, the Robert Flaherty Award, the 1964 British cinematography awards, the Certificates of Merit of 1954) and many nominees, and no page lists the publicly voted Lloyds Bank People's Vote of 1994–1996 or the Orange Film of the Year of 1998–2005. These nominations and awards are added from BAFTA's own results pages, each confirmed by a second source except the 1996 People's Vote: Wikipedia's page for the category, the trade papers of the time (Kinematograph Weekly, Variety, Canadian Film Weekly's year books, read on archive.org), or newspaper reports for the Orange Film of the Year (`detail` names the sources).
  - The people BAFTA's own results pages name and the ceremony page leaves out (producers, sound, effects and make-up teams, the makers of short films) are in `nominees`, with their IDs where a person could be tied to the film and `?` where not.
  - Some short animation and documentary winners and nominees of the 1980s and 1990s were television programmes (for example *Henry's Cat*, *SuperTed*, *The Men Who Killed Kennedy*). They are kept, with `work_type` = `tv`.
- **Venice:**
  - *Selected:* the competition, out of competition, Orizzonti (Horizons) and Orizzonti Extra, special screenings, and the official sections of earlier decades as the pages name them.
  - *Won:* the official prizes of the main competition and Orizzonti, and the Lion of the Future, with the jury's lesser awards the Biennale lists (the International Awards of 1948–1952, the second prizes after the Golden Lion; the 1955 medals to new directors; special Lions and mentions). For 1947 the Biennale's own prizes, given beside the international jury's to films and actors of the competition, are included from its list. From 1934 to 1942 the top prize was the Mussolini Cup, given to an Italian and a foreign film: the rows of 1934–1938 have the categories `Best Italian Film`, `Best Foreign Film` and `Best Film`, those of 1939–1942 `Mussolini Cup – Best Film`, `– Best Italian Film` and `– Best Foreign Film`.
  - Short-film prizes are included (Orizzonti's short-film award, the Lion for the best short film (Silver Lion, Corto Cortissimo Lion), the UIP award for the best European short (2002–2008), and the early years' prizes for shorts).
  - *Not in `main`:* the line-ups of short films, including those the pages list inside the Orizzonti and out-of-competition tables (scope `shorts`); Venice Classics and the retrospectives (`classics`); Venice Immersive, Biennale College and the side sections of earlier decades (`sidebar`); Critics' Week and Giornate degli Autori (`parallel`); the collateral awards (`independent`).
  - Includes the wartime editions of 1940–1942, which the Biennale later declared void, and the 1946 edition, which had no jury: a committee of journalists named a best film and commended others (`Journalists' Commendation`).
  - 1932, the first edition, had no competition and no jury: its films are under `Official Selection`, and its prizes came from an audience referendum.
  - English Wikipedia lists only the prizes for 1932 and only the French and Italian films for 1946. Those films, four 1972 films missing from the English page, and prizes the pages lack (among them some of 1937–1942, 1947–1968 and the 1980s), come from other sources, at least two independent ones for each (Italian and French Wikipedia, the Biennale's own archive, TCM, Unifrance). The short-film prizes the pages leave out (105, from the documentary and short-film exhibitions of 1947–1968 and the short-film competitions of 1997–2021) come from the Biennale's own archive, the authority on what the Biennale gave. The other prizes of those exhibitions (documentary, scientific, art, children's, sports and tourism films) are in scope `sidebar` with their line-ups.
  - For 1934–1942 the English pages give the prizes and a few films each year. The rest of each line-up, every film the countries sent, comes from the Biennale's archive: the features as `In Competition`, since every film sent was eligible for a prize (the two the archive marks as shown out of competition are `Out of Competition`); the shorts and medium-length films in scope `shorts`, the narrow-gauge film shows of 1934–1936 in `sidebar` and the French retrospective of 1938 in `classics`. Each row's `note` gives the other reading: a country's entry shown without being judged.
  - 1969–1971 had no competition: the films are under the Festival's own section names, `Invited Films` (1969, 1970) and `Selected Films` (1971).
  - No prizes were given in 1969–1979, and no Golden Lion in 1953 or 1956. There are no rows for 1973, 1977 and 1978. In 1974 and 1975 there was a reduced programme, taken from the Biennale's archive. A programme was also held in 1977; it is not in the file, and that of 1976 is not complete.
- **Berlin:**
  - *Selected:* the competition, out of competition, Berlinale Special, Encounters, Perspectives and Panorama.
  - *Won:* the official prizes of the main competition (Golden Bear, Silver Bears, the Alfred Bauer Prize, the Blue Angel Award of 1993–2005 and the Piper-Heidsieck New Talent Awards of 2001–2002), Encounters, Perspectives, the first-feature and documentary awards, and the short-film prizes (the Golden and Silver Bears for short films and the short-film jury's other prizes). The festival's awards archive is followed on what was given: prizes it lists that the English pages leave out are added from it.
  - *Not in `main`:* the short-film line-ups (scope `shorts`), Forum (`parallel`), Generation and Perspektive Deutsches Kino (`sidebar`), the series strands (`television`), the Retrospective, Homage and Berlinale Classics (`classics`), the honorary awards (`person`) and the independent juries' awards (`independent`).
  - 1951 had a German jury, which gave bears by genre, alongside an audience vote and prizes of the City of Berlin; in 1952–1955 the prizes were decided by audience vote; an international jury returned in 1956, with an audience vote beside it that year.
  - The 1970 festival ended without prizes.
- **European Film Awards:**
  - Every prize and nomination on the European Film Academy's site since the first ceremony of 1988, the audience's and the young audience's awards, the discovery, documentary, animation and short-film prizes included.
  - The Academy's pages of each year leave out whole prizes that its pages on the films have (documentaries and short films of 2001–2011, make-up of 2017–2023 and others). Those rows are in, and the `note` says where the nomination stands. 14 rows are on neither and rest on two other sources, often Wikipedia and Wikidata, which may copy each other; each has a `note`.
  - The ceremony moved from December to January, so there was none in 2025. The one prize of that year, the LUX Audience Award of April 2025, stands under 2025.
  - Three works made for television were honoured in film categories (*Notturno* 1988, *Women Make Film* 2020, *Small Axe* 2021): `work_type` is `film`, with the series number in `tmdb_tv` and a `note`.
  - Prizes that name a person and no film are `person` rows: the lifetime and world-cinema honours, the co-production award, the audience's choice of an actor or actress.
- **César:**
  - Every nomination and prize in the database of the Académie des César, from the first ceremony of 1976, compared with French Wikipedia. Where the two disagree the case was researched; the points left open keep the Academy's value, with a `note`.
  - A nomination for two or three films is one row for each film, with a `note`.
  - In some years one prize took animated films of both lengths; the `note` says which were short. The advertisements that competed in 1985 and 1986 are in, without IDs.
  - *Not included:* the Academy's other prizes (the Prix Daniel Toscan du Plantier, the Médaille d'or, César et Techniques) and evenings of tribute it does not count as a César.

### Outside the main coverage

- **BAFTA's television awards (`BAFTA TV`, `BAFTA TV Craft`):** every nomination on BAFTA's own list, read from archived copies.
  - A nomination that names several programmes has one row for each, with a `note`. In the early years an award could go to a person for a year's work: the programmes listed are rows, and where none is named `film` is empty.
  - An entry for one episode, a play in a strand or one edition of a programme such as Panorama has its own IMDb number where one was found, and otherwise the numbers of its series; the `note` says which. `tmdb_tv` is always the number of the series. Teams credited as "Production Team" stand in `detail` only.
  - BAFTA has moved the ceremonies it once dated 1966–1968 one year back, to 1965–1967, so there are no awards under 1968. Wikipedia still uses the older years; the rows say so.
  - Where BAFTA's list marks no winner, the winner was added when other sources settle it. One category stays open: Children's Programme: Factual 1994, where most lists name *It'll Never Work* but all seem to go back to IMDb. The Panorama interview with the Princess of Wales (Talk Show 1996) is `won`: the BBC returned the award in 2021, and the `note` says so.
  - 97% of the rows that name a programme have at least one ID, and 96% of the people named. Programmes are identified least before 1970 and in sports and news, people in the sports, news and craft categories.
  - BAFTA's list gives winners only for 1955–1964, 1966, 1967 and 1969, so there are no nominees in those years.
  - The Robert Flaherty documentary award and the short animation award of 1984–1991, which BAFTA also lists with television, are in the film awards.
- **BAFTA's branch awards (`BAFTA Children's`, `BAFTA Scotland`, `BAFTA Cymru`):** the nominations and winners on BAFTA's own results pages, read from archived copies; nearly every row rests on that one source. They honour television programmes above all, and films, games and websites too. The numbers are found less often than elsewhere, because many programmes were shown in one region only: 77% of the rows that name a work have at least one ID. BAFTA's pages have no entries for the children's awards of 2020 and 2021, Cymru 1992, and Scotland 1992, 1994, 1996, 1998–2003 and 2010, so the file has none. The Los Angeles branch is not in the file.
- **BAFTA's games awards (`BAFTA Games`) and Interactive Awards (`BAFTA Interactive`):** every nomination on BAFTA's own pages, the public votes included. BAFTA held no games ceremony dated 2008 and no interactive awards dated 2003. 96% of the games have at least one ID; an expansion or a later edition can carry the numbers of its main game, and the `note` says so. Of the websites, discs, installations and games of the Interactive Awards only 31% have one. About a third of the nominations for games name people; the others name the game alone or its development team.
- **Television and podcast (Golden Globes):** the television categories as the English Wikipedia ceremony pages list them, from the first television awards of 1956, nominees and winners, and the Best Podcast award since 2026. A programme has its IMDb number and, for a series, TMDB's series number in `tmdb_tv`. A season of an anthology series nominated under its own title (*American Horror Story: Coven*) keeps that title and takes the IDs of the series. In 2023 there were two supporting awards for actors and two for actresses, one for series and one for limited series and television films; they are four categories that year. Five categories the pages lack come from the Globes' own records, with the reports of the time where they were found: Best Television Series – Drama 1963 (The Defenders), Best Television Special 1973 (the Globes' database names it Television Special – Variety or Musical, but the reports of the time say Television Special and its nominees were not variety programmes), the television-film award of 1976 and 1979 (filed under its later name, Best Limited or Anthology Series or Television Film) and Best Television Special – Variety or Musical 1982. Their winners are in the press of the time, except 1982's; most nominees rest on the Globes' list alone, and each row's `note` says so. International News Coverage 1963, which went to the Telstar satellite and names no programme, is a `person` row.
- **Television at the festivals:** `television` only where the festival itself ran a strand for series: Il Telefilm (1974), La Televisione Bulgara (1975), Venezia TV (1984–1986) and Out of Competition – Series at Venice, Berlinale Series and Berlinale Special – Series at Berlin, `result` = `selected`, except the Venezia TV Awards of 1984–1986 (`won`, six rows) and the Berlinale Series Award of 2023 (`won`, two rows). A series a festival showed in a film section (Cannes Premiere, Out of Competition, Berlinale Special) is a row of that section in `main`, `work_type` = `film`, with the series number in `tmdb_tv` and a `note`.
- **Honours to people:** career and honorary awards (Cecil B. DeMille Award, BAFTA Fellowship, Honorary Golden Bear, Golden Lion for Lifetime Achievement, Honorary Palme d'Or), tributes, and awards to newcomers that name no film (BAFTA Rising Star, with its nominees). BAFTA's special television awards come from its own list. The others are reviewed by hand in [`data/people-awards.csv`](data/people-awards.csv); each line names its sources, the award's own list first where there is one, and says where sources disagree. Honours a partner gives at a festival (the Trophée Chopard, the Société des réalisateurs de films' Carrosse d'Or, the Pierre Angénieux tribute, the Special Teddy Award) are here too, not among the independent juries' prizes.
- **Independent juries (Cannes, Venice, Berlin):** the prizes of the critics', church, youth and trade juries and of sponsors, from the festival pages of Wikipedia in several languages, the festivals' own lists, the juries' own sites (FIPRESCI, Interfilm, the Teddy Award, the Critics' Week, the Directors' Fortnight, the Giornate degli Autori) and, for the last gaps, Filmweb's lists of each year's prizes. 186 rows rest on one source and say so in `note`. A prize keeps the name its source gives it, so one prize can appear under two names in different years.
- **Classics:** the films as the festival pages list them, completed from the festivals' own archives. A film's IDs come from the article the page links, and only when that film's director is the one the page names, or from a search by title, director and year together. A classics film is never identified by its title alone, because old titles have too many namesakes.
- **Venice's separate shows of 1947–1968:** beside the Mostra the Biennale ran shows of documentaries and shorts, scientific films, films on art, children's films and newsreels, each with its own jury and prizes. Line-ups and prizes come from the Biennale's archive. `category_label` keeps the archive's Italian heading. A film shown in two shows of one year has two rows. The film markets of those years are left out. Few of these films are on Wikidata, and for about 500 the archive names no director. The other reading: these are events of their own and not part of the festival; to leave them out, drop the Venice rows whose `section` ends in `Show` or is `Special Sections`.
- **Parallel sections:** line-ups, short-film programmes and the sections' own prizes (the Critics' Week Grand Prize, the Giornate's GdA Director's Award and others). The Forum and Forum Expanded come mostly from the Berlinale's archive and, for 1971–2008, from the programme archive of the Arsenal, the only source for most of 1972–1981; the English pages list the Forum for nine years only (1971, 2011, 2013, 2015, 2022–2026). Where a page lists the Forum Expanded works inside the Forum's table (2023–2025), they are filed under `Forum Expanded` as in the other years. 28 of the archive's Forum and Forum Expanded entries (and 5 of its Retrospective entries) are programmes of several films or exhibitions, not single films; they are kept as listed, with a `note`. About 90 Forum Expanded rows are installations, live performances or works of the section's exhibition, and say so. Concerts and talks are left out. Critics' Week, Directors' Fortnight and Giornate prizes missing from the pages were added from the organisers' own sites, archived copies included.
- **Sidebars:** the festivals' other sections as the pages and the festivals' own lists give them, with their prizes (the La Cinef prizes, the Generation juries' Crystal Bears, the Venice Immersive awards). Virtual-reality works and installations are `work_type` = `immersive`. The Berlinale's section for children and young people is under its later name `Generation` also for 1982–2006, when it was the Kinderfilmfest, and `category` says `Generation Kplus` or `Generation 14plus` where the source names the two competitions. A sidebar film found by its title is refused when Wikidata's item names another director than the page. Two Venice sections sit in two scopes: Informativa is `sidebar` for 1957–1962 and 1968 but `main` for 1969 and 1971, the years without a competition, and the Venice Spotlight line-up (2025–2026) is `main` with its audience award in `sidebar`.
- **Short-film line-ups:** the competitions and programmes of short films. Many of these films are in no database, so only some rows have IDs (75.3%).
- **A film named without a link** on a row outside `main` takes the IDs of the same film's row at the same festival in the same year when the title is the same and all rows of that title there are one film; a line-up row also needs a person in common (the same person item, or a surname named on both rows), while a prize row does not, because a prize at a festival goes to a film shown there that year (a short film's line-up row and its prize row in `main`, an independent jury's prize and the film's row in a parallel section). The row's `note` says which row lent the IDs and why. A line-up row whose title agrees but whose people cannot be compared stays without IDs.
- **Not included:** the awards of BAFTA's Los Angeles branch (separate ceremonies); the other prizes of the César Academy; the film markets and fringe events.
- **Known gaps inside the years the table gives:** no Venice Critics' Week rows for 1995–1996; no Homage at Berlin for 1999–2006, 2021 and 2025–2026, and one Berlin classics row for 2021; no Venice Classics for 2021; few or no short-film line-ups at Venice between 1952 and 1996 outside the shows of 1947–1968; no Berlin `sidebar` rows for 1967–1969 and 1971–1981. The parallel sections' own prizes are in the file only for these years: Cannes Critics' Week 2000 and from 2002, Directors' Fortnight from 2024, Venice Critics' Week from 2004, Giornate degli Autori 2005, 2010 and from 2013.

## Sources

| What | Source |
|---|---|
| The starting point: Golden Globes, BAFTA, the festivals' selections, prizes and many of their other sections | English Wikipedia's ceremony and festival articles |
| 11,945 Venice rows the pages lack: line-ups, side sections, retrospectives, the shows of 1947–1968, prizes | The Biennale's archive ([ASAC](https://asac.labiennale.org/)) and its lists of collateral awards |
| 12,394 Berlin rows the pages lack: Forum, Panorama, Retrospective, Generation, short films, prizes | The Berlinale's archive (berlinale.de) |
| 1,134 Berlin rows of the Forum | The Arsenal's archive of the Forum's programme sheets (arsenal-berlin.de) |
| 805 Cannes rows: classics, short films, La Cinef, prizes; 249 of the ACID programme | The Festival de Cannes' own lists; lacid.org |
| The prizes of the independent juries | The juries' and sections' own sites (fipresci.org, inter-film.org, teddyaward.tv, semainedelacritique.com, quinzaine-cineastes.fr, sicvenezia.it, giornatedegliautori.com), Wikipedia in German, French and Italian, Filmweb |
| Golden Globes corrections and additions | The Golden Globes' records (goldenglobes.com), their awards database as archived in 2006, the Los Angeles Times' list of winners |
| BAFTA's television, children's, Scotland, Cymru, games and interactive awards; corrections, additions and people of its film awards | BAFTA's results pages (archived copies at web.archive.org) |
| European Film Awards | The European Film Academy's site (europeanfilmawards.eu), compared with Wikipedia and Wikidata; the European Parliament's site for the LUX Audience Award |
| César | The database of the Académie des César (academie-cinema.org), compared with French Wikipedia |
| Single cases | The press of the time (Variety, Boxoffice, Motion Picture Exhibitor, Kinematograph Weekly, l'Unità, Bianco e nero, Dutch newspapers), film archives and catalogues; `detail`, `note` and `evidence.csv` name them |
| 4 Cannes competition films | The [gt](https://github.com/rstudio/gt) package, `data-raw/films.csv` (MIT) |
| IMDb, TMDB and Wikidata IDs | [Wikidata](https://www.wikidata.org/) (CC0); for some films without a Wikidata item, IMDb numbers found by title and checked by director (each has a `note`); [TMDB](https://www.themoviedb.org/)'s API and [IMDb's public data files](https://developer.imdb.com/non-commercial-datasets/) for numbers Wikidata lacks, and for people through a film's credits |

Only facts were taken: what was shown, nominated or awarded, when, and to whom. From TMDB and IMDb only the numbers were taken, no texts or pictures. This product uses the TMDB API but is not endorsed or certified by TMDB.

Films are identified through the Wikipedia article an entry links to, or by a search of Wikidata, TMDB or IMDb's data files on title, director and year; television programmes by title and the years they ran. A title alone does not count. Where the row names nobody to compare, title and year had to do, and the `note` says so.

## Accuracy

`evidence.csv` says for each row which sources were read and what they have. Rows by the number of independent sources that agree with them:

| Award | `main`: two or more | one | none | other scopes: two or more | one | none |
|---|--:|--:|--:|--:|--:|--:|
| Golden Globes | 5,459 | 79 | 1 | 3,522 | 51 | 0 |
| BAFTA | 6,534 | 182 | 3 | 7 | 266 | 0 |
| BAFTA TV | | | | 2,904 | 2,277 | 0 |
| BAFTA TV Craft | | | | 1,824 | 217 | 0 |
| BAFTA Children's | | | | 0 | 2,044 | 0 |
| BAFTA Scotland | | | | 0 | 1,338 | 0 |
| BAFTA Cymru | | | | 0 | 3,007 | 0 |
| BAFTA Games | | | | 2,236 | 51 | 0 |
| BAFTA Interactive | | | | 116 | 283 | 0 |
| European Film Awards | 1,971 | 481 | 0 | 90 | 81 | 0 |
| César | 4,755 | 9 | 0 | 54 | 9 | 0 |
| Cannes | 4,789 | 133 | 3 | 6,608 | 1,552 | 5 |
| Venice | 4,216 | 692 | 0 | 5,678 | 11,089 | 0 |
| Berlin | 3,267 | 2,460 | 5 | 5,215 | 9,582 | 49 |

"Agree" means that the source has the same award, year, film, result and people. It does not cover the IDs. Sources copy each other, so two lines are not always two independent witnesses. Most rows outside `main` rest on one source, usually the festival's own archive, which is the authority on what it showed. "None" means that no source has the row exactly as it stands: the sources differ in a detail, or their reading was not kept.

- 40 rows are marked disputed in `note`: the evidence could not settle them, and the cautious value stands.
- **Checks of the IDs:** the films' and people's IMDb numbers were compared with IMDb's data files of 25 December 2026: is the row's director credited on the film, does the running time fit the festival's, is the number still alive, is the person's trade the one of the category. What did not fit was read case by case. For 92 people credited in `main`, a second reader chose the number without being told ours, and chose the same one in 90.
- **The latest ceremonies** (2025–2027) were read again on 1 January 2027: no winner had changed.
- **The new awards** were checked the same way: of 90 random rows of the European Film Awards and the César every film, category and person was right and every number the same, and one result was wrong (a double on the César Academy's list, now out). For 60 random rows of those added from the Academy's film pages and other sources, result, film number and person were the same in all 60. For 70 random rows of the games awards every number the reader found was the same as ours.
- **Random samples, read by a second reader who did not see our sources (December 2026):** of 260 rows of BAFTA and the Golden Globes, 258 were right, one repeated a slip of BAFTA's own page and one was not found elsewhere; of 255 prizes of outside juries and side programmes, 241 were right, none was wrong, 3 were partly right and 11 had no second source; of 220 people's IMDb numbers, 218 were right and 2 could not be proved.
- **Original titles** taken from the festivals' archives are the weakest column: a sample had 3 to 5 in 100 wrong, mostly the English title of a foreign film. Many were corrected afterwards; some will remain.
- **Against the Academy's data:** the reader of the Wikipedia pages, run on the Oscars pages, found 93.8% of the nominated films in the Academy's official data, with 0.2% of its matches wrong, and 98% of the winners.

The rows outside `main` have been checked less: expect some doubles and wrong IDs to remain, and please report them as issues.

## Adding the Oscars

```bash
curl -L -o oscars.csv https://raw.githubusercontent.com/DLu/oscar_data/main/oscars.csv
python3 -I scripts/merge_sources.py --base data/awards-db.csv --oscars oscars.csv --out all-awards.csv
```

This adds one row per film per Oscar nomination from DLu's current file, with the nominees and their IMDb IDs, and looks up TMDB and Wikidata IDs for the films. DLu's data is under the BSD 2-Clause licence; keep [its notice](https://github.com/DLu/oscar_data/blob/main/LICENSE) if you redistribute the result.

## How the file is kept

Until December 2026 the file was built again from Wikipedia and Wikidata each time, with lists of corrections on top. It is now a table that is edited row by row. Wikipedia, the awards' own sites, Wikidata, film archives and newspapers are read and compared with it; none of them writes to it.

- Each comparison leaves a line in `evidence.csv`.
- A changed nominee, winner, film or existing ID in the `main` rows needs the award's own list or two independent sources, and a second check.
- Where the sources cannot settle a point, the cautious value stays and the row says so in `note`.
- A source that repeats something because of this dataset does not count as a source for it. `independent` is `no` on lines that do not count as a source of their own.

`scripts/master.py` is the tool: `propose` compares a source with the table, `apply` makes the decided changes, `check` tests that every change since the start has a decision, `export` writes the published file. `scripts/check_category_map.py` tests that every row joins one line of the category map, and `scripts/audit_db.py` looks for breaks in the file's own patterns. `scripts/build_awards_db.py` reads the Wikipedia pages.

## If you use it

The data is free to use without asking. If it helps your project, a mention with a link to this repository is appreciated: it helps other people find it.

> Film awards dataset, https://github.com/fluzao/film-awards-db

## Licence

- **Code** (`scripts/`): MIT, see [LICENSE](LICENSE).
- **Data** (`data/`): dedicated to the public domain under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), except the 4 rows from gt (MIT, notice in [NOTICE.md](NOTICE.md)).

Award names are trademarks of their owners. This project is not affiliated with the Golden Globes, BAFTA, the European Film Academy, the Académie des César, TMDB, the Festival de Cannes, La Biennale di Venezia or the Berlinale.
