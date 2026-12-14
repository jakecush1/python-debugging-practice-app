# Python bug drills

**Live:** [jakecushway.ca/python-bug-drills](https://www.jakecushway.ca/python-bug-drills/)

Practice for debugging interviews. Each drill is a Python file with planted bugs. You find the line, say what happens at runtime, say the fix, and then prove the fix against a hidden test. It all runs in the browser: no account, no server, no AI.

- 107 drills with 295 planted bugs, in three sizes: 10–20 lines with 1 bug, 50–80 lines with 2–3 bugs, 200–400 lines with 5–8 bugs
- 16 topics, plus three mock-interview files that mix bug kinds the way a real round does
- Python runs in the page (Pyodide), so Run, a console line and the hidden tests work without installing anything

## Use it

Open `index.html`, or serve the folder and open it from there:

```
python3 -m http.server 8000
# then http://localhost:8000
```

To put it on GitHub Pages, push the folder and turn Pages on for the branch (Settings, Pages, deploy from a branch, root). `.nojekyll` is there so Pages serves the files as they are.

The first load needs an internet connection: the Python runtime comes from the jsDelivr CDN (about 12 MB, cached afterwards), the editor from cdnjs and the fonts from Google Fonts. Without the editor's files the page falls back to a plain text box; without the Python runtime you can still read drills and check answers against the key, but nothing runs. See "Running without the CDN" below.

## How a drill goes

1. Read the task line and the code. Use **Run** and the console line (`>>>`) to print things and call functions by hand. The Helpers and data tab lists the fake API, the sample data and the fake clock the drill provides.
2. For each bug, give an answer in three parts: **the line**, **what happens at runtime**, **the fix**. Press **Check my answer**.
3. A right line shows the answer key next to what you wrote. A wrong line gets feedback and one nudge (the kind of bug and the function it is in). A second wrong line shows the answer and counts it as missed.
4. Fix the code and press **Check my fix**. The hidden test fails on the file as shipped and passes when every bug is fixed.
5. Long files end with the interview's closing question: say what the file is for and name two improvements, then open the wrap-up notes to compare.

Only your line number is checked against the key. Your explanation is read by a few plain rules, not understood: they flag hedging phrases, answers over about 80 words, a missing runtime effect, and saying "it raises" where the key says it does not (or the other way round). You compare the rest with the key yourself and mark whether it matched.

Files of 50 lines and more do not say how many bugs they hold until you ask. The score bar counts bugs found on the first try, after a nudge and missed, lists the bug kinds you miss most, and "Mixed" leans towards those. Progress is kept in this browser's localStorage under `python-bug-drills.standalone.v1`; **Reset progress** clears it.

## What is in the bank

| Topic | Small | Medium | Long |
| --- | --- | --- | --- |
| Loops and pagination | 4 | 2 | 2 |
| Batching | 4 | 2 | 2 |
| HTTP requests and APIs | 4 | 2 | 2 |
| Web crawler | 4 | 2 | 2 |
| Dictionaries and JSON | 4 | 2 | 2 |
| Types and None | 4 | 2 | 2 |
| Functions and their contracts | 4 | 2 | 2 |
| Error handling | 4 | 2 | 2 |
| Retries, limits and caching | 3 | 1 | 1 |
| Parsing messy text and CSV | 3 | 1 | 1 |
| Shared mutable state | 3 | 1 | 1 |
| Loops, scope and closures | 3 | 1 | 1 |
| Boundaries and off-by-one | 3 | 1 | 1 |
| Numbers, rounding and money | 3 | 1 | 1 |
| Dates and times | 3 | 1 | 1 |
| Business rules and specs | 3 | 1 | 1 |
| Mock interview (mixed) | | | 3 |

`RESEARCH.md` lists the interview write-ups the topics and bug kinds were taken from.

## Files

| File | What it is |
| --- | --- |
| `index.html` | The whole app: page, styles and script. No build step. |
| `drills.js` | The drill bank, generated from `drills/*.txt`. It holds the answers and the hidden tests, so do not read it if you want an honest score. |
| `harness.js` | The Python that runs a drill in the browser, generated from `tools/harness.py`. |
| `py-libs.js` | Third-party Python libraries as source text (requests, urllib3, idna, certifi, charset-normalizer, python-dateutil, six, attrs, tenacity, more-itertools, typing-extensions), written into the in-browser Python at start-up. Their licences are in the `*.dist-info` entries inside. |
| `drills/*.txt` | One source file per drill. |
| `tools/verify.py` | Checks every drill and writes `drills.js` and `harness.js`. |
| `tools/runvariant.py` | Runs one drill with only some of its bugs present. |
| `tools/bundle_libs.py` | Rebuilds `py-libs.js` from pinned PyPI wheels. |

## Add or change a drill

Copy a file in `drills/`, edit it, then run:

```
pip install requests        # once; only the HTTP drills need it
python3 tools/verify.py
```

`verify.py` runs each drill through the same harness the page uses and refuses to write `drills.js` unless, for every drill, the hidden tests fail on the code as written, pass with every fix applied, catch each bug on its own, and the demo block runs cleanly on the fixed code with output that differs from the buggy run. `python3 tools/verify.py name -v -b` shows one drill's demo output and, for each bug, what the tests report when only that bug is present: read that against your `runtime:` text.

A drill file has these sections, in this order:

```
===META===
topic: pagination          one of the topic keys in index.html (TYPES), or mock_interview
level: drill               drill (10-20 code lines, 1 bug), file (50-80, 2-3) or long (200-400, 5-8)
try: get_page(2)           a console call to suggest
===TITLE===
Fetch every user
===TASK===
One sentence saying what the code should do. It is shown above the editor.
===SETUP===
Python that runs before the code: fake APIs, sample data, a fake clock, and a reset() function.
Fakes that are called in a loop should raise RuntimeError("... (infinite loop?)") after a few hundred calls.
===CODE===
The buggy file. It must end with an  if __name__ == "__main__":  block that prints something useful.
===HELPERS===
Plain text for the Helpers and data tab.
===TESTS===
def test_something():      each test_* function runs alone, on a fresh copy of setup and code, after reset()
    assert ...
===REVIEW===               required for long files: the wrap-up notes
purpose: What the file is for.
better: One improvement.   (two or more "better:" lines)
===BUG===
type: boundaries           optional for small drills; it defaults to the topic
summary: one line naming the bug
runtime: what happens when the code runs, with real values, and whether anything is raised
explain: why, and what the fix is
---find---
the buggy line or lines, copied exactly; they must appear once in the code
---replace---
the fixed line or lines
===END===
```

Things the in-browser Python cannot do, so drills must not need them: threads, `asyncio.run`, `zoneinfo` (use `timezone(timedelta(hours=...))`), real waiting (`time.sleep` returns at once: give the drill a fake clock) and real network access (`requests` only reaches a handler registered with `mockhttp.serve(handler)` in the setup section). Each run and each test is stopped after 2.5 seconds.

## Running without the CDN

The page looks for a `py/` folder beside `index.html` before it asks the CDN. Unpack a Pyodide 0.27.7 release there (`pyodide.js`, `pyodide.asm.js`, `pyodide.asm.wasm`, `python_stdlib.zip`, `pyodide-lock.json`) and Python loads from your own files. The folder adds about 15 MB.

## Credits

Python in the browser is [Pyodide](https://pyodide.org) (MPL-2.0). The editor is [CodeMirror 5](https://codemirror.net/5/) (MIT). The bundled Python libraries keep their own licences, as noted above. This repository has no licence file yet: add one before inviting other people to reuse the drills.
