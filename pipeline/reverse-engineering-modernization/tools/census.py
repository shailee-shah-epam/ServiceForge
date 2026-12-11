#!/usr/bin/env python3
"""Step 0 for code-inventory: language-agnostic file census (no LLM).
Writes modernization/e1/raw/source-inventory-raw.md and inventory.json."""
import collections, pathlib
from _common import *

LANG = {".java":"Java",".kt":"Kotlin",".scala":"Scala",".cs":"C#",".vb":"VB.NET",".py":"Python",".js":"JavaScript",
        ".jsx":"JavaScript",".ts":"TypeScript",".tsx":"TypeScript",".go":"Go",".rs":"Rust",".c":"C",".h":"C/C++ header",
        ".cpp":"C++",".cc":"C++",".hpp":"C++ header",".pas":"Delphi",".dfm":"Delphi form",".php":"PHP",".rb":"Ruby",
        ".sql":"SQL",".cbl":"COBOL",".cob":"COBOL",".sh":"Shell",".ps1":"PowerShell",".html":"HTML",".css":"CSS",
        ".xml":"XML",".json":"JSON",".yml":"YAML",".yaml":"YAML",".properties":"Properties",".toml":"TOML",
        ".gradle":"Gradle",".csproj":"MSBuild",".md":"Markdown",".txt":"Text",".ini":"INI",".config":"Config"}
SOURCE = {"Java","Kotlin","Scala","C#","VB.NET","Python","JavaScript","TypeScript","Go","Rust","C","C++","Delphi","PHP","Ruby","SQL","COBOL","Shell","PowerShell"}
BINARY = {".png",".jpg",".jpeg",".gif",".ico",".jar",".dll",".exe",".class",".zip",".pdf",".woff",".woff2",".ttf",".so",".pyc",".bin"}

def kind(rel_, lang, ext):
    if ext in BINARY: return "binary"
    if is_test_path(rel_): return "test"
    if lang in SOURCE or lang in ("C/C++ header","C++ header","Delphi form","HTML","CSS"): return "source"
    if lang in ("XML","JSON","YAML","Properties","TOML","INI","Config","MSBuild","Gradle"): return "config/build"
    if lang in ("Markdown","Text"): return "doc"
    return "other"

def main():
    root = legacy_root()
    files, by = [], collections.defaultdict(lambda: [0, 0])
    for p in walk_source(root):
        r, ext = rel(p, root), p.suffix.lower()
        lang = LANG.get(ext, "Other" if ext not in BINARY else "Binary")
        k = kind(r, lang, ext)
        n = 0 if k == "binary" else read_text(p).count("\n") + 1
        files.append({"path": r, "language": lang, "kind": k, "lines": n})
        by[(lang, k)][0] += 1; by[(lang, k)][1] += n
    tot_f, tot_l = len(files), sum(f["lines"] for f in files)
    L = ["# Source Inventory (RAW — script output, tool: census.py)", "",
         f"Root: `{root}`  \nFiles: **{tot_f}**  Lines (estimated): **{tot_l}**", "",
         "| Language | Kind | Files | Lines |", "|---|---|---:|---:|"]
    for (lang, k), (c, l) in sorted(by.items(), key=lambda x: -x[1][1]):
        L.append(f"| {lang} | {k} | {c} | {l} |")
    mods = collections.defaultdict(lambda: {"files": 0, "lines": 0, "tests": 0})
    for f in files:
        if f["kind"] in ("source", "test"):
            d = str(pathlib.PurePosixPath(f["path"]).parent)
            m = mods[d]; m["files"] += f["kind"] == "source"; m["tests"] += f["kind"] == "test"; m["lines"] += f["lines"]
    L += ["", "## Directories holding source (module candidates)", "", "| Directory | Source files | Test files | Lines |", "|---|---:|---:|---:|"]
    for d, m in sorted(mods.items()):
        L.append(f"| `{d}` | {m['files']} | {m['tests']} | {m['lines']} |")
    L += ["", "## File list", "", "| Path | Language | Kind | Lines |", "|---|---|---|---:|"]
    L += [f"| `{f['path']}` | {f['language']} | {f['kind']} | {f['lines']} |" for f in sorted(files, key=lambda f: f['path'])]
    out_path("e1", "raw", "source-inventory-raw.md").write_text("\n".join(L) + "\n")
    out_path("e1", "raw", "inventory.json").write_text(json.dumps({"root": str(root), "files": files}, indent=1))
    print(f"census: {tot_f} files, {tot_l} lines -> modernization/e1/raw/source-inventory-raw.md")

if __name__ == "__main__":
    main()
