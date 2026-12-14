#!/usr/bin/env python3
"""Deterministic code graph (no LLM, no API key).
  build            -> raw/graph.json + raw/code-graph-raw.md
  stats | neighbours <text> | path <a> <b> | god-nodes [n]   (queries)
ENGINES: Python uses the stdlib `ast` (real syntax tree). Java/C#/JS/TS/Go/C/C++ use a regex+brace-matching
FALLBACK because no tree-sitter is bundled: nothing there is EXTRACTED, edges are INFERRED (unique name) or
AMBIGUOUS (several candidates). The tier is written into graph.json; the graph contract is engine-independent,
so a tree-sitter engine can replace `build_brace()` without touching any agent."""
import ast, collections, re, sys
from _common import *

BRACE = {".java":"jvm",".kt":"jvm",".scala":"jvm",".cs":"cs",".js":"js",".jsx":"js",".ts":"js",".tsx":"js",".go":"go",
         ".c":"c",".cc":"c",".cpp":"c",".h":"c",".hpp":"c"}
KW = {"if","for","while","switch","catch","return","new","else","foreach","using","lock","synchronized","throw","sizeof","typeof",
      "await","function","def","print","println","super","this","base","assert","do","try","finally","case","elif","with","not","and","or","in","is"}
DEF = {
 "jvm": re.compile(r"^\s*(?:@\w+(?:\([^)]*\))?\s*)*(?:(?:public|private|protected|internal|static|final|abstract|open|override|suspend|synchronized)\s+)*[\w<>\[\],.?]+\s+(\w+)\s*\([^;{)]*\)\s*(?:throws\s+[\w., ]+)?\s*\{?\s*$"),
 "cs":  re.compile(r"^\s*(?:\[[^\]]*\]\s*)*(?:(?:public|private|protected|internal|static|virtual|override|async|sealed|abstract|partial)\s+)*[\w<>\[\],.?]+\s+(\w+)\s*\([^;{)]*\)\s*\{?\s*$"),
 "js":  re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s*\*?\s*(\w+)\s*\(|^\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>|^\s*(?:static\s+|async\s+|public\s+|private\s+|protected\s+)*(\w+)\s*\([^)]*\)\s*(?::\s*[^{=]+?)?\s*\{\s*$"),
 "go":  re.compile(r"^func\s+(?:\([^)]*\)\s*)?(\w+)\s*\("),
 "c":   re.compile(r"^[\w:<>\*&\s]+?\b(\w+)\s*\([^;]*\)\s*(?:const)?\s*\{?\s*$"),
}
CLS = re.compile(r"\b(?:class|interface|enum|record|struct)\s+(\w+)")
CALL = re.compile(r"(?<![\w$])(?:[\w$]+\s*\.\s*)*([A-Za-z_]\w*)\s*\(")
NEW = re.compile(r"\bnew\s+(\w+)")
ENTRY_ANN = re.compile(r"@(Get|Post|Put|Delete|Patch|Request)Mapping|@RestController|@Controller|@Scheduled|@KafkaListener|@RabbitListener|@EventListener|@PostConstruct|\[Http(Get|Post|Put|Delete|Patch)|\[Route|\[HttpPost|@WebServlet|@Path\b|@GET|@POST")
ROUTE_JS = re.compile(r"\b(app|router|server)\.(get|post|put|delete|patch|use|listen)\s*\(|exports\.handler|module\.exports")
ANG_ENTRY_FILE = re.compile(r"\.(component|guard|interceptor|resolver|directive|pipe)\.ts$|(^|/)(main|app\.config|app\.routes|app-routing\.module)\.ts$")
TEST_ANN = re.compile(r"@Test\b|\[Fact\]|\[Test\]|\[TestMethod\]|\bdescribe\(|\bit\(|\btest\(")
BOUNDARY = {"database": re.compile(r"(?i)\bjdbc\b|executeQuery|executeUpdate|\bcursor\.execute|session\.query|DbContext|EntityManager|sqlalchemy|\bSELECT\b.+\bFROM\b|\bINSERT\s+INTO\b"),
            "http": re.compile(r"(?i)HttpClient|RestTemplate|WebClient|requests\.(get|post|put|delete)|\bfetch\(|axios|urllib|https?://"),
            "filesystem": re.compile(r"\bopen\([^)]*[\"'][rwa]|FileInputStream|FileOutputStream|File\.(Read|Write)|fs\.(read|write)|os\.remove"),
            "messaging": re.compile(r"(?i)KafkaTemplate|RabbitTemplate|\bsqs\b|sendMessage|basic_publish|ServiceBus"),
            "process": re.compile(r"os\.system|subprocess\.|Runtime\.getRuntime|Process\.Start")}
EVENT = re.compile(r"(?i)^(publish|emit|dispatch|fire|trigger|raise\w*|notify\w*)$")

def strip_strings(s): return re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', s)

def find_end(lines, i):
    depth, started = 0, False
    for j in range(i, min(len(lines), i + 4000)):
        for ch in strip_strings(lines[j]):
            if ch == "{": depth += 1; started = True
            elif ch == "}": depth -= 1
        if started and depth <= 0: return j + 1
        if not started and j > i + 2: return i + 1
    return min(len(lines), i + 1)

def build_brace(path, lang, relp, nodes, bodies, boundaries):
    text = read_text(path); lines = text.splitlines(); test = is_test_path(relp)
    mod = str(pathlib.PurePosixPath(relp).parent)
    cur_class, spans = None, []
    for i, ln in enumerate(lines):
        mc = CLS.search(ln)
        if mc and not ln.strip().startswith(("//", "*", "#")): cur_class = mc.group(1)
        m = DEF[lang].match(ln)
        if not m or ln.strip().startswith(("//", "*", "return", "else")): continue
        name = next((g for g in m.groups() if g), None)
        if not name or name in KW: continue
        end = find_end(lines, i)
        ctx = " ".join(lines[max(0, i - 3):i + 1])
        nid = f"{relp}::{(cur_class + '.') if cur_class else ''}{name}@{i+1}"
        entry = bool(ENTRY_ANN.search(ctx)) or name in ("main", "Main")

        tst = test or bool(TEST_ANN.search(ctx))
        nodes[nid] = {"id": nid, "name": name, "owner": cur_class, "file": relp, "line_start": i + 1, "line_end": end, "kind": "function",
                      "module": mod, "entry": entry and not tst, "test": tst, "entry_reason": "annotation/main" if entry else None}
        spans.append((i + 1, end, nid))
    top = f"{relp}::<module>"
    entry_js = lang == "js" and bool(ROUTE_JS.search(text))
    nodes[top] = {"id": top, "name": "<module>", "owner": None, "file": relp, "line_start": 1, "line_end": len(lines), "kind": "module-body", "module": mod,
                  "entry": (entry_js or bool(re.search(r"(^|/)(index|main|server|app|program)\.\w+$", relp, re.I))) and not test, "test": test,
                  "entry_reason": "route registration / app file" if entry_js else None}
    for i, ln in enumerate(lines, 1):
        owner = next((nid for s, e, nid in spans if s < i <= e), top)   # def line itself is not a call
        if i in {s for s, _, _ in spans}: continue
        if ln.strip().startswith(("//", "*", "/*", "#", "import ", "using ", "package ")): continue
        calls = [(m.group(1), "direct") for m in CALL.finditer(strip_strings(ln))]
        calls += [(m.group(1), "new") for m in NEW.finditer(ln)]
        bodies.append((owner, i, relp, ln, calls))
        for b, rx in BOUNDARY.items():
            if rx.search(ln): boundaries.append({"kind": b, "file": relp, "line": i, "from": owner})

def build_py(path, relp, nodes, bodies, boundaries):
    text = read_text(path)
    try: tree = ast.parse(text)
    except SyntaxError: return False
    lines = text.splitlines(); test = is_test_path(relp); mod = str(pathlib.PurePosixPath(relp).parent)
    top = f"{relp}::<module>"
    nodes[top] = {"id": top, "name": "<module>", "owner": None, "file": relp, "line_start": 1, "line_end": len(lines), "kind": "module-body", "module": mod,
                  "entry": any(isinstance(n, ast.If) and "__main__" in ast.dump(n.test) for n in tree.body) and not test, "test": test, "entry_reason": "__main__ guard"}
    def visit(node, owner_cls):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, ast.ClassDef):
                nodes[f"{relp}::{ch.name}@{ch.lineno}"] = {"id": f"{relp}::{ch.name}@{ch.lineno}", "name": ch.name, "owner": None, "file": relp, "line_start": ch.lineno, "line_end": ch.end_lineno, "kind": "class", "module": mod, "entry": False, "test": test}
                visit(ch, ch.name)
            elif isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                nid = f"{relp}::{(owner_cls + '.') if owner_cls else ''}{ch.name}@{ch.lineno}"
                decos = " ".join(ast.unparse(d) for d in ch.decorator_list)
                entry = bool(re.search(r"route|\.(get|post|put|delete|patch)\b|command|task|listener|receiver|app\.|api_view", decos)) or ch.name == "main"
                tst = test or ch.name.startswith("test_")
                nodes[nid] = {"id": nid, "name": ch.name, "owner": owner_cls, "file": relp, "line_start": ch.lineno, "line_end": ch.end_lineno, "kind": "function", "module": mod,
                              "entry": entry and not tst, "test": tst, "entry_reason": "decorator/main" if entry else None, "py_ast": True}
                visit(ch, owner_cls)
            else:
                visit(ch, owner_cls)
    visit(tree, None)
    spans = sorted([(n["line_start"], n["line_end"], n["id"]) for n in nodes.values() if n["file"] == relp and n["kind"] == "function"], key=lambda s: s[1] - s[0])
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func; name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
            if not name: continue
            ln = node.lineno
            owner = next((nid for s, e, nid in spans if s <= ln <= e), top)
            bodies.append((owner, ln, relp, lines[ln - 1] if ln <= len(lines) else "", [(name, "direct")]))
    for i, ln in enumerate(lines, 1):
        for b, rx in BOUNDARY.items():
            if rx.search(ln):
                owner = next((nid for s, e, nid in spans if s <= i <= e), top)
                boundaries.append({"kind": b, "file": relp, "line": i, "from": owner})
    return True

def build():
    root = legacy_root(); nodes, bodies, boundaries, engines = {}, [], [], collections.Counter()
    for p in walk_source(root):
        ext, relp = p.suffix.lower(), rel(p, root)
        if ext == ".py":
            if build_py(p, relp, nodes, bodies, boundaries): engines["python-ast"] += 1; continue
        if ext in BRACE:
            build_brace(p, BRACE[ext], relp, nodes, bodies, boundaries); engines["regex-fallback"] += 1
    by_name = collections.defaultdict(list)
    for n in nodes.values():
        if n["kind"] in ("function", "class"): by_name[n["name"]].append(n["id"])
    edges, seen = [], set()
    for owner, ln, relp, text, calls in bodies:
        for name, how in calls:
            if name in KW: continue
            cands = [c for c in by_name.get(name, []) if c != owner and not (nodes[c]["kind"] == "function" and nodes[c]["line_start"] == ln and nodes[c]["file"] == relp)]
            if how == "new": cands = [c for c in cands if nodes[c]["kind"] == "class"] or cands
            if not cands: continue
            same = [c for c in cands if nodes[c]["file"] == relp]
            owner_node = nodes[owner]
            if len(cands) == 1: conf = "EXTRACTED" if relp.endswith(".py") and cands[0].startswith(relp + "::") else "INFERRED"
            elif same and len(same) == 1: conf = "INFERRED"; cands = same
            else: conf = "AMBIGUOUS"
            kind = "event" if EVENT.match(name) else "direct"
            for c in cands:
                key = (owner, c, ln)
                if key in seen: continue
                seen.add(key); edges.append({"from": owner, "to": c, "kind": kind, "confidence": conf, "file": relp, "line": ln})
    mod_edges = collections.Counter()
    for e in edges:
        a, b = nodes[e["from"]]["module"], nodes[e["to"]]["module"]
        if a != b: mod_edges[(a, b)] += 1
    # label-propagation communities (deterministic)
    adj = collections.defaultdict(set)
    for e in edges: adj[e["from"]].add(e["to"]); adj[e["to"]].add(e["from"])
    label = {n: n for n in nodes}
    for _ in range(10):
        for n in sorted(adj):
            cnt = collections.Counter(label[m] for m in adj[n])
            if cnt: label[n] = sorted(cnt.items(), key=lambda x: (-x[1], x[0]))[0][0]
    comm = collections.defaultdict(list)
    for n, l in label.items():
        if n in adj: comm[l].append(n)
    tier = "python-ast" if engines.get("python-ast") and not engines.get("regex-fallback") else "regex-fallback" if engines.get("regex-fallback") and not engines.get("python-ast") else "mixed(python-ast+regex-fallback)" if engines else "empty"
    g = {"tier": tier, "engines": dict(engines), "nodes": list(nodes.values()), "edges": edges,
         "module_edges": [{"from": a, "to": b, "count": c} for (a, b), c in sorted(mod_edges.items())],
         "boundaries": boundaries, "communities": [{"size": len(v), "members": sorted(v)[:25]} for v in sorted(comm.values(), key=lambda x: -len(x))[:15]],
         "unresolved_dispatch": [e for e in edges if e["confidence"] == "AMBIGUOUS"]}
    out_path(E1, "raw", "graph.json").write_text(json.dumps(g, indent=1))
    ent = [n for n in nodes.values() if n["entry"]]
    L = ["# Code Graph (RAW — script output, tool: codegraph.py)", "", f"Evidence tier: **{tier}** — engines: {dict(engines)}",
         "Edge confidence: EXTRACTED (syntax tree, same-file) · INFERRED (unique name match) · AMBIGUOUS (several candidates).",
         "" if tier != "empty" else "**GRAPH IS EMPTY** — unsupported language or wrong root. Degrade to prose and say so.",
         f"", f"Nodes: {len(nodes)} · Edges: {len(edges)} (EXTRACTED {sum(e['confidence']=='EXTRACTED' for e in edges)}, INFERRED {sum(e['confidence']=='INFERRED' for e in edges)}, AMBIGUOUS {sum(e['confidence']=='AMBIGUOUS' for e in edges)}) · Entry points: {len(ent)}", "",
         "## Entry Points", "", "| Node | Reason | File:Line |", "|---|---|---|"]
    L += [f"| `{n['id']}` | {n.get('entry_reason') or ''} | `{n['file']}:{n['line_start']}` |" for n in ent]
    L += ["", "## Module Dependency Edges", "", "| From | To | Call edges |", "|---|---|---:|"] + [f"| `{m['from']}` | `{m['to']}` | {m['count']} |" for m in g["module_edges"]]
    L += ["", "## Terminal Boundaries (where control leaves the system)", "", "| Kind | File:Line | From |", "|---|---|---|"] + [f"| {b['kind']} | `{b['file']}:{b['line']}` | `{b['from']}` |" for b in boundaries]
    L += ["", "## Unresolved Dispatch Points (every AMBIGUOUS edge)", "", "| From | Candidate | File:Line |", "|---|---|---|"] + [f"| `{e['from']}` | `{e['to']}` | `{e['file']}:{e['line']}` |" for e in g["unresolved_dispatch"]]
    out_path("e1", "raw", "code-graph-raw.md").write_text("\n".join(L) + "\n")
    print(f"codegraph: tier={tier} nodes={len(nodes)} edges={len(edges)} entries={len(ent)} ambiguous={len(g['unresolved_dispatch'])} -> raw/graph.json, raw/code-graph-raw.md")

def load():
    p = E1 / "raw" / "graph.json"
    if not p.exists(): die("graph.json missing - run: python3 tools/codegraph.py build")
    return json.loads(p.read_text())

def query(cmd, args):
    g = load(); N = {n["id"]: n for n in g["nodes"]}
    def find(t): return [i for i in N if t in i]
    if cmd == "stats":
        print(json.dumps({"tier": g["tier"], "nodes": len(N), "edges": len(g["edges"]), "entry_points": sum(n["entry"] for n in N.values()),
                          "modules": len({n["module"] for n in N.values()}), "ambiguous": len(g["unresolved_dispatch"])}, indent=1))
    elif cmd == "neighbours":
        for i in find(args[0])[:5]:
            print(i); [print("  ->", e["to"], e["confidence"], f"{e['file']}:{e['line']}") for e in g["edges"] if e["from"] == i]
            [print("  <-", e["from"], e["confidence"], f"{e['file']}:{e['line']}") for e in g["edges"] if e["to"] == i]
    elif cmd == "path":
        a, b = find(args[0]), find(args[1]); adj = collections.defaultdict(list)
        for e in g["edges"]: adj[e["from"]].append(e["to"])
        for s in a[:3]:
            prev, q = {s: None}, collections.deque([s])
            while q:
                x = q.popleft()
                for y in adj[x]:
                    if y not in prev: prev[y] = x; q.append(y)
            for t in b[:3]:
                if t in prev:
                    path, x = [], t
                    while x: path.append(x); x = prev[x]
                    print(" -> ".join(reversed(path))); return
        print("no path")
    elif cmd == "god-nodes":
        deg = collections.Counter()
        for e in g["edges"]: deg[e["from"]] += 1; deg[e["to"]] += 1
        for i, d in deg.most_common(int(args[0]) if args else 10): print(d, i)

if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else "build"
    build() if c == "build" else query(c, sys.argv[2:])
