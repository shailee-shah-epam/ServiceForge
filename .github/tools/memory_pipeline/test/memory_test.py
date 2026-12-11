#!/usr/bin/env python3
# Run: python .github/tools/memory_pipeline/test/memory_test.py
import os
import sys
import json
import time
import tempfile
import unittest
import subprocess

tmp = tempfile.mkdtemp(prefix='sf-mem-')
os.environ['MEMORY_STORE'] = os.path.join(tmp, 'store.json')
os.environ['MEMORY_REPO'] = 'serviceforge'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import config as cfg
from filter import evaluate
from tokens import estimate
from write_path import ingest
from read_path import retrieve
import store
from promote import promote
from summarize import summarize

MAIN = 'serviceforge:main:dev'
BRANCH = 'serviceforge:feature/SF-2-parts:dev'
OTHER = 'serviceforge:feature/SF-9-other:dev'


def cand(**over):
    base = {'type_tag': 'decision', 'title': 'Buffer',
            'text': 'Every booked job reserves an additional 45 minute travel buffer because technicians must drive to the next site.',
            'source_task': 'feature-1', 'status': 'active', 'pointer': 'x.md'}
    base.update(over)
    return base


def fresh():
    for f in [cfg.STORE_PATH, str(cfg.STORE_PATH) + '.lock']:
        try:
            os.unlink(f)
        except OSError:
            pass


