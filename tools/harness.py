"""The Python side of the page: it runs a drill's setup cell, the code in the editor and the hidden tests.

index.html loads this text (through harness.js) into Pyodide, and tools/verify.py runs the very same file in ordinary
Python, so a drill behaves the same way in both places. Do not import this as a module: it is executed as one block.

job(payload) takes a JSON string and returns one. The kinds are:
  run     the setup cell, then the code with its demo block      -> stdout, error, line
  check   the setup cell, the code, then each hidden test alone  -> results per test
  verify  check (and optionally run) for several variants of the code, used when drills are verified
  eval    the setup cell, the code, then one console expression  -> value, stdout, error
Every step is stopped after 2.5 seconds, time.sleep() does nothing, and the requests library only reaches the fake
server a drill registers with mockhttp.serve(handler).
"""
import sys, io, json, time, traceback, linecache, ast, contextlib, types, http, pprint, importlib.abc, importlib.util
from urllib.parse import urlsplit, parse_qs

HFILE = "_drill_harness.py"
STEP_S = 2.5
time.sleep = lambda *a, **k: None


class DrillTimeout(BaseException):
    pass


class Cap(io.TextIOBase):
    def __init__(self, limit=20000):
        self.parts = []
        self.size = 0
        self.limit = limit
        self.truncated = False

    def writable(self):
        return True

    def write(self, s):
        s = str(s)
        room = self.limit - self.size
        if room > 0:
            piece = s[:room]
            self.parts.append(piece)
            self.size += len(piece)
        if len(s) > max(room, 0):
            self.truncated = True
        return len(s)

    def getvalue(self):
        return "".join(self.parts)


def tracer(seconds):
    deadline = time.monotonic() + seconds
    n = 0

    def tr(frame, event, arg):
        nonlocal n
        n += 1
        if n % 300 == 0 and time.monotonic() > deadline:
            raise DrillTimeout("stopped after %gs: the code never finished (infinite loop?)" % seconds)
        return tr

    return tr


def guarded(fn, seconds=STEP_S):
    sys.settrace(tracer(seconds))
    try:
        return fn()
    finally:
        sys.settrace(None)


def fmt(exc):
    te = traceback.TracebackException.from_exception(exc)
    todo, seen = [te], set()
    while todo:
        t = todo.pop()
        if t is None or id(t) in seen:
            continue
        seen.add(id(t))
        t.stack[:] = [f for f in t.stack if f.filename != HFILE]
        todo.append(t.__cause__)
        todo.append(t.__context__)
    return "".join(te.format())


def where(exc, filename="drill.py"):
    if isinstance(exc, SyntaxError) and exc.filename == filename:
        return exc.lineno
    line = None
    for f in traceback.extract_tb(exc.__traceback__):
        if f.filename == filename:
            line = f.lineno
    return line


def run_src(src, filename, ns, show=False):
    if show:
        linecache.cache[filename] = (len(src), None, src.splitlines(True), filename)
    try:
        code = compile(src, filename, "exec")
        guarded(lambda: exec(code, ns))
    except BaseException as exc:
        return exc
    return None


def quiet():
    sink = Cap(2000)
    stack = contextlib.ExitStack()
    stack.enter_context(contextlib.redirect_stdout(sink))
    stack.enter_context(contextlib.redirect_stderr(sink))
    return stack


def job_run(j, beat):
    t0 = time.perf_counter()
    ns = {"__name__": "__main__"}
    http_reset()
    beat()
    with quiet():
        exc = run_src(j["setup"], "<setup>", ns)
    if exc is not None:
        return {"stdout": "", "truncated": False, "error": fmt(exc), "phase": "setup",
                "timeout": isinstance(exc, DrillTimeout), "line": None, "ms": round((time.perf_counter() - t0) * 1000)}
    beat()
    out = Cap()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        exc = run_src(j["code"], "drill.py", ns, show=True)
    return {"stdout": out.getvalue(), "truncated": out.truncated,
            "error": fmt(exc) if exc is not None else None,
            "phase": "code" if exc is not None else None,
            "timeout": isinstance(exc, DrillTimeout),
            "line": where(exc) if exc is not None else None,
            "ms": round((time.perf_counter() - t0) * 1000)}


def test_names(src):
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    return [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]


