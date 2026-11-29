# F-028 Plan · Transactional outbox·worker 내구성
상태: Approved

## Metadata
- Feature ID: F-028
- GitHub Issue: #44
- Feature Spec: ../features/F-028-outbox-worker.md
- Branch: feat/F-028-outbox-worker

## Goal
outbox worker가 lease·잠금·지수 backoff·DLQ·수신처 idempotency key로 재시작·중복·실패를 견디고, mock receipt가 outbox당 하나만 남는다. 저장 경로의 원자적 롤백을 실패 지점별로 검증한다.

## References
- `apps/backend/hr_ops/worker.py`(`tick`), `service.py`(`confirm`, `view`), `persistence.py`(`Outbox`, `MockReceipt`), `api.py`(`/api/mock-worker/tick`, 변경 없음)
- `migrations/versions/0001_handoff.py`, `0002_tenant_rbac.py`
- `specs/contracts/domain-contracts.md` §2.6, §4, `specs/adr/0002-outbox-and-approval.md`
- 기존 테스트: `tests/test_handoff.py`(fixture `client`·`payload`, `count()`, `before_cursor_execute` 실패 주입), `tests/auth/test_rbac_isolation.py::test_F_022_AC_01_migration_backfill_and_roundtrip`(subprocess alembic 패턴), `tests/contracts/test_migration_heads.py`
- `scripts/smoke_compose.py`는 worker 출력 `worker processed=N`에 의존한다

