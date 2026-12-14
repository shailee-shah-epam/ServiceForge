import os
import sys
from pathlib import Path

os.environ.setdefault('MEMORY_STORE', str(Path(__file__).resolve().parent / 'memory' / 'memory_store.json'))
os.environ['MEMORY_REPO'] = 'serviceforge'

import extract
from read_path import retrieve
from write_path import ingest


def main():
    main_namespace = 'serviceforge:main:dev'
    next_namespace = 'serviceforge:feature/demo:dev'
    prior = [candidate for candidate in extract.all_repo_candidates() if candidate.get('source_task') == 'feature-1']
    written = ingest(prior, namespace=main_namespace)
    example = {'type_tag': 'decision', 'title': 'Example reservation validation',
               'text': 'Reservations validate stock before mutation because partial updates can leave inconsistent inventory.',
               'source_task': 'feature-2', 'status': 'active', 'pointer': 'synthetic-demo'}
    ingest([example], namespace=next_namespace)
    result = retrieve(prompt='technician booked jobs travel buffer 45 minutes', namespace=next_namespace,
                      agent='planner-agent')
    isolated = retrieve(prompt='reservation stock validation inconsistent inventory', namespace='serviceforge:feature/other:dev')
    checks = {
        'prior architectural decision indexed': any(item['type_tag'] == 'decision' and item['outcome'] in ('added', 'skipped') for item in written),
        'prior decision retrieved across features': any(item['namespace'] == main_namespace and item['type_tag'] == 'decision' for item in result['items']),
        'injection fits agent budget': result['tokens'] <= result['ceiling'],
        'other branch cannot see demo branch': all(item['namespace'] != next_namespace for item in isolated['items']),
    }
    print(f'Store: {os.environ["MEMORY_STORE"]}')
    print('The next-feature reservation record is synthetic demonstration data.')
    print(result['injection'])
    for name, passed in checks.items():
        print(f'{"PASS" if passed else "FAIL"}: {name}')
    return 0 if all(checks.values()) else 1


if __name__ == '__main__':
    sys.exit(main())