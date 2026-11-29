from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    kind: str
    expected: str
    actual: str
    result: str


CASES = [
    ('S1', '정상', 'migration exit 0, health 200'),
    ('S2', '정상', 'POST 200, 같은 case 조회'),
    ('S3', '정상', 'exit 0, processed=1'),
    ('S4', '중복', '같은 case, exit 0, processed=0'),
    ('S5', '재시작', 'migration exit 0'),
    ('S6', '거부', 'POST 403'),
    ('S7', '실패', 'exit 1, DATABASE_URL 이름만'),
    ('S8', '실패', '비정상 종료, principal 변수 이름만'),
]


class ComposeRunner:
    def run(self, args: list[str], env_overrides: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        env.update(env_overrides or {})
        return subprocess.run(['docker', 'compose', *args], capture_output=True, text=True, env=env)


def docker_available() -> bool:
    try:
        return subprocess.run(['docker', 'info'], capture_output=True).returncode == 0
    except OSError:
        return False


def not_run_results(reason: str) -> list[CaseResult]:
    return [CaseResult(i, k, e, reason, 'NOT RUN') for i, k, e in CASES]


def render_table(results: list[CaseResult]) -> str:
    rows = ['| ID | 종류 | 예상 | 실제 | 결과 |', '| --- | --- | --- | --- | --- |']
    for r in results:
        rows.append('| ' + ' | '.join(str(x).replace('|', '\\|').replace('\n', ' ') for x in (r.case_id, r.kind, r.expected, r.actual, r.result)) + ' |')
    return '\n'.join(rows)


def exit_code(results: list[CaseResult], require_docker: bool) -> int:
    if any(r.result == 'FAIL' for r in results):
        return 1
    if any(r.result == 'NOT RUN' for r in results) or not results:
        return 1 if require_docker else 2
    return 0


def run_cases(compose: ComposeRunner, base_url: str) -> list[CaseResult]:
    fixture = Path(__file__).resolve().parents[1] / 'data/fixtures/hire-confirmed.json'
    payload = fixture.read_bytes()
    state = {}
    def request(path, data=None, auth=True):
        headers = {'Content-Type': 'application/json'}
        if auth:
            headers['Authorization'] = 'Bearer local-demo-only'
        try:
            with urlopen(Request(base_url + path, data=data, headers=headers), timeout=3) as response:
                return response.status, json.loads(response.read())
        except HTTPError as exc:
            return exc.code, {}
    def run_worker(extra=None):
        return compose.run(['run', '--rm', '--no-deps', *(extra or []), 'worker', 'uv', 'run', '--no-sync', 'python', '-m', 'hr_ops.worker'])
    def s1():
        p = compose.run(['up', '-d', '--build', 'api'])
        if p.returncode:
            return False, f'compose exit {p.returncode}'
        migration = compose.run(['ps', '--all', '--format', '{{.ExitCode}}', 'migrate'])
        migrated = migration.returncode == 0 and migration.stdout.strip() == '0'
        status = 0
        for _ in range(30):
            try:
                status, _ = request('/health')
                if status == 200:
                    break
            except (OSError, URLError):
                pass
            time.sleep(1)
        return migrated and status == 200, f'migration {"exit 0" if migrated else "not verified"}, health {status}'
    def s2():
        status, body = request('/api/hire-confirmations', payload)
        state['id'] = body.get('id')
        get_status, found = request('/api/cases/' + str(state['id']))
        same = bool(state['id']) and found.get('id') == state['id']
        return status == 200 and get_status == 200 and same, f'POST {status}, GET {get_status}, same case {same}'
    def s3():
        p = run_worker()
        return p.returncode == 0 and 'worker processed=1' in p.stdout, f'exit {p.returncode}, processed=1 {"worker processed=1" in p.stdout}'
    def s4():
        status, body = request('/api/hire-confirmations', payload)
        p = run_worker()
        same = bool(state.get('id')) and body.get('id') == state['id']
        processed = 'worker processed=0' in p.stdout
        return status == 200 and same and p.returncode == 0 and processed, f'POST {status}, same case {same}, exit {p.returncode}, processed=0 {processed}'
    def s5():
        p = compose.run(['run', '--rm', 'migrate'])
        return p.returncode == 0, f'exit {p.returncode}'
    def s6():
        status, _ = request('/api/hire-confirmations', payload, False)
        return status == 403, f'POST {status}'
    def s7():
        p = run_worker(['-e', 'DATABASE_URL='])
        output = p.stdout + p.stderr
        safe = 'DATABASE_URL' in output and 'demo:demo' not in output
        return p.returncode == 1 and safe, f'exit {p.returncode}, expected error and no credentials {safe}'
    def s8():
        p = compose.run(['run', '--rm', '--no-deps', '-e', 'DEMO_HR_TOKEN=', '-e', 'DEMO_PRINCIPALS=', 'api', 'uv', 'run', '--no-sync', 'python', '-c', 'from hr_ops.api import create_app; create_app()'])
        output = p.stdout + p.stderr
        safe = 'DEMO_HR_TOKEN' in output and 'DEMO_PRINCIPALS' in output and 'local-demo-only' not in output and 'demo:demo' not in output
        return p.returncode != 0 and safe, f'exit {p.returncode}, expected error and no credentials {safe}'
    results = []
    for (case_id, kind, expected), case in zip(CASES, (s1, s2, s3, s4, s5, s6, s7, s8)):
        try:
            passed, actual = case()
        except Exception:
            passed, actual = False, 'case execution error'
        results.append(CaseResult(case_id, kind, expected, actual, 'PASS' if passed else 'FAIL'))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--require-docker', action='store_true')
    args = parser.parse_args(argv)
    compose = ComposeRunner()
    try:
        results = run_cases(compose, 'http://127.0.0.1:8000') if docker_available() else not_run_results('Docker unavailable')
        table = render_table(results)
        print(table)
        if os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as stream:
                stream.write(table + '\n')
        return exit_code(results, args.require_docker)
    finally:
        try:
            compose.run(['down', '-v', '--remove-orphans'])
        except OSError:
            pass


if __name__ == '__main__':
    raise SystemExit(main())
