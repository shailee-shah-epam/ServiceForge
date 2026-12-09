const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const { tracker, STATE } = require('./orchestration-progress.cjs');

function setup() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'serviceforge-progress-'));
  const write = (name, contents = 'artifact') => {
    const file = path.join(root, name);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, contents);
  };
  write(STATE, JSON.stringify({ version: 1, features: {} }));
  const api = tracker(root);
  api.init('9', 'pipeline/features/feature-9-test.md');
  return { root, write, api };
}

test('requires artifacts and recorded approval, and resumes in-progress work', () => {
  const { root, write, api } = setup();
  try {
    api.start('9', 1);
    assert.match(api.resume('9'), /in_progress/);
    assert.throws(() => api.finish('9', 1, 'READY'), /Missing artifacts/);
    write('pipeline/features/feature-9-test.md', '## Artifacts');
    write('pipeline/requirements/feature-9-requirements.md');
    api.finish('9', 1, 'READY');
    assert.match(api.resume('9'), /HG-1/);
    write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |\n| HG-1 | REJECTED |');
    assert.throws(() => api.start('9', 2), /HG-1/);
    write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |');
    api.start('9', 2);
    assert.match(api.resume('9'), /Phase 2.*in_progress/);
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
});

test('persists and limits developer retries after review', () => {
  const { root, write, api } = setup();
  try {
    const files = ['pipeline/features/feature-9-test.md', 'pipeline/requirements/feature-9-requirements.md',
      'pipeline/adr/feature-9-adr.md', 'pipeline/decisions/feature-9-decisions.md',
      'pipeline/adr/feature-9-design-review.md', 'pipeline/plans/feature-9-plan.md',
      'backend/src/main/Change.java', 'pipeline/reviews/feature-9-code-review.md'];
    files.forEach(name => write(name, '## Artifacts'));
    for (let phase = 1; phase <= 5; phase++) {
      api.start('9', phase);
      api.finish('9', phase, 'READY', ...(phase === 5 ? [files[6]] : []));
      if (phase === 1) write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |');
      if (phase === 4) write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |\n| HG-3 | APPROVED |');
    }
    for (let attempt = 0; attempt < 3; attempt++) {
      api.start('9', 6);
      api.finish('9', 6, 'CHANGES-REQUIRED');
      if (attempt < 2) {
        tracker(root).rework('9');
        api.start('9', 5);
        api.finish('9', 5, 'READY', files[6]);
      }
    }
    assert.match(api.resume('9'), /retry limit.*HG-4/);
    assert.throws(() => api.rework('9'), /retry limit/);
    assert.throws(() => api.resolve('9', 6), /HG-4/);
    write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |\n| HG-3 | APPROVED |\n| HG-4 | APPROVED |');
    api.resolve('9', 6);
    assert.match(api.resume('9'), /Phase 7.*ready/);
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
});

test('design refinement and rejected gates reopen the correct phases', () => {
  const { root, write, api } = setup();
  try {
    for (const name of ['pipeline/features/feature-9-test.md', 'pipeline/requirements/feature-9-requirements.md',
      'pipeline/adr/feature-9-adr.md', 'pipeline/decisions/feature-9-decisions.md', 'pipeline/adr/feature-9-design-review.md']) write(name);
    api.start('9', 1); api.finish('9', 1, 'READY');
    write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |');
    api.start('9', 2); api.finish('9', 2, 'READY');
    api.start('9', 3);
    api.finish('9', 3, 'REFINE');
    assert.match(api.resume('9'), /rework/);
    api.rework('9');
    assert.match(api.resume('9'), /Phase 2.*ready/);
    api.start('9', 2);
    api.finish('9', 2, 'READY');
    api.start('9', 3);
    api.finish('9', 3, 'REFINE');
    api.rework('9');
    api.start('9', 2); api.finish('9', 2, 'READY');
    api.start('9', 3); api.finish('9', 3, 'REFINE');
    assert.match(api.resume('9'), /design retry limit.*HG-2/);
    assert.throws(() => api.rework('9'), /design retry limit/i);
    assert.throws(() => api.resolve('9', 3), /HG-2/);
    write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |\n| HG-2 | APPROVED |');
    api.resolve('9', 3);
    assert.match(api.resume('9'), /Phase 4.*ready/);
    write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | REJECTED |');
    api.reopen('9', 1, 'HG-1');
    assert.match(api.resume('9'), /Phase 1.*ready/);
    api.start('9', 1);
    api.finish('9', 1, 'READY');
    assert.match(api.resume('9'), /HG-1/);
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
});

test('verification failure restarts review loop and HG-5 stays pending', () => {
  const { root, write, api } = setup();
  try {
    const files = ['pipeline/features/feature-9-test.md', 'pipeline/requirements/feature-9-requirements.md',
      'pipeline/adr/feature-9-adr.md', 'pipeline/decisions/feature-9-decisions.md',
      'pipeline/adr/feature-9-design-review.md', 'pipeline/plans/feature-9-plan.md',
      'backend/src/main/Change.java', 'pipeline/reviews/feature-9-code-review.md',
      'pipeline/verification/feature-9-verification.md', 'backend/src/test/ChangeTest.java', 'pipeline/pr/feature-9-pr.md'];
    files.forEach(name => write(name, '## Artifacts'));
    for (let phase = 1; phase <= 6; phase++) {
      api.start('9', phase);
      api.finish('9', phase, phase === 6 ? 'APPROVE' : 'READY', ...(phase === 5 ? [files[6]] : []));
      if (phase === 1) write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |');
      if (phase === 4) write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |\n| HG-3 | APPROVED |');
    }
    api.start('9', 7);
    api.finish('9', 7, 'FAIL');
    assert.match(api.resume('9'), /rework/);
    api.rework('9');
    assert.match(api.resume('9'), /Phase 5.*ready/);
    api.start('9', 5); api.finish('9', 5, 'READY', files[6]);
    api.start('9', 6); api.finish('9', 6, 'APPROVE');
    api.start('9', 7);
    assert.throws(() => api.finish('9', 7, 'PASS'), /test files/);
    api.finish('9', 7, 'PASS', files[9]);
    api.start('9', 8); api.finish('9', 8, 'READY');
    assert.match(api.resume('9'), /awaiting HG-5/);
    write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |\n| HG-3 | APPROVED |\n| HG-5 | APPROVED |');
    assert.match(api.resume('9'), /HG-5 approved/);
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
});

test('old approvals and deleted artifacts cannot authorize resumed work', () => {
  const { root, write, api } = setup();
  try {
    write('pipeline/features/feature-9-test.md');
    write('pipeline/requirements/feature-9-requirements.md');
    write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |');
    api.start('9', 1); api.finish('9', 1, 'READY');
    assert.match(api.resume('9'), /HG-1/);
    write('pipeline/approvals/feature-9-approvals.md', '| HG-1 | APPROVED |\n| HG-1 | APPROVED |');
    assert.match(api.resume('9'), /Phase 2.*ready/);
    fs.unlinkSync(path.join(root, 'pipeline/requirements/feature-9-requirements.md'));
    assert.match(api.resume('9'), /artifacts missing/);
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
});