class MemoryTests(unittest.TestCase):
    def test_task_relevance_not_feature_popularity(self):
        fresh()
        ingest([cand()], namespace=MAIN)
        for prompt in ['', 'the and for', 'sourdough recipe oven hydration starter']:
            result = retrieve(prompt=prompt, feature=1, namespace=MAIN)
            self.assertEqual(result['injection'], '')
            self.assertEqual(result['tokens'], 0)

    def test_wrapper_accounts_for_assembled_estimate(self):
        fresh()
        ingest([cand()], namespace=MAIN)
        result = retrieve(prompt='travel buffer booked jobs', namespace=MAIN)
        self.assertTrue(result['items'])
        self.assertIn(f'used="{result["tokens"]:04d}"', result['injection'])
        self.assertEqual(result['tokens'], estimate(result['injection']))
        for ceiling in (0, 1, 40, 100, 500):
            bounded = retrieve(prompt='travel buffer booked jobs', namespace=MAIN, ceiling=ceiling)
            self.assertLessEqual(bounded['tokens'], ceiling)
            self.assertEqual(sum(item['tokens'] for item in bounded['items']), bounded['tokens'])

    def test_incidental_match_cannot_rescue_popular_memory(self):
        fresh()
        ingest([cand(title='Popular accounting decision', text='Booked jobs account for travel because technicians drive between sites.')], namespace=MAIN)
        result = retrieve(prompt='memory retrieval token accounting readable usage reports canonical audit saved publication',
                          feature=1, namespace=MAIN)
        self.assertEqual(result['injection'], '')

    def test_01_ma_w2_filter_discards(self):
        """[MA-W2] filter: discards raw stdout, stack traces, chatter, transient state, secrets, PII -- with a reason code"""
        cases = [
            ('[INFO] Scanning for projects...\n[INFO] BUILD SUCCESS\n[INFO] Total time: 3.2 s', 'D1'),
            ('java.lang.NullPointerException: x\n    at com.serviceforge.service.A.run(A.java:12)\n    at com.serviceforge.B.go(B.java:9)', 'D1'),
            ('Sure, I will take a look at that for you right now.', 'D2'), ('ok', 'D2'),
            ('Currently running the maven build and waiting for the server to come up on port 8080.', 'D4'),
            ('The deploy key is AKIAIOSFODNN7EXAMPLE and must be used for the bucket access always.', 'D3'),
            ('Customer john.smith@gmail.com reported that the booking decision was rejected because of overlap.', 'D3'),
            ('I think maybe the buffer is probably 45 minutes but I am not sure about it really.', 'D8'),
        ]
        for text, code in cases:
            v = evaluate({'type_tag': 'decision', 'text': text})
            self.assertFalse(v['retain'], text)
            self.assertEqual(v['code'], code, text)
            self.assertTrue(v['reason'])

    def test_02_ma_w2_filter_retains(self):
        """[MA-W2] filter: retains decisions, facts, dependencies, bugfixes and conventions via named rules; default is discard"""
        self.assertEqual(evaluate(cand())['code'], 'R1')
        self.assertEqual(evaluate(cand(type_tag='fact', text='Constant TRAVEL_BUFFER_MINUTES = 45 in TechnicianAvailabilityService for scheduling.'))['code'], 'R2')
        self.assertEqual(evaluate(cand(type_tag='dependency', text='Feature 2 depends on the Job model and booking flow from Feature 1 entirely.'))['code'], 'R3')
        self.assertEqual(evaluate(cand(type_tag='bugfix', text='Root cause was an exact start-time match; the fix compares intervals and a regression test covers it.'))['code'], 'R4')
        self.assertEqual(evaluate(cand(type_tag='convention', text='Rule: overlap checks must compare intervals and never rely on equality of a single field.'))['code'], 'R5')
        self.assertEqual(evaluate(cand(text='The service class lives in the service package alongside the other service classes here.'))['code'], 'D0')

    def test_03_ma_w3_provenance(self):
        """[MA-W3] write path: every stored memory carries provenance (source_task, timestamp, type_tag, status, namespace, hash)"""
        fresh()
        r = ingest([cand()], namespace=MAIN)
        self.assertEqual(r[0]['outcome'], 'added')
        m = store.list_()[0]
        for k in ['source_task', 'timestamp', 'type_tag', 'status', 'namespace', 'content_hash', 'id', 'retain_rule']:
            self.assertTrue(m.get(k), k)

    def test_04_ma_w4_idempotent(self):
        """[MA-W4] write path: idempotent -- re-ingesting adds nothing; near-duplicates are skipped (D5/D5b)"""
        fresh()
        ingest([cand()], namespace=MAIN)
        self.assertEqual(ingest([cand()], namespace=MAIN)[0]['code'], 'D5')
        self.assertEqual(ingest([cand(text='Every booked job reserves an additional 45 minute travel buffer because technicians must drive to the next site!')], namespace=MAIN)[0]['outcome'], 'skipped')
        self.assertEqual(len(store.list_()), 1)

    def test_05_ma_w6_summary_cap(self):
        """[MA-W6] write path: summaries are capped at 110 tokens and keep identifiers intact"""
        long = 'TRAVEL_BUFFER_MINUTES = 45 is the buffer. ' + 'Filler sentence about nothing in particular. ' * 60
        s = summarize(long, cfg.MAX_SUMMARY_TOKENS)
        self.assertLessEqual(estimate(s), cfg.MAX_SUMMARY_TOKENS)
        self.assertIn('TRAVEL_BUFFER_MINUTES', s)

    def test_06_ma_w5_concurrent_writers(self):
        """[MA-W5] write path: concurrent writers do not lose updates (lock + atomic rename)"""
        fresh()
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
        script = (
            "import sys; sys.path.insert(0, " + repr(here) + "); from write_path import ingest; n = sys.argv[1]; "
            "ingest([{'type_tag':'decision','title':'T'+n,'text':'Decision number '+n+' was taken because reason number '+n+' applies to booking widgets.',"
            "'source_task':'feature-1','status':'active','pointer':'x'}], namespace=" + repr(MAIN) + ")"
        )
        procs = [subprocess.Popen([sys.executable, '-c', script, str(i * 7919)], env=os.environ) for i in range(6)]
        for p in procs:
            p.wait()
        self.assertEqual(len(store.list_()), 6)

    def test_07_ma_r3_token_ceiling(self):
        """[MA-R3] read path: token ceiling is never exceeded (ceilings 500, 300, 150, 80, 40)"""
        fresh()
        import extract
        ingest([c for c in extract.all_repo_candidates() if c.get('source_task') == 'feature-1'], namespace=MAIN)
        for ceiling in [500, 300, 150, 80, 40]:
            r = retrieve(prompt='reserve parts against a booked job and check technician scheduling conflicts', feature=2, namespace=BRANCH, ceiling=ceiling)
            self.assertLessEqual(r['tokens'], ceiling)
            self.assertLessEqual(estimate(r['injection']), ceiling)

    def test_explicit_ceiling_cannot_override_agent_budget(self):
        fresh()
        ingest([cand(title='Buffer decision')], namespace=MAIN)
        result = retrieve(prompt='travel buffer for booked jobs and technicians', namespace=MAIN,
                          agent='pr-generator-agent', ceiling=10000)
        self.assertEqual(result['ceiling'], cfg.agent_ceiling('pr-generator-agent'))
        self.assertLessEqual(result['tokens'], result['ceiling'])
        with self.assertRaises(ValueError):
            retrieve(prompt='buffer', namespace=MAIN, agent='unknown', ceiling=100)

    def test_08_ma_r4_progressive_disclosure(self):
        """[MA-R4] read path: progressive disclosure -- a tight budget degrades items to pointer lines instead of dropping everything"""
        r = retrieve(prompt='travel buffer minutes for booked jobs', feature=2, namespace=BRANCH, ceiling=130)
        self.assertGreaterEqual(len(r['items']), 1)
        self.assertTrue(any(i['level'] < 2 for i in r['items']))

    def test_09_ma_r2_r5_hybrid_ranking(self):
        """[MA-R2,MA-R5] read path: ranking is hybrid -- relevance beats recency/importance, and an irrelevant query injects nothing"""
        fresh()
        import extract
        ingest([candidate for candidate in extract.all_repo_candidates() if candidate.get('source_task') == 'feature-1'], namespace=MAIN)
        hit = retrieve(prompt='what is the travel buffer between technician jobs', feature=2, namespace=BRANCH)
        self.assertTrue(any('45 minutes' in i['title'] for i in hit['items'][:3]))
        self.assertTrue(all(i['relevance'] >= cfg.MIN_RELEVANCE for i in hit['items']))
        none_r = retrieve(prompt='how do I configure kubernetes ingress certificates for grafana', namespace=BRANCH)
        self.assertEqual(none_r['injection'], '')
        self.assertEqual(len(none_r['items']), 0)
        unrelated = retrieve(prompt='sourdough recipe oven hydration starter', namespace=BRANCH)
        self.assertEqual(unrelated['injection'], '')

    def test_10_ma_r2_recency(self):
        """[MA-R2] read path: recency matters -- with equal relevance the newer memory wins"""
        fresh()
        a = ingest([cand(title='Old stock note', text='Stock reservation decision A was chosen because validation happens before mutation of counters.', event_date='2025-01-01')], namespace=MAIN)
        b = ingest([cand(title='New stock note', type_tag='convention', text='Stock reservation rule B: validation must happen before mutation of counters, always.', event_date='2026-12-01')], namespace=MAIN)
        self.assertEqual(a[0]['outcome'], 'added')
        self.assertEqual(b[0]['outcome'], 'added')
        import datetime
        now = datetime.datetime.fromisoformat('2026-12-03').timestamp() * 1000
        r = retrieve(prompt='stock reservation validation before mutation counters', namespace=MAIN, now=now)
        self.assertEqual(r['items'][0]['title'], 'New stock note')
        new_item = next(i for i in r['items'] if i['title'] == 'New stock note')
        old_item = next(i for i in r['items'] if i['title'] == 'Old stock note')
        self.assertGreater(new_item['recency'], 0.9)
        self.assertLess(old_item['recency'], 0.01)

    def test_11_ma_r2_superseded(self):
        """[MA-R2] read path: superseded memories are never returned; resolved ones rank below active ones"""
        fresh()
        ingest([cand(title='Active buffer rule')], namespace=MAIN)
        ingest([cand(title='Resolved buffer rule', status='resolved', type_tag='fact', text='Every booked job reserves an additional 45 minute travel buffer because technicians must drive on!')], namespace=MAIN)
        first = retrieve(prompt='travel buffer minute booked job technicians drive', namespace=MAIN)
        self.assertEqual(first['items'][0]['title'], 'Active buffer rule')
        store.set_status(first['items'][0]['id'], 'superseded')
        after = retrieve(prompt='travel buffer minute booked job technicians drive', namespace=MAIN)
        self.assertFalse(any(i['title'] == 'Active buffer rule' for i in after['items']))

    def test_12_ma_s2_namespace_isolation(self):
        """[MA-S2] namespaces: reads see own branch + main only; other branches and other envs never leak"""
        fresh()
        ingest([cand(title='Main buffer fact')], namespace=MAIN)
        ingest([cand(title='Other branch secret plan', text='Other branch decided to reserve the travel buffer differently because of an experiment on booked jobs.')], namespace=OTHER)
        ingest([cand(title='Prod env buffer', text='Production environment decided buffer travel booked jobs differently because of customer contracts here.')], namespace='serviceforge:main:prod')
        r = retrieve(prompt='travel buffer booked jobs decision', namespace=BRANCH)
        titles = [i['title'] for i in r['items']]
        self.assertIn('Main buffer fact', titles)
        self.assertNotIn('Other branch secret plan', titles)
        self.assertNotIn('Prod env buffer', titles)
        self.assertTrue(all(i['namespace'] in cfg.read_chain(BRANCH) for i in r['items']))
        self.assertEqual(cfg.read_chain(BRANCH), [BRANCH, MAIN])

    def test_13_ma_s3_write_requires_namespace(self):
        """[MA-S3] namespaces: writes go only to the caller namespace; store.add refuses a memory with no namespace"""
        fresh()
        with self.assertRaisesRegex(ValueError, 'namespace'):
            store.add({'type_tag': 'decision', 'status': 'active', 'source_task': 'x', 'timestamp': 'now', 'summary': 's', 'vec': [1]})

    def test_14_ma_s4_promotion(self):
        """[MA-S4] promotion on merge: branch memories are copied to main once, with promoted_from"""
        fresh()
        ingest([cand(title='Feature 2 lock decision', text='Reservation synchronises on the data store because check-then-act races can drive stock negative.')], namespace=BRANCH)
        self.assertEqual(promote(BRANCH, MAIN), {'promoted': 1, 'skipped': 0})
        self.assertEqual(promote(BRANCH, MAIN), {'promoted': 0, 'skipped': 1})
        self.assertEqual(next(m for m in store.list_() if m['namespace'] == MAIN)['promoted_from'], BRANCH)

    def test_15_ma_w1_post_turn_hook_nonblocking(self):
        """[MA-W1] hook: post-turn Stop hook is non-blocking (returns in <300ms, exit 0) even with garbage input"""
        t0 = time.time()
        hook = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hooks', 'post_turn_hook.py')
        r = subprocess.run([sys.executable, hook], input='not json', text=True, env={**os.environ, 'CLAUDE_PROJECT_DIR': tmp})
        self.assertEqual(r.returncode, 0)
        self.assertLess((time.time() - t0) * 1000, 300, f'took {(time.time() - t0) * 1000}ms')

    def test_16_ma_r7_jit_session_ceiling(self):
        """[MA-R7] hook: JIT hook injects relevant memory to stdout, enforces the session ceiling, never re-injects the same id"""
        fresh()
        ingest([cand(title='Buffer decision')], namespace=MAIN)
        hook = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hooks', 'jit_inject_hook.py')

        def run(prompt):
            return subprocess.run([sys.executable, hook], input=json.dumps({'session_id': f'test-{os.getpid()}', 'prompt': prompt}),
                                   text=True, capture_output=True, env={**os.environ, 'MEMORY_BRANCH': 'feature/SF-2-parts'})

        a = run('what is the travel buffer for booked jobs and technicians')
        self.assertEqual(a.returncode, 0)
        self.assertIn('Buffer decision', a.stdout)
        self.assertLessEqual(estimate(a.stdout), 500)
        b = run('what is the travel buffer for booked jobs and technicians')
        self.assertEqual(b.stdout.strip(), '', 'same id must not be injected twice in a session')
        try:
            os.unlink(os.path.join(tempfile.gettempdir(), f'sf-memory-test-{os.getpid()}.json'))
        except OSError:
            pass

    def test_17_ma_r6_jit_fails_open(self):
        """[MA-R6] hook: JIT hook fails OPEN -- corrupt store, missing store, garbage stdin all exit 0 with no output"""
        hook = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hooks', 'jit_inject_hook.py')

        def run(inp, env=None):
            return subprocess.run([sys.executable, hook], input=inp, text=True, capture_output=True, env={**os.environ, **(env or {})})

        with open(cfg.STORE_PATH, 'w', encoding='utf8') as f:
            f.write('{ corrupt')
        r = run(json.dumps({'prompt': 'what is the travel buffer for booked jobs'}))
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, '')
        fresh()
        r = run(json.dumps({'prompt': 'what is the travel buffer for booked jobs'}))
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, '')
        r = run('%%%')
        self.assertEqual(r.returncode, 0)

    def test_18_ma_w2_transcript_extraction(self):
        """[MA-W2] transcript extraction: only explicitly marked lines become candidates; chatter in the same turn is ignored"""
        import extract
        f = os.path.join(tmp, 't.jsonl')
        lines = [
            {'type': 'user', 'message': {'role': 'user', 'content': 'go'}},
            {'type': 'assistant', 'message': {'role': 'assistant', 'content': [{'type': 'text', 'text':
                'Sure, running the build now.\n[INFO] BUILD SUCCESS\nDECISION: Reservation synchronises on MockDataStore instead of rolling back because rollback code is error-prone.\nDone!'}]}},
        ]
        with open(f, 'w', encoding='utf8') as fh:
            fh.write('\n'.join(json.dumps(x) for x in lines))
        c = extract.from_transcript(f, 'feature-2')
        self.assertEqual(len(c), 1)
        self.assertEqual(c[0]['type_tag'], 'decision')

    def test_19_ma_r8_spec_redundancy(self):
        """[MA-R8] read path: memories derived from the active feature spec are not re-injected (already in working context)"""
        fresh()
        ingest([cand(title='Spec echo', type_tag='dependency', text='Feature 2 depends on the Job model and booking flow from Feature 1 for part reservations.',
                      source_task='feature-1', pointer='pipeline/features/feature-1-technician-availability.md')], namespace=BRANCH)
        r = retrieve(prompt='reserve parts against a booked job using the booking flow', feature=1, namespace=BRANCH)
        self.assertFalse(any(i['title'] == 'Spec echo' for i in r['items']))
        self.assertTrue(any('working context' in d.get('reason', '') for d in r['dropped']))

    def test_demo_reuses_one_store(self):
        path = os.path.join(tmp, 'shared-demo', 'memory_store.json')
        demo = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'demo_round_trip.py')
        env = {**os.environ, 'MEMORY_STORE': path, 'PYTHONUTF8': '1'}
        first = subprocess.run([sys.executable, demo], text=True, capture_output=True, env=env)
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        first_store = store.load(path)
        self.assertTrue(any(memory['source_task'] == 'feature-1' for memory in first_store['memories']))
        self.assertTrue(any(memory['source_task'] == 'feature-2' for memory in first_store['memories']))
        second = subprocess.run([sys.executable, demo], text=True, capture_output=True, env=env)
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(store.load(path), first_store)

    def test_20_store_creates_parent_directory(self):
        path = os.path.join(tmp, 'new-directory', 'store.json')
        result = ingest([cand()], namespace=MAIN, store_file=path)
        self.assertEqual(result[0]['outcome'], 'added')
        self.assertEqual(len(store.list_(path)), 1)

    def test_21_copilot_transformed_prompt(self):
        fresh()
        ingest([cand(title='Buffer decision')], namespace=MAIN)
        hook = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'hooks', 'jit_inject_hook.py')
        session = f'copilot-test-{os.getpid()}'
        payload = {'sessionId': session, 'prompt': 'what is the travel buffer for booked jobs and technicians',
                   'transformedPrompt': 'Original model-facing content'}
        result = subprocess.run([sys.executable, hook], input=json.dumps(payload), text=True, capture_output=True,
                                env={**os.environ, 'MEMORY_BRANCH': 'feature/SF-2-parts'})
        self.assertEqual(result.returncode, 0)
        transformed = json.loads(result.stdout)['modifiedTransformedPrompt']
        self.assertTrue(transformed.startswith(payload['transformedPrompt']))
        self.assertIn('Buffer decision', transformed)
        repeated = subprocess.run([sys.executable, hook], input=json.dumps(payload), text=True, capture_output=True,
                                  env={**os.environ, 'MEMORY_BRANCH': 'feature/SF-2-parts'})
        self.assertEqual(repeated.stdout, '')
        os.unlink(os.path.join(tempfile.gettempdir(), f'sf-memory-{session}.json'))

    def test_22_ma_d2_cross_namespace_duplicates_collapse(self):
        """[MA-D2] read path: identical content in the branch and in main is injected once; reason and avoided tokens are logged"""
        fresh()
        ingest([cand(title='Buffer decision')], namespace=BRANCH)   # branch first: legacy order, so write-time D5c doesn't apply
        ingest([cand(title='Buffer decision')], namespace=MAIN)
        self.assertEqual(len(store.list_()), 2)
        r = retrieve(prompt='what is the travel buffer for booked jobs and technicians', namespace=BRANCH)
        self.assertEqual([i['title'] for i in r['items']].count('Buffer decision'), 1)
        self.assertEqual(r['items'][0]['namespace'], MAIN)
        dup = [d for d in r['dropped'] if d.get('reason', '').startswith('duplicate of')]
        self.assertEqual(len(dup), 1)
        self.assertGreater(dup[0]['tokens_avoided'], 0)

    def test_23_ma_d2_write_skips_content_already_in_main(self):
        """[MA-D2] write path: content already stored in main is not stored again in a branch namespace (D5c)"""
        fresh()
        ingest([cand()], namespace=MAIN)
        out = ingest([cand()], namespace=BRANCH)
        self.assertEqual((out[0]['outcome'], out[0]['code']), ('skipped', 'D5c'))
        self.assertEqual(len(store.list_()), 1)

    def test_24_ma_d2_consolidate_supersedes_branch_copy(self):
        """[MA-D2] consolidate: branch copies of content main already holds are superseded, idempotently"""
        fresh()
        ingest([cand()], namespace=BRANCH)
        ingest([cand()], namespace=MAIN)
        from consolidate import apply
        self.assertEqual(len(apply(cfg.STORE_PATH)), 1)
        states = {m['namespace']: m['status'] for m in store.list_()}
        self.assertEqual((states[BRANCH], states[MAIN]), ('superseded', 'active'))
        self.assertEqual(apply(cfg.STORE_PATH), [])


if __name__ == '__main__':
    unittest.main()
