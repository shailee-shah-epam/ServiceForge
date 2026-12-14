# Candidate extractors: turn repo artifacts and the last assistant turn into *candidates*. Nothing is stored here --
# every candidate must still pass filter.evaluate() in the write path.
import os
import re
import sys
import json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import ROOT


def read(f):
    with open(f, 'r', encoding='utf8') as fh:
        return fh.read().replace('\r\n', '\n')


def rel(f):
    return os.path.relpath(f, ROOT).replace('\\', '/')


def feature_of(text):
    m = re.search(r'Feature (\d+)', text)
    return f'feature-{m.group(1)}' if m else 'repo'


def field(body, label):
    m = re.search(rf'\*\*{label}:?\*\*:?\s*([\s\S]*?)(?=\n\n\*\*|\n## |$)', body, re.I)
    return m.group(1).strip() if m else ''


def list_dir(dir_, pattern):
    try:
        return [os.path.join(ROOT, dir_, x) for x in sorted(os.listdir(os.path.join(ROOT, dir_))) if re.search(pattern, x)]
    except OSError:
        return []


# pipeline/decisions/feature-N-decisions.md  ->  one decision per "## Decision:" block, plus a fact per `CONSTANT = n` it mentions
def from_decision_log(file):
    text = read(file)
    fm = re.search(r'feature-(\d+)', file)
    task = f'feature-{fm.group(1)}' if fm else 'repo'
    out = []
    blocks = re.split(r'^## Decision: ', text, flags=re.M)[1:]
    for block in blocks:
        lines = block.split('\n')
        title = lines[0].strip()
        body = '\n'.join(lines[1:])
        resolved = bool(re.search(r'\*\*Status:\s*fixed', body, re.I))
        what = field(body, 'What was decided') or field(body, 'What changed')
        why = field(body, r'Why it matters beyond Feature \\d+')
        problem = ''
        if resolved:
            pm = re.search(r'\*\*Status:\s*fixed\.?\*\*\s*([\s\S]*?)(?=\n\n\*\*|$)', body, re.I)
            problem = pm.group(1) if pm else ''
        text1 = ' '.join(x for x in [problem, what, why] if x) or body
        slug = re.sub(r'[^a-z0-9]+', '-', title.lower())[:40]
        out.append({'type_tag': 'decision', 'title': title, 'text': text1, 'source_task': task,
                    'status': 'resolved' if resolved else 'active', 'pointer': f'{rel(file)}#decision-{slug}'})
        for m in re.finditer(r'`([A-Z][A-Z0-9_]{3,}) = (\d+)`', body):
            wm = re.search(r'`([^`]*/([A-Za-z]+)\.java)`', body)
            where = wm.group(2) if wm else None
            out.append({'type_tag': 'fact', 'title': f'{m.group(1)} = {m.group(2)}',
                        'text': f"Constant {m.group(1)} = {m.group(2)}{f' in {where}' if where else ''}. {what}",
                        'source_task': task, 'status': 'active', 'pointer': rel(file)})
    return out


# pipeline/bugs_finding/*.md  ->  one bugfix per "## <title> -- <date>" entry
def from_bug_findings(file):
    text = read(file)
    out = []
    blocks = re.split(r'^## ', text, flags=re.M)[1:]
    for block in blocks:
        lines = block.split('\n')
        head = lines[0]
        m = re.match(r'^(.*?)\s+—\s+(\d{4}-\d{2}-\d{2})', head)
        if not m:
            continue
        body = '\n'.join(lines[1:])
        t = (f"Bug: {field(body, 'Bug')} Root cause: {field(body, 'Root cause')} "
             f"Fix: {field(body, 'Fix')} Regression test: {field(body, 'Regression test')}")
        out.append({'type_tag': 'bugfix', 'title': m.group(1).strip(), 'text': t, 'source_task': feature_of(body),
                    'status': 'resolved', 'event_date': m.group(2), 'pointer': rel(file)})
    return out


