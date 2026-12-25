# Changelog

What changed in each release of the dataset, newest first. A release is named by its date. From the release of 23 December 2026 on, every single change is in [`data/decisions.csv.zip`](data/decisions.csv.zip), with the old value, the new one, the reason and the sources.

## 25 December 2026, evening

77,356 rows (27,796 `main`), up from 77,233 (27,800 `main`). The second release of the day, tag `2026-12-25b`: mostly IDs, and corrections of wrong ones.

| Award | Before | Now |
|---|--:|--:|
| Golden Globes | 9,111 | 9,112 |
| BAFTA | 6,996 | 6,995 |
| BAFTA TV | 5,181 | 5,181 |
| BAFTA TV Craft | 2,041 | 2,041 |
| Cannes | 12,769 | 12,776 |
| Venice | 20,787 | 20,834 |
| Berlin | 20,348 | 20,417 |

**If you already use the file**
- The columns and the row numbers are the same. If you joined on IDs, join again: numbers were corrected as well as added.
- These `main` rows had a number of another film, or a wrong number in one of the three databases, and are corrected. BAFTA: La Boule (23934), The Apple (22100), Race for Life (21744; the film is *Si tous les gars du monde*), the United Nations Award of 1964 (22230; John Irvin's *Inheritance*), Dilemma (23377), Sleeping with the Fishes (26644), Henry Moore (21363). Cannes: Oh My Darling (31285), Murderers (35186, 35211), Lovers Rock (38290). Venice: Der zerbrochene Krug (40142), Carnival in Flanders (40239, 40282), Studies for Louisiana Story (42904), Orfeo (45002), La Storia (45064), On Your Mark (48127), Warriors of the Rainbow (49375), Redemption (49873), Back Home (52603), Dust (53010), Intermission (53018), Oasis (53030), Conversation with the Sea (53042). Berlin: Come Back Swallow (54399), Aşura (62244), What Comes Around (64096), Greta (64450), Hell Hole (64451), Selfie (64464), Nardjes A. (64841), Bad Living (65652, 65767), Where To? (66665). About 30 more outside `main`.
- Two results changed: The Governor & J.J. won the Golden Globe for best television comedy of 1970 (13791), not The Carol Burnett Show (13787). The Associated Press report of the ceremony and the Los Angeles Times' list agree.
- The Samuel Goldwyn Award of 1965 went to Marriage Italian-Style, not to Sallah Shabati (13276). BAFTA's Safety Net (23319) had film and director in reverse.
- 41 rows are gone, four of them `main`: two films that only the English Wikipedia lists at Cannes (34313, 36490) and two doubles (21303, 75871). The others are 29 more doubles (among them nine Venice prizes under two names of one giver), two prizes under the wrong giver (47206, 75405), and six entries of Berlin programmes that are not films, such as concerts and a talk.
- One row moved from `main` to `independent`: the Golden Phoenix for Marianne and Juliane at Venice (44342), an outside prize.
- About 60 titles that had been cut short are whole again, and about 150 misprinted titles and the names on 285 rows are corrected. `detail` keeps the source's own spelling.

**Added**
- First IDs for 4,838 rows of films and programmes, and for about 6,700 credits of people. Many come from IMDb's public data files. Rows of works without any ID: 6,277, down from 11,123.
- 161 prizes of outside juries (OCIC, CICAE, UNICEF, UNESCO, CIFEJ, Ciak and others) at Berlin, Venice and Cannes. Those known from one list say so in the `note`.
- About 100 co-directors, producers and writers that the rows had left out.
- `wikipedia` on about 6,900 more rows, `original_title` on about 1,170 more.

**Fixed**
- People: about 200 credits had the number of a namesake, and about 160 a number IMDb has since merged into another.
- Wikidata items: 36 people were linked to somebody else of the same name (a biochemist for a set decorator, a cricketer for a screenwriter).
- Television: about 140 series numbers were changed or taken off, mostly numbers of a later series or a remake of the same name. About 280 rows that name an episode or a single play now have its own IMDb number.
- Berlin, Forum Expanded: installations, live performances and works of the exhibition say so in the `note`.
- About 15 disputed rows are settled, most of them with newspapers of the time.

**Known limits**
- Films matched on title and year alone, with no director to compare, say so in the `note`.
- 6,277 rows of works and about 4,570 credits of people have no ID.
- About 480 people on BAFTA rows were matched as the only one of the name with the right trade and years; no credit confirms them.
- 170 rows, nearly all of them outside prizes, rest on one secondary source; their `note` says so.

## 25 December 2026

77,233 rows (27,800 `main`), up from 68,825 (27,786 `main`).

| Award | Before | Now |
|---|--:|--:|
| Golden Globes | 9,111 | 9,111 |
| BAFTA | 6,995 | 6,996 |
| BAFTA TV | – | 5,181 |
| BAFTA TV Craft | – | 2,041 |
| Cannes | 12,763 | 12,769 |
| Venice | 20,779 | 20,787 |
| Berlin | 19,177 | 20,348 |

**If you already use the file**
- `award` has two new values, `BAFTA TV` and `BAFTA TV Craft`. `award == "BAFTA"` still gives the film awards only.
- Scope `television` grows from 3,485 rows to 10,509. For the Golden Globes' television awards alone, filter on `award` too.
- The columns are the same. Ten rows are gone, none of them `main`: nine doubles and one prize that had been given to the wrong film.
- The category map has 15 new groups, all named `Television – …`, and about 190 lines moved to another group.

**Added**
- The British Academy Television Awards (1955–2026) and Television Craft Awards (2000–2026): the whole of BAFTA's own list, 7,222 rows. 84% of the rows that name a programme and 65% of the people named have at least one ID.
- Berlin Forum: 1,133 films of 1971–2008 from the archive of the Arsenal, which runs the section. The years 1972–1981 were missing before.
- About 60 other rows, most of them prizes: the Berlin Today Award, critics' and Catholic juries' prizes of the 1960s to 1990s, the UNICEF jury at Berlin, and the Palme d'Or of the 1939 edition.
- IDs on rows of the last release: 6,742 TMDB and 1,624 IMDb numbers of films, and about 7,700 TMDB and 3,000 IMDb numbers of people. Most come from TMDB's API, found by the film's IMDb number, title and director, or through the film's credits.

**Fixed**
- Every linked person was compared with the film's credits. About 80 rows pointed to a namesake and are corrected (John Smith, John Hughes, Faith Hubley, Julie Cohen, Peter Davis and others).
- Six films had the IMDb number of a television series with the same title (*Patriot*, *Queens*, *Coming of Age*, *Vingança*, *Take 3*, *Money Honey*).
- About 50 rows for a shared prize now name all the winners; one name had been lost on each.
- The Pasinetti prize of 1985 is *Tangos, the Exile of Gardel*, not *The Tango of Our Childhood*.
- *Nymphomaniac* is in as the part each festival showed.

**Known limits**
- BAFTA's television rows rest on BAFTA's own list alone, with other sources read for single cases. The list gives winners only for 1955–1964, 1966, 1967 and 1969. Programmes are identified least before 1970 and in sports and news, people in sports, news and craft.
- One television winner is open (Children's Programme: Factual, 1994); the row's `note` says why.

## 23 December 2026

68,825 rows (27,786 `main`), up from 52,341 (25,292 `main`).

| Award | Before | Now |
|---|--:|--:|
| Golden Globes | 9,072 | 9,111 |
| BAFTA | 6,982 | 6,995 |
| Cannes | 11,715 | 12,763 |
| Venice | 10,896 | 20,779 |
| Berlin | 13,676 | 19,177 |

**If you already use the file**
- There is a new first column, `row_id`. Code that reads columns by position needs a change; code that reads them by name does not.
- `?` in the people's ID columns is much more common, because people without a known ID are now named too.
- 40 of the earlier `main` rows are no longer there under the same category and title, and 3 have another result.

**Added**
- Venice: the documentary, scientific, art, children's and newsreel shows of 1947–1968 with their prizes; the retrospectives and homages of 1947–2003; the editions of 1974 and 1975.
- Berlin: the Panorama and Information Show line-ups and short films from the festival's archive.
- Cannes: the ACID programme since 1993.
- About 2,200 more prizes of independent juries at the three festivals.
- IDs and names: 960 `main` rows of the last release gained an IMDb number, and 951 name more people than before.
- Three tables: `evidence.csv` (what each source says about each row), `decisions.csv.zip` (every change) and `rejected.csv` (what was left out, and why).

**Changed**
- The file is now a table edited row by row. It is no longer built again from Wikipedia and Wikidata.
- A band is credited as the award words it: under its own name, or by its members where the award lists them.

**Known limits**
- 34 rows are marked disputed in `note`, and about 200 prizes rest on one secondary source and say so.
- Most rows outside `main` rest on the festival's own archive alone.

## 21 December 2026

52,341 rows (25,292 `main`), up from 51,406.

- **Added:** Venice's line-ups of 1934–1942 from the Biennale's archive; the category map (`category-map.csv`, `category-groups.csv`), which puts each category under one group across awards and years; five Golden Globes television categories the ceremony pages lack.
- **Changed:** `section` is filled on the `main` rows too.
- **Fixed:** about 60 `main` rows, after research with two sources each, among them prizes at Cannes and Venice and wrong film links.

## 19 December 2026

51,406 rows (24,994 `main`), up from 24,963.

- **Added:** every other part of the five awards: television, podcasts, honours to people, independent juries, classics, parallel sections, other sections and short films.
- **Added columns:** `scope`, `section` and `tmdb_tv`. The file as it was before is the rows with `scope` = `main`.

## 14–17 December 2026

The first versions, updated several times a day. 9,812 rows at the start, 24,963 at the end.

- **14 December:** first version, with the Golden Globes and Cannes; then people's IDs, original titles, BAFTA, Venice and Berlin. The Golden Globes winners of 1992–1999, missing at first, were added.
- **15 December:** the columns `note` and `work_type`; BAFTA compared with its own results pages; one name per prize within each award.
- **16 December:** the Golden Globes, Cannes, Venice and Berlin compared with their own lists; short-film prizes.
- **17 December:** more of the people BAFTA names.
