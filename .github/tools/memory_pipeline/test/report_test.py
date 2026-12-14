import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config as cfg
import lifecycle
import ledger
import store
import token_report
from read_path import retrieve, render, line
from write_path import ingest


class ReportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / 'memory_store.json'
        settings = patch.multiple(cfg, STORE_PATH=self.path, ROOT=self.root)
        settings.start()
        self.addCleanup(settings.stop)
        environment = patch.dict(os.environ, MEMORY_LEDGER_SOURCE='live', MEMORY_BRANCH='main')
        environment.start()
        self.addCleanup(environment.stop)
        self.namespace = 'serviceforge:main:dev'
        ingest([{'type_tag': 'decision', 'title': 'Travel buffer', 'text':
                 'Booked jobs reserve 45 minutes of travel buffer because technicians drive between sites.',
                 'pointer': 'decisions.md', 'source_task': 'feature-1', 'status': 'active'}], namespace=self.namespace)
        self.memory = store.list_()[0]

    def test_report_displays_ids_for_snapshots_legacy_entries_and_updates(self):
        retrieve(prompt='travel buffer', namespace=self.namespace)
        ledger.append('read', {'tokens': 8, 'baseline_tokens': 9,
                              'retrieved': [{'id': self.memory['id']}, {'id': 'mem_unknown'}],
                              'skipped': [{'id': self.memory['id'], 'reason': 'near-duplicate of ' + self.memory['id']}]})
        store.set_status(self.memory['id'], 'resolved')
        ingest([{'type_tag': 'decision', 'title': 'Travel buffer', 'text': self.memory['summary'],
                 'pointer': 'decisions.md'}], namespace=self.namespace)
        lifecycle.report()
        report = (self.root / 'memory-usage-report.md').read_text(encoding='utf-8')
        self.assertIn(self.memory['id'], report)
        self.assertIn('mem_unknown', report)
        self.assertIn('near-duplicate of ' + self.memory['id'], report)
        self.assertNotIn(self.memory['summary'], report)
        self.assertNotIn('source: decisions.md', report)
        self.assertIn('active -> resolved', report)
        self.assertIn('skipped', report)
        self.assertIn('legacy summary-only', report)

    def test_estimated_tokens_and_comparable_baseline(self):
        result = retrieve(prompt='travel buffer', namespace=self.namespace)
        event = ledger.read()[-1]
        baseline = render([line(self.memory, 2)], self.namespace, result['ceiling'])[1]
        self.assertEqual(event['baseline_tokens'], baseline)
        self.assertEqual(sum(item['tokens'] for item in result['items']), result['tokens'])
        self.assertEqual(event['token_method'], 'ceil(characters/3.5)')
        ledger.append('read', {'tokens': 10, 'baseline_tokens': 9999})
        lifecycle.report()
        report = (self.root / 'memory-usage-report.md').read_text(encoding='utf-8')
        self.assertIn(f'With memory: {result["tokens"]}; hypothetical full-store: {baseline}', report)
        self.assertIn('Comparable rendered-block events: 1', report)
        self.assertIn('Actual provider usage and cost: unavailable', report)

    def test_single_canonical_audit_preserves_legacy_evidence(self):
        (self.root / 'memory_audit.md').write_text('Old findings', encoding='utf-8')
        (self.root / 'memory_audit.json').write_text('{"old": true}', encoding='utf-8')
        lifecycle.write_audit('# Current audit\n')
        report = (self.root / 'memory-audit-report.md').read_text(encoding='utf-8')
        self.assertIn('Old findings', report)
        self.assertIn('Not current verification evidence', report)
        self.assertEqual([path.name for path in self.root.glob('*audit*')], ['memory-audit-report.md'])
        lifecycle.write_audit('# Updated audit\n')
        self.assertEqual([path.name for path in self.root.glob('*audit*')], ['memory-audit-report.md'])
        self.assertIn('Old findings', (self.root / 'memory-audit-report.md').read_text(encoding='utf-8'))

    def test_completion_requires_saved_publication_and_runs_one_generator(self):
        arguments = ['lifecycle.py', 'complete', '9', '8']
        with patch.object(sys, 'argv', arguments), patch.object(lifecycle.subprocess, 'run') as run:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                lifecycle.main()
            run.assert_not_called()
        state_path = self.root / 'pipeline/state/orchestration-progress.json'
        state_path.parent.mkdir(parents=True)
        state_path.write_text(json.dumps({'features': {'9': {'phases': [{}] * 7 +
                              [{'status': 'completed', 'publicationUrl': 'https://github.com/example/repo/pull/42'}]}}}), encoding='utf-8')
        before = state_path.read_bytes()
        with patch.object(sys, 'argv', arguments), patch.object(lifecycle.extract, 'all_repo_candidates', return_value=[]), \
                patch.object(lifecycle.subprocess, 'run') as run:
            run.return_value.returncode = 1
            self.assertEqual(lifecycle.main(), 1)
            run.assert_called_once()
            self.assertTrue(run.call_args.args[0][1].endswith('validate\\audit.py') or
                            run.call_args.args[0][1].endswith('validate/audit.py'))
        self.assertEqual(state_path.read_bytes(), before)

    def test_usage_only_refresh_does_not_generate_audit(self):
        with patch.object(sys, 'argv', ['lifecycle.py', 'report']), patch.object(lifecycle.subprocess, 'run') as run:
            self.assertEqual(lifecycle.main(), 0)
            run.assert_not_called()
        self.assertTrue((self.root / 'memory-usage-report.md').exists())
        self.assertFalse((self.root / 'memory-audit-report.md').exists())

    def test_report_refresh_preserves_historical_ledger_bytes_and_events(self):
        historical = [{'ts': f'2026-12-09T06:05:0{index}Z', 'kind': 'read',
                       'agent': 'developer-agent', 'feature': 2, 'tokens': 8,
                       'baseline_tokens': 99, 'retrieved': [{'id': self.memory['id']}],
                       'skipped': []} for index in range(7)]
        historical.append({'ts': '2026-12-09T06:06:00Z', 'kind': 'write',
                           'added': 1, 'items': [{'id': self.memory['id'], 'outcome': 'added'}]})
        probes = [{'kind': 'read', 'source': source, 'tokens': 10, 'baseline_tokens': 20,
                   'baseline_method': 'full rendered readable store', 'retrieved': [], 'skipped': []}
                  for source in ('live', 'test', 'demo')]
        events = historical + probes
        ledger_path = Path(ledger.path())
        before = ('\r\n'.join(json.dumps(event, indent=None) for event in events) + '\r\n').encode('utf-8')
        ledger_path.write_bytes(before)
        for _ in range(2):
            with patch.object(sys, 'argv', ['lifecycle.py', 'report']):
                self.assertEqual(lifecycle.main(), 0)
            lifecycle.write_audit('# Current standalone audit\n')
            self.assertEqual(ledger_path.read_bytes(), before)
            self.assertEqual(ledger.read(), events)
        report = (self.root / 'memory-usage-report.md').read_text(encoding='utf-8')
        self.assertIn('Live retrieval events: 8', report)
        self.assertIn('Comparable rendered-block events: 1', report)
        self.assertEqual(report.count('| developer-agent | 2 | ' + self.memory['id']), 7)
        self.assertNotIn('source: decisions.md', report)
        self.assertIn('legacy summary-only', report)
        self.assertIn('added 1', report)
        self.assertIn('do not demonstrate meaningful savings', report)
        self.assertIn(self.memory['id'], report)

    def test_usage_cli_refresh_preserves_ledger_bytes(self):
        before = Path(ledger.path()).read_bytes()
        result = subprocess.run([sys.executable, str(Path(lifecycle.__file__)), 'report'],
                                env=dict(os.environ, MEMORY_STORE=str(self.path)),
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(ledger.path()).read_bytes(), before)

    def test_feature_token_report_is_read_only_and_per_agent(self):
        retrieve(prompt='travel buffer', feature=2, namespace=self.namespace, agent='ba-agent')
        before = Path(ledger.path()).read_bytes()
        path = token_report.write(2, 'final')
        text = path.read_text(encoding='utf-8')
        self.assertEqual(path.name, 'feature-2-token-report.md')
        self.assertIn('ba-agent', text)
        self.assertIn('not provider usage', text)
        self.assertEqual(Path(ledger.path()).read_bytes(), before)
        self.assertFalse((self.root / 'memory-audit-report.md').exists())


if __name__ == '__main__':
    unittest.main()