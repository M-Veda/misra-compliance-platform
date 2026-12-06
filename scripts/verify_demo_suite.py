import os, sys, json, requests

BASE = 'http://127.0.0.1:8000/api'
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
perf_dir = os.path.join(project_root, 'perf_test')
expected_files = {'small.c', 'medium.c', 'large.c'}
actual_files = {f for f in os.listdir(perf_dir) if f.endswith('.c')}
print('Directory verification:')
print('Expected files:', expected_files)
print('Actual files  :', actual_files)
if actual_files != expected_files:
    print('ERROR: Unexpected files present or missing files')
    sys.exit(1)
# Line counts
print('\nLine counts:')
for fname in sorted(actual_files):
    with open(os.path.join(perf_dir, fname), 'r', encoding='utf-8') as fp:
        lines = fp.readlines()
    print(f'{fname}: {len(lines)} lines')
# Analyzer checks for each demo C file
for fname in ['small.c', 'medium.c', 'large.c']:
    path = os.path.join(perf_dir, fname)
    with open(path, 'rb') as fp:
        resp = requests.post(f'{BASE}/upload', files={'file': (fname, fp, 'text/plain')})
    if resp.status_code != 200:
        print(f'Upload failed for {fname}:', resp.text)
        sys.exit(1)
    data = resp.json()
    violations = data.get('violations', [])
    print(f'\n--- Analysis of {fname} ---')
    print('Total violations:', len(violations))
    rule_ids = {v.get('rule_number') for v in violations}
    print('Rule IDs detected:', sorted(rule_ids))
    for v in violations:
        print(f"Line {v.get('line')}: Rule {v.get('rule_number')} - {v.get('message')}")
    # Preview Accept for each violation
    for v in violations:
        pr = requests.post(f'{BASE}/preview-patch', json={'source_code': data['source_code'], 'violation': v, 'decision': 'Accept'}).json()
        print(f"Preview accept for rule {v.get('rule_number')}: can_autopatch={pr.get('can_autopatch')}, changed={pr.get('patch_actually_changed')}")
    # Bulk accept all violations
    bulk = requests.post(f'{BASE}/apply-patches', json={'source_code': data['source_code'], 'violations': violations}).json()
    print('Bulk apply result: success=', bulk.get('success'), 'ops_applied=', bulk.get('ops_applied'), 'parse_valid=', bulk.get('parse_valid'))
    assert bulk["success"] and bulk["parse_valid"], bulk.get("error")
    rescanned=requests.post(f"{BASE}/upload",files={"file":(fname,bulk["modified_code"].encode())},timeout=60)
    rescanned.raise_for_status()
    assert rescanned.json()["violations"] == bulk["analysis"]["violations"]
    print("Reanalysis matched the verified final findings.")
print('\nVerification completed successfully.')