def fresh(j, beat):
    ns = {"__name__": "drill"}
    http_reset()
    with quiet():
        beat()
        exc = run_src(j["setup"], "<setup>", ns)
        if exc is not None:
            return ns, {"phase": "setup", "error": fmt(exc), "line": None}
        beat()
        exc = run_src(j["code"], "drill.py", ns, show=True)
        if exc is not None:
            return ns, {"phase": "code", "error": fmt(exc), "line": where(exc)}
    return ns, None


def failure(exc, tests_src):
    if isinstance(exc, DrillTimeout):
        return {"kind": "timeout", "message": str(exc), "line": where(exc)}
    if isinstance(exc, AssertionError):
        msg = str(exc).strip()
        if not msg:
            lines = tests_src.splitlines()
            for f in traceback.extract_tb(exc.__traceback__):
                if f.filename == "<tests>" and 0 < f.lineno <= len(lines):
                    msg = lines[f.lineno - 1].strip()
        return {"kind": "assert", "message": msg or "assertion failed", "line": None}
    return {"kind": "error", "message": "%s: %s" % (type(exc).__name__, exc), "line": where(exc)}


def job_check(j, beat):
    tests = j["tests"]
    names = test_names(tests)
    if names is None:
        return {"load_error": {"phase": "tests", "error": "The hidden test has a syntax error.", "line": None},
                "results": [], "passed": 0, "total": 0}
    ns, err = fresh(j, beat)
    if err is not None:
        return {"load_error": err, "results": [], "passed": 0, "total": len(names)}
    results = []
    todo = names or [None]
    for i, name in enumerate(todo):
        label = name or "hidden test"
        if i:
            ns, err = fresh(j, beat)
            if err is not None:
                results.append({"name": label, "ok": False, "kind": "error", "message": "the code failed to load", "line": err.get("line")})
                continue
        beat()
        with quiet():
            exc = run_src(tests, "<tests>", ns)
            if exc is None and name is not None:
                try:
                    reset = ns.get("reset")
                    if callable(reset):
                        reset()
                    guarded(ns[name])
                except BaseException as e:
                    exc = e
        if exc is None:
            results.append({"name": label, "ok": True})
        else:
            item = {"name": label, "ok": False}
            item.update(failure(exc, tests))
            results.append(item)
    return {"load_error": None, "results": results,
            "passed": sum(1 for r in results if r["ok"]), "total": len(results)}


def job_verify(j, beat):
    out = {}
    for v in j["variants"]:
        sub = {"setup": j["setup"], "code": v["code"], "tests": j["tests"]}
        r = job_check(sub, beat)
        if v.get("run"):
            r["run"] = job_run(sub, beat)
        out[v["id"]] = r
    return {"variants": out}


def job_eval(j, beat):
    """The console line: load setup and code afresh (no demo block), then evaluate one expression or statement."""
    t0 = time.perf_counter()
    ns, err = fresh(j, beat)
    if err is not None:
        return {"load_error": err, "stdout": "", "truncated": False, "value": None, "error": None, "ms": 0}
    src = j["expr"]
    linecache.cache["<console>"] = (len(src), None, src.splitlines(True), "<console>")
    out = Cap()
    box = {"value": None}

    def work():
        try:
            code = compile(src, "<console>", "eval")
        except SyntaxError:
            exec(compile(src, "<console>", "exec"), ns)
            return
        result = eval(code, ns)
        if result is not None:
            text = pprint.pformat(result, width=100, compact=True)
            box["value"] = text if len(text) <= 6000 else text[:6000] + " ...[cut]"

    exc = None
    beat()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            guarded(work)
        except BaseException as e:
            exc = e
    return {"load_error": None, "stdout": out.getvalue(), "truncated": out.truncated, "value": box["value"],
            "error": fmt(exc) if exc is not None else None, "ms": round((time.perf_counter() - t0) * 1000)}


# ---- mockhttp: a fake server behind the real requests library, so code can make HTTP calls with no network ----
HTTP = {"handler": None, "calls": []}


def http_reset():
    HTTP["handler"] = None
    HTTP["calls"].clear()


