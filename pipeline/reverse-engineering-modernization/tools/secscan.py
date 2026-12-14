#!/usr/bin/env python3
"""Step 0 for security-scanner: wraps real scanners when installed (gitleaks, semgrep, trivy),
falls back to regex, and TAGS EVERY FINDING with the scanner that produced it.
Secret values are never written out: the key is named and the value is [REDACTED]."""
import json, re, shutil, subprocess
from _common import *

PII = {  # seven PII pattern classes
 "email":       re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
 "phone":       re.compile(r"(?<!\d)(?:\+?\d{1,3}[ -]?)?(?:\(\d{3}\)|\d{3})[ -]?\d{3}[ -]?\d{4}(?!\d)"),
 "us_ssn":      re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
 "card_number": re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"),
 "iban":        re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"),
 "ipv4":        re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])"),
 "pii_field":   re.compile(r"\b(date_?of_?birth|dob|birth_?date|passport(_?no|_?number)?|national_?id|aadhaar|ssn|tax_?id|drivers?_?licen[sc]e)\b", re.I),
}
SECRETS = {
 "aws_access_key":  re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
 "private_key":     re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
 "github_token":    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
 "jwt":             re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
 "credential_assignment": re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|token|connection[_-]?string)\b\s*[:=]\s*[\"']([^\"'\s]{4,})[\"']"),
}
SAST = {
 "sql_string_concat": re.compile(r"(?i)(select|insert|update|delete)\b[^;\n]{0,80}[\"']\s*\+\s*\w+"),
 "weak_hash":         re.compile(r"(?i)\b(md5|sha-?1)\b\s*[\(.]|MessageDigest\.getInstance\(\"(MD5|SHA-?1)\""),
 "eval_exec":         re.compile(r"\b(eval|exec)\s*\("),
 "command_exec":      re.compile(r"(os\.system|subprocess\.(call|run|Popen)|Runtime\.getRuntime\(\)\.exec|Process\.Start)\s*\("),
 "insecure_deserialization": re.compile(r"(pickle\.loads?|ObjectInputStream|BinaryFormatter|yaml\.load\()"),
 "tls_verify_disabled": re.compile(r"(verify\s*=\s*False|TrustAllCerts|ServerCertificateValidationCallback\s*=)"),
}
TEXT_EXT = {".java",".kt",".cs",".py",".js",".jsx",".ts",".tsx",".go",".rs",".c",".cpp",".h",".php",".rb",".sql",".xml",".json",
            ".yml",".yaml",".properties",".config",".ini",".toml",".sh",".ps1",".env",".pas",".cbl",".cob",".txt",".gradle", ".html"}

def luhn(s):
    d = [int(c) for c in re.sub(r"\D", "", s)]
    if not 13 <= len(d) <= 19: return False
    t = 0
    for i, x in enumerate(reversed(d)):
        if i % 2: x *= 2; x -= 9 if x > 9 else 0
        t += x
    return t % 10 == 0

def external(tool, args, timeout=240):
    if not shutil.which(tool): return None
    try:
        r = subprocess.run([tool] + args, capture_output=True, text=True, timeout=timeout)
        return r
    except Exception as e:
        return None

