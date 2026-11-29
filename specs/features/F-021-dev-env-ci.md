# F-021. 개발 환경·CI 검증

## Metadata
- Feature ID: F-021
- GitHub Issue: #35 `[FEAT-021] 개발 환경·CI 검증`
- Parent Epic: EP-01 `[EPIC-01] Project Foundation & SDD`
- Priority: P0
- Milestone: M0 · Project Foundation
- Track: DevOps

## Objective
잠금 파일로 고정한 의존성에서 backend 테스트·frontend build·PostgreSQL Compose 경로를 CI와 로컬에서 같은 방식으로 검증하고, 결과를 PASS/FAIL/NOT RUN으로 남긴다. 필수 환경변수가 없으면 값을 노출하지 않고 시작을 거부한다.

## Why
CI는 SQLite 기반 테스트만 실행하고, PostgreSQL 경로(db → migrate → api·worker)는 F-001·F-020·F-022에서 모두 NOT RUN이었다. 또 `DATABASE_URL`이 없으면 API·worker·alembic이 조용히 `./hr_ops.db`로 넘어가고, principal 설정이 없으면 API는 뜨지만 모든 요청을 401로 거부한다. 이런 조용한 fallback은 환경 차이로 인한 통합 실패의 원인이다(Constitution 9·12, D8).

## Requirements
- THE SYSTEM SHALL `uv.lock`·`package-lock.json`으로 고정한 의존성에서 backend 테스트와 frontend build를 실행하고 단계별 결과를 PASS/FAIL로 CI job summary에 기록한다.
- THE SYSTEM SHALL 새 PostgreSQL DB에 Alembic migration을 적용한 뒤 API와 worker가 합성 fixture로 동작하는지 smoke로 검증한다.
- IF API·worker·alembic 시작 시 `DATABASE_URL`이 없거나 비어 있으면 THEN THE SYSTEM SHALL 변수 이름만 담은 고정 문구로 시작을 거부한다.
- IF API 시작 시 `DEMO_HR_TOKEN`과 `DEMO_PRINCIPALS`가 모두 없거나 비어 있으면 THEN THE SYSTEM SHALL 변수 이름만 담은 고정 문구로 시작을 거부한다.
- IF `DATABASE_URL`의 형식이 틀리면 THEN THE SYSTEM SHALL 값을 반사하지 않는 고정 문구로 시작을 거부한다.
- IF Docker를 사용할 수 없으면 THEN THE SYSTEM SHALL smoke 케이스를 NOT RUN으로 기록하고 성공으로 표시하지 않는다.

## Acceptance Criteria
- F-021-AC-01: WHEN 잠금 파일로 검증하면 THE SYSTEM SHALL backend 테스트·frontend build·PostgreSQL smoke 결과를 PASS/FAIL로 CI job summary에 남긴다.
- F-021-AC-02: WHEN 새 PostgreSQL DB에 migration을 적용하면 THE SYSTEM SHALL API·worker가 준비 상태가 된다. IF 필수 환경변수가 없거나 비었거나 형식이 틀리면 THEN THE SYSTEM SHALL 변수 이름만 담은 고정 문구로 시작을 거부하고 값을 출력하지 않는다.
  - 필수 환경변수: `DATABASE_URL`(API·worker·alembic), `DEMO_HR_TOKEN` 또는 `DEMO_PRINCIPALS`(API)
- F-021-AC-03: WHEN 정상·거부·중복·실패 경계를 합성 fixture로 검증하면 THE SYSTEM SHALL 케이스별 예상/실제와 PASS/FAIL/NOT RUN을 기록하고, Docker가 없으면 NOT RUN으로 표시하며 미검증 결과를 성공으로 표시하지 않는다.

## Do Not Touch
- `migrations/versions/`, `compose.yaml`의 서비스 구성·자격 값
- `.github/workflows/ci.yml`의 Gitleaks·Sonar 단계, `.github/workflows/notion-sync.yml`
- `auth.load_principals`의 파싱 규칙, `worker.tick()`의 시그니처와 동작
- `apps/frontend/`

## Out of Scope
- 실제 비밀 관리, `.env` 자동 로드, 운영 배포, Sonar 실행
- Compose healthcheck 추가, frontend 컨테이너 smoke
- 실제 SSO, outbox 동시성(F-028), pgvector 기능
- `postgres-smoke`를 PR 필수 체크로 지정하는 브랜치 보호 설정

## Dependencies
- 선행: F-001(#34) CLOSED
- 외부 조건: smoke 실행에는 Docker daemon이 필요하다. 없으면 NOT RUN.

## Verification
| AC | 검증 방법 | 기대 결과 |
|---|---|---|
| F-021-AC-01 | CI `verify` summary 단계, `postgres-smoke` job | 단계별 PASS/FAIL이 summary에 기록된다 |
| F-021-AC-02 | `tests/devenv/test_settings.py`, smoke S1~S3·S7·S8 | 정상 기동, 누락·형식 오류 시 이름만 담은 거부 |
| F-021-AC-03 | `tests/devenv/test_smoke_report.py`, smoke S1~S8, `docs/verification.md` | 예상/실제와 PASS/FAIL/NOT RUN 기록, Docker 없음은 NOT RUN |

## Open Questions
- Q1: `postgres-smoke`를 PR 필수 체크로 지정할지는 사람이 결정한다(브랜치 보호 설정 변경). (해결 2026-11-29: 사용자 요청으로 ruleset `main_branch_protection`의 필수 체크에 `postgres-smoke` 추가. 기존 `verify` 유지)

## References
- `specs/constitution.md` 원칙 9·10·12, D8
- `specs/architecture.md`, `compose.yaml`, `.github/workflows/ci.yml`
- `specs/features/F-001-scaffold-verification.md`(Compose 경로 NOT RUN 기록)
- 현행 구현: `apps/backend/hr_ops/persistence.py`(`database`), `apps/backend/hr_ops/api.py`(`create_app`), `apps/backend/hr_ops/worker.py`, `migrations/env.py`
- 합성 fixture: `data/fixtures/hire-confirmed.json`
