"""Check every drill in drills/ and write the files the page loads: drills.js and harness.js.

Each drill is run through tools/harness.py, the same Python the page runs in the browser. A drill is accepted when the
hidden tests fail on the code as written, pass once every replacement is applied, catch each bug on its own, and the
demo block runs cleanly on the fixed code and prints something different from the buggy code.

Usage: python3 tools/verify.py [name-filter] [-v] [-b] [-q] [-f]
  name-filter  only report drills whose file name contains this text (all drills are still written)
  -v           also print the end of the demo output, buggy and fixed
  -b           for each bug, print its runtime text next to what the tests report with only that bug present
  -q           print failures and the summary only
  -f           ignore the cache and check everything again
Needs Python 3.10 or newer, and "pip install requests" for the drills that make HTTP calls.
"""
import glob, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DRILLS = os.path.join(ROOT, "drills")
LEVELS = {"drill": ((10, 20), (1, 1)), "file": ((50, 80), (2, 3)), "long": ((200, 400), (5, 8))}
BUG_TYPES = ["pagination", "dicts_json", "types", "api_calls", "docstring_contract", "error_handling", "web_crawler", "batching",
             "mutable_state", "loops_scope", "boundaries", "numbers_money", "dates_times", "retries_limits", "parsing", "business_rules"]
TOPICS = BUG_TYPES + ["mock_interview"]  # mock_interview is a kind of file (mixed bug types), never a bug type
CACHE = os.path.join(HERE, ".verify_cache.json")

harness = open(os.path.join(HERE, "harness.py"), encoding="utf-8").read()
H = {"__name__": "__main__"}
exec(compile(harness, "_drill_harness.py", "exec"), H)
job = lambda payload: json.loads(H["job"](json.dumps(payload)))

rstrip = lambda lines: [l.rstrip() for l in lines]
def clean(lines):
    a = rstrip(lines)
    while a and not a[0].strip(): a.pop(0)
    while a and not a[-1].strip(): a.pop()
    return "\n".join(a)

def parse(text):
    secs, cur = [], None
    for raw in text.replace("\r\n", "\n").split("\n"):
        m = re.match(r"^={3,}\s*([A-Za-z_]+)\s*={3,}\s*$", raw)
        if m:
            cur = (m.group(1).upper(), []); secs.append(cur)
        elif cur:
            cur[1].append(raw)
    d = {"bugs": []}
    for name, lines in secs:
        if name == "META":
            for l in lines:
                m = re.match(r"^\s*(\w+)\s*:\s*(.*)$", l)
                if m: d[m.group(1).lower()] = m.group(2).strip()
        elif name in ("TITLE", "TASK"):
            d[name.lower()] = " ".join(" ".join(lines).split())
        elif name in ("SETUP", "CODE", "HELPERS", "TESTS"):
            d[name.lower()] = clean(lines)
        elif name == "REVIEW":
            d["better"] = []
            for l in lines:
                m = re.match(r"^\s*(purpose|better)\s*:\s*(.*)$", l, re.I)
                if m and m.group(1).lower() == "purpose": d["purpose"] = m.group(2).strip()
                elif m: d["better"].append(m.group(2).strip())
                elif l.strip() and d.get("purpose") and not d["better"]: d["purpose"] += " " + l.strip()
                elif l.strip() and d["better"]: d["better"][-1] += " " + l.strip()
        elif name == "BUG":
            b, mode, key, f, r = {}, "head", None, [], []
            for raw in lines:
                if re.match(r"^\s*-{3,}\s*find\s*-{3,}\s*$", raw, re.I): mode = "find"; continue
                if re.match(r"^\s*-{3,}\s*replace\s*-{3,}\s*$", raw, re.I): mode = "replace"; continue
                if mode == "find": f.append(raw)
                elif mode == "replace": r.append(raw)
                else:
                    m = re.match(r"^\s*(type|summary|runtime|explain)\s*:\s*(.*)$", raw, re.I)
                    if m: key = m.group(1).lower(); b[key] = m.group(2).strip()
                    elif key and raw.strip(): b[key] += " " + raw.strip()
            b["find"], b["replace"] = clean(f), clean(r)
            d["bugs"].append(b)
    return d

def locate(code, find):
    C, F = rstrip(code.split("\n")), rstrip(find.split("\n"))
    hits = [i for i in range(len(C) - len(F) + 1) if C[i:i + len(F)] == F]
    return hits

def apply(code, bugs, skip=-1):
    C = code.split("\n")
    edits = sorted(((locate(code, b["find"])[0], b) for i, b in enumerate(bugs) if i != skip), key=lambda e: -e[0])
    for at, b in edits:
        C[at:at + len(b["find"].split("\n"))] = b["replace"].split("\n") if b["replace"] else []
    return "\n".join(C)

