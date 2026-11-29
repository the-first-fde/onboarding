# F-001. 프로젝트 scaffold 검증·보완

## Metadata
- Feature ID: F-001
- GitHub Issue: #34 `[FEAT-001] 프로젝트 scaffold 검증·보완`
- Parent Epic: #22 `[EPIC-01] Project Foundation & SDD`
- Priority: P0
- Milestone: M0 · Project Foundation
- Track: Foundation

## Objective
새 개발자가 합성 환경에서 backend·worker·frontend를 문서 순서대로 시작하고 health를 확인할 수 있게 한다. 기존 scaffold를 구현·부분 구현·미구현으로 구분해 기록한다.

## Why
F-022·F-028·F-003 등 후속 Feature는 이 실행 환경을 기준으로 개발한다. 그런데 현재 README 순서는 worker를 먼저 실행하면 스키마가 없어 traceback으로 끝난다. 또 문서에는 현재 CI 상태와 맞지 않는 서술이 남아 있다. scaffold의 존재만으로 기능이 완료됐다고 오해하지 않도록 상태를 구분해 둔다(Constitution 12).

## Requirements
- THE SYSTEM SHALL backend·worker·frontend의 로컬 시작 절차를 하나의 순서로 문서화하고, 각 절차의 health 확인 방법을 제공한다.
- THE SYSTEM SHALL 스키마 초기화 경로를 Alembic 하나로 안내한다.
- IF worker가 DB에 접근하지 못하거나 스키마가 없으면 THEN THE SYSTEM SHALL traceback·DB URL 없이 고정 문구로 실패를 알리고 0이 아닌 코드로 종료한다.

## Acceptance Criteria
- F-001-AC-01: WHEN 새 합성 환경에서 앱을 시작하면 THE SYSTEM SHALL backend/frontend/worker의 시작 절차와 health 응답을 재현한다.
  - backend `GET /health`는 인증 없이 200과 `{"status":"ok","mode":"synthetic-mock","full_service":false}`를 반환한다.
  - worker 단발 실행은 성공하면 `worker processed=<N>`을 출력하고 exit 0으로 끝난다. 스키마가 없으면 고정 문구를 출력하고 exit 1로 끝난다.
  - frontend는 `npm run build`가 통과하고, dev server가 `/`와 `/api` proxy에 응답한다.
- F-001-AC-02: WHEN 기존 scaffold를 평가하면 THE SYSTEM SHALL 구현·부분 구현·미구현을 구분하고 기능 전체 완료로 간주하지 않는다.
  - `docs/scaffold-assessment.md`에 구성 요소별 상태와 근거(파일·테스트·명령)를 적는다.
- F-001-AC-03: WHEN 정상·거부·중복·실패 경계를 합성 fixture로 검증하면 THE SYSTEM SHALL 예상/실제 결과와 PASS/FAIL/NOT RUN을 기록하고 미검증 결과를 성공으로 표시하지 않는다.
  - Docker가 꺼져 있으면 Compose·PostgreSQL 경로는 NOT RUN으로 기록한다.

## Do Not Touch
- `compose.yaml`, Dockerfile, `.github/`, `migrations/versions/`, `apps/frontend/`
- `worker.tick()`의 시그니처와 동작
- 기존 테스트 파일

## Out of Scope
- Compose healthcheck, frontend 전용 health endpoint, worker health server
- 인증·RBAC(F-022), outbox 내구성(F-028), PostgreSQL 동시성 검증
- 평가 대상 디렉터리의 미구현 기능 구현

## Dependencies
- 선행: F-019(#21), F-020(#33) Done
- 외부 조건: Compose 검증에는 Docker daemon이 필요하다.

## Verification
| AC | 검증 방법 | 기대 결과 |
|---|---|---|
| F-001-AC-01 | `tests/scaffold/test_startup.py`, README 순서 수동 재현 | 모든 케이스 PASS |
| F-001-AC-02 | `docs/scaffold-assessment.md` 리뷰 | 구성 요소마다 상태·근거가 있다 |
| F-001-AC-03 | `docs/verification.md` | 예상/실제와 PASS/FAIL/NOT RUN 기록 |

## Open Questions
- Q1: Compose 검증을 PASS로 만들려면 Docker 기동이 필요하다. 켜지 않으면 NOT RUN으로 두고 F-022·F-028의 PostgreSQL 검증과 함께 다룬다.

## References
- `specs/constitution.md` 원칙 9·12, D8
- `specs/architecture.md`, `README.md`, `docs/operations-guide.md`, `docs/implementation-status.md`
- 현행 구현: `apps/backend/hr_ops/api.py`(`/health`, lifespan), `apps/backend/hr_ops/worker.py`, `compose.yaml`
- `docs/feature-id-map.md`: legacy LF-018