class HttpRequest:
    """One request as the fake server sees it."""

    def __init__(self, prepared):
        parts = urlsplit(prepared.url or "")
        self.method = (prepared.method or "GET").upper()
        self.url = prepared.url
        self.path = parts.path or "/"
        self.query_lists = parse_qs(parts.query, keep_blank_values=True)
        self.query = {k: v[-1] for k, v in self.query_lists.items()}
        self.headers = prepared.headers
        body = prepared.body
        if isinstance(body, bytes):
            body = body.decode("utf-8", "replace")
        self.body = body if isinstance(body, str) else ""
        kind = str(prepared.headers.get("Content-Type") or "").lower()
        self.json = None
        self.form = None
        if self.body and "json" in kind:
            try:
                self.json = json.loads(self.body)
            except ValueError:
                pass
        elif self.body and "x-www-form-urlencoded" in kind:
            self.form = {k: v[-1] for k, v in parse_qs(self.body, keep_blank_values=True).items()}

    def __repr__(self):
        return "<Request %s %s>" % (self.method, self.url)


def http_send(adapter, request, stream=False, timeout=None, verify=True, cert=None, proxies=None):
    import requests
    seen = HttpRequest(request)
    HTTP["calls"].append(seen)
    if len(HTTP["calls"]) > 300:
        raise RuntimeError("more than 300 HTTP requests in one run (infinite loop?)")
    handler = HTTP["handler"]
    if handler is None:
        raise requests.exceptions.ConnectionError(
            "No network here. requests only reaches a fake server registered with mockhttp.serve(handler), and this file has none.",
            request=request)
    result = handler(seen)
    shape = "a mockhttp handler returns a body (dict, list or str), a status int, (status, body) or (status, body, headers)"
    status, payload, headers = 200, result, {}
    if isinstance(result, bool):
        raise TypeError(shape)
    if isinstance(result, int):
        status, payload = result, None
    elif isinstance(result, tuple):
        if not result or isinstance(result[0], bool) or not isinstance(result[0], int):
            raise TypeError(shape)
        status = result[0]
        payload = result[1] if len(result) > 1 else None
        headers = dict(result[2]) if len(result) > 2 and result[2] else {}
    resp = requests.Response()
    resp.status_code = status
    try:
        resp.reason = http.HTTPStatus(status).phrase
    except ValueError:
        resp.reason = ""
    if isinstance(payload, (dict, list)):
        body = json.dumps(payload).encode("utf-8")
        headers.setdefault("Content-Type", "application/json")
    elif isinstance(payload, bytes):
        body = payload
    elif payload is None:
        body = b""
    else:
        body = str(payload).encode("utf-8")
        headers.setdefault("Content-Type", "text/plain; charset=utf-8")
    resp._content = body
    resp._content_consumed = True
    resp.headers = requests.structures.CaseInsensitiveDict(headers)
    resp.encoding = "utf-8"
    resp.url = request.url
    resp.request = request
    return resp


def http_serve(handler):
    if handler is not None and not callable(handler):
        raise TypeError("mockhttp.serve() takes a function: handler(request) -> response")
    HTTP["handler"] = handler


mockhttp = types.ModuleType("mockhttp", "A fake HTTP server for the requests library: mockhttp.serve(handler), mockhttp.calls, mockhttp.reset().")
mockhttp.serve = http_serve
mockhttp.calls = HTTP["calls"]
mockhttp.reset = HTTP["calls"].clear
mockhttp.Request = HttpRequest
sys.modules["mockhttp"] = mockhttp


class PatchRequests(importlib.abc.MetaPathFinder):
    """When requests.adapters is first imported, send every request to the fake server instead of the network."""
    busy = False

    def find_spec(self, name, path, target=None):
        if name != "requests.adapters" or PatchRequests.busy:
            return None
        PatchRequests.busy = True
        try:
            spec = importlib.util.find_spec(name)
        finally:
            PatchRequests.busy = False
        if spec is None or spec.loader is None:
            return None
        load = spec.loader.exec_module

        def exec_module(module):
            load(module)
            module.HTTPAdapter.send = http_send

        spec.loader.exec_module = exec_module
        return spec


sys.meta_path.insert(0, PatchRequests())


def job(payload, beat=None):
    j = json.loads(payload)

    def b():
        if beat is not None:
            try:
                beat()
            except Exception:
                pass

    kinds = {"run": job_run, "check": job_check, "verify": job_verify, "eval": job_eval}
    return json.dumps(kinds[j["kind"]](j, b))