## Dependencies
- F-001(#34), F-020(#33) Closed. F-022의 0002가 현재 head

## Scope
Claude(문서):
- 이 Plan, Feature Spec, `specs/contracts/domain-contracts.md`, `docs/verification.md`, `docs/implementation-status.md`, `docs/traceability-matrix.md`

Codex(코드·테스트):
- 수정 `apps/backend/hr_ops/worker.py`, `persistence.py`, `service.py`
- 신규 `migrations/versions/0003_outbox_durability.py`(`revision="0003"`, `down_revision="0002"`)
- 신규 `tests/outbox/test_outbox_worker.py`, `tests/outbox/test_outbox_postgres.py`(`tests/outbox/__init__.py`는 필요할 때만)
- 갱신 허용 1건: `tests/test_handoff.py::test_worker_receipt_failure_rolls_back_status`. 계약 §2.6 전이에 따라 기대값을 "실패 후 `pending` 유지"에서 "실패 후 `failed`·receipt 0, backoff 시각 이후 재처리 시 `succeeded`·receipt 1"로 바꾼다. 검증을 약화하지 않는다

수정 금지: `api.py`(응답 `{"processed": n}` 유지), `scripts/smoke_compose.py`, `compose.yaml`, Dockerfile, `.github/`, `apps/frontend/`, `contracts.py`, 위 1건 외 기존 테스트.

## Design
### 데이터 (0003)
| 테이블 | 컬럼 | 타입 | null | 비고 |
|---|---|---|---|---|
| outbox | `action_type` | String(80) | N | 기존 `action` 이름 변경 |
| outbox | `idempotency_key` | String(200) | N | UNIQUE. backfill `<case_id>:<action_type>` |
| outbox | `approval_id` | String(36) | Y | F-012가 채운다. FK 없음(approval 테이블 미존재) |
| outbox | `attempts` | Integer | N | 기본 0 |
| outbox | `next_attempt_at` | DateTime(timezone) | Y | |
| outbox | `lease_until` | DateTime(timezone) | Y | |
| outbox | `last_error` | String(80) | Y | 예외 클래스명만 |
| outbox | `created_at` | DateTime(timezone) | N | backfill 현재 시각 |
| outbox | `case_id` | | N | UNIQUE 제거 |
| outbox | 인덱스 | `(status, next_attempt_at)` | | |
| mock_receipt | `idempotency_key` | String(200) | N | UNIQUE. backfill outbox에서 |

- status 값은 소문자 유지: `pending`, `processing`, `succeeded`, `failed`, `dead`
- SQLite 호환을 위해 `batch_alter_table`을 쓴다. downgrade는 0002 스키마로 역순 복원한다

### 함수
| 대상 | 시그니처 | 책임 |
|---|---|---|
| 상수 | `MAX_ATTEMPTS=5`, `LEASE_SECONDS=60`, `BACKOFF_BASE_SECONDS=2`, `BACKOFF_CAP_SECONDS=300` | 기술 기본값(Spec Q1) |
| `worker.Claim` | frozen dataclass(`outbox_id`, `idempotency_key`, `attempts`) | claim 결과. `attempts`는 fencing 토큰 |
| `worker.backoff_seconds` | `(attempts: int) -> int` | `min(cap, base * 2**(attempts-1))` |
| `worker.claim` | `(factory, now: datetime, limit: int) -> list[Claim]` | 한 트랜잭션. 대상: `pending` / `failed`이고 `next_attempt_at <= now` / `processing`이고 `lease_until < now`. `with_for_update(skip_locked=True)`로 잠그고 `processing`, `attempts+1`, `lease_until=now+LEASE`로 바꿔 커밋 |
| `worker.deliver_mock` | `(session, claim) -> None` | 같은 `idempotency_key`의 receipt가 있으면 쓰지 않는다(수신처 idempotency). 없으면 `outbox_id`·`idempotency_key`로 receipt 기록. 외부 호출 없음 |
| `worker.complete` | `(factory, claim, now) -> bool` | 한 트랜잭션에서 `deliver_mock` 후 `status='processing' AND attempts=claim.attempts` 조건으로 `succeeded`, `lease_until=NULL`. 0행이면 롤백하고 False |
| `worker.fail` | `(factory, claim, now, error_code: str) -> None` | 별도 트랜잭션, 같은 fencing 조건. `attempts >= MAX_ATTEMPTS`이면 `dead`, 아니면 `failed`·`next_attempt_at=now+backoff`. `last_error=error_code`, `lease_until=NULL` |
| `worker.tick` | `(factory, mode: str = "mock", *, now: datetime \| None = None, limit: int = 100) -> int` | `mode != "mock"`이면 `RuntimeError`(DB 접근 전). `now` 기본값은 현재 UTC. claim 후 건별 `complete`, 예외 시 `fail(type(exc).__name__)`. 반환은 이번 tick의 succeeded 건수. `__main__` 출력 형식 유지 |
| `service.confirm` | 시그니처 유지 | outbox 생성 시 `action_type="mock-preparation-request"`, `idempotency_key=f"{case_id}:{action_type}"`, `created_at` |
| `service.view` | 시그니처 유지 | 변경 없음. `execution_status`에 새 상태 값이 그대로 나간다 |
| `persistence.Outbox`·`MockReceipt` | 모델 | 위 표와 일치. `alembic check` 차이 없음 |

approval 재확인(계약 §2.5 worker 규칙)은 approval 테이블이 생기는 F-012에서 구현한다.

## Steps
1. Codex가 AC별 실패 테스트를 먼저 쓰고 구현한 뒤 `uv run pytest`를 실행한다.
2. Claude가 diff를 리뷰하고 독립 리뷰(`ecc:python-reviewer` 또는 `ecc:database-reviewer`)를 1회 받는다.
3. Claude가 PostgreSQL 테스트와 compose smoke를 실행하고 문서를 갱신한다.

## Security and Privacy
- 합성 fixture만 쓴다. `last_error`에는 예외 클래스명만 저장하고 메시지·payload를 저장하지 않는다.
- 외부 호출 없음. `mode != "mock"` fail-closed 유지.
- tick은 시스템 worker로 전체 tenant를 처리한다(F-022 R3). 응답은 건수뿐이다.

## Test Plan
테스트 이름에 `F_028_AC_01`·`F_028_AC_02`를 넣는다. 시각은 `now`를 주입한다(기준 `T0`).

| AC | 케이스 | 입력(합성) | 기대 | 검증 방법 |
|---|---|---|---|---|
| AC-01 | 실패: 저장 경로 | `before_cursor_execute`로 `handoff_event`·`onboarding_case`·`outbox`·`audit_record`·`case_access` INSERT 각각 실패(parametrize, `buddy_id` 있는 payload) | 500, 5개 테이블 0건. 리스너 제거 후 같은 payload 재전송 시 각 테이블 기대 건수 | integration |
| AC-01 | 실패: worker receipt | `mock_receipt` INSERT 실패, `tick(now=T0)` | 예외가 tick 밖으로 나가지 않음, 반환 0, receipt 0, outbox `failed`·`attempts=1`·`next_attempt_at=T0+2s`·`last_error`=예외 클래스명 | integration |
| AC-02 | 정상 | `tick(T0)` 2회 | 1 → 0, receipt 1, `succeeded`, `lease_until` NULL | integration |
| AC-02 | 재시작 | 새 `database(url)` factory로 tick | 0, receipt 1 유지 | integration |
| AC-02 | 크래시·lease 만료 | `claim(T0)` 후 complete 없이 버림, `tick(T0+61s)` | 1, receipt 1, `attempts=2` | integration |
| AC-02 | lease 유효 | `claim(T0)` 후 `tick(T0+10s)` | 0 | integration |
| AC-02 | stale worker | A=`claim(T0)`, B=`claim(T0+61s)`·`complete(B)`, 이후 `complete(A)` | A False, receipt 1, `succeeded` | integration |
| AC-02 | backoff | 1회 실패 후 `tick(T0+1s)`, `tick(T0+2s)` | 0, 1 | integration |
| AC-02 | DLQ | 5회 연속 실패(각 backoff 이후 시각) | `dead`, `attempts=5`, 이후 먼 미래 tick도 0, DB에 예외 메시지 문자열 없음 | integration |
| AC-02 | 수신처 idempotency | 같은 `idempotency_key` receipt를 미리 넣고 complete | receipt 1 유지, `succeeded` | integration |
| AC-02 | 유일성 | 같은 `idempotency_key` outbox 2건 INSERT | IntegrityError | integration |
| AC-02 | fail-closed | `tick(mode="notion")` | `RuntimeError`, SQL 0건 | integration |
| AC-02 | migration | 임시 SQLite에 `upgrade 0002`, 0002 스키마로 행 삽입, `upgrade head`, `downgrade 0002`, `upgrade head` | backfill `idempotency_key='<case_id>:<action>'`·`attempts=0`·receipt 키, 성공 | subprocess(alembic) |
| AC-02 | PostgreSQL 잠금 | `F028_POSTGRES_URL`이 있을 때만. 스키마 생성 후 outbox 1건, 세션 A가 claim 대상 행을 `FOR UPDATE`로 잡은 채 `claim(B)` | B 0건. 없으면 `pytest.skip`(NOT RUN) | integration(PostgreSQL) |
| AC-03 | 기록 | 위 결과 | Claude가 `docs/verification.md`에 기록 | 문서 |

기존 `tests/`는 위 1건 갱신 외 수정 없이 통과해야 한다.

## Failure and Recovery
- 0003 downgrade로 스키마를 되돌린다. 코드는 revert로 되돌린다.
- crash 시 lease 만료 후 재처리하고, 중복은 receipt `idempotency_key` 유일로 막는다.
- `dead` 행 재처리 도구는 범위 밖이다.

## Out of Scope
- Feature Spec과 같다.

## Risks and Open Questions
- R1: 공유 계약 변경(outbox `action`→`action_type`, `last_error` 추가, `mock_receipt.idempotency_key` 추가, `case_id` 유일 제거). Plan 승인을 계약 변경 승인으로 본다.
- R2: 기존 테스트 1건의 기대값 변경. 계약 전이에 맞춘 갱신이며 검증은 강화된다.
- R3: worker 상태 전이 audit 미기록(F-043). 원칙 9는 생성 경로만 충족한다. PR 남은 문제에 적는다.
- R4: PostgreSQL 잠금 테스트는 CI에서 env가 없어 skip된다(`.github/` 수정 금지). 로컬 Docker로 실행해 기록한다.
- Q1~Q2: Feature Spec 참조.

## Approval
- 승인자 / 시각 / 조건: Product Owner / 2026-11-29 16:06 KST / 세션 Plan 승인. 조건 없음. 공유 계약 변경(R1)과 기존 테스트 1건 갱신(R2) 포함.

## Change Log
- 2026-11-29: 독립 리뷰(ecc:database-reviewer, CRITICAL 0·HIGH 0·MEDIUM 1·LOW 4)를 반영했다.
  - MEDIUM: lease가 만료된 `processing` 행은 `fail()`을 거치지 않아 `MAX_ATTEMPTS`를 넘어도 재claim됐다(crash를 반복하는 poison 행). `claim`에서 lease가 만료됐고 `attempts >= MAX_ATTEMPTS`인 행은 다시 claim하지 않고 `dead`(`last_error="LeaseExpired"`, `lease_until=NULL`)로 보낸다. 계약 §2.6 DLQ 규칙의 누락을 보완한 것이며 범위·계약 변경은 아니다.
  - LOW(수용): SQLite는 `FOR UPDATE`를 무시해 동시 claim이 가능하나 receipt 유일·fencing으로 중복은 막힌다. `now` 1회 고정은 limit 100의 mock 처리에서 영향이 작다. downgrade는 case당 outbox가 2건 이상이면 `case_id` UNIQUE 복원이 실패한다(데이터 자동 삭제 없음). PR 남은 문제에 적는다.

## Implementation Log
- 중단 (model switch): Plan의 AC별 실패 테스트를 모두 먼저 작성해야 하나 AC-02 일부만 작성한 뒤 구현을 시작하여 TDD 순서를 놓침. Claude가 sol로 같은 Plan을 이어서 실행해야 함.
- 변경 파일: `apps/backend/hr_ops/worker.py`, `apps/backend/hr_ops/persistence.py`, `apps/backend/hr_ops/service.py`, `tests/outbox/test_outbox_worker.py`, 이 Implementation Log. 구현과 테스트는 미완성; migration 및 나머지 테스트 미작성.
- 실행: `uv run pytest tests/outbox/test_outbox_worker.py -q` — FAIL (구현 전 `claim` import 불가; 예상된 초기 실패). 구현 후 검증 및 전체 `uv run pytest` — NOT RUN.
- 남은 작업: Plan의 전체 AC 테스트 작성 및 실패 확인, migration과 구현 완성, 허용된 기존 테스트 갱신, 전체 검증. 기존 `specs/contracts/domain-contracts.md` 변경 및 untracked Spec/Plan은 작업 시작 전부터 존재함.
- 모델 전환(Claude, 2026-11-29 KST): terra가 TDD 순서 누락으로 전환 조건을 기록하고 중단했다. 같은 Plan을 `gpt-6.1-sol`로 이어서 실행한다. 부분 변경(worker·persistence·service·tests/outbox)은 보존한 채 이어 쓴다.

### Codex 재개 · 2026-11-29
- 기준 확인: Plan `Approved`, Branch `feat/F-028-outbox-worker`, 연결 Feature Spec `F-028-outbox-worker.md`. 기존 부분 구현과 계약 문서 변경을 보존하고 재개했다. 계약 문서·Feature Spec·Plan 본문은 수정하지 않았다.
- implemented: 기존 `worker.py`·`persistence.py`·`service.py`의 부분 구현을 검증했다. claim/lease/fencing, backoff/DLQ, 수신처 idempotency, mock 외 모드 거부, 생성 시 idempotency key 기록은 테스트로 확인했다.
- 신규 변경: `migrations/versions/0003_outbox_durability.py`, `tests/outbox/test_outbox_worker.py`, `tests/outbox/test_outbox_postgres.py`. 기존 테스트 수정은 승인된 `tests/test_handoff.py::test_worker_receipt_failure_rolls_back_status` 1건뿐이며, failed·backoff·재처리 성공까지 검증을 강화했다.
- TDD 재개: 누락된 AC-01·AC-02 테스트를 migration 구현 전에 모두 작성했다. 이미 존재하던 worker 부분 구현의 테스트는 초기부터 통과했다. 초기 `uv run pytest tests/outbox -q` — 예상된 FAIL: migration 미존재로 `0003` 검증 실패(14 passed, 1 failed, 1 skipped). 이전 작업의 TDD 순서 누락을 소급하여 충족했다고 주장하지 않는다.
- migration: SQLite batch 변경, 기존 행 backfill, 0002 왕복 복원, `alembic check`를 검증했다. 기존 UNIQUE 제약 이름 차이를 재현한 추가 실패 테스트 후, 실제 제약 이름을 조회해 제거하도록 구현했다. named-constraint 합성 fixture의 PK NOT NULL 누락으로 발생한 metadata check 실패도 fixture를 기존 스키마에 맞춰 수정했다.
- 실행 `uv run pytest tests/outbox tests/test_handoff.py -q` — PASS (named-constraint 추가 전: 31 passed, 1 skipped).
- 실행 `uv run pytest -q` — 중간 FAIL (206 passed, 1 failed, 1 skipped): 위 합성 fixture의 PK nullability 불일치. 수정 후 재실행했다.
- 최종 실행 `uv run pytest -q` — PASS: 207 passed, 1 skipped, 2 warnings (31.87s). 경고는 Starlette/httpx 및 Alembic path_separator deprecation이며 설정은 변경하지 않았다.
- 실행 `git diff --check` — PASS. 브랜치 재확인 일치. 커밋·push·PR·Issue/Project 변경 없음.
- AC-01 — PASS: 저장 경로 5개 테이블 INSERT별 실패/원자적 롤백/재전송, receipt 실패 시 rollback 및 backoff 후 복구.
- AC-02 — SQLite PASS: 중복·재시작·lease 유효/만료·stale 성공/실패 fencing·backoff·5회 실패 DLQ·오류 메시지 미저장·수신처/송신처 키 유일성·limit·fail-closed·migration 왕복과 ORM 일치.
- AC-02 PostgreSQL 잠금 — NOT RUN: `F028_POSTGRES_URL` 부재로 1 skip. 테스트는 매번 독립 합성 schema를 생성·정리하고 lock timeout을 설정한다. 실제 PostgreSQL 동시 잠금 검증은 주장하지 않는다.
- AC-03 — 실행 근거는 이 Log에 기록. `docs/verification.md` 등 문서 갱신은 Claude 범위이므로 deferred.
- NOT RUN: compose smoke 및 독립 리뷰는 Plan Steps 2~3의 Claude 후속 작업. 프론트엔드 변경 없음으로 `npm run build`는 N/A.
- 관련 Issue `gh issue view 44 --repo the-first-fde/onboarding --json number,title,state` — 조회 FAIL: api.github.com 네트워크 연결 불가. Issue의 최신 상태·선행 조건은 원격 재확인하지 못했으며 승인된 Plan의 References/Dependencies를 기준으로 구현했다.
- 남은 질문: 새 명세 질문 없음. Q1/Q2 및 R3/F-043 audit 미기록은 기존대로 남는다. downgrade는 0002의 case_id UNIQUE를 복원하므로, 동일 case의 복수 action이 실제 적재된 데이터에서는 사전 정리 없이는 제약 복원이 실패할 수 있다(자동 데이터 삭제 없음).
- 인계: Codex 범위 구현·SQLite 회귀 검증 완료. PostgreSQL/compose 검증, 독립 리뷰, 문서 갱신 및 사람의 최종 수용은 미완료이며 Feature 전체 완료로 승인하지 않는다.

### MEDIUM 리뷰 반영 · 2026-11-29
- 기준: Change Log 2026-11-29 MEDIUM 및 사용자의 구현 지시. Plan `Approved`, 현재 Branch `feat/F-028-outbox-worker` 일치 확인.
- 변경 파일: `apps/backend/hr_ops/worker.py`, `tests/outbox/test_outbox_worker.py`, 이 Implementation Log만 수정. 기존 작업 트리 변경은 보존했다.
- TDD RED: `test_F_028_AC_02_five_crashes_exhaust_lease_retries`를 먼저 작성하고 `uv run pytest tests/outbox/test_outbox_worker.py -k five_crashes_exhaust_lease_retries -q` 실행 — 예상된 FAIL (1 failed, 16 deselected). complete/fail 없이 claim 후 crash를 5회 반복하면 다음 claim이 `attempts=6`으로 반환되는 문제를 재현했다.
- implemented: `claim`의 잠긴 대상 행 처리 중, lease 만료 `processing`이면서 `attempts >= MAX_ATTEMPTS`이면 같은 트랜잭션에서 `status='dead'`, `last_error='LeaseExpired'`, `lease_until=NULL`로 전환한다. attempts를 증가시키거나 claim 결과에 포함하지 않는다.
- TDD GREEN: 같은 대상 명령 재실행 — PASS (1 passed, 16 deselected). 별도 session에서 dead·attempts=5·LeaseExpired·lease NULL·receipt 0을 확인하고, 이후 현재/먼 미래 tick도 0이며 receipt가 계속 0임을 검증했다.
- 전체 `uv run pytest` — PASS (208 passed, 1 skipped, 2 warnings, 33.61s). PostgreSQL 잠금 테스트 1건은 `F028_POSTGRES_URL` 부재로 skip, NOT RUN. 기존 Starlette/httpx 및 Alembic deprecation 경고 2건은 유지했다.
- `git diff --check` — PASS. 프론트엔드 변경 없음으로 build는 N/A. 새 질문 없음. 커밋·push·PR·Issue/Project 변경 없음.
