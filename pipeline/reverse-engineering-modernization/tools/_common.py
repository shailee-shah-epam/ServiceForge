"""Shared helpers for the modernization kit scripts.
KIT = pipeline/reverse-engineering-modernization (parent of tools/).
  KIT/config.json  KIT/status.md  KIT/pipeline.json
  E1 = KIT/reverse-engineering     (reverse-engineering outputs)
  E2 = KIT/modernization           (design outputs; guardrails/ lives here)
  E3 = KIT/modernization/execute   (execution outputs)
The repo to analyse is repo_root (default ../.. from KIT); only source_roots inside it are scanned."""
import json, os, pathlib, re, sys

KIT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = KIT / "config.json"
E1 = KIT / "reverse-engineering"
E2 = KIT / "modernization"
E3 = E2 / "execute"
GUARDRAILS = E2 / "guardrails"
STAGE = {"e1": E1, "e2": E2, "e3": E3}

DEFAULT_EXCLUDE = {".git", "node_modules", "target", "bin", "obj", "build", "dist", "__pycache__", ".venv", "venv",
                   ".idea", ".vscode", ".gradle", ".mvn", ".angular", "coverage", "out-tsc", ".nx", ".cache"}
DEFAULT_EXCLUDE_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml"}

_CFG = None
def cfg(reload=False):
    global _CFG
    if _CFG is None or reload:
        d = {"repo_root": "../..", "source_roots": ["backend", "frontend"], "target_root": "",
             "exclude_dirs": sorted(DEFAULT_EXCLUDE), "exclude_files": sorted(DEFAULT_EXCLUDE_FILES)}
        if CONFIG.exists():
            d.update(json.loads(CONFIG.read_text()))
        _CFG = d
    return _CFG

def repo_root():
    return (KIT / cfg()["repo_root"]).resolve()

def legacy_root():                       # old name, kept so the other scripts work unchanged
    return repo_root()

def source_roots():
    r = repo_root(); want = cfg()["source_roots"]
    found = [p for p in ((r / s).resolve() for s in want) if p.is_dir()]
    if want and not found:
        die(f"none of the source roots {want} exist under {r} - check repo_root/source_roots in config.json")
    return found

def is_excluded(path) -> bool:
    path = pathlib.Path(path).resolve()
    try:
        path.relative_to(KIT); return True            # never analyse the pipeline's own files
    except ValueError:
        pass
    try:
        parts = path.relative_to(repo_root()).parts   # judge by the path INSIDE the repo, not the clone location
    except ValueError:
        return True                                   # outside the repo
    ex = set(cfg()["exclude_dirs"])
    return any(part in ex for part in parts)

def walk_source(root=None):
    """Yield every non-excluded file under the configured source roots (backend/, frontend/).
    `root` is accepted only for backward compatibility and is ignored."""
    skip = set(cfg()["exclude_files"])
    for base in source_roots():
        for dp, dns, fns in os.walk(base):
            dns[:] = [d for d in dns if not is_excluded(pathlib.Path(dp) / d)]
            for fn in fns:
                if fn in skip:
                    continue
                p = pathlib.Path(dp) / fn
                if not is_excluded(p):
                    yield p

def rel(p, root=None):
    """Path relative to the repo root, e.g. backend/src/main/java/... (this is what citations use)."""
    return str(pathlib.Path(p).resolve().relative_to(root or repo_root())).replace(os.sep, "/")

def read_text(p):
    try:
        return pathlib.Path(p).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""

def out_path(*parts):
    """out_path("e1","raw","x.json") -> E1/raw/x.json ; first part may be e1 | e2 | e3, else relative to KIT."""
    p = STAGE[parts[0]].joinpath(*parts[1:]) if parts and parts[0] in STAGE else KIT.joinpath(*parts)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p

def dump(p, obj):
    p = pathlib.Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1))

def resolve_arg(p):
    """A path argument may be absolute, relative to the cwd (repo root), or relative to KIT."""
    p = pathlib.Path(p)
    return p if (p.is_absolute() or p.exists()) else KIT / p

def die(msg, code=2):
    print(msg, file=sys.stderr)
    sys.exit(code)

TEST_RE = re.compile(r"(^|/)(tests?|__tests__|spec|specs|testing|it|e2e)(/|$)|"
                     r"(Test|Tests|Spec|IT)\.(java|cs|kt|scala)$|test_[^/]*\.py$|[^/]*_test\.(py|go)$|"
                     r"\.(test|spec)\.(js|jsx|ts|tsx)$", re.I)
def is_test_path(relpath): return bool(TEST_RE.search(relpath))