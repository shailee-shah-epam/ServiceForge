#!/usr/bin/env python3
"""python3 pipeline/reverse-engineering-modernization/tools/apimap.py
Deterministic first pass of the API contract: Spring endpoints (backend/) vs Angular HttpClient calls (frontend/).
Writes reverse-engineering/raw/api-contract-raw.md and raw/api-contract.json. Regex based: evidence tier regex-fallback."""
import re
from _common import *

WS = " \t\r\n"
VERB = {"Get": "GET", "Post": "POST", "Put": "PUT", "Delete": "DELETE", "Patch": "PATCH"}

def paren(t, i, quotes='"'):
    """t[i] == '(' -> (inner text, index after the matching ')'). Ignores parens inside string literals."""
    depth, q, j = 0, None, i
    while j < len(t):
        c = t[j]
        if q:
            if c == "\\": j += 1
            elif c == q: q = None
        elif c in quotes: q = c
        elif c == "(": depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0: return t[i + 1:j], j + 1
        j += 1
    return t[i + 1:], len(t)

def skip_ws(t, i):
    while i < len(t) and t[i] in WS: i += 1
    return i

def lineno(t, pos): return t.count("\n", 0, pos) + 1
def esc(s): return str(s).replace("|", "\\|").replace("\n", " ")

def path_of(args):
    m = re.search(r'\b(?:value|path)\s*=\s*\{?\s*"([^"]*)"', args)
    if m: return m.group(1)
    m = re.match(r'\s*\{?\s*"([^"]*)"', args)
    return m.group(1) if m else ""

def join(*parts):
    segs = [p.strip().strip("/") for p in parts if p and p.strip().strip("/")]
    return "/" + "/".join(segs)

def key(p):
    p = re.sub(r"\{[^}]*\}", "{}", p.split("?")[0])
    p = re.sub(r"/+", "/", p)
    return p.rstrip("/") or "/"

def skip_annotations(s):
    i = 0
    while True:
        mm = re.match(r"\s*@\w+(?:\.\w+)*", s[i:])
        if not mm: return s[i:]
        i += mm.end()
        j = skip_ws(s, i)
        if j < len(s) and s[j] == "(":
            i = paren(s, j)[1]

# ---------------- backend (Spring) ----------------
def backend(relp, t):
    if not re.search(r"@(?:Rest)?Controller\b", t): return []
    cm = re.search(r"^[ \t]*(?:(?:public|final|abstract)\s+)*class\s+(\w+)", t, re.M)
    if not cm: return []
    cls, cstart = cm.group(1), cm.start()
    am = re.search(r"@(PreAuthorize|Secured|RolesAllowed)\s*\(([^)]*)\)", t[:cstart])
    cauth = f"(class) {am.group(1)}({am.group(2).strip()})" if am else ""
    prefix, out = "", []
    for m in re.finditer(r"@(Get|Post|Put|Delete|Patch|Request)Mapping\b", t):
        kind = m.group(1)
        k = skip_ws(t, m.end())
        args, end = paren(t, k) if k < len(t) and t[k] == "(" else ("", m.end())
        if m.start() < cstart:
            if kind == "Request": prefix = path_of(args)
            continue
        if kind == "Request":
            vm = re.findall(r"RequestMethod\.(\w+)", args)
            verb = "/".join(vm) if vm else "ANY"
        else:
            verb = VERB[kind]
        chunk = t[end:end + 2500]
        rest = skip_annotations(chunk)
        npos = end + (len(chunk) - len(rest))
        sm = re.match(r"\s*(?:(?:public|protected|private|static|final|synchronized)\s+)*([\w.<>\[\],? ]+?)\s+(\w+)\s*\(", rest)
        ret, name, params = "?", "?", ""
        if sm:
            ret, name = sm.group(1).strip(), sm.group(2)
            params = paren(rest, sm.end() - 1)[0]
        seg = t[max(t.rfind("}", 0, m.start()), t.rfind(";", 0, m.start()), cstart):npos]
        au = re.search(r"@(PreAuthorize|Secured|RolesAllowed)\s*\(([^)]*)\)", seg)
        auth = f"{au.group(1)}({au.group(2).strip()})" if au else (cauth or "none found on controller/method")
        bm = re.search(r"@RequestBody\s+(?:@\w+(?:\([^)]*\))?\s+)*(?:final\s+)?([\w.]+(?:<[^()]*?>)?(?:\[\])?)\s+\w+", params)
        pv = re.findall(r"@(PathVariable|RequestParam)\b(?:\([^)]*\))?\s+(?:final\s+)?[\w.<>\[\],?]+\s+(\w+)", params)
        out.append({"verb": verb, "path": join(prefix, path_of(args)), "file": relp, "line": lineno(t, m.start()),
                    "class": cls, "method": name, "request": bm.group(1) if bm else "", "response": ret,
                    "params": ", ".join(f"{a}:{b}" for a, b in pv), "auth": auth})
    return out

