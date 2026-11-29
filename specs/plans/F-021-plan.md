# F-021 Plan · 개발 환경·CI 검증
상태: Implemented
파일 이름: `specs/plans/F-021-plan.md`. 작성 규칙은 `docs/development-workflow.md`의 One Plan·Six Steps를 따른다. 구현 코드는 쓰지 않는다(시그니처와 책임만).

## Metadata
- Feature ID: F-021
- GitHub Issue: #35
- Feature Spec: ../features/F-021-dev-env-ci.md
- Branch: feat/F-021-dev-env-ci

## Goal
잠금 의존성으로 backend 테스트·frontend build·PostgreSQL Compose smoke를 CI와 로컬에서 실행하고 결과를 PASS/FAIL/NOT RUN으로 남긴다. 필수 환경변수가 없으면 API·worker·alembic이 값 노출 없이 시작을 거부한다.

## References
- Spec: `specs/features/F-021-dev-env-ci.md`
- `specs/constitution.md` 9·10·12, D8
- `compose.yaml`, `.github/workflows/ci.yml`, `apps/backend/Dockerfile`
- 합성 fixture: `data/fixtures/hire-confirmed.json`

## Dependencies
- F-001(#34) CLOSED 확인(2026-11-29)
- 로컬 Docker daemon 동작 확인(29.9.3)

## Scope
Codex가 수정할 수 있는 파일. 이 목록 밖은 수정하지 않는다.
- apps/backend/hr_ops/settings.py (신규)
- apps/backend/hr_ops/api.py
- apps/backend/hr_ops/worker.py
- apps/backend/hr_ops/persistence.py
- migrations/env.py (`migrations/versions/` 제외)
- apps/backend/Dockerfile (CMD만)
- scripts/smoke_compose.py (신규)
- .github/workflows/ci.yml (`verify` 끝의 summary 단계 추가, `postgres-smoke` job 추가만. Gitleaks·Sonar 단계 불변)
- tests/conftest.py (신규)
- tests/devenv/test_settings.py (신규)
- tests/devenv/test_smoke_report.py (신규)
- 기존 테스트 파일: 필수 환경변수 주입 방식 조정만 허용. 단언을 약화하거나 테스트를 삭제하지 않는다.

Claude가 직접 수정(Codex 수정 금지): `README.md`, `docs/verification.md`, `docs/scaffold-assessment.md`, `docs/operations-guide.md`.

## Design
| 대상 | 시그니처 | 책임 |
|---|---|---|
| `settings.ConfigError` | `class ConfigError(Exception)` | 변수 이름만 담은 고정 문구 예외. 값을 메시지에 넣지 않는다 |
| `settings.require_database_url` | `(env: Mapping[str, str]) -> str` | 없음·빈 값이면 `ConfigError("missing required environment variable: DATABASE_URL")` |
| `persistence.database` | `(url: str \| None = None)` | url이 없으면 `require_database_url(os.environ)`. SQLite 기본값 제거. URL 파싱 실패(`sqlalchemy.exc.ArgumentError`)는 `ConfigError("invalid DATABASE_URL")`로 바꾸고 원인 체인을 끊는다(`from None`) |
| `api.create_app` | `(url: str \| None = None) -> FastAPI` | `load_principals` 결과가 비면 `ConfigError("missing required environment variable: DEMO_HR_TOKEN or DEMO_PRINCIPALS")`. 기존 `ADAPTER_MODE`·policy 검사 유지 |
| `api` 모듈 수준 `app` | 제거 | import 시점 부작용 제거. 실행은 `uvicorn --factory hr_ops.api:create_app` |
| `apps/backend/Dockerfile` CMD | `uv run --no-sync uvicorn --factory hr_ops.api:create_app --host 0.0.0.0 --port 8000` | factory 실행 |
| `worker` `__main__` | 기존 흐름 | `ConfigError` → stderr에 예외 메시지(고정 문구)만 출력, exit 1. 기존 DBAPIError 문구·exit 1 유지 |
| `migrations/env.py` | — | `require_database_url(os.environ)` 사용. `ConfigError`는 traceback 없이 고정 문구로 종료(0이 아닌 exit) |
| `smoke_compose.CaseResult` | `@dataclass(frozen=True) (case_id: str, kind: str, expected: str, actual: str, result: str)` | `result ∈ {"PASS","FAIL","NOT RUN"}` |
| `smoke_compose.ComposeRunner` | `run(args: list[str], env_overrides: dict[str, str] \| None = None) -> CompletedProcess` | `docker compose` 호출 래퍼. 테스트에서 fake로 대체 가능 |
| `smoke_compose.docker_available` | `() -> bool` | `docker info` 성공 여부 |
| `smoke_compose.run_cases` | `(compose: ComposeRunner, base_url: str) -> list[CaseResult]` | 아래 S1~S8을 순서대로 실행. 한 케이스의 예외는 그 케이스 FAIL로 기록하고 계속 진행 |
| `smoke_compose.not_run_results` | `(reason: str) -> list[CaseResult]` | Docker가 없을 때 S1~S8 모두 NOT RUN |
| `smoke_compose.render_table` | `(results: list[CaseResult]) -> str` | Markdown 표(ID·종류·예상·실제·결과) |
| `smoke_compose.exit_code` | `(results: list[CaseResult], require_docker: bool) -> int` | 전부 PASS 0, FAIL 하나라도 있으면 1, NOT RUN만 있으면 2. `require_docker`이면 NOT RUN도 1 |
| `smoke_compose.main` | `(argv: list[str] \| None = None) -> int` | 실행 → 표를 stdout에 출력하고 `GITHUB_STEP_SUMMARY`가 있으면 append → 항상 `docker compose down -v --remove-orphans`로 정리 |

smoke는 stdlib(`subprocess`, `urllib.request`, `json`, `dataclasses`, `argparse`)만 쓴다. 의존성 추가 없음.
실제 출력·오류 문구를 표의 "실제" 칸에 옮길 때 응답 본문 전체가 아니라 status·exit code·판정에 필요한 요약만 적는다.

### Smoke 케이스
합성 `data/fixtures/hire-confirmed.json`, compose의 demo 토큰 `local-demo-only`만 쓴다. compose의 `worker`(loop) 서비스는 띄우지 않고, 같은 이미지를 단발 실행한다(`docker compose run --rm --no-deps worker uv run --no-sync python -m hr_ops.worker`).
| ID | 종류 | 동작 | 기대 |
|---|---|---|---|
| S1 | 정상 | `docker compose up -d --build api`(db·migrate 포함) 후 `/health` 폴링(제한 시간 내) | migrate exit 0, `/health` 200 |
| S2 | 정상 | 인증 POST `/api/hire-confirmations` 후 GET `/api/cases/{id}` | 200, 같은 case 조회 |
| S3 | 정상 | worker 단발 실행 | exit 0, `worker processed=1` |
| S4 | 중복 | 같은 이벤트 재전송 후 worker 재실행 | 같은 case id, `worker processed=0` |
| S5 | 재시작 | `docker compose run --rm migrate` 재실행 | exit 0 |
| S6 | 거부 | 인증 없이 POST | 403(기존 인증 계약, `tests/test_handoff.py::test_unauthorized_never_creates_case`) |
| S7 | 실패 | worker를 `-e DATABASE_URL=`로 단발 실행 | exit 1, 출력에 `DATABASE_URL` 포함, `demo:demo` 미포함 |
| S8 | 실패 | API 이미지에서 `-e DEMO_HR_TOKEN= -e DEMO_PRINCIPALS=`로 `create_app()` 호출 | 0이 아닌 exit, 출력에 변수 이름 포함, `local-demo-only`·`demo:demo` 미포함 |

### CI
- `verify` job: 기존 단계에 `id`를 붙이고, 마지막에 `if: always()` 단계로 backend tests·frontend build의 `steps.<id>.outcome`을 PASS(success)/FAIL(failure)/NOT RUN(skipped·cancelled)으로 `GITHUB_STEP_SUMMARY`에 표로 적는다.
- 신규 job `postgres-smoke`: `runs-on: ubuntu-24.04`, `timeout-minutes: 20`, job 수준 `permissions: contents: read`, secrets 사용 없음. 단계: checkout(`persist-credentials: false`, 기존과 같은 SHA 고정) → `python3 scripts/smoke_compose.py --require-docker`.

## Steps
1. TDD: `tests/devenv/test_settings.py`, `tests/devenv/test_smoke_report.py`를 실패하는 테스트로 먼저 쓴다.
2. `settings.py` 추가, `persistence.database`·`api.create_app`·`worker`·`migrations/env.py` 수정, 모듈 수준 `app` 제거.
3. `tests/conftest.py`로 합성 `DEMO_HR_TOKEN`을 미설정 시에만 주입(autouse). 기존 테스트 통과 확인.
4. Dockerfile CMD 변경.
5. `scripts/smoke_compose.py` 구현. 로컬 Docker로 실행해 S1~S8 확인.
6. `ci.yml`에 summary 단계와 `postgres-smoke` job 추가.
7. `uv run pytest` 전체, `apps/frontend`에서 `npm ci --ignore-scripts && npm run build`. Implementation Log에 기록.

## Security and Privacy
- 오류 메시지와 smoke 표에 환경변수 값·DB URL·토큰을 넣지 않는다. 변수 이름만 쓴다.
- smoke는 compose에 이미 있는 demo 자격(`demo`/`local-demo-only`)과 합성 fixture만 쓴다. 실제 HR 데이터·외부 API 호출 없음.
- 새 CI job은 secrets를 참조하지 않고 `contents: read` 권한만 쓴다. 외부 전송 없음.
- `ADAPTER_MODE=mock` 외 실행 차단은 유지한다.

## Test Plan
| AC | 케이스 | 입력(합성) | 기대 | 검증 방법 |
|---|---|---|---|---|
| F-021-AC-02 | 정상 | `DATABASE_URL`(임시 SQLite)·`DEMO_HR_TOKEN` 설정 | `create_app()` 성공, `/health` 200 | unit |
| F-021-AC-02 | 거부: DB URL 없음 | `DATABASE_URL` 미설정, 빈 값 각각 | `ConfigError`, 메시지 = 고정 문구 | unit |
| F-021-AC-02 | 거부: principal 없음 | `DEMO_HR_TOKEN`·`DEMO_PRINCIPALS` 미설정, 빈 값 | `ConfigError`, 메시지 = 고정 문구 | unit |
| F-021-AC-02 | 실패: 형식 오류 | 마커 문자열을 포함한 잘못된 `DATABASE_URL` | `invalid DATABASE_URL`, 메시지·`__cause__`·`__context__` 출력에 마커 없음 | unit |
| F-021-AC-02 | 실패: worker | subprocess, `DATABASE_URL` 미설정 | exit 1, stderr = 고정 문구, traceback 없음 | integration |
| F-021-AC-02 | 실패: alembic | subprocess `alembic upgrade head`, `DATABASE_URL` 미설정 | 0이 아닌 exit, 출력에 이름 포함·traceback 없음 | integration |
| F-021-AC-03 | 판정: 전부 PASS | fake results | exit 0, 표에 PASS만 | unit |
| F-021-AC-03 | 판정: FAIL 포함 | fake results | exit 1 | unit |
| F-021-AC-03 | 판정: Docker 없음 | `not_run_results` | 모두 NOT RUN, exit 2, `require_docker`이면 1, 표에 PASS 없음 | unit |
| F-021-AC-03 | run_cases 예외 격리 | fake ComposeRunner가 한 케이스에서 예외 | 해당 케이스 FAIL, 나머지 계속 실행 | unit |
| F-021-AC-01 | 회귀 | 전체 | `uv run pytest` PASS, `npm run build` PASS | CI·로컬 |
| F-021-AC-01·02·03 | Compose smoke | S1~S8 | 모두 PASS | 로컬 Docker, CI `postgres-smoke` |

테스트 이름에 `F_021_AC_0N`을 남긴다. smoke 실제 실행(S1~S8)은 pytest에 넣지 않는다(Docker 의존).

## Failure and Recovery
- smoke 실패·중단 시에도 `docker compose down -v --remove-orphans`로 컨테이너와 볼륨을 정리한다. 재실행은 같은 명령으로 처음부터 한다.
- 설정 오류는 시작 전에 거부하므로 DB 상태를 바꾸지 않는다.

## Out of Scope
- 실제 비밀 관리, `.env` 자동 로드, 운영 배포, Sonar 실행, Compose healthcheck 추가, frontend 컨테이너 smoke
- 실제 SSO, outbox 동시성(F-028), pgvector 기능
- 브랜치 보호(필수 체크) 설정

## Risks and Open Questions
- R1: `--factory` 전환으로 README의 uvicorn 명령이 바뀐다. README에 반영한다(Claude).
- R2: SQLite fallback 제거로 `DATABASE_URL` 없이 쓰던 로컬 절차가 실패한다(의도된 변화). README 1단계에 `DATABASE_URL=sqlite:///./hr_ops.db`를 명시한다(Claude).
- R3: CI Docker 빌드 시간. 실측해 기록한다.
- Q1: `postgres-smoke`를 필수 체크로 지정할지는 사람이 결정한다. (해결 2026-11-29: 사용자 요청으로 ruleset `main_branch_protection`의 필수 체크에 `postgres-smoke` 추가. 기존 `verify` 유지)

## Approval
- 승인자: 저장소 소유자(사용자) / 시각: 2026-11-29 KST / 조건: `DATABASE_URL`과 principal 설정 둘 다 필수(사용자 선택), 위 Scope 내 구현

## Change Log
- 2026-11-29: S6 기대값을 401 → 403으로 정정. Plan 작성 시 기존 인증 계약(`hr_ops.auth`, 403)을 확인하지 않은 오류다. 기존 계약에 맞추는 정정이라 범위·데이터 계약·보안 변경이 아니므로 재승인 대상이 아니다(Codex 질문에 대한 Claude 답변).

## Implementation Log
Codex가 작성한다: 변경 파일, 실행 명령과 PASS/FAIL, 질문, 모델 전환 기록.

### Codex implementation · 2026-11-29
- 상태: **중단 — Plan과 기존 인증 계약 충돌**. S6은 인증 없는 POST에 401을 요구하지만 `hr_ops.auth.authenticate`는 403을 반환하며 `tests/test_handoff.py::test_unauthorized_never_creates_case`도 403을 명시한다. 인증 모듈은 Scope 밖이고 기존 단언을 약화할 수 없다.
- 질문: S6 기대값을 기존 계약인 403으로 정정할지, 인증 계약을 401로 변경하는 별도 승인·Scope 조정을 할지 결정이 필요하다.
- 변경 파일: `apps/backend/hr_ops/settings.py`, `apps/backend/hr_ops/api.py`, `apps/backend/hr_ops/worker.py`, `apps/backend/hr_ops/persistence.py`, `migrations/env.py`, `apps/backend/Dockerfile`, `scripts/smoke_compose.py`, `.github/workflows/ci.yml`, `tests/conftest.py`, `tests/devenv/test_settings.py`, `tests/devenv/test_smoke_report.py`; 이 Plan의 Implementation Log.
- TDD: `uv run pytest tests/devenv -q` 최초 실행 **FAIL** (신규 모듈 없음), 구현 후 **PASS** (11개).
- `uv run pytest -q`: **PASS** (189개, 경고 2개).
- `apps/frontend`에서 `npm ci --ignore-scripts && npm run build`: **PASS**.
- `COMPOSE_PROJECT_NAME=f021-codex-smoke uv run python scripts/smoke_compose.py --require-docker`: **FAIL**. S1~S5, S7~S8 **PASS**; S6 **FAIL** (예상 401, 실제 403). 격리된 Compose 프로젝트 정리 완료.
- CI 실행 및 CI 빌드 시간 실측: **NOT RUN**. Q1(필수 체크 지정)은 사람 결정 대기.
- 구현 상태: 설정·보고·CI 변경은 작성됨; S6 충돌로 Feature 전체 검증은 미완료. 모델 전환 조건은 해당 없음.

### Codex review 반영 · 2026-11-29
- Change Log의 S6 정정(403)을 반영하고 이전 인증 계약 충돌 질문을 해소했다.
- 변경 파일: `scripts/smoke_compose.py`(S6 기대값), `apps/backend/hr_ops/api.py`(중복 principal 검사 제거), `migrations/env.py`(online 분기에서만 engine 생성), `tests/conftest.py`(일반 import), `tests/devenv/test_settings.py`(절대 경로 subprocess, 누락·빈 값 및 worker 오류 검증). 이 Plan의 Implementation Log를 갱신했다.
- `uv run pytest tests/devenv -q`: **PASS** (13개, 경고 1개).
- `uv run pytest`: **PASS** (191개, 경고 2개).
- `COMPOSE_PROJECT_NAME=f021-codex-review-20261129 uv run python scripts/smoke_compose.py --require-docker`: **PASS** (S1~S8 모두 PASS, S6 실제 403). 종료 시 격리 프로젝트 정리 명령 실행.
- 프런트엔드 빌드: 이전 실행 **PASS**, 이번 리뷰 변경 후 재실행 **NOT RUN** (프런트엔드 변경 없음). CI 실행 및 CI 빌드 시간 실측: **NOT RUN**.
- 남은 질문: Q1 (`postgres-smoke` 필수 체크 지정)은 사람 결정 대기. 모델 전환 조건 해당 없음.

### Codex review 2차 반영 · 2026-11-29
- 변경 파일: `scripts/smoke_compose.py` 맨 위에 `from __future__ import annotations` 추가; 이 Plan의 Implementation Log 기록.
- `/usr/bin/python3 -c 'import ast,sys; compile(open("scripts/smoke_compose.py").read(),"s","exec")'`: **PASS**.
- `PYTHONPATH=scripts /usr/bin/python3 -c 'import smoke_compose'`: **PASS**.
- `uv run pytest -q`: **PASS** (191개, 경고 2개).
