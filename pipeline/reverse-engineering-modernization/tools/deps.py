#!/usr/bin/env python3
"""Step 0 for code-inventory: parse dependency manifests across seven ecosystem families
(npm, Maven, NuGet, pip, Go, Cargo, Gradle). Writes raw/dependency-map-raw.md + deps.json."""
import json, re, tomllib
import xml.etree.ElementTree as ET
from _common import *

def pinned(v):
    return bool(v) and bool(re.fullmatch(r"v?\d+(\.\d+)*([-.\w]*)?", v.strip("=")) ) and not re.search(r"[\^~*<>|x]", v)

def strip_ns(tag): return tag.split("}")[-1]

def npm(p, t):
    d = json.loads(t); out = []
    for sec in ("dependencies", "devDependencies", "peerDependencies"):
        for n, v in (d.get(sec) or {}).items(): out.append((n, v, sec))
    return out

def maven(p, t):
    out = []
    try: root = ET.fromstring(t)
    except ET.ParseError: return out
    for dep in root.iter():
        if strip_ns(dep.tag) == "dependency":
            g = {strip_ns(c.tag): (c.text or "").strip() for c in dep}
            out.append((f"{g.get('groupId','?')}:{g.get('artifactId','?')}", g.get("version", "(managed/unset)"), g.get("scope", "compile")))
    return out

def nuget(p, t):
    out = []
    for m in re.finditer(r'<PackageReference\s+Include="([^"]+)"\s+Version="([^"]+)"', t): out.append((m[1], m[2], "PackageReference"))
    for m in re.finditer(r'<package\s+id="([^"]+)"\s+version="([^"]+)"', t): out.append((m[1], m[2], "packages.config"))
    return out

def pip(p, t):
    out = []
    if p.name.endswith(".txt"):
        for ln in t.splitlines():
            ln = ln.split("#")[0].strip()
            if not ln or ln.startswith("-"): continue
            m = re.match(r"([A-Za-z0-9_.\-\[\]]+)\s*([<>=!~].*)?$", ln)
            if m: out.append((m[1], (m[2] or "(unpinned)").strip(), "requirements"))
    else:
        try: d = tomllib.loads(t)
        except Exception: return out
        for s in (d.get("project", {}).get("dependencies") or []):
            m = re.match(r"([A-Za-z0-9_.\-]+)\s*(.*)", s); out.append((m[1], m[2] or "(unpinned)", "pyproject"))
        for n, v in (d.get("tool", {}).get("poetry", {}).get("dependencies") or {}).items():
            if n != "python": out.append((n, v if isinstance(v, str) else str(v), "poetry"))
    return out

def gomod(p, t):
    out = []
    for m in re.finditer(r"^\s*(?:require\s+)?([\w.\-/]+\.[\w.\-/]+)\s+(v[\w.\-+]+)", t, re.M): out.append((m[1], m[2], "require"))
    return out

def cargo(p, t):
    try: d = tomllib.loads(t)
    except Exception: return []
    out = []
    for sec in ("dependencies", "dev-dependencies", "build-dependencies"):
        for n, v in (d.get(sec) or {}).items(): out.append((n, v if isinstance(v, str) else v.get("version", "(path/git)"), sec))
    return out

def gradle(p, t):
    out = []
    for m in re.finditer(r"""(implementation|api|compile|testImplementation|runtimeOnly|compileOnly|classpath)\s*\(?\s*['"]([^'":]+):([^'":]+)(?::([^'"]+))?['"]""", t):
        out.append((f"{m[2]}:{m[3]}", m[4] or "(managed/unset)", m[1]))
    return out

PARSERS = [("npm", lambda n: n == "package.json", npm), ("Maven", lambda n: n == "pom.xml", maven),
           ("NuGet", lambda n: n.endswith(".csproj") or n == "packages.config", nuget),
           ("pip", lambda n: n in ("requirements.txt", "pyproject.toml") or re.match(r"requirements.*\.txt", n), pip),
           ("Go", lambda n: n == "go.mod", gomod), ("Cargo", lambda n: n == "Cargo.toml", cargo),
           ("Gradle", lambda n: n.endswith(".gradle") or n.endswith(".gradle.kts"), gradle)]

def main():
    root, rows, manifests = legacy_root(), [], []
    for p in walk_source(root):
        for eco, match, fn in PARSERS:
            if match(p.name):
                try: deps = fn(p, read_text(p))
                except Exception as e: deps = []; print(f"WARN parse failed {p}: {e}")
                manifests.append({"ecosystem": eco, "manifest": rel(p, root), "count": len(deps)})
                rows += [{"ecosystem": eco, "manifest": rel(p, root), "name": n, "version": v, "scope": s, "pinned": pinned(v)} for n, v, s in deps]
    L = ["# Dependency Map (RAW — script output, tool: deps.py)", "",
         "A package name alone is a lead, not evidence. Versions marked `pinned: no` are ranges or unset.", "",
         "## Manifests", "", "| Ecosystem | Manifest | Dependencies |", "|---|---|---:|"]
    L += [f"| {m['ecosystem']} | `{m['manifest']}` | {m['count']} |" for m in manifests]
    L += ["", "## Dependencies", "", "| Ecosystem | Name | Version | Scope | Pinned | Manifest |", "|---|---|---|---|---|---|"]
    L += [f"| {r['ecosystem']} | {r['name']} | {r['version']} | {r['scope']} | {'yes' if r['pinned'] else 'no'} | `{r['manifest']}` |" for r in rows]
    if not manifests: L += ["", "No manifests found for the seven supported families. State this in dependency-map.md; do not guess dependencies."]
    out_path("e1", "raw", "dependency-map-raw.md").write_text("\n".join(L) + "\n")
    out_path("e1", "raw", "deps.json").write_text(json.dumps({"manifests": manifests, "dependencies": rows}, indent=1))
    print(f"deps: {len(manifests)} manifests, {len(rows)} dependencies -> modernization/e1/raw/dependency-map-raw.md")

if __name__ == "__main__":
    main()