# ---------------- frontend (Angular) ----------------
def split_top(s, sep):
    parts, buf, depth, q, i = [], "", 0, None, 0
    while i < len(s):
        c = s[i]
        if q:
            buf += c
            if c == "\\" and i + 1 < len(s): buf += s[i + 1]; i += 1
            elif c == q: q = None
        elif c in "'\"`": q = c; buf += c
        elif c in "([{": depth += 1; buf += c
        elif c in ")]}": depth -= 1; buf += c
        elif c == sep and depth == 0: parts.append(buf); buf = ""
        else: buf += c
        i += 1
    parts.append(buf)
    return parts

def ident(expr, consts):
    name = re.sub(r"^(this\.|environment\.)+", "", expr.strip())
    return consts.get(name, "{}") if re.fullmatch(r"[\w.]+", name) else "{}"

def url_value(expr, consts):
    expr = expr.strip()
    if expr.startswith("`"):
        return re.sub(r"\$\{([^}]*)\}", lambda m: ident(m.group(1), consts), expr.strip("`"))
    out = ""
    for part in split_top(expr, "+"):
        part = part.strip()
        if part[:1] in ("'", '"'): out += part[1:-1]
        elif part.startswith("`"): out += url_value(part, consts)
        else: out += ident(part, consts)
    return out

def norm_url(v):
    return re.sub(r"^https?://[^/]+", "", v.strip()).split("?")[0]

CALL = re.compile(r"\b(\w*[Hh]ttp\w*)\s*\.\s*(get|post|put|delete|patch|request)\s*(?:<([^()]*?)>)?\s*\(")

def frontend(relp, t, consts):
    local = dict(consts)
    for m in re.finditer(r"^[ \t]*(?:(?:private|public|protected|readonly|static)\s+)*(\w+)\s*(?::\s*string)?\s*=\s*(['\"])([^'\"\n$]*)\2", t, re.M):
        local[m.group(1)] = m.group(3)
    out = []
    for m in CALL.finditer(t):
        meth, gen = m.group(2), (m.group(3) or "").strip()
        args = paren(t, m.end() - 1, "'\"`")[0]
        a = [x.strip() for x in split_top(args, ",")]
        if meth == "request":
            if len(a) < 2: continue
            verb, ue, pay = a[0].strip("'\"`").upper(), a[1], (a[2] if len(a) > 2 else "")
        else:
            verb, ue = meth.upper(), (a[0] if a else "")
            pay = a[1] if len(a) > 1 and meth in ("post", "put", "patch") else ""
        if not ue: continue
        path = norm_url(url_value(ue, local))
        cls = [c.group(1) for c in re.finditer(r"\bclass\s+(\w+)", t[:m.start()])]
        out.append({"verb": verb, "expr": ue[:80], "path": path, "resolved": path.startswith("/"),
                    "file": relp, "line": lineno(t, m.start()), "class": cls[-1] if cls else "?",
                    "payload": pay[:60], "response": gen})
    return out

JAVA_X = [(r"@(?:Rest)?ControllerAdvice\b", "ControllerAdvice (error shape)"), (r"@ExceptionHandler\b", "ExceptionHandler"),
          (r"\bSecurityFilterChain\b", "SecurityFilterChain (auth rules)"), (r"@CrossOrigin\b", "CrossOrigin"),
          (r"\baddCorsMappings\b", "CORS config"), (r"@Enable(?:Web|Method)Security\b", "Security enabled")]
TS_X = [(r"\bHttpInterceptor\b", "HttpInterceptor"), (r"\bHTTP_INTERCEPTORS\b", "HTTP_INTERCEPTORS"),
        (r"\bwithInterceptors\b", "withInterceptors"), (r"\bcanActivate\b", "route guard (canActivate)")]

def cross_cutting(relp, t, pats, side):
    return [(side, label, f"{relp}:L{lineno(t, m.start())}") for rx, label in pats for m in [re.search(rx, t)] if m]

def table(head, rows):
    if not rows: return ["_none_", ""]
    return (["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] +
            ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows] + [""])

