# Scaffold 평가 (F-001) · 2026-11-29 KST
F-001-AC-02 산출물이다. 저장소의 구성 요소마다 상태와 근거를 적는다. 여기 적힌 "구현"은 합성 mock 범위에서 동작과 테스트가 있다는 뜻이다. 해당 Feature 전체가 완료됐다는 뜻은 아니다. 담당 Feature의 AC 충족 여부는 그 Feature의 검증 기록으로 판단한다.

## 상태 정의
| 상태 | 뜻 |
|---|---|
| 구현 | 코드가 동작하고, 자동 테스트나 직접 실행한 검증이 있다 |
| 부분 구현 | 일부 경로만 동작한다. 빠진 범위는 "한계" 열에 적는다 |
| scaffold | 설정·구조만 있고 동작 검증이 없다 |
| 미구현 | README나 설계 문서만 있다 |

## 실행 구성
| 구성 요소 | 상태 | 근거 | 한계 · 담당 Feature |
|---|---|---|---|
| FastAPI 앱, `GET /health` | 구현 | `apps/backend/hr_ops/api.py`, `tests/scaffold/test_startup.py` | health는 프로세스 생존만 나타낸다. DB 연결은 확인하지 않는다 |
| HireConfirmedEvent 계약(`extra=forbid`) | 구현 | `contracts.py`, `tests/contracts/` | 실원천 adapter 없음(F-006) |
| demo 인증·RBAC·tenant 격리 | 부분 구현 | `auth.py`, `service.scoped_cases`, `tests/auth/` | 환경변수의 합성 principal(HR·LEADER·BUDDY)만. 실제 SSO·토큰 만료·역할별 응답 축소 없음(F-022 이후, F-047) |
| case·ON-01~03·outbox·audit 트랜잭션 | 부분 구현 | `service.py` `confirm`, `tests/test_handoff.py` | ON-04~56 생성 없음(F-008). task 테이블 없음(F-003) |
| DB worker(mock receipt) | 부분 구현 | `worker.py`, `tests/test_handoff.py`, `tests/scaffold/test_startup.py` | 단일 프로세스. lease·backoff·DLQ 없음(F-028). 실제 외부 실행 없음 |
| SQLAlchemy 모델 | 구현 | `persistence.py` | 테이블 5개뿐(`handoff_event`, `onboarding_case`, `outbox`, `mock_receipt`, `audit_record`). 나머지는 `specs/contracts/domain-contracts.md` §4 순서로 추가 |
| Alembic migration | 구현(SQLite·PostgreSQL) | `migrations/versions/`, `tests/contracts/test_migration_heads.py`, `tests/scaffold/test_startup.py`, `scripts/smoke_compose.py` S1·S5 | 새 PostgreSQL DB 적용과 재실행 멱등성은 F-021 smoke로 확인. `DATABASE_URL` 필수 |
| React Console | 부분 구현 | `apps/frontend/src/main.tsx`(33줄), CI `npm run build` | demo 이벤트 승인과 case 조회만 가능. 테스트 없음. 증거·승인 화면 없음(F-013 등) |
| Docker Compose(db·migrate·api·worker·frontend) | 부분 구현 | `compose.yaml`, `scripts/smoke_compose.py`, CI `postgres-smoke` | db·migrate·api와 worker 단발 실행은 F-021 smoke S1~S8로 검증. worker loop 서비스·frontend 컨테이너는 smoke 대상 아님. healthcheck는 db에만 있다 |
| PostgreSQL + pgvector | 부분 구현 | `compose.yaml`, `migrations/init-vector.sql`, F-021 smoke | 기동·migration·API/worker 왕복만 검증. 동시성(F-028)·pgvector 사용 기능은 미검증 |
| CI `verify` | 구현 | `.github/workflows/ci.yml`, PR #93·#94·#95 통과 | Gitleaks·pytest·frontend build. Sonar는 명시 승인 시에만 실행 |
| Notion 동기화 | 부분 구현 | `scripts/collaboration/`, `tests/collaboration/`, `.github/workflows/notion-sync.yml` | 실제 동기화 NOT RUN(F-059 검증 기록 참조) |

## 설계만 있는 영역
| 디렉터리 | 상태 | 근거 | 담당 Feature |
|---|---|---|---|
| `apps/backend/hr_ops/agents/` | 미구현 | README만 있음. 모델 호출 금지 | F-011 |
| `mcp_servers/` | 미구현 | README만 있음 | F-045 등 |
| `knowledge/`(wiki·index) | 미구현 | 디렉터리와 README만 있음. 색인·검색 없음 | F-042 등 |
| `evaluations/` | 미구현 | `scenarios.json` 상태가 `planned_not_run` | F-018 등 |
| `policies/` | 미구현(설계 명세) | JSON은 runtime에 강제되지 않음. 현재 강제되는 것은 mock-only와 allowlist뿐 | F-012·F-009 |
| `workflows/onboarding-v3.2.json` | 정의만 | 56개 업무 정의. 실행은 ON-01~03만 | F-008 |
| `data/` | 합성 fixture | 합성 이벤트·replay 입력. 데이터팩 import 없음 | F-002 |

## 이번 Feature에서 고친 것
- worker를 스키마 없는 DB에서 실행하면 traceback으로 끝나던 문제
  - 지금은 고정 문구와 exit 1로 끝난다.
  - 성공하면 `worker processed=<N>`을 출력한다.
- README의 시작 순서
  - Alembic 초기화를 첫 단계로 둔다.
  - 단계마다 health 확인 방법을 붙인다.
- CI 상태에 관한 오래된 서술(README, `docs/operations-guide.md`, `docs/implementation-status.md`)

## 남은 확인
- Compose·PostgreSQL 기동은 F-021에서 `python3 scripts/smoke_compose.py`로 검증했다(`docs/verification.md`). Docker가 없으면 NOT RUN으로 기록된다.
- 브라우저 E2E는 없다.