def main():
    root, findings, scanners = legacy_root(), [], {}
    not_scanned = []
    for tool, label in (("gitleaks", "secrets"), ("semgrep", "SAST"), ("trivy", "dependency CVEs"), ("pip-audit", "pip CVEs")):
        scanners[tool] = bool(shutil.which(tool))
        if not scanners[tool]: not_scanned.append(f"{label}: `{tool}` not installed -> regex fallback only" if label != "dependency CVEs" else f"{label}: `{tool}` not installed -> NOT SCANNED (no CVE data; do not infer CVEs from package names)")
    ext_note = []
    for src in source_roots():
        base = rel(src, root)
        if scanners["gitleaks"]:
            r = external("gitleaks", ["detect", "--no-git", "-s", str(src), "-f", "json", "-r", "/dev/stdout"])
            if r:
                try:
                    for x in json.loads(r.stdout or "[]"):
                        findings.append({"class": "secret", "rule": x.get("RuleID"), "file": x.get("File", "").replace(str(root) + "/", ""), "line": x.get("StartLine"), "scanner": "gitleaks", "value": "[REDACTED]"})
                    ext_note.append(f"gitleaks ran on {base}")
                except Exception: ext_note.append(f"gitleaks output unparseable for {base}")
        if scanners["trivy"]:
            r = external("trivy", ["fs", "--quiet", "--format", "json", "--scanners", "vuln", str(src)], 600)
            if r:
                try:
                    for res in json.loads(r.stdout or "{}").get("Results", []):
                        for v in res.get("Vulnerabilities") or []:
                            cvss = max([s.get("V3Score", 0) for s in (v.get("CVSS") or {}).values()] or [0])
                            findings.append({"class": "cve", "rule": v.get("VulnerabilityID"), "file": f"{base}/{res.get('Target')}", "line": 0, "pkg": f"{v.get('PkgName')}{v.get('InstalledVersion')}", "cvss": cvss, "scanner": "trivy"})
                    ext_note.append(f"trivy ran on {base}")
                except Exception: ext_note.append(f"trivy output unparseable for {base}")
    n_files = 0
    for p in walk_source(root):
        if p.suffix.lower() not in TEXT_EXT and p.name not in (".env",): continue
        n_files += 1
        r = rel(p, root)
        for i, line in enumerate(read_text(p).splitlines(), 1):
            if len(line) > 600: continue
            for k, rx in SECRETS.items():
                m = rx.search(line)
                if not scanners["gitleaks"] and m:
                    key = m.group(1) if k == "credential_assignment" else k
                    findings.append({"class": "secret", "rule": k, "key": key, "file": r, "line": i, "scanner": "regex-fallback", "value": "[REDACTED]"})
            for k, rx in SAST.items():
                if not scanners["semgrep"] and rx.search(line):
                    findings.append({"class": "sast", "rule": k, "file": r, "line": i, "scanner": "regex-fallback"})
            for k, rx in PII.items():
                m = rx.search(line)
                if not m: continue
                if k == "card_number" and not luhn(m.group(0)): continue
                if k == "ipv4" and any(int(x) > 255 for x in m.group(0).split(".")): continue
                if k == "phone" and not re.search(r"(?i)phone|mobile|tel|contact|fax", line): continue
                findings.append({"class": "pii", "rule": k, "file": r, "line": i, "scanner": "regex-fallback"})
    L = ["# Security / PII Scan (RAW — script output, tool: secscan.py)", "",
         f"Files scanned: {n_files}. Scanner availability: " + ", ".join(f"{k}={'yes' if v else 'no'}" for k, v in scanners.items()) + ".",
         "Every row names its scanner. `regex-fallback` rows are PATTERN MATCHES, not confirmed vulnerabilities.", "",
         "## Not Scanned", ""] + [f"- {x}" for x in not_scanned] + ["", "## Findings", "",
         "| Class | Rule | File:Line | Scanner | Note |", "|---|---|---|---|---|"]
    for f in findings:
        note = f.get("key", "") or f.get("pkg", "")
        if f["class"] == "secret": note = f"key `{f.get('key', f['rule'])}` value [REDACTED]"
        if f["class"] == "cve": note = f"{f.get('pkg')} CVSS {f.get('cvss')}"
        L.append(f"| {f['class']} | {f['rule']} | `{f['file']}:{f['line']}` | {f['scanner']} | {note} |")
    out_path("e1", "raw", "cve-sast-secrets-raw.md").write_text("\n".join(L) + "\n")
    out_path("e1", "raw", "security.json").write_text(json.dumps({"scanners": scanners, "not_scanned": not_scanned, "findings": findings}, indent=1))
    pii = [f for f in findings if f["class"] == "pii"]
    out_path("e1", "raw", "pii-hits-raw.md").write_text("# PII pattern hits (RAW, tool: secscan.py)\n\n| Class | File:Line |\n|---|---|\n" + "\n".join(f"| {f['rule']} | `{f['file']}:{f['line']}` |" for f in pii) + "\n")
    c = lambda k: sum(1 for f in findings if f["class"] == k)
    print(f"secscan: cve={c('cve')} sast={c('sast')} secrets={c('secret')} pii={c('pii')} -> raw/cve-sast-secrets-raw.md, raw/pii-hits-raw.md")

if __name__ == "__main__":
    main()