def main():
    files = sorted(walk_source())
    consts = {}
    for p in files:
        if re.match(r"environment.*\.ts$", p.name):
            for k, v in re.findall(r"(\w+)\s*:\s*['\"`]([^'\"`$]*)['\"`]", read_text(p)): consts.setdefault(k, v)
    be, fe, cross = [], [], []
    for p in files:
        relp = rel(p)
        if is_test_path(relp): continue
        t = read_text(p)
        if p.suffix == ".java":
            be += backend(relp, t); cross += cross_cutting(relp, t, JAVA_X, "spring")
        elif p.suffix == ".ts" and not p.name.endswith(".spec.ts"):
            fe += frontend(relp, t, consts); cross += cross_cutting(relp, t, TS_X, "angular")
        elif p.name.startswith("proxy.conf"):
            cross.append(("angular", "dev proxy config (can rewrite /api): read it", f"{relp}:L1"))
    for n, b in enumerate(sorted(be, key=lambda x: (x["file"], x["line"])), 1): b["id"] = f"BE-{n:03d}"
    for n, f in enumerate(sorted(fe, key=lambda x: (x["file"], x["line"])), 1): f["id"] = f"FE-{n:03d}"
    be.sort(key=lambda x: x["id"]); fe.sort(key=lambda x: x["id"])

    idx = {}
    for b in be:
        for v in (["ANY"] if b["verb"] == "ANY" else b["verb"].split("/")):
            idx.setdefault((v, key(b["path"])), []).append(b)
    def find(verb, k): return idx.get((verb, k), []) + idx.get(("ANY", k), [])
    used, possible, matched, fonly, amb = set(), {}, [], [], []
    for f in fe:
        if f["resolved"]:
            hit = find(f["verb"], key(f["path"]))
            if hit: used.update(b["id"] for b in hit); matched.append((f, hit[0]))
            else: fonly.append(f)
        else:
            rem = re.sub(r"^(\{\}/?)+", "", f["path"]); cands = []
            if rem:
                kk = key("/" + rem)
                cands = [b for b in be if (b["verb"] == "ANY" or f["verb"] in b["verb"].split("/")) and key(b["path"]).endswith(kk)]
            for b in cands: possible.setdefault(b["id"], []).append(f["id"])
            amb.append((f, cands))
    bonly = [b for b in be if b["id"] not in used]

    L = ["# API contract raw (deterministic, regex based)", "",
         "Evidence tier: regex-fallback. Spring annotations and Angular `http*.get/post/put/delete/patch/request` call sites; no type resolution.",
         f"Backend endpoints: {len(be)} · Frontend HTTP calls: {len(fe)} · MATCHED {len(matched)} · BACKEND-ONLY {len(bonly)} · FRONTEND-ONLY {len(fonly)} · AMBIGUOUS {len(amb)}", "",
         "Known limits: HTTP calls through wrapper services not named `*http*`, URLs built by helper functions, Spring Security rules in config classes,",
         "error response shapes and interceptor behaviour are NOT resolved here. See the cross-cutting list and read those files.", "",
         "## Backend endpoints"]
    L += table(["Id", "Method", "Path", "Controller:Line", "Request body", "Response type", "Params", "Auth"],
               [[b["id"], b["verb"], b["path"], f"{b['file']}:L{b['line']} ({b['class']}.{b['method']})", b["request"], b["response"], b["params"], b["auth"]] for b in be])
    L += ["## Frontend HTTP calls"]
    L += table(["Id", "Method", "Resolved path", "URL expression", "Call site", "Payload", "Response generic"],
               [[f["id"], f["verb"], f["path"], f["expr"], f"{f['file']}:L{f['line']} ({f['class']})", f["payload"], f["response"]] for f in fe])
    L += ["## MATCHED (verb + path equal after host and path-variable normalisation)"]
    L += table(["Frontend", "Backend", "Method", "Path"], [[f["id"], b["id"], f["verb"], b["path"]] for f, b in matched])
    L += ["## BACKEND-ONLY (no frontend call found)"]
    L += table(["Backend", "Method", "Path", "Possible caller (ambiguous)"], [[b["id"], b["verb"], b["path"], ", ".join(possible.get(b["id"], []))] for b in bonly])
    L += ["## FRONTEND-ONLY (resolved path with no backend endpoint)"]
    L += table(["Frontend", "Method", "Path", "Call site"], [[f["id"], f["verb"], f["path"], f"{f['file']}:L{f['line']}"] for f in fonly])
    L += ["## AMBIGUOUS (base URL or path could not be resolved; candidates are NOT matches)"]
    L += table(["Frontend", "Method", "URL expression", "Candidate backend ids"], [[f["id"], f["verb"], f["expr"], ", ".join(b["id"] for b in c)] for f, c in amb])
    L += ["## Cross-cutting rules to verify by reading the file (auth, errors, CORS, interceptors)"]
    L += table(["Side", "What", "Where"], [list(c) for c in cross])
    out_path("e1", "raw", "api-contract-raw.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    dump(out_path("e1", "raw", "api-contract.json"), {"tier": "regex-fallback", "backend": be, "frontend": fe,
         "matched": [[f["id"], b["id"]] for f, b in matched], "backend_only": [b["id"] for b in bonly],
         "frontend_only": [f["id"] for f in fonly], "ambiguous": [f["id"] for f, _ in amb]})
    print(f"apimap: backend={len(be)} frontend={len(fe)} matched={len(matched)} backend-only={len(bonly)} "
          f"frontend-only={len(fonly)} ambiguous={len(amb)} -> raw/api-contract-raw.md")

if __name__ == "__main__":
    main()