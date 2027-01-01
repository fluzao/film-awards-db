# Changelog

What changed in each release of the dataset, newest first. A release is named by its date. From the release of 23 December 2026 on, every single change is in [`data/decisions.csv.zip`](data/decisions.csv.zip), with the old value, the new one, the reason and the sources.

## 1 January 2027

95,194 rows (35,039 `main`), up from 85,058 (27,823 `main`).

| Award | Before | Now |
|---|--:|--:|
| Golden Globes | 9,112 | 9,112 |
| BAFTA | 6,992 | 6,992 |
| BAFTA TV | 5,181 | 5,181 |
| BAFTA TV Craft | 2,041 | 2,041 |
| BAFTA Children's | 2,044 | 2,044 |
| BAFTA Scotland | 1,338 | 1,338 |
| BAFTA Cymru | 3,007 | 3,007 |
| BAFTA Games | – | 2,287 |
| BAFTA Interactive | – | 399 |
| European Film Awards | – | 2,623 |
| César | – | 4,827 |
| Cannes | 13,090 | 13,090 |
| Venice | 21,675 | 21,675 |
| Berlin | 20,578 | 20,578 |

**If you already use the file**
- **`scope` = `main` now holds seven awards.** A filter on `main` alone returns the European Film Awards and the César too (7,216 rows). For the earlier coverage add `award` in Golden Globes, BAFTA, Cannes, Venice, Berlin.
- `BAFTA Games` and `BAFTA Interactive` are under the scope `branch`; their honours to people and companies are `person`.
- No row is gone, and no result, film or category of an earlier row has changed. The columns and the row numbers are the same.
- On `César` rows `film` is the French title, as the Academy lists it, and `original_title` the original one. The César keep the French name each category had that year; the category map joins them.
- The category map has 12 new groups: 11 for games (`Games – …`) and `Digital – Website, Disc or Interactive Work`. The category `Game` of BAFTA Children's, Scotland and Cymru moved there from `Television – Other Craft Prize`.

**Added**
- The European Film Awards since 1988, from the European Film Academy's site, and the LUX Audience Award given with the European Parliament. 14 rows are no longer on the Academy's site and rest on two other sources; their `note` names them.
- The César since 1976, from the Academy's database, compared with French Wikipedia entry by entry.
- BAFTA's games awards (2004–2026) and Interactive Awards (1998–2005), from BAFTA's own pages.
- First Wikidata items for 83 earlier rows, and a few numbers of films and people that were missing.

**Known limits**
- The 84th Golden Globes and the 39th European Film Awards (both January 2027) have nominations only.
- Websites, discs and installations of the Interactive Awards are in no film database: 31% of the rows have an ID.

**Checked**
- A second reader who did not see our values looked up 90 random rows of the European Film Awards and the César: one was wrong, a double on the César Academy's list, now out. For 60 random rows of those added from the Academy's film pages and other sources, result, film number and person were the same in all 60. For 70 rows of the games awards every number the reader found was the same as ours.
- The latest three years of the five older awards were read again on 1 January 2027: no winner had changed.
- The new lines of the category map had a second blind reading.

## 26 December 2026

85,058 rows (27,823 `main`), up from 77,356 (27,796 `main`).

| Award | Before | Now |
|---|--:|--:|
| Golden Globes | 9,112 | 9,112 |
| BAFTA | 6,995 | 6,992 |
| BAFTA TV | 5,181 | 5,181 |
| BAFTA TV Craft | 2,041 | 2,041 |
| BAFTA Children's | – | 2,044 |
| BAFTA Scotland | – | 1,338 |
| BAFTA Cymru | – | 3,007 |
| Cannes | 12,776 | 13,090 |
| Venice | 20,834 | 21,675 |
| Berlin | 20,417 | 20,578 |

