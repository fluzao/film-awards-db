# Film awards dataset (CSV): Golden Globes, BAFTA, Cannes, Venice and Berlin nominees and winners, with IMDb, TMDB and Wikidata IDs

A dataset in one CSV file covering five major film awards from their first edition to today:

- **Golden Globes** (film categories) and **BAFTA Film Awards**: every nominee and winner.
- **Cannes, Venice and Berlin film festivals**: every film in the official selection, and the winners of the official prizes (Palme d'Or, Golden Lion, Golden Bear and the rest, short-film prizes included).

Each row carries the film's **IMDb, TMDB and Wikidata IDs** and the same three IDs for the **people** (actors, directors, writers), so it can be joined to other film data.

Other open datasets of these awards match on title text. Wikidata itself holds only a handful of nominations per year for most of them. This dataset adds the identifiers.

**Oscars:** the Academy Awards are already well covered by [DLu/oscar_data](https://github.com/DLu/oscar_data), compiled from the Academy's official database and kept up to date, so they are not copied here. The merge script can add DLu's current file in this same format (see [Adding the Oscars](#adding-the-oscars)).

| Award | Ceremonies | Rows | Distinct films | Films that won | Rows with an IMDb ID | Rows naming people |
|---|---|--:|--:|--:|--:|--:|
| Golden Globes | 1st–84th (1944–2027) | 5,503 | 2,676 | 860 | 99.8% | 4,089 |
| BAFTA | 1st–79th (1949–2026) | 6,706 | 2,973 | 918 | 92.4% | 5,833 |
| Cannes | 1946–2026 | 4,868 | 4,050 | 1,015 | 95.4% | 4,693 |
| Venice | 1932–2026 | 4,272 | 3,519 | 944 | 90.1% | 3,911 |
| Berlin | 1st–76th (1951–2026) | 3,614 | 2,882 | 923 | 91.6% | 3,256 |
| **Total** | | **24,963** | | | | |

Built 17 December 2026. The 84th Golden Globes (January 2027) have nominations only; the winners will be added after the ceremony.

**Also available on** [Kaggle](https://www.kaggle.com/datasets/piripak/golden-globes-and-cannes-awards-with-imdbtmdb-ids) and [Hugging Face](https://huggingface.co/datasets/piripak/film-awards-db). This repository is the home of the dataset: the code is here, and corrections are welcome as issues.

## Files

- [`data/awards-db.csv`](data/awards-db.csv) — the database, one row per film per category per ceremony.
- [`data/category-names.csv`](data/category-names.csv) — how a prize written several ways is filed under one `category` (Venice's Luigi De Laurentiis award has 14 spellings across the years; Orizzonti's "Best Film" is the Orizzonti Award for Best Film), with the festival's own name where its archive gives one.
- [`data/by-year.md`](data/by-year.md) — a summary table: per award and year, how many films were nominated or selected, and how many won.
- [`scripts/`](scripts/) — the code that builds it (Python 3, standard library only).

## Columns

| Column | Meaning |
|---|---|
| `award` | `Golden Globes`, `BAFTA`, `Cannes`, `Venice` or `Berlin` (`Oscars` too, when merged with DLu's data) |
| `ceremony_year` | Year of the ceremony or festival, not the films' release year |
| `ceremony` | e.g. `83rd Golden Globe Awards`, `2025 Cannes Film Festival` |
| `category` | One name for one category or prize across the years, within each award: Golden Globes and BAFTA take the current title of Wikipedia's article for the category (`Best Actor in a Motion Picture – Drama` also for the years it was `Best Actor – Motion Picture Drama`); festivals give the section (`In Competition`, `Un Certain Regard`, `Orizzonti`, `Panorama`…) or the prize, a section's prizes named with the section (`Orizzonti Award for Best Film`). The same name at two awards does not mean the same prize. |
| `category_label` | The category as it was named that year, as the source wrote it |
| `result` | `won`, `nominated`, or `selected` (a festival's official selection) |
| `film` | Film title in English (Wikidata's English label, else the title as listed) |
| `original_title` | Title in the film's original language, from Wikidata; empty where Wikidata has none |
| `work_type` | `film`, or `tv` for a television programme that BAFTA honoured in one of its film-award categories (short animation, short film, documentary in the 1980s and 1990s). Filter on `film` for films only |
| `imdb`, `tmdb`, `wikidata` | Identifiers of the film |
| `wikipedia` | English Wikipedia article of the film |
| `nominees`, `nominee_imdb`, `nominee_tmdb`, `nominee_wikidata` | The people credited on the row, with IMDb `nm` IDs, TMDB person IDs and Wikidata items. Several people are separated by `\|`, in the same order in all four columns; `?` marks an unknown ID. See [People](#people). |
| `detail` | The entry as listed, e.g. `Sicario – Denis Villeneuve` or `Best Actor: Wagner Moura for The Secret Agent` |
| `source` | Where the row comes from (see below); `(film matched by title)` marks films identified without a Wikipedia link |
| `note` | A footnote where the data needs one: a known gap, or a place where sources disagree and how it was settled. Empty for most rows. The notes live in [`data/notes.csv`](data/notes.csv) |

```csv
award,ceremony_year,ceremony,category,category_label,result,film,original_title,work_type,imdb,tmdb,wikidata,wikipedia,nominees,nominee_imdb,nominee_tmdb,nominee_wikidata,detail,source,note
Golden Globes,2026,83rd Golden Globe Awards,Best Actor in a Motion Picture – Drama,Best Male Actor in a Motion Picture – Drama,won,The Secret Agent,O Agente Secreto,film,tt27847051,1220564,Q132531438,The Secret Agent (2025 film),Wagner Moura,nm0609944,52583,Q922503,Wagner Moura – The Secret Agent as Marcelo Alves / Armando Solimões / Fernando Solimões,English Wikipedia + Wikidata,
```

## People

The people are the ones *linked* on the Wikipedia line for that entry: the nominee for a personal award, the director for a film in a festival selection, the winner for a prize. Nearly all have an IMDb ID, and about 98% a TMDB person ID. Where the line links a duo's article (the Coen brothers, Kander and Ebb, Pasek and Paul), the row names the members the line names, or all of them when it names none ([`data/people-groups.csv`](data/people-groups.csv)). The writers of Golden Globe songs whose lines name only the song or a duo come from the Golden Globes' own film pages. Songs the Globes credit to a band by its name (U2, The Association) name no people.

- A name written as plain text, without a link, is not picked up; it remains in `detail`. One exception: when a row has no people, a name written on the line is taken from the film's Wikidata item if that item credits the person in the matching role: the director for festival selections and festival prizes for a film (for prizes, the name must follow "by"); the editor, production designer, cinematographer, composer, costume designer, make-up artist, writer or director for the Golden Globes' and BAFTA's craft categories. A festival prize for a craft or for direction ("Best Cinematography: Ossos for Emmanuel Machuel") takes the person in that role the same way. The full name must be written, and a band name or a pen name does not count.
- Best-film categories often have no people, because the ceremony pages list the film alone.
- The character played and the author of the source material ("based on the novel by ...") are left out.
- Tested on the Oscars pages against DLu/oscar_data: 96.9% of the person IDs found this way are official nominees for that film. Most of the rest are genuine credits that are not formally the nominee (the director of a foreign-language film, studio-era producers).
- The 5 Cannes rows from gt have the director's name only, without IDs.

## What counts

- **Golden Globes:**
  - Film categories only, nominees and winners. Television is left out.
  - The ceremonies of 1944–1949 and 1955–1956 have winners only, and 1954 has just two nominees. The Golden Globes' own database also lists only winners for those years (the Wikipedia page for 1955 notes one award as "exceptionally preceded by nominations"); no source found explains why. Nominees are present for 1950–1953 and from 1957 on.
  - From 1955 to 1960 the Golden Globes gave the foreign-language film award to every film they listed, so several films win in one category; Variety's report of the 1960 ceremony (16 March 1960) lists all five of that year's films as recipients, although Wikipedia's page for that ceremony marks no winner. From 1961 one film wins. These rows carry a `note`.
  - Also the special awards of the early years where the ceremony page names a film (Samuel Goldwyn Award, Special Achievement Award, New Star of the Year and similar).
  - The Wikipedia ceremony pages of the 1950s and 1960s leave out much of the foreign film, Samuel Goldwyn and New Star of the Year awards, and the original score nominees of 1962–1966 were misread. 124 nominations are added from the Golden Globes' own records (`data/golden-globes-additions.csv`), each checked against Wikipedia's ceremony or category pages, the trade papers of the time (Variety, Boxoffice, Motion Picture Exhibitor) or, for a newcomer, the film's cast on Wikidata; the row's `detail` names the sources. Where these sources disagree (the 1963 Goldwyn award, the 1964 English-language foreign film award) the row keeps the Globes' own result and carries a `note`.
  - Category names are unified where Wikipedia links them to a category article, following renamed articles to their current title; a few early-year headings (e.g. `Drama`, `Film`) are kept as written.
- **Cannes:**
  - *Selected:* the official selection — competition, out of competition, Un Certain Regard, Cannes Premiere, and special and midnight screenings.
  - *Won:* the official prizes — the main competition, Un Certain Regard, the Caméra d'Or and the short-film prizes (the Short Film Palme d'Or and the short-film jury's other prizes; in the early years, prizes for documentary, scientific and educational shorts). Short-film prizes that share a name with a feature prize carry `Short Film` in front (`Short Film Jury Prize`).
  - *Not included:* the short-film competition line-ups, Cinéfondation (La Cinef), Cannes Classics, and the parallel sections (Critics' Week, Directors' Fortnight, ACID), unless a film from them won the Caméra d'Or.
  - A few prizes the competition jury gave that English Wikipedia files among the independent awards are included, because the festival lists them as its own and the press of the time confirms them: the Gary Cooper Award (1961, 1963), the 1963 prize for the best evocation of a revolutionary epic and the 1979 Young Cinema Award. Jury prizes the English pages leave out or credit to another body come from [`data/cannes-additions.csv`](data/cannes-additions.csv), each line naming its sources: the 1949 music and set-design prizes (the festival's list and the Polish monthly Film's report), the 1981 contemporary cinema prize (the festival's list and l'Unità), the 2001 technical prize to the sound engineer Tu Duu-chih, which English Wikipedia files under the technical commission's prize although that was not given in 2001 (the festival's list, La Libre Belgique, Screen International), Alain Resnais's exceptional jury prize of 2009, the 2000 special mention for the cast of *The Wedding* (the festival's list and Netribution's report), and three 1946 prizes given at the festival by professional bodies: the SACEM's for the score (Georges Auric, *La Symphonie pastorale*), the SACD's for the screenplay (Boris Chirskov, *The Turning Point*), both confirmed by Variety's report from Cannes, and the Association des Auteurs de Films' (Mikhail Romm, *Girl No. 217*). The 1946 Peace Prizes, to *The Last Chance* and to Sergei Yutkevich's short *Molodost nashey strany*, are on the festival's list and included; Valérie Pozner's history of the Soviet delegation at Cannes (*1895*, no. 83, 2017) shows that the prize was created at the Soviets' proposal by the Union nationale des intellectuels français, apart from the jury's prizes. The 1946 short films, listed on the English page without their prizes, carry the festival's prize names. Short-film prizes on the festival's list that the English pages leave out are added from it: the five 1954 prizes, the four 1960 tributes, and the 1992 short-film jury prize, and the 2018 and 2020 Short Film Palmes. The Caméra d'Or's special mentions (1989–2025) are included; each is on the festival's list.
  - There was no festival in 1948 or 1950. In 2020 there was only the "Cannes 2020" label selection, with no competition and no prizes: its 56 films are listed under the Festival's own groups (The Faithful, The Newcomers, The First Features, Omnibus Film, Documentary Films, Comedy Films, Animated Films).
- **BAFTA:**
  - The British Academy Film Awards, every category, nominees and winners, plus special awards where the page names a film.
  - The first two ceremonies were both held in 1949.
  - The Wikipedia ceremony pages of the 1950s and early 1960s leave out whole categories (newcomers, documentaries, animated, short and specialised films, the United Nations Award of 1958-1961, the Robert Flaherty Award, the 1964 British cinematography awards, the Certificates of Merit of 1954) and many nominees, and no page lists the publicly voted Orange Film of the Year of 1998–2005. 192 of these nominations and awards are added from BAFTA's own results pages, each confirmed by a second source: Wikipedia's page for the category, the trade papers of the time (Kinematograph Weekly, Variety, Canadian Film Weekly's year books, read on archive.org), or newspaper reports for the Orange Film of the Year (`data/bafta-additions.csv`; their `detail` names the sources).
  - The people BAFTA's own results pages name and the ceremony page leaves out (producers, sound, effects and make-up teams, the makers of short films) are added when Wikidata identifies them: by the film's credits, by an award statement on the person for that film, by the person's credits for the film on TMDB or in the catalogue of ACMI (Australia's museum of the moving image) as Wikidata links them, or as the only person of that name with a fitting occupation, confirmed by a further source (the person's Wikipedia article, IMDb, TMDB, or the film catalogues of ACMI and ČSFD) (`data/bafta-people.csv`, about 640 nominations; the `sources` column says which way each was identified). About 980 names BAFTA gives have no Wikidata item that can be tied to the film, and are not in the file.
  - Some short animation, short film and documentary winners and nominees of the 1980s and 1990s were television programmes (for example *Henry's Cat*, *SuperTed*, *This Week*). They are kept, with `work_type` = `tv`.
- **Venice:**
  - *Selected:* the competition, out of competition, Orizzonti (Horizons) and Orizzonti Extra, special screenings, and the official sections of earlier decades as the pages name them.
  - *Won:* the official prizes of the main competition and Orizzonti, and the Lion of the Future, with the jury's lesser awards the Biennale lists (the International Awards of 1948–1952, the second prizes after the Golden Lion; the 1955 medals to new directors; special Lions and mentions). For 1947 the Biennale's own prizes, given beside the international jury's to films and actors of the competition, are included from its list. In the 1930s the top prize was the Mussolini Cup.
  - Short-film prizes are included (Orizzonti's short-film award, the Lion for the best short film (Silver Lion, Corto Cortissimo Lion), the UIP award for the best European short (2002–2008), and the early years' prizes for shorts).
  - *Not included:* the line-ups of short films, including those the pages list inside the Orizzonti and out-of-competition tables; Venice Classics, the 1989 retrospective (Venezia Risguardi), Venice Immersive, Biennale College, the independent sections (Critics' Week, Giornate degli Autori) and the collateral awards.
  - Includes the wartime editions of 1940–1942, which the Biennale later declared void, and the 1946 edition, which had no jury: a committee of journalists named a best film and commended others (`Journalists' Commendation`).
  - 1932, the first edition, had no competition and no jury: its films are under `Official Selection`, and its prizes came from an audience referendum.
  - English Wikipedia lists only the prizes for 1932 and only the French and Italian films for 1946. Those films, four 1972 films missing from the English page, and a few prizes no Wikipedia page has (1980, 1991), come from [`data/venice-additions.csv`](data/venice-additions.csv): each line names its sources, at least two independent ones (Italian and French Wikipedia, the Biennale's own archive, TCM, Unifrance). The short-film prizes the pages leave out (103, from the documentary and short-film exhibitions of 1947–1968 and the short-film competitions of 1997–2021) come from the Biennale's own archive, the authority on what the Biennale gave; `category_as_listed` keeps the archive's Italian name of each prize. The archive's prizes of those exhibitions that do not say they are for short films (sports, tourism and newsreel films) and the two prizes for "long or short" films that went to features (1952, 1953) are not included.
  - 1969–1971 had no competition: the films are under the Festival's own section names, `Invited Films` (1969, 1970) and `Selected Films` (1971).
  - No prizes were given in 1969–1979, and no Golden Lion in 1953 or 1956. There are no rows for 1973–1975, 1977 and 1978, years with no regular edition.
- **Berlin:**
  - *Selected:* the competition, out of competition, Berlinale Special, Encounters, Perspectives and Panorama.
  - *Won:* the official prizes of the main competition (Golden Bear, Silver Bears, the Alfred Bauer Prize, the Blue Angel Award of 1993–2005 and the Piper-Heidsieck New Talent Awards of 2001–2002), Encounters, Perspectives, the first-feature and documentary awards, and the short-film prizes (the Golden and Silver Bears for short films and the short-film jury's other prizes). The festival's awards archive is followed on what was given: prizes it lists that the English pages leave out are added from it (`data/berlin-additions.csv`).
  - *Not included:* the short-film line-ups, Forum, Generation, series, retrospectives, the honorary awards and the independent juries' awards.
  - 1951 had a German jury, which gave bears by genre, alongside an audience vote and prizes of the City of Berlin; in 1952–1955 the prizes were decided by audience vote; an international jury returned in 1956, with an audience vote beside it that year.
  - The 1970 festival ended without prizes.

## Sources

| Rows | Source | Licence |
|---|---|---|
| Golden Globes, BAFTA, and the festivals' selections and prizes | English Wikipedia ceremony and festival articles | Facts only; article text is CC BY-SA |
| 5 Cannes competition films missing from Wikipedia's lists | [gt](https://github.com/rstudio/gt) package, `data-raw/films.csv` | MIT |
| 27 Cannes prizes of 1946–2020 missing from English Wikipedia (`data/cannes-additions.csv`) | The Festival de Cannes' own list, Variety (1946, 1949), Film (Warsaw, 1949), l'Unità, La Libre Belgique, Screen International, Netribution, Cineuropa, Loredana Latil's history of the festival, Valérie Pozner's study of the Soviet delegation of 1946 (*1895*, 2017), French and Russian Wikipedia | Facts only |
| 214 Venice films and prizes missing from English Wikipedia (`data/venice-additions.csv`) | Italian and French Wikipedia, the Biennale's archive ([ASAC](https://asac.labiennale.org/)), Bianco e nero (the juries' verdicts), l'Unità, American Cinema Papers, Dutch newspapers on Delpher, TCM, Unifrance, each line naming two or more; the short-film prizes from the Biennale's archive | Facts only |
| 211 Berlin prizes of 1951–2026 missing from English Wikipedia (`data/berlin-additions.csv`) | The Berlinale's own awards archive (berlinale.de, Archive > Awards & Juries) | Facts only |
| 124 Golden Globes nominations of 1949–1967 missing from the ceremony pages (`data/golden-globes-additions.csv`) | The Golden Globes' records (goldenglobes.com), Wikipedia, Variety, Boxoffice and Motion Picture Exhibitor (archive.org), Wikidata | Facts only |
| 192 BAFTA nominations and awards of 1949–2005 missing from the ceremony pages (`data/bafta-additions.csv`) | BAFTA's results pages (archived copies at web.archive.org), Wikipedia's category pages, Kinematograph Weekly, Variety and Canadian Film Weekly (archive.org), newspaper reports | Facts only |
| People on about 640 BAFTA nominations that the ceremony pages leave out (`data/bafta-people.csv`) | BAFTA's results pages (archived copies), identified on Wikidata | Facts only |
| 60 duos and trios a page links as one name, and their members (`data/people-groups.csv`) | Wikidata ("has part") | CC0 |
| IMDb, TMDB and Wikidata IDs | [Wikidata](https://www.wikidata.org/) | CC0 |

Films are identified through the Wikipedia article each entry links to, and the IDs come from that article's Wikidata item. Links whose Wikidata item is not a film are dropped: TV series shown at the festivals (left out by choice) and the Golden Globes' television awards. BAFTA's television programmes are the exception (see `work_type`). Entries whose link lands on the winner, a novel or a song instead of the film were corrected by hand; a few with no film item in Wikidata are kept without IDs.

A film without an English Wikipedia article is looked up on Wikidata directly, by its English or original title in any language, and accepted only when the year fits and the director or another person credited on the entry agrees; the same ceremony's page on French, Italian and German Wikipedia is tried last. These rows say `(film matched by title)` in `source` (about 1,000 rows). When a prize line names a film without linking it, the row takes the IDs of the same film's other row that year. Rows still without an ID are mostly short films and films that Wikidata does not have.

## Accuracy

Two checks, both reproducible with the scripts.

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

## Adding the Oscars

```bash
curl -L -o oscars.csv https://raw.githubusercontent.com/DLu/oscar_data/main/oscars.csv
python3 -I scripts/merge_sources.py --base data/awards-db.csv --oscars oscars.csv --out all-awards.csv
```

This adds one row per film per Oscar nomination from DLu's current file, with the nominees and their IMDb IDs, and looks up TMDB and Wikidata IDs for the films. DLu's data is under the BSD 2-Clause licence; keep [its notice](https://github.com/DLu/oscar_data/blob/main/LICENSE) if you redistribute the result.

## Rebuilding

```bash
python3 -I scripts/build_awards_db.py wikipedia.csv cache/     # --globes N --bafta N --cannes YEAR --venice N --berlin N set the latest edition
curl -L -o gt_films.csv https://raw.githubusercontent.com/rstudio/gt/master/data-raw/films.csv
python3 -I scripts/merge_sources.py --wikipedia wikipedia.csv --gt gt_films.csv --out data/awards-db.csv
python3 -I scripts/make_tables.py data/awards-db.csv --table data/by-year.md

# optional: check against the awards' own lists
python3 -I scripts/fetch_official.py cache/
python3 -I scripts/parse_official.py cache/ official.csv
python3 -I scripts/fetch_titles.py data/awards-db.csv titles.json     # the festival films' titles in every language, from Wikidata
python3 -I scripts/compare_official.py data/awards-db.csv official.csv --titles titles.json --years-out by-year-check.csv --people-out people-check.csv
```

The first step reads about 500 Wikipedia pages, including the Oscars pages used for the accuracy check, and resolves about 30,000 links to films and people. It works in batches of 50 with polite delays, so the first run takes roughly 40 minutes. The cache keeps pages and IDs; delete a page's cache file to fetch it again after a ceremony.

The merge keeps what Wikidata answers (original titles; the item and TMDB number of an IMDb ID) in `cache/merge-wikidata.json`, with the time each answer was fetched. Its first run asks about every film and takes about half an hour; after that a run asks only for what it has never asked and takes seconds. `--refresh` asks for everything again, to pick up edits on Wikidata (a new title, a merged item): use it before a release. `--refresh HOURS` keeps the answers of the last HOURS hours.

### After a small change

One command runs the build, the merge, a check of the main rows against a file you trust and the self-audit, and prints one line per step:

```bash
python3 -I scripts/rebuild.py --work build/ --gt gt_films.csv --reference-public data/awards-db.csv
python3 -I scripts/rebuild.py --work build/ --gt gt_films.csv --reference-public data/awards-db.csv --refresh    # before a release
```

It writes `build/wikipedia.csv`, `build/public.csv` and `build/audit.csv`, with each step's log beside them, and says what changed since the run before in that folder; nothing in `data/` is touched. From a full cache it takes one to two minutes: the build is run with `--no-reask`, which skips its slowest step, searching Wikidata again for the recent films it found no item for last time (a film whose line changed is still searched). With `--refresh` the build asks again and the merge fetches everything fresh. `--oscars oscars.csv` also writes `build/full.csv` (the file with the Oscars added) and `--background` starts the run detached. `--scopes`, `--globes N`, `--bafta N`, `--cannes YEAR`, `--venice N`, `--berlin N` and `--latest-oscars N` (the build's `--oscars N`) are passed on to the build. One run at a time: a second one on the same cache or the same work folder refuses to start. The runner needs macOS or Linux (it uses file locks); elsewhere, run the steps above by hand.

`make_tables.py --library films.json --library-csv mine.csv` also counts, per year, how many of the films are in your own collection, given a JSON list of films with IMDb IDs.

## If you use it

The data is free to use without asking. If it helps your project, a mention with a link to this repository is appreciated: it helps other people find it.

> Film awards dataset, https://github.com/fluzao/film-awards-db

## Licence

- **Code** (`scripts/`): MIT, see [LICENSE](LICENSE).
- **Data** (`data/`): dedicated to the public domain under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), except the 5 rows from gt (MIT, notice in [NOTICE.md](NOTICE.md)).

Award names are trademarks of their owners. This project is not affiliated with the Golden Globes, BAFTA, the Festival de Cannes, La Biennale di Venezia or the Berlinale.
