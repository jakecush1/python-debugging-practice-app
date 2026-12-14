"""Run one drill with only some of its bugs present, to see what really happens at runtime.

Usage: python3 tools/runvariant.py <drill-name> <bugs to keep> '<python statements to run after the code>'
  bugs to keep   numbers in file order, 1-based: 3, or 2,5, or none (fully fixed), or all (as shipped)
Example: python3 tools/runvariant.py pagination-drill none 'print(len(fetch_all_users()))'
The demo block does not run; reset() is called before your statements.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "verify.py"), encoding="utf-8").read()
G = {"__name__": "verify_parts", "__file__": os.path.join(HERE, "verify.py")}
exec(src[:src.index("def check(name, d):")], G)  # the parser and the harness, without checking anything
if len(sys.argv) != 4:
    sys.exit(__doc__)
name, keep, stmt = sys.argv[1], sys.argv[2], sys.argv[3]
d = G["parse"](open(os.path.join(G["DRILLS"], name + ".txt"), encoding="utf-8").read())
n = len(d["bugs"])
kept = set(range(n)) if keep == "all" else set() if keep == "none" else {int(k) - 1 for k in keep.split(",")}
code = d["code"]
edits = sorted(((G["locate"](code, b["find"])[0], b) for i, b in enumerate(d["bugs"]) if i not in kept), key=lambda e: -e[0])
C = code.split("\n")
for at, b in edits:
    C[at:at + len(b["find"].split("\n"))] = b["replace"].split("\n") if b["replace"] else []
ns = {"__name__": "drill"}
exec(compile(d["setup"], "<setup>", "exec"), ns)
exec(compile("\n".join(C), "drill.py", "exec"), ns)
if callable(ns.get("reset")):
    ns["reset"]()
exec(stmt, ns)