**If you already use the file**
- Three new awards, `BAFTA Children's`, `BAFTA Scotland` and `BAFTA Cymru`, under the new `scope` value `branch` (their honours to people are `person`). `work_type` has two new values, `game` and `other`. To leave them out: `award` not one of the three.
- 156 rows are gone. 113 of them are films of a season the Biennale held in the spring of 2000, not at the festival. The others are doubles, and films or prizes that the festivals' own lists or a second source showed to be mistakes; 12 were `main` rows.
- `main` rows with another film: the special mention of the Caméra d'Or 2004 went to Bitter Dream, not Earth and Ashes (34563); a Golden Osella of Venice 1998 went to Luca Bigazzi for Shooting the Moon (46708), not for The Way We Laughed; Naughty Boys at Venice 1983 (44749) is Eric de Kuyper's film, not the Hong Kong one; The Funeral stood as The Funerals (46415, 46464).
- `main` rows with another category: seven Volpi Cups of 1993–1996 went to supporting roles; two technical prizes of 1948 and 1950 are Best Production Design (41308, 41411); the Orizzonti prizes of 2005 for East of Paradise and First on the Moon were the wrong way round (48113, 48114); the Education Ministry's cup for Heimat (Venice 1938, 40502) was filed as Best Director and is now `independent`; 38 Cannes films of 1982–2013 are Special Screenings instead of Out of Competition; four screenings for honorary Palmes d'Or of 2024 have a category of their own.
- Cannes: the Catholic jury's prizes of 1952–1973 are called `OCIC Award`; `Prize of the Ecumenical Jury` starts in 1974. The immersive works of 2024 and 2025 outside the competition are `Immersive Selection – …`.
- One spelling for the same title and the same person in `film`, `original_title` and `nominees`; what the source prints is in `detail`.
- `nominee_imdb`, `nominee_tmdb` and `nominee_wikidata` always have one entry per name in `nominees`, with `?` for an unknown one.

**Added**
- BAFTA's awards for children's programmes (1996–2022), in Scotland (1991–2025) and in Wales (1991–2025), from BAFTA's own results pages.
- Venice: the shows of 1969–1972, and about 250 outside prizes, most of 1952–1968 and 1976–1999, from newspapers of the time and the film journal Bianco e Nero. Those known from one of them say so in the `note`.
- Cannes: about 200 films of the side sections and the short-film days, from the sections' own old pages. Berlin: films of 1966–1979 from newspapers and film journals, and the NETPAC prizes of 1994–1996.
- `original_title` on about 20,300 rows that had none, and about 2,070 dubbed, translated, cut or damaged titles corrected. Most of the new ones come from the festivals' own archives, which sometimes give the English title of a foreign film; a sample before the last clean-up had 3 to 5 in 100 wrong.
- First ID numbers for about 770 rows that had none. People with a number: about 93,800 of 96,700, up from 83,100 of 87,700. Rows of works without any number: about 7,200, up from 6,277, because the new rows are mostly short films and local programmes that no database has.

**Fixed**
- About 60 films have the co-director they lacked.
- Names of about 60 Venice prizes, after the juries' printed statements.
- Prizes whose givers' own lists do not have them are out (FIPRESCI Venice 2015 and Berlin 2003, Palm Dog 2009).
- Golden Globes 1969: Michel Legrand is no longer named for the song "Star!"; the Globes' own records do not have him.
- Numbers of namesakes, and episodes that carried the numbers of the whole film, corrected or taken off.

**Checked**
- Random samples read by a second reader who did not see our sources: 255 prizes of outside juries and side programmes (241 right, none wrong, 11 without a second source); 260 rows of BAFTA and the Golden Globes (258 right, 1 slip of BAFTA's own page, 1 not found elsewhere); 220 numbers of people (218 right, 2 not provable). Earlier samples of the same week had found a few wrong titles and numbers, now corrected.
- The people of about 40,000 films and programmes compared with TMDB's credits.
- About 600 Venice prizes of 1937–1968 against the juries' statements in Bianco e Nero, and about 1,250 prizes against the lists of the prize-givers and the festivals.
- 281 prizes that stood on one source were looked up again: 106 have a second independent source now, the doubtful ones say so in the `note`.
- The new lines of the category map had a second blind reading.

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
