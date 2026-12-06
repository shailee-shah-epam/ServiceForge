const test = require('node:test');
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { decide } = require('./protect-approvals.cjs');

test('denies direct edits to approval records with Windows or Unix paths', () => {
  for (const filePath of ['pipeline/approvals/feature-2-approvals.md', 'C:\\repo\\pipeline\\approvals\\feature-2-approvals.md']) {
    assert.equal(decide({ toolName: 'edit', toolArgs: { filePath } }).permissionDecision, 'deny');
  }
});

test('denies approval paths in patch and JSON encoded arguments', () => {
  assert.equal(decide({ toolName: 'apply_patch', toolArgs: '*** Update File: pipeline/approvals/feature-2-approvals.md' }).permissionDecision, 'deny');
  assert.equal(decide({ toolName: 'create_file', toolArgs: JSON.stringify({ filePath: 'pipeline/approvals/feature-2-approvals.md' }) }).permissionDecision, 'deny');
  assert.equal(decide({ toolName: 'str_replace_editor', toolArgs: { path: 'pipeline/approvals/feature-2-approvals.md' } }).permissionDecision, 'deny');
  assert.equal(decide({ toolName: 'apply_patch', toolArgs: '*** Move to: pipeline/approvals/feature-2-approvals.md' }).permissionDecision, 'deny');
});

test('denies terminal commands that explicitly target approval files', () => {
  assert.equal(decide({ toolName: 'run_in_terminal', toolArgs: { command: 'Set-Content pipeline/approvals/feature-2-approvals.md approved' } }).permissionDecision, 'deny');
  assert.equal(decide({ toolName: 'execute', toolArgs: { command: 'echo approved > pipeline/approvals/feature-2-approvals.md' } }).permissionDecision, 'deny');
  assert.deepEqual(decide({ toolName: 'run_in_terminal', toolArgs: { command: 'python .github/tools/orchestration_progress.py record-approval 2 HG-1 APPROVED' } }), {});
});

test('does not block reads or unrelated edits', () => {
  assert.deepEqual(decide({ toolName: 'read', toolArgs: { filePath: 'pipeline/approvals/feature-2-approvals.md' } }), {});
  assert.deepEqual(decide({ toolName: 'edit', toolArgs: { filePath: 'pipeline/features/feature-2.md' } }), {});
  assert.deepEqual(decide({ toolName: 'edit', toolArgs: { filePath: 'README.md', content: 'See pipeline/approvals/ for decisions.' } }), {});
});

test('rejects malformed event data', () => {
  assert.throws(() => decide({ toolArgs: {} }), /Missing toolName/);
});

test('configured hook accepts stdin and returns a Copilot decision', () => {
  const config = require('./guardrails.json');
  assert.equal(config.version, 1);
  assert.equal(config.hooks.preToolUse[0].command, 'node .github/hooks/protect-approvals.cjs');
  const result = spawnSync(process.execPath, [require.resolve('./protect-approvals.cjs')], {
    input: JSON.stringify({ toolName: 'edit', toolArgs: { path: 'pipeline/approvals/test.md' } }),
    encoding: 'utf8'
  });
  assert.equal(result.status, 0);
  assert.equal(JSON.parse(result.stdout).permissionDecision, 'deny');
});