def check(name, d):
    bad, warn = [], []
    for k in ("topic", "level", "title", "task", "setup", "code", "helpers", "tests"):
        if not d.get(k): bad.append("missing " + k)
    if bad: return bad, warn
    if d["topic"] not in TOPICS: bad.append("unknown topic " + d["topic"])
    if d["level"] not in LEVELS: return bad + ["unknown level"], warn
    (lo, hi), (blo, bhi) = LEVELS[d["level"]]
    n = len(d["code"].split("\n"))
    d["_lines"] = n
    if not lo <= n <= hi: bad.append("CODE has %d lines, needs %d-%d" % (n, lo, hi))
    if not blo <= len(d["bugs"]) <= bhi: bad.append("%d bugs, needs %d-%d" % (len(d["bugs"]), blo, bhi))
    if not re.search(r'^if __name__ == "__main__":', d["code"], re.M): bad.append("no demo block")
    if d["level"] == "long" and not (d.get("purpose") and len(d.get("better", [])) >= 2): bad.append("long files need a REVIEW block: purpose and at least two better lines")
    if d["topic"] == "mock_interview" and d["level"] != "long": bad.append("mock_interview files are long only")
    if d["topic"] == "mock_interview" and not all(b.get("type") for b in d["bugs"]): bad.append("every bug in a mock_interview file needs its own type")
    for i, l in enumerate(d["code"].split("\n")):
        m = re.search(r"(^|\s)#(.*)$", l)
        if m and re.search(r"\b(bug|fixme|todo|hack|xxx|wrong|incorrect|broken|oops|off[- ]by[- ]one)\b", m.group(2), re.I): bad.append("hint comment on line %d" % (i + 1))
    spans = []
    for i, b in enumerate(d["bugs"]):
        b.setdefault("type", d["topic"])
        if b["type"] not in BUG_TYPES: bad.append("bug %d: unknown type %s" % (i + 1, b["type"]))
        for k in ("summary", "runtime", "explain"):
            if not b.get(k): bad.append("bug %d: missing %s" % (i + 1, k))
        hits = locate(d["code"], b["find"])
        if len(hits) != 1: bad.append("bug %d: find matches %d times" % (i + 1, len(hits))); continue
        if b["find"] == b["replace"]: bad.append("bug %d: find == replace" % (i + 1))
        b["line"] = hits[0] + 1
        spans.append((hits[0], hits[0] + len(b["find"].split("\n")) - 1, i + 1))
    spans.sort()
    for a, b in zip(spans, spans[1:]):
        if b[0] <= a[1]: bad.append("bugs %d and %d overlap" % (a[2], b[2]))
    if bad: return bad, warn
    if d["level"] != "drill" and d["topic"] != "mock_interview" and sum(1 for b in d["bugs"] if b["type"] == d["topic"]) * 2 < len(d["bugs"]): bad.append("fewer than half the bugs are of the drill's topic")
    fixed = apply(d["code"], d["bugs"])
    variants = [{"id": "buggy", "code": d["code"], "run": True}, {"id": "fixed", "code": fixed, "run": True}]
    variants += [{"id": "only%d" % i, "code": apply(d["code"], d["bugs"], i)} for i in range(len(d["bugs"]))]
    v = job({"kind": "verify", "setup": d["setup"], "tests": d["tests"], "variants": variants})["variants"]
    A, B = v["buggy"], v["fixed"]
    fails = lambda r: "; ".join("%s: %s" % (x["name"], x.get("message")) for x in r["results"] if not x["ok"])
    if A["load_error"]: bad.append("buggy code does not load (%s): %s" % (A["load_error"]["phase"], A["load_error"]["error"][-400:]))
    elif not A["total"]: bad.append("no tests")
    elif A["passed"] == A["total"]: bad.append("tests pass on the buggy code")
    if not bad:
        if B["load_error"]: bad.append("fixed code does not load: " + B["load_error"]["error"][-400:])
        elif B["passed"] != B["total"]: bad.append("tests fail on the fixed code: " + fails(B)[:600])
        if B["run"]["error"]: bad.append("demo raises on the fixed code: " + B["run"]["error"][-400:])
        if not A["run"]["error"] and A["run"]["stdout"] == B["run"]["stdout"]: bad.append("demo prints the same with and without the bugs")
        for i, b in enumerate(d["bugs"]):
            r = v["only%d" % i]
            if r["load_error"]: bad.append("bug %d alone: code does not load" % (i + 1))
            elif r["passed"] == r["total"]: bad.append("bug %d (line %d) is not caught on its own" % (i + 1, b["line"]))
            else:
                b["_caught"] = [x["name"] for x in r["results"] if not x["ok"]]
                b["_alone"] = ["%s: %s" % (x["name"], (x.get("message") or "")[:230]) for x in r["results"] if not x["ok"]][:2]
        d["_buggy_out"] = (A["run"]["stdout"] + (A["run"]["error"] or "")).strip()[-300:]
        d["_fixed_out"] = B["run"]["stdout"].strip()[-300:]
        d["_tests"] = "%d/%d fail on bug" % (A["total"] - A["passed"], A["total"])
    return bad, warn

