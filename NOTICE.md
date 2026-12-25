# Third-party notices

`data/awards-db.csv` contains material from the sources below.

## 5 Cannes competition rows — gt package (MIT)

Rows with `source = gt package films dataset (Posit)` come from `data-raw/films.csv` in [rstudio/gt](https://github.com/rstudio/gt). Its notice is reproduced as its licence requires.

```
Copyright (c) 2018-2026 Posit Software, PBC

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## All other rows

Nominations, selections and prizes were read from the ceremony and festival articles of the [English Wikipedia](https://en.wikipedia.org/) (text available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); thanks to its contributors). Only facts were extracted: what was nominated or selected, in which category, and the result. Many rows come from the awards' and festivals' own lists and archives and from the press; the README and each row name them. Most IMDb, TMDB and Wikidata identifiers come from [Wikidata](https://www.wikidata.org/), whose data is [CC0](https://creativecommons.org/publicdomain/zero/1.0/); for some films without a Wikidata item, IMDb numbers were found by title and checked by director. Numbers that Wikidata lacks also come from [TMDB](https://www.themoviedb.org/), through its API, and from [IMDb's public data files](https://developer.imdb.com/non-commercial-datasets/); only the numbers were taken.

This product uses the TMDB API but is not endorsed or certified by TMDB.

## Oscars — not included

The Oscars are not part of this repository. `scripts/merge_sources.py --oscars` reads `oscars.csv` from [DLu/oscar_data](https://github.com/DLu/oscar_data) (BSD 2-Clause), which you download yourself.
