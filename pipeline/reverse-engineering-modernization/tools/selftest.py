#!/usr/bin/env python3
"""python3 tools/selftest.py [--smoke]
Static contract check: tools compile and carry no stale paths; agents <-> skills <-> scripts <-> orchestration files <-> pipeline.json.
--smoke builds a throw-away repo (backend/ + frontend/ + a copy of this kit) and runs every Step 0 script on it."""
import py_compile, re, shutil, subprocess, sys, tempfile
from _common import *

errs, warns = [], []
def fm(path):
    m = re.match(r"---\r?\n(.*?)\r?\n---", read_text(path), re.S); out = {}
    if m:
        for ln in m.group(1).splitlines():
            if ":" in ln:
                k, v = ln.split(":", 1); out[k.strip()] = v.strip()
    return out

c = cfg(); R = repo_root()
agents_dir = R / c.get("agents_dir", "agents/reverse-engineering-modernization")
skills_dir = R / c.get("skills_dir", ".github/skills")
tools = {p.stem for p in (KIT / "tools").glob("*.py")}
for p in sorted((KIT / "tools").glob("*.py")):
    try: py_compile.compile(str(p), doraise=True)
    except Exception as e: errs.append(f"compile {p.name}: {e}")
    if p.name != "selftest.py":
        t = read_text(p)
        if re.search(r"\bMOD\b", t) or ".claude" in t: errs.append(f"{p.name}: stale reference to MOD or .claude")

if not agents_dir.is_dir(): errs.append(f"agents_dir not found: {agents_dir}")
if not skills_dir.is_dir(): errs.append(f"skills_dir not found: {skills_dir}")
skills = {p.parent.name for p in skills_dir.glob("*/SKILL.md")}
agents = set()
for p in sorted(agents_dir.glob("*.agent.md")):
    name = p.name[:-len(".agent.md")]; agents.add(name); f = fm(p); t = read_text(p)
    for k in ("name", "description", "tools"):
        if not f.get(k): errs.append(f"agent {name}: missing {k}")
    if f.get("name") != name: errs.append(f"agent {name}: frontmatter name is {f.get('name')!r}")
    for s in re.findall(r"skills/([\w\-]+)/SKILL\.md", t):
        if s not in skills: errs.append(f"agent {name}: unknown skill {s}")
    for s in re.findall(r"tools/(\w+)\.py", t):
        if s not in tools: errs.append(f"agent {name}: unknown script {s}.py")
    if "(validator)" in t and "edit" in f.get("tools", "").lower() and name != "arch-reviewer":
        warns.append(f"validator {name} has an edit tool: after every run check it wrote only its review file")

orch = ""
for n in ("reverse-engineering-orchestration.md", "modernization-orchestration.md"):
    if (KIT / n).exists(): orch += read_text(KIT / n)
    else: errs.append(f"missing {n}")
for s in set(re.findall(r"tools/(\w+)\.py", orch)):
    if s not in tools: errs.append(f"orchestration: unknown script {s}.py")
called = set(re.findall(r"@([a-z]+(?:-[a-z]+)+)\b", orch))
for a in sorted(called - agents): errs.append(f"orchestration calls @{a} but {a}.agent.md does not exist in {agents_dir}")
for a in sorted(agents - called): errs.append(f"agent {a} is never called by an orchestration file")
try: steps = [s["id"] for s in json.loads(read_text(KIT / "pipeline.json"))["steps"]]
except Exception as e: steps = []; errs.append(f"pipeline.json unreadable: {e}")
for sid in steps:
    if sid not in orch: errs.append(f"pipeline step {sid} is not mentioned in either orchestration file")
print(f"{len(agents)} agents, {len(skills)} skills, {len(tools)} scripts, {len(steps)} pipeline steps")

POM = "<project xmlns='http://maven.apache.org/POM/4.0.0'><dependencies><dependency><groupId>org.springframework</groupId><artifactId>spring-web</artifactId><version>6.1.0</version></dependency></dependencies></project>"
JAVA = """package com.acme;
import org.springframework.web.bind.annotation.*;

@RestController
public class TechController {
    @GetMapping("/technicians")
    public String list() {
        return helper();
    }
    String helper() {
        return "x";
    }
}
"""
PKG = '{"dependencies": {"@angular/core": "^17.0.0"}}'
TS = """export class TechComponent {
  ngOnInit(): void {
    this.load();
  }
  load(): void {
    console.log('x');
  }
}
"""
if "--smoke" in sys.argv:
    tmp = pathlib.Path(tempfile.mkdtemp()); repo = tmp / "ServiceForge"; kit = repo / "pipeline" / "reverse-engineering-modernization"
    shutil.copytree(KIT, kit, ignore=shutil.ignore_patterns("__pycache__", "status.md", "reverse-engineering", "modernization"))
    for rp, body in (("backend/pom.xml", POM), ("backend/src/main/java/com/acme/TechController.java", JAVA),
                     ("frontend/package.json", PKG), ("frontend/src/app/tech.component.ts", TS), ("AGENTS.md", "# not source\n")):
        f = repo / rp; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(body)
    def run(*a):
        r = subprocess.run([sys.executable, *a], cwd=repo, capture_output=True, text=True)
        if r.returncode: errs.append(f"smoke {' '.join(a)}: {r.stderr.strip()[:300]}")
        return r.stdout.strip()
    def show(out): print("  " + (out.splitlines()[0] if out else "(no output)"))
    T = "pipeline/reverse-engineering-modernization/tools/"
    show(run(T + "init.py", "--repo", "../..", "--sources", "backend", "frontend"))
    for s in ("census", "deps", "secscan", "codegraph", "deadcode"):
        show(run(T + f"{s}.py", *(["build"] if s == "codegraph" else [])))
    show(run(T + "status.py", "resume"))
    raw = kit / "reverse-engineering" / "raw"
    for nf in ("source-inventory-raw.md", "dependency-map-raw.md", "cve-sast-secrets-raw.md", "code-graph-raw.md", "dead-code-candidates-raw.md"):
        if not (raw / nf).exists() or (raw / nf).stat().st_size == 0: errs.append(f"smoke: {nf} missing or empty")
    try:
        seen = {f["path"].split("/")[0] for f in json.loads(read_text(raw / "inventory.json"))["files"]}
        if seen != {"backend", "frontend"}: errs.append(f"smoke: census saw top folders {sorted(seen)}, expected backend and frontend only")
        names = {(n["file"], n["name"]) for n in json.loads(read_text(raw / "graph.json"))["nodes"]}
        if not any(f.startswith("backend/") for f, _ in names): errs.append("smoke: no backend nodes in the code graph")
        if ("frontend/src/app/tech.component.ts", "ngOnInit") not in names: errs.append("smoke: Angular method with a return type not detected (DEF['js'] patch missing?)")
    except Exception as e: errs.append(f"smoke: could not verify outputs: {e}")
    shutil.rmtree(tmp, ignore_errors=True)

for w in warns: print("WARN:", w)
for e in errs: print("FAIL:", e)
print("SELFTEST FAIL" if errs else "SELFTEST PASS")
sys.exit(1 if errs else 0)