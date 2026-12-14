# Golden Globes and Cannes Film Festival dataset (CSV): nominees and winners with IMDb, TMDB and Wikidata IDs

A dataset in one CSV file: every film nominated at the **Golden Globes** in the film categories (1944–2027), with nominees and winners, and every film in the **Cannes Film Festival**'s official selection or prize list (1946–2026), with the Palme d'Or and the other prize winners. Each row carries the film's **IMDb, TMDB and Wikidata IDs** and the same three IDs for the **people** (actors, directors, writers), so it can be joined to other film data.

For the Golden Globes there was no open dataset with identifiers: Wikidata holds only a handful of nominations per year. For Cannes, the [gt](https://github.com/rstudio/gt) package covers the films in competition, but not the other sections or the prizes. This dataset fills those gaps.

**Oscars:** the Academy Awards are already well covered by [DLu/oscar_data](https://github.com/DLu/oscar_data), compiled from the Academy's official database and kept up to date, so they are not copied here. The merge script can add DLu's current file in this same format (see [Adding the Oscars](#adding-the-oscars)).

| Award | Ceremonies | Rows | Distinct films | Films that won | Rows with an IMDb ID |
|---|---|--:|--:|--:|--:|
| Golden Globes | 1st–84th (1944–2027) | 5,237 | 2,575 | 786 | 99.7% |
| Cannes | 1946–2026 | 4,575 | 3,784 | 756 | 93.9% |

Built 14 December 2026. The 84th Golden Globes (January 2027) have nominations only; the winners will be added after the ceremony.

## Files

- [`data/awards-db.csv`](data/awards-db.csv) — the database, one row per film per category per ceremony.
- [`data/by-year.md`](data/by-year.md) — a summary table: per award and year, how many films were nominated or selected, and how many won.
- [`scripts/`](scripts/) — the code that builds it (Python 3, standard library only).

## Columns

| Column | Meaning |
|---|---|
| `award` | `Golden Globes` or `Cannes` (`Oscars` too, when merged with DLu's data) |
| `ceremony_year` | Year of the ceremony or festival, not the films' release year |
| `ceremony` | e.g. `83rd Golden Globe Awards`, `2025 Cannes Film Festival` |
| `category` | Golden Globes: the category under one name across the years, e.g. `Best Motion Picture – Drama`. Cannes: the section (`In Competition`, `Un Certain Regard`…) or the prize. |
| `category_label` | The category as it was named that year |
| `result` | `won`, `nominated`, or `selected` (Cannes official selection) |
| `film` | Film title in English (Wikidata's English label, else the title as listed) |
| `original_title` | Title in the film's original language, from Wikidata; empty where Wikidata has none |
| `imdb`, `tmdb`, `wikidata` | Identifiers of the film |
| `wikipedia` | English Wikipedia article of the film |
| `nominees`, `nominee_imdb`, `nominee_tmdb`, `nominee_wikidata` | The people credited on the row, with IMDb `nm` IDs, TMDB person IDs and Wikidata items. Several people are separated by `\|`, in the same order in all four columns; `?` marks an unknown ID. See [People](#people). |
| `detail` | The entry as listed, e.g. `Sicario – Denis Villeneuve` or `Best Actor: Wagner Moura for The Secret Agent` |
| `source` | Where the row comes from (see below) |

```csv
award,ceremony_year,ceremony,category,category_label,result,film,original_title,imdb,tmdb,wikidata,wikipedia,nominees,nominee_imdb,nominee_tmdb,nominee_wikidata,detail,source
Golden Globes,2026,83rd Golden Globe Awards,Best Actor in a Motion Picture – Drama,Best Male Actor in a Motion Picture – Drama,won,The Secret Agent,O Agente Secreto,tt27847051,1220564,Q132531438,The Secret Agent (2025 film),Wagner Moura,nm0609944,52583,Q922503,Wagner Moura – The Secret Agent as Marcelo Alves / Armando Solimões / Fernando Solimões,English Wikipedia + Wikidata
```

## People

The people are the ones *linked* on the Wikipedia line for that entry: the nominee for a personal award, the director for a film in a Cannes selection, the winner for a prize. 3,822 of the 5,237 Golden Globes rows and 4,147 of the 4,575 Cannes rows carry at least one person (about 2,000 and 2,200 distinct people). Nearly all have an IMDb ID, and about 98% a TMDB person ID.

- A name written as plain text, without a link, is not picked up; it remains in `detail`.
- Best-film categories at the Golden Globes have no people, because the ceremony pages list the film alone.
- The character played and the author of the source material ("based on the novel by ...") are left out.
- Tested on the Oscars pages against DLu/oscar_data: 96.9% of the person IDs found this way are official nominees for that film. Most of the rest are genuine credits that are not formally the nominee (the director of a foreign-language film, studio-era producers).
- The 56 Cannes rows from gt have the director's name only, without IDs.

## What counts

- **Golden Globes:**
  - Film categories only, nominees and winners. Television is left out.
  - The ceremonies of 1944–1949 and 1955–1956 have winners only, and 1954 has just two nominees, as on the Wikipedia pages.
  - Also the special awards of the early years where the ceremony page names a film (Samuel Goldwyn Award, Special Achievement Award, New Star of the Year and similar).
  - Category names are unified where Wikipedia links them to a category article; a few early-year headings (e.g. `Drama`, `Film`) are kept as written.
- **Cannes:**
  - *Selected:* the official selection — competition, out of competition, Un Certain Regard, Cannes Premiere, and special and midnight screenings.
  - *Won:* the official prizes — the main competition, Un Certain Regard and the Caméra d'Or.
  - *Not included:* shorts, Cannes Classics, and the parallel sections (Critics' Week, Directors' Fortnight, ACID), unless a film from them won the Caméra d'Or.
  - There was no festival in 1948 or 1950, and 2020 had only the "label" selection, with no prizes.

## Sources

| Rows | Source | Licence |
|---|---|---|
| Golden Globes, and Cannes selections and prizes | English Wikipedia ceremony and festival articles | Facts only; article text is CC BY-SA |
| 56 Cannes competition films missing from Wikipedia's lists | [gt](https://github.com/rstudio/gt) package, `data-raw/films.csv` | MIT |
| IMDb, TMDB and Wikidata IDs | [Wikidata](https://www.wikidata.org/) | CC0 |

Films are identified through the Wikipedia article each entry links to, and the IDs come from that article's Wikidata item. Links whose Wikidata item is not a film are dropped (104 of them, mostly newsreels and TV productions). When a prize line names a film without linking it, the row takes the IDs of the same film's other row that year. Rows without an IMDb ID are entries whose film has no English Wikipedia article.

## Accuracy

The same Wikipedia reader was run on the Oscars ceremony pages and compared with the Academy's official data. It found 93.8% of nominated films, with 0.2% of its matches wrong, and 98% of winners. Most of the misses were 1940s shorts and documentaries. The Golden Globes and Cannes rows come from the same reader, so expect similar accuracy. Corrections are welcome as issues or pull requests.

## Adding the Oscars

```bash
curl -L -o oscars.csv https://raw.githubusercontent.com/DLu/oscar_data/main/oscars.csv
python3 -I scripts/merge_sources.py --base data/awards-db.csv --oscars oscars.csv --out all-awards.csv
```

This adds one row per film per Oscar nomination from DLu's current file, with the nominees and their IMDb IDs, and looks up TMDB and Wikidata IDs for the films. DLu's data is under the BSD 2-Clause licence; keep [its notice](https://github.com/DLu/oscar_data/blob/main/LICENSE) if you redistribute the result.

## Rebuilding

```bash
python3 -I scripts/build_awards_db.py wikipedia.csv cache/     # --globes N --cannes YEAR set the latest ceremony
curl -L -o gt_films.csv https://raw.githubusercontent.com/rstudio/gt/master/data-raw/films.csv
python3 -I scripts/merge_sources.py --wikipedia wikipedia.csv --gt gt_films.csv --out data/awards-db.csv
python3 -I scripts/make_tables.py data/awards-db.csv --table data/by-year.md
```

The first step reads about 260 Wikipedia pages, including the Oscars pages used for the accuracy check, and resolves about 9,000 links. It works in batches of 50 with polite delays, so it takes roughly 20 minutes. The cache keeps pages and IDs; delete a page's cache file to fetch it again after a ceremony.

`make_tables.py --library films.json --library-csv mine.csv` also counts, per year, how many of the films are in your own collection, given a JSON list of films with IMDb IDs.

## Licence

- **Code** (`scripts/`): MIT, see [LICENSE](LICENSE).
- **Data** (`data/`): dedicated to the public domain under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), except the 56 rows from gt (MIT, notice in [NOTICE.md](NOTICE.md)).

Award names are trademarks of their owners. This project is not affiliated with the Golden Globes or the Festival de Cannes.
