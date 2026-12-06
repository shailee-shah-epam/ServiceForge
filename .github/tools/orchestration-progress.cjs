const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const STATE = 'pipeline/state/orchestration-progress.json';
const NAMES = ['requirements', 'design', 'design-review', 'planning', 'implementation', 'code-review', 'verification', 'pr'];
const SUCCESS = ['READY', 'READY', 'READY', 'READY', 'READY', 'APPROVE', 'PASS', 'READY'];
const VERDICTS = [
  ['READY', 'BLOCKED'], ['READY', 'BLOCKED'], ['READY', 'REFINE', 'NEEDS-HUMAN'],
  ['READY', 'BLOCKED'], ['READY', 'BLOCKED'], ['APPROVE', 'CHANGES-REQUIRED', 'NEEDS-HUMAN'],
  ['PASS', 'FAIL', 'BLOCKED'], ['READY', 'BLOCKED']
];

function tracker(root = ROOT) {
  const statePath = path.join(root, STATE);
  const load = () => JSON.parse(fs.readFileSync(statePath, 'utf8'));
  const save = state => {
    const temporary = `${statePath}.${process.pid}.tmp`;
    fs.writeFileSync(temporary, `${JSON.stringify(state, null, 2)}\n`);
    fs.renameSync(temporary, statePath);
  };
  const fileExists = name => {
    const absolute = path.resolve(root, name);
    if (!fs.existsSync(absolute) || !fs.statSync(absolute).isFile()) return false;
    const relative = path.relative(fs.realpathSync(root), fs.realpathSync(absolute));
    return relative !== '' && !relative.startsWith('..' + path.sep) && relative !== '..' && !path.isAbsolute(relative);
  };
  const feature = (state, id) => {
    if (!state.features[id]) throw new Error(`Unknown feature ${id}; initialize it first`);
    return state.features[id];
  };
  const gateRows = (id, gate) => {
    const file = path.join(root, `pipeline/approvals/feature-${id}-approvals.md`);
    if (!fs.existsSync(file)) return [];
    const rows = fs.readFileSync(file, 'utf8').split(/\r?\n/).map(line => line.split('|').map(cell => cell.trim()));
    return rows.filter(cells => cells[1] === gate);
  };
  const gateDecision = (id, gate) => {
    const rows = gateRows(id, gate);
    return rows.length ? rows[rows.length - 1][2] : null;
  };
  const approved = (item, id, gate) => gateDecision(id, gate) === 'APPROVED' &&
    gateRows(id, gate).length > (item.gateBaselines[gate] ?? 0);
  const required = (item, id, index, extras = []) => {
    const prefix = `feature-${id}`;
    const artifacts = [
      [item.spec, `pipeline/requirements/${prefix}-requirements.md`],
      [`pipeline/adr/${prefix}-adr.md`, `pipeline/decisions/${prefix}-decisions.md`],
      [`pipeline/adr/${prefix}-design-review.md`],
      [`pipeline/plans/${prefix}-plan.md`],
      [item.spec, `pipeline/decisions/${prefix}-decisions.md`, ...extras],
      [`pipeline/reviews/${prefix}-code-review.md`],
      [`pipeline/verification/${prefix}-verification.md`, ...extras],
      [`pipeline/pr/${prefix}-pr.md`]
    ][index];
    if ((index === 4 || index === 6) && extras.length === 0) {
      throw new Error(index === 4 ? 'Provide the changed code files' : 'Provide the test files');
    }
    const missing = artifacts.filter(name => !fileExists(name));
    if (missing.length) throw new Error(`Missing artifacts: ${missing.join(', ')}`);
    if (index === 4 && !/artifacts/i.test(fs.readFileSync(path.join(root, item.spec), 'utf8'))) {
      throw new Error('Spec must contain its Artifacts section');
    }
    return artifacts;
  };
  const gateFor = (item, index) => {
    if (index === 1) return 'HG-1';
    if (index === 3 && item.phases[2].verdict === 'NEEDS-HUMAN') return 'HG-2';
    if (index === 4) return 'HG-3';
    if (index === 6 && item.phases[5].verdict === 'NEEDS-HUMAN') return 'HG-4';
    return null;
  };
  const assertPrerequisites = (item, id, index) => {
    for (let previous = 0; previous < index; previous++) {
      const phase = item.phases[previous];
      if (phase.status !== 'completed') throw new Error(`Phase ${previous + 1} is not completed`);
      const missing = phase.artifacts.filter(name => !fileExists(name));
      if (missing.length) throw new Error(`Phase ${previous + 1} artifacts missing: ${missing.join(', ')}`);
    }
    for (let next = 0; next <= index; next++) {
      const gate = gateFor(item, next);
      if (gate && !approved(item, id, gate)) throw new Error(`${gate} requires a new approved last recorded row`);
    }
  };
  const phaseIndex = value => {
    const number = Number(value);
    if (!Number.isInteger(number) || number < 1 || number > NAMES.length) throw new Error('Phase must be 1 through 8');
    return number - 1;
  };
  const resetFrom = (item, index) => {
    for (let current = index; current < NAMES.length; current++) {
      Object.assign(item.phases[current], { status: current === index ? 'ready' : 'pending', verdict: null, artifacts: [] });
    }
  };

  return {
    init(id, spec, jira = '', branch = '') {
      if (!/^[1-9]\d*$/.test(id)) throw new Error('Feature ID must be a positive integer');
      if (!new RegExp(`^pipeline/features/feature-${id}-[^/\\\\]+\\.md$`).test(spec)) throw new Error('Provide the feature spec path');
      const state = load();
      if (state.features[id]) throw new Error(`Feature ${id} already exists`);
      state.features[id] = { spec, jira, branch, designRetries: 0, reviewRetries: 0, gateBaselines: {}, phases: NAMES.map((name, index) => ({
        name, status: index === 0 ? 'ready' : 'pending', verdict: null, artifacts: []
      })) };
      save(state);
    },
    start(id, number) {
      const state = load(), item = feature(state, id), index = phaseIndex(number), phase = item.phases[index];
      if (!['ready', 'in_progress', 'failed'].includes(phase.status)) throw new Error(`Cannot start phase ${number}: ${phase.status}`);
      if ((index === 5 && ['CHANGES-REQUIRED', 'NEEDS-HUMAN'].includes(phase.verdict)) ||
          (index === 6 && phase.verdict === 'FAIL') || (index === 2 && ['REFINE', 'NEEDS-HUMAN'].includes(phase.verdict))) {
        throw new Error('Use rework or resolve before restarting this phase');
      }
      assertPrerequisites(item, id, index);
      phase.status = 'in_progress';
      phase.verdict = null;
      save(state);
    },
    finish(id, number, verdict, ...extras) {
      const state = load(), item = feature(state, id), index = phaseIndex(number), phase = item.phases[index];
      if (phase.status !== 'in_progress') throw new Error('Phase must be in progress');
      assertPrerequisites(item, id, index);
      if (!VERDICTS[index].includes(verdict)) throw new Error(`Invalid verdict ${verdict}`);
      if (verdict === SUCCESS[index]) {
        phase.artifacts = required(item, id, index, extras);
        phase.status = 'completed';
        const gate = { 0: 'HG-1', 3: 'HG-3', 7: 'HG-5' }[index];
        if (gate) item.gateBaselines[gate] = gateRows(id, gate).length;
        if (index + 1 < NAMES.length) item.phases[index + 1].status = 'ready';
      } else {
        if ((index === 2 && verdict !== 'READY') || (index === 5 && verdict !== 'APPROVE')) {
          phase.artifacts = required(item, id, index);
        }
        if (index === 6 && verdict === 'FAIL') {
          const report = `pipeline/verification/feature-${id}-verification.md`;
          if (!fileExists(report)) throw new Error(`Missing artifacts: ${report}`);
          phase.artifacts = [report];
        }
        phase.status = 'failed';
        if (index === 2 && ['REFINE', 'NEEDS-HUMAN'].includes(verdict)) item.gateBaselines['HG-2'] = gateRows(id, 'HG-2').length;
        if (index === 5 && (verdict === 'NEEDS-HUMAN' || (verdict === 'CHANGES-REQUIRED' && item.reviewRetries >= 2))) {
          item.gateBaselines['HG-4'] = gateRows(id, 'HG-4').length;
        }
      }
      phase.verdict = verdict;
      save(state);
    },
    rework(id) {
      const state = load(), item = feature(state, id), review = item.phases[5], verification = item.phases[6];
      if (item.phases[2].status === 'failed' && item.phases[2].verdict === 'REFINE') {
        if (item.designRetries >= 2) throw new Error('Design retry limit reached; request HG-2');
        item.designRetries++;
        resetFrom(item, 1);
        save(state);
        return;
      } else if (review.status === 'failed' && review.verdict === 'CHANGES-REQUIRED') {
        if (item.reviewRetries >= 2) throw new Error('Review retry limit reached; request HG-4');
        item.reviewRetries++;
      } else if (verification.status === 'failed' && verification.verdict === 'FAIL') {
        item.reviewRetries = 0;
      } else {
        throw new Error('Rework requires CHANGES-REQUIRED or verification FAIL');
      }
      resetFrom(item, 4);
      save(state);
    },
    reopen(id, number, gate) {
      const state = load(), item = feature(state, id), index = phaseIndex(number);
      const gateOwners = { 'HG-1': 0, 'HG-2': 2, 'HG-3': 3, 'HG-4': 5, 'HG-5': 7 };
      if (!(gate in gateOwners) || gateDecision(id, gate) !== 'REJECTED') throw new Error('A recorded rejected gate is required');
      if (index > gateOwners[gate] || item.phases[gateOwners[gate]].status === 'pending') throw new Error('Invalid phase for this gate rejection');
      resetFrom(item, index);
      save(state);
    },
    resolve(id, number) {
      const state = load(), item = feature(state, id), index = phaseIndex(number), phase = item.phases[index];
      const gate = index === 2 ? 'HG-2' : index === 5 ? 'HG-4' : null;
        if (!gate || phase.status !== 'failed' || (phase.verdict !== 'NEEDS-HUMAN' &&
          !(index === 2 && phase.verdict === 'REFINE' && item.designRetries >= 2) &&
          !(index === 5 && phase.verdict === 'CHANGES-REQUIRED' && item.reviewRetries >= 2))) {
        throw new Error('No eligible escalation to resolve');
      }
        assertPrerequisites(item, id, index);
      if (!approved(item, id, gate)) throw new Error(`${gate} requires a new approved last recorded row`);
      phase.artifacts = required(item, id, index);
      phase.status = 'completed';
      phase.verdict = 'NEEDS-HUMAN';
      item.phases[index + 1].status = 'ready';
      save(state);
    },
    resume(id) {
      const item = feature(load(), id);
      const index = item.phases.findIndex(phase => phase.status !== 'completed');
      if (index === -1) {
        try { assertPrerequisites(item, id, NAMES.length); } catch (error) { return `BLOCKED: ${error.message}`; }
        return approved(item, id, 'HG-5') ? 'All phases completed; HG-5 approved' : 'All artifacts completed; awaiting HG-5 approval';
      }
      const phase = item.phases[index];
      try { assertPrerequisites(item, id, index); } catch (error) { return `BLOCKED: ${error.message}`; }
      if (index === 5 && phase.verdict === 'CHANGES-REQUIRED') return item.reviewRetries >= 2 ? 'BLOCKED: review retry limit reached; request HG-4' : 'Run rework to start the next developer retry';
      if ((index === 2 || index === 5) && phase.verdict === 'NEEDS-HUMAN') return `BLOCKED: request ${index === 2 ? 'HG-2' : 'HG-4'} and resolve`;
      if (index === 2 && phase.verdict === 'REFINE') return item.designRetries >= 2 ? 'BLOCKED: design retry limit reached; request HG-2' : 'Run rework to return findings to the architect';
      if (index === 6 && phase.verdict === 'FAIL') return 'Run rework to return to the developer';
      return `Phase ${index + 1} (${phase.name}): ${phase.status}; use start to resume`;
    }
  };
}

if (require.main === module) {
  const [command, ...args] = process.argv.slice(2);
  const api = tracker();
  if (!['init', 'start', 'finish', 'rework', 'reopen', 'resolve', 'resume'].includes(command)) {
    console.error('Usage: node .github/tools/orchestration-progress.cjs <init|start|finish|rework|reopen|resolve|resume> <feature-number> [arguments]');
    process.exitCode = 1;
  } else {
    try { console.log(api[command](...args) || 'Progress updated'); }
    catch (error) { console.error(`BLOCKED: ${error.message}`); process.exitCode = 1; }
  }
}

module.exports = { tracker, STATE };