stamp = hashlib.sha256((harness + open(os.path.abspath(__file__)).read()).encode()).hexdigest()
try:
    cache = json.load(open(CACHE))
    if cache.get("stamp") != stamp: cache = {"stamp": stamp, "files": {}}
except Exception:
    cache = {"stamp": stamp, "files": {}}
def checked(name, text):
    """check() with a cache keyed by the file's text: returns (bad, warn, d)."""
    key = hashlib.sha256(text.encode()).hexdigest()
    hit = cache["files"].get(name)
    if hit and hit["key"] == key and "-f" not in sys.argv:
        return [], [], hit["d"]
    d = parse(text)
    bad, warn = check(name, d)
    if not bad: cache["files"][name] = {"key": key, "d": d}
    else: cache["files"].pop(name, None)
    return bad, warn, d

only = sys.argv[1] if len(sys.argv) > 1 else ""
quiet = "-q" in sys.argv
library, failed = [], 0
for path in sorted(glob.glob(os.path.join(DRILLS, "*.txt"))):
    name = os.path.basename(path)[:-4]
    bad, warn, d = checked(name, open(path, encoding="utf-8").read())
    if only and only not in name and not only.startswith("-"):
        if not bad: library.append((name, d))
        continue
    if bad:
        failed += 1
        print("FAIL %-32s" % name + "\n     " + "\n     ".join(bad))
    else:
        library.append((name, d))
        if not quiet:
            print("ok   %-32s %3d lines, %d bug(s) on lines %s, %s" % (name, d["_lines"], len(d["bugs"]), [b["line"] for b in d["bugs"]], d["_tests"]))
            if "-v" in sys.argv: print("     buggy: %r\n     fixed: %r" % (d["_buggy_out"], d["_fixed_out"]))
            if "-b" in sys.argv:  # what the tests report with each bug present on its own, next to what its runtime text claims
                for i, bug in enumerate(d["bugs"]):
                    print("     bug %d (line %d) %s\n        says: %s" % (i + 1, bug["line"], bug["summary"], bug["runtime"][:330]))
                    for line in bug.get("_alone", []): print("        test: " + line)
rows = []
for name, d in library:
    rows.append({"id": name, "topic": d["topic"], "level": d["level"], "title": d["title"], "task": d["task"], "tryThis": d.get("try", ""),
                 "setup": d["setup"], "code": d["code"], "helpers": d["helpers"], "tests": d["tests"],
                 "bugs": [{k: b[k] for k in ("type", "summary", "runtime", "explain", "find", "replace")} for b in d["bugs"]]})
    if d.get("purpose"): rows[-1].update({"purpose": d["purpose"], "better": d.get("better", [])})
order = {t: i for i, t in enumerate(TOPICS)}
rows.sort(key=lambda r: (["drill", "file", "long"].index(r["level"]), order[r["topic"]], r["id"]))
def script_safe(text):
    """JSON that can sit inside a <script> file: no "</script" and no line separators that old browsers reject."""
    return text.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")

if failed:
    print("\ndrills.js was not written: fix the %d failing drill(s) first." % failed)
else:
    with open(os.path.join(ROOT, "drills.js"), "w", encoding="utf-8") as f:
        f.write("// Generated by tools/verify.py from drills/*.txt. Do not edit by hand.\nwindow.DRILLS = [\n"
                + ",\n".join(script_safe(json.dumps(r, ensure_ascii=False)) for r in rows) + "\n];\n")
    with open(os.path.join(ROOT, "harness.js"), "w", encoding="utf-8") as f:
        f.write("// Generated by tools/verify.py from tools/harness.py. Do not edit by hand.\nwindow.HARNESS_PY = "
                + script_safe(json.dumps(harness, ensure_ascii=False)) + ";\n")
have = {}
for r in rows: have.setdefault(r["level"], []).append(r["topic"])
print("\n%d drills in the library, %d failed. " % (len(rows), failed) + "; ".join("%s: %d" % (k, len(v)) for k, v in have.items()))
json.dump(cache, open(CACHE, "w"))
for lv in ("drill", "file", "long"):
    miss = [t for t in BUG_TYPES if t not in have.get(lv, [])]
    if miss: print("  no %s yet for: %s" % (lv, ", ".join(miss)))
