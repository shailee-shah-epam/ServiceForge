const fs = require('node:fs');

const approvalPath = /(?:^|[\s\\/])pipeline[\\/]approvals(?:[\\/]|$)/i;
const editTool = /(?:^|[._/])(edit|write|create|delete|apply_patch|str_replace_editor|replace_string_in_file|multi_replace_string_in_file|insert_edit_into_file|create_file)(?:$|[._/])/i;
const commandTool = /^(execute|run_in_terminal|terminal|bash|powershell)$/i;

function containsApprovalPath(value, key = '') {
  if (typeof value === 'string') {
    if (/path|uri/i.test(key)) return approvalPath.test(value);
    return value.split(/\r?\n/).some(line => /^\*\*\* (?:(?:Add|Update|Delete) File|Move to):/.test(line) && approvalPath.test(line));
  }
  if (Array.isArray(value)) return value.some(item => containsApprovalPath(item, key));
  if (value && typeof value === 'object') return Object.entries(value).some(([name, item]) => containsApprovalPath(item, name));
  return false;
}

function containsApprovalPathText(value) {
  if (typeof value === 'string') return approvalPath.test(value);
  if (Array.isArray(value)) return value.some(containsApprovalPathText);
  if (value && typeof value === 'object') return Object.values(value).some(containsApprovalPathText);
  return false;
}

function decide(event) {
  if (typeof event.toolName !== 'string') throw new Error('Missing toolName');
  let args = event.toolArgs;
  if (typeof args === 'string') {
    try { args = JSON.parse(args); } catch {}
  }
  if (editTool.test(event.toolName) && containsApprovalPath(args)) {
    return {
      permissionDecision: 'deny',
      permissionDecisionReason: 'Approval records must be written by a human, not an agent editing tool.'
    };
  }
  if (commandTool.test(event.toolName) && containsApprovalPathText(args)) {
    return {
      permissionDecision: 'deny',
      permissionDecisionReason: 'Use the orchestration tracker to record approval decisions.'
    };
  }
  return {};
}

if (require.main === module) {
  try {
    process.stdout.write(JSON.stringify(decide(JSON.parse(fs.readFileSync(0, 'utf8')))));
  } catch (error) {
    process.stderr.write(`Approval guard failed: ${error.message}\n`);
    process.exitCode = 1;
  }
}

module.exports = { decide };