# pipeline/features/feature-N-*.md  ->  dependency (from "Depends on") and a contract fact (from "What's implemented")
def from_feature_spec(file):
    text = read(file)
    nm = re.search(r'feature-(\d+)', file)
    n = nm.group(1) if nm else ''
    task = f'feature-{n}'
    out = []
    dep = re.search(r'\|\s*\*\*Depends on\*\*\s*\|\s*(.*?)\s*\|\s*$', text, re.M)
    if dep:
        out.append({'type_tag': 'dependency', 'title': f'Feature {n} dependencies', 'text': dep.group(1),
                    'source_task': task, 'status': 'active', 'pointer': rel(file)})
    impl = re.search(r"## What's implemented\n\n([\s\S]*?)(?=\n## |$)", text)
    if impl:
        items = [re.sub('`', '', re.sub(r'^-\s*', '', line)) for line in impl.group(1).split('\n') if line.startswith('-')]
        out.append({'type_tag': 'fact', 'title': f'Feature {n} API contract',
                    'text': f'Feature {n} exposes: ' + '; '.join(items), 'source_task': task, 'status': 'active', 'pointer': rel(file)})
    return out


# .github/rules/*.md -> convention
def from_rule(file):
    text = read(file)
    tm = re.search(r'^# (?:Rule: )?(.*)$', text, re.M)
    title = tm.group(1) if tm else os.path.basename(file)
    rm = re.search(r'## The rule\s*\n([\s\S]*?)(?=\n## |$)', text)
    rule = rm.group(1) if rm else ''
    return [{'type_tag': 'convention', 'title': title, 'text': f'Rule: {title}. {rule}', 'source_task': feature_of(text),
             'status': 'active', 'pointer': rel(file)}]


# pipeline/adr/feature-N-adr.md -> one decision (Reason + Impact)
def from_adr(file):
    text = read(file)
    nm = re.search(r'feature-(\d+)', file)
    n = nm.group(1) if nm else ''
    reason_m = re.search(r'## 3\. Reason\n\n([\s\S]*?)(?=\n## |$)', text)
    reason = reason_m.group(1) if reason_m else ''
    impact_m = re.search(r'## 4\. Impact\n\n([\s\S]*?)(?=\n## |$)', text)
    impact = impact_m.group(1) if impact_m else ''
    tm = re.search(r'^# (.*)$', text, re.M)
    title = tm.group(1) if tm else f'Feature {n} ADR'
    title = re.sub(rf'^Feature {n} — ', f'Feature {n} design: ', title)
    return [{'type_tag': 'decision', 'title': title, 'text': f'{reason} {impact}', 'source_task': f'feature-{n}',
             'status': 'active', 'pointer': rel(file)}]


# Last assistant turn of a Claude Code transcript (JSONL): only explicitly-marked lines are candidates (DECISION:/FACT:/BUGFIX:/DEPENDENCY:/CONVENTION:)
def from_transcript(file, default_task):
    last = ''
    with open(file, 'r', encoding='utf8') as f:
        for line in f.read().split('\n'):
            if not line.strip():
                continue
            try:
                j = json.loads(line)
                msg = j.get('message', j)
                if j.get('type') == 'assistant' or msg.get('role') == 'assistant':
                    c = msg.get('content')
                    if isinstance(c, str):
                        t = c
                    elif isinstance(c, list):
                        t = '\n'.join(b.get('text', '') for b in c if b.get('type') == 'text')
                    else:
                        t = ''
                    if t:
                        last = t
            except Exception:
                pass
    mapping = {'DECISION': 'decision', 'FACT': 'fact', 'BUGFIX': 'bugfix', 'DEPENDENCY': 'dependency', 'CONVENTION': 'convention'}
    out = []
    for m in re.finditer(r'^(DECISION|FACT|BUGFIX|DEPENDENCY|CONVENTION):\s*(.+)$', last, re.M):
        title = re.split(r'[.:—-]', m.group(2))[0][:80].strip()
        out.append({'type_tag': mapping[m.group(1)], 'title': title, 'text': m.group(2).strip(),
                    'source_task': default_task, 'status': 'active', 'pointer': 'transcript-turn'})
    return out


def all_repo_candidates():
    out = []
    for f in list_dir('pipeline/decisions', r'^feature-\d+-decisions\.md$'):
        out += from_decision_log(f)
    for f in list_dir('pipeline/bugs_finding', r'\.md$'):
        out += from_bug_findings(f)
    for f in list_dir('pipeline/features', r'^feature-\d+-.*\.md$'):
        out += from_feature_spec(f)
    for f in list_dir('.github/rules', r'\.md$'):
        out += from_rule(f)
    for f in list_dir('pipeline/adr', r'^feature-\d+-adr\.md$'):
        out += from_adr(f)
    return out
