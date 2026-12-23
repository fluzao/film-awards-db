# Changelog

What changed in each release of the dataset, newest first. A release is named by its date. From the release of 23 December 2026 on, every single change is in [`data/decisions.csv.zip`](data/decisions.csv.zip), with the old value, the new one, the reason and the sources.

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
