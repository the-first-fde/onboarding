from smoke_compose import CaseResult, exit_code, not_run_results, render_table, run_cases


def test_F_021_AC_03_pass_and_fail():
    ok = [CaseResult('S1', 'normal', 'ok', 'ok', 'PASS')]
    assert exit_code(ok, False) == 0
    assert 'PASS' in render_table(ok)
    assert exit_code(ok + [CaseResult('S2', 'failure', 'ok', 'failed', 'FAIL')], False) == 1


def test_F_021_AC_03_not_run():
    results = not_run_results('Docker unavailable')
    assert len(results) == 8 and all(r.result == 'NOT RUN' for r in results)
    assert exit_code(results, False) == 2
    assert exit_code(results, True) == 1
    assert 'PASS' not in render_table(results)


def test_F_021_AC_03_exception_isolation():
    class Broken:
        def run(self, args, env_overrides=None):
            raise RuntimeError('synthetic failure')
    results = run_cases(Broken(), 'http://127.0.0.1:1')
    assert len(results) == 8
    assert all(r.result == 'FAIL' for r in results)
