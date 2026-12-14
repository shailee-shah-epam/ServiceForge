---
name: dead-code-analysis
description: Reachability-based dead-code classification, the four false-positive checks, and the exclusion-list format that routing and scope consume.
---
# Dead code - reachability, not intuition

Step 0: `python3 tools/deadcode.py` -> `raw/dead-code-candidates-raw.md` (candidates only; an unverified candidate is a risk, not a finding).

## Verify each candidate
Classify: `unreachable` | `deprecated` | `superseded` (name the replacement) | `test-only`.
**Four ways live code looks dead - check ALL for every candidate and record the result:**
1. **Dynamic dispatch** - reflection, factories, lookup tables, polymorphism (same name in several classes), `getattr`/`Class.forName`.
2. **Config-driven** - referenced from XML/YAML/properties/DI wiring/job schedules/DB rows.
3. **Test-only** - reachable solely from the test suite (not dead for the build; decide explicitly).
4. **Called from outside** - public API, exported library surface, scheduled/queue entry, other repo.
Search the repo for each; cite what you searched.

## Output: `modernization/e1/analyse/dead-code-exclusion.md`
Exactly this table (the planner script parses it):
`| Level | Target | Decision | Reason | Evidence |` with Level = `module|file|symbol`, Decision = `EXCLUDE` or `FALSE-POSITIVE (kept)`.
- Publish the false positives too, so the call stays reviewable.
- Only `EXCLUDE` rows at Level module/file remove scope downstream; symbol rows are informational for the module's owner.
- **Exclusion is not deletion.** Never touch the source tree.
After writing it: rebuild the graph on the cleaned view (`python3 tools/codegraph.py build`), note the delta, and write `analyse/code-graph.md` (declare evidence tier, entry points, boundaries, unresolved dispatch).
