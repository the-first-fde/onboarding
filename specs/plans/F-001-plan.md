# F-001 Plan · 프로젝트 scaffold 검증·보완
상태: Approved

## Metadata
- Feature ID: F-001
- GitHub Issue: #34
- Feature Spec: ../features/F-001-scaffold-verification.md
- Branch: feat/F-001-scaffold-verification

## Goal
README 순서대로 새 환경에서 backend·worker·frontend를 시작하고 health를 확인할 수 있다. worker가 스키마 없는 DB에서 traceback 없이 명확히 실패한다.

## References
- `apps/backend/hr_ops/worker.py`(`tick`, `__main__`), `apps/backend/hr_ops/api.py`(`create_app`, `/health`), `apps/backend/hr_ops/persistence.py`(`database`, 기본 URL `sqlite:///./hr_ops.db`)
- `migrations/env.py`(`DATABASE_URL` 사용), `alembic.ini`
- 기존 테스트 패턴: `tests/test_handoff.py`(fixture `client`·`payload`), `tests/contracts/test_migration_heads.py`(`ROOT` 기준 절대 경로)

## Dependencies
- F-019(#21), F-020(#33) Done

## Scope
Claude(문서):
- `specs/features/F-001-scaffold-verification.md`, 이 Plan
- `docs/scaffold-assessment.md`(신규), `README.md`, `docs/operations-guide.md`, `docs/implementation-status.md`, `docs/verification.md`, `docs/traceability-matrix.md`

Codex(코드·테스트):
- `apps/backend/hr_ops/worker.py`: `__main__` 경로만 수정
- `tests/scaffold/test_startup.py`(신규), `tests/scaffold/__init__.py`(필요할 때만)

`compose.yaml`, Dockerfile, `.github/`, `migrations/versions/`, `apps/frontend/`, 기존 테스트 파일은 수정하지 않는다.

## Design
| 대상 | 시그니처 | 책임 |
|---|---|---|
| `worker.py` `__main__` | `python -m hr_ops.worker [--loop]` | `tick()` 호출을 감싼다. `sqlalchemy.exc.DBAPIError`(`OperationalError`·`ProgrammingError` 포함)가 나면 stderr에 `worker failed: database unavailable or schema not initialized; run alembic upgrade head`만 출력하고 exit 1. 단발 실행 성공 시 stdout에 `worker processed=<N>`, exit 0. `--loop`일 때도 tick마다 같은 형식으로 출력해도 된다. DB URL·입력값·traceback은 출력하지 않는다 |
| `tick()` | 변경 없음 | — |
| `test_startup.py` | 테스트 함수 여러 개. 이름에 `F_001_AC_01`을 넣는다 | 아래 Test Plan. subprocess는 `sys.executable -m hr_ops.worker`·`sys.executable -m alembic upgrade head`로 실행한다. `cwd=tmp_path`, env에 `DATABASE_URL=sqlite:///<tmp_path>/x.db`, `PYTHONPATH=<ROOT>/apps/backend`, `ADAPTER_MODE=mock`. alembic은 `-c <ROOT>/alembic.ini`를 쓰고, `script_location`이 상대 경로면 저장소 루트를 cwd로 쓴다 |

## Test Plan
| AC | 케이스 | 입력(합성) | 기대 | 검증 방법 |
|---|---|---|---|---|
| F-001-AC-01 | 정상: backend health | 인증 헤더 없는 `GET /health` | 200, 본문 `{"status":"ok","mode":"synthetic-mock","full_service":false}`와 정확히 같다 | integration(TestClient) |
| F-001-AC-01 | 거부: 비 mock 모드 | `ADAPTER_MODE=real`로 앱 시작 | RuntimeError. `tests/test_handoff.py::test_worker_restart_and_real_adapter_fail_closed`가 앱 시작 거부까지 단언하면 생략하고 Log에 적는다 | integration |
| F-001-AC-01 | 실패: 스키마 없음 | 빈 임시 SQLite에서 worker 단발 실행 | exit 1, stderr에 고정 문구, `Traceback`과 DB 경로 문자열 없음 | subprocess |
| F-001-AC-01 | 정상: migration 후 | 같은 DB에 `alembic upgrade head` 후 worker 실행 | exit 0, stdout에 `worker processed=0` | subprocess |
| F-001-AC-01 | 재시작: 연속 실행 | migration 후 worker 2회 | 둘 다 exit 0, `processed=0` | subprocess |
| F-001-AC-01 | 정상: 대기 작업 처리 | migration한 DB를 `create_app(url)`로 열고 fixture 이벤트 1건 승인 → worker 2회 | 1회차 `processed=1`, 2회차 `processed=0` | integration + subprocess |

저장소 루트의 `hr_ops.db`를 만들거나 건드리지 않는다.

## Steps
1. Codex가 실패하는 테스트를 먼저 쓰고 `worker.py`를 고친 뒤 `uv run pytest`를 실행한다.
2. Claude가 리뷰하고 독립 리뷰(ecc:python-reviewer)를 1회 받는다.
3. Claude가 문서를 갱신하고, README 순서로 수동 재현해 결과를 기록한다.

## Security and Privacy
- 합성 fixture `data/fixtures/hire-confirmed.json`과 demo 토큰만 쓴다.
- worker 오류 출력에 DB URL(자격 포함 가능)을 넣지 않는다.

## Failure and Recovery
- worker 변경은 `__main__` 경로에 한정되어 revert로 되돌릴 수 있다. Compose의 worker는 `--loop`로 같은 경로를 타므로 DB 오류 시 exit 1로 끝나고 재시작 정책에 맡긴다(현행과 같다).

## Out of Scope
- Compose healthcheck, frontend health endpoint, worker health server, 인증·outbox 내구성

## Risks and Open Questions
- R1: `worker processed=N` 출력을 health 신호로 고정한다. F-028에서 로그 형식을 바꾸면 테스트도 함께 바꾼다.
- R2: `--loop` 중 일시적 DB 오류도 exit 1로 끝난다. 재시도·backoff는 F-028 소관이다.
- Q1: Feature Spec 참조.

## Approval
- 승인자 / 시각 / 조건: Product Owner / 2026-11-29 KST / 세션 Plan 승인. 조건 없음. Docker 미기동 시 Compose는 NOT RUN.

## Change Log
- 2026-11-29: 독립 리뷰(CRITICAL 0, HIGH 0, MEDIUM 1, LOW 3)를 반영했다.
  - worker가 잡는 예외를 `OperationalError`에서 `DBAPIError`로 넓혔다. PostgreSQL에서 테이블이 없으면 `ProgrammingError`가 나서 traceback이 출력되기 때문이다. Spec Requirement("스키마가 없으면 고정 문구")를 지키기 위한 수정이고, 범위·계약은 바뀌지 않는다. SQLite로는 `ProgrammingError`를 재현할 수 없어 PostgreSQL 검증 때 확인한다.
  - README: API의 SQLite `create_all`로 만든 기존 `hr_ops.db`가 있으면 `alembic upgrade head`가 실패한다(재현함). 삭제 후 실행하라는 안내를 추가했다.
  - 비 mock 시작 거부 테스트는 기존 `test_worker_restart_and_real_adapter_fail_closed`(worker `tick` 거부)와 대상이 달라 유지한다.

## Implementation Log

- 변경 파일: `apps/backend/hr_ops/worker.py`, `tests/scaffold/test_startup.py`, 이 Plan의 Implementation Log.
- TDD: `uv run pytest tests/scaffold/test_startup.py -q` — FAIL (구현 전 3 failed, 2 passed: 스키마 오류 traceback 및 처리 건수 미출력).
- 검증: `uv run pytest` — PASS (150 passed, 경고 2건).
- `npm run build` — NOT RUN (프론트엔드 변경 없음; 문서 담당자의 수동 재현 범위).
- 남은 질문: 없음. Compose 및 README 수동 재현과 문서 갱신은 Plan의 후속 단계.
- 2026-11-29: `worker.py`의 처리 예외를 `DBAPIError`로 변경. `uv run pytest` — PASS (150 passed, 경고 2건). PostgreSQL `ProgrammingError` 경로는 NOT RUN.
