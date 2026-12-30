# Try the priority score in a browser

A static page that runs a JavaScript copy of the ranking and averaging in `backbone/workers.py`. You pick one made-up industry, see its four numbers, their ranks and its priority score, and try what happens when a number is missing. It makes no requests, keeps nothing, and every industry and number on it is made up. DECISIONS D11 has the reasons.

Run it locally:

    python3 -m http.server 8080 --bind 127.0.0.1 --directory web

then open http://127.0.0.1:8080/. Opening `index.html` from disk also works.

## Files

| File | What it is |
|---|---|
| `index.html`, `style.css`, `app.js` | The page. `app.js` puts text on the page with `textContent` and `setAttribute` only, never as markup. |
| `priority.js` | The copy of `percent_ranks()` and `priority()`, plus the page's own handling of marked numbers and of counting a gap as 0. Also loads in node. |
| `sample.js` | The 12 made-up industries. Edit this to change what the page shows. |
| `parity-check.js` | Run by the tests with node, never by the page. |

## What the page adds to the build

Two things are the page's own, not the build's. Both are labelled that way on the page.

- **Marks.** Mark one of an industry's numbers as not measured, and the score and the place change as if the source had withheld it.
- **Count a gap as 0.** Switch every missing number on the page to 0 before ranking. The build never does this (DECISIONS D4). The page shows what it would do: an industry with no AI number looks like it has none because it has the least, and an industry with one number gets a score.

## How the copy is kept honest

The page cannot call Python, so it carries a copy, and a copy can drift. These tests hold it to the real functions. They need node and pandas, and in CI a missing node fails a test, so a comparison cannot be skipped by accident.

- `tests/test_web_parity.py`: the real `percent_ranks()` and `priority()` and the copy on the same industries, compared exactly (the ranks, the number of numbers used, the score, no tolerance): the 12 samples, generated sets of 1 to 17 industries with many ties and gaps, scores that fall exactly on a half, and numbers marked as not measured. It also checks the place and the sort order against a reference written in Python, and that "beats 8 of the 9 others" divides to the rank.
- `tests/test_web_render.py`: `tests/page_run.js` runs `app.js` against a stand-in for the page, and every number the page writes (the cards, the score and place lines, the two ways of handling a gap side by side, the sorted table) is checked against the Python for all 12 industries, both ways of handling a gap, and eight sets of marks. It also checks that picking another industry puts the marks back, that reset puts everything back, and that text from the sample goes on the page as text, never as markup.
- `tests/test_web_sample.py`: the sample holds every kind of gap, never uses 0 for a missing number, and each industry's one-line description is true of its numbers.
- `tests/test_web_page.py`: the content security policy, no inline script or style, no call that writes markup, makes a request or keeps data, no address except the link to this repo, every id and label present, the page opens the way the build handles a gap, and the page's own limits text.

### Deliberate edits

`python scripts/mutate_web_copy.py` makes one small wrong edit at a time to a temporary copy of the page's files (a rank direction swapped, a half rounded up, a gap counted as one half, a place off by one, a label removed) and runs those tests against it. It first runs the tests on an unedited copy, and it counts as a catch only a failed comparison or a copy that stopped working, so a broken test cannot pass for a catch. It takes a few minutes and is not part of the test run; a test only checks that every edit still applies.

Last run, Dec 30, on the files in this commit: the unedited copy passed, then 81 edits (41 in `priority.js`, 29 in `app.js`, 8 in `index.html` and 3 in `sample.js`). 80 were caught and 1 survived.

The survivor, `order-leaves-ties-to-the-sort`, takes out the tie-break by position in the sorted list (`|| a.i - b.i`). JavaScript sorts are stable, so industries with equal scores keep the order they were given in anyway, and a visitor cannot tell the difference. The script lists it as equivalent, and exits with an error if that edit is ever caught or if any other edit survives.

## Where the copy differs from the Python, on purpose

- The page has 12 industries, the real table has 96. A rank among 12 made-up industries says nothing about a rank among the real ones.
- Ranks are printed with `toFixed(3)`. For a value that falls exactly on a half in the fourth decimal, JavaScript rounds up and Python's formatting rounds to the even neighbour. That needs a denominator with a factor of 16, so 17 or more industries. With 12 it cannot happen, and the tests do not compare the printed ranks, only the numbers.
- The score is rounded the way numpy does it, halves to the even neighbour (`rint(x * 1000) / 1000`). A test pins both halves: 0.0625 becomes 0.062 and 0.1875 becomes 0.188.
- The mean adds the ranks in the order of the four numbers, the order pandas uses, so the results agree to the last bit in every case the tests try.

## Limits

- It is the scoring rule only. It does not fetch, read or build any Census or O*NET data, so it says nothing about a real industry.
- The sample is made up and small. It is shaped like the backbone's industry table and holds every kind of gap on purpose.
- The score is a sorting aid, not a measurement (DECISIONS D8). It does not weight a share by how many workers were sampled for it.
- One page, one browser tab. Nothing is saved, so a reload starts again.

Built with Claude Code.
