# F-003 Plan · 공통 Task Engine
상태: Implemented

## Metadata
- Feature ID: F-003
- GitHub Issue: #43
- Feature Spec: ../features/F-003-task-engine.md
- Branch: feat/F-003-task-engine

## Goal
업무가 `task_instance`에 유일 키로 저장된다. 상태는 계약 §2.2의 허용 전이로만 바뀐다. 모든 전이는 audit와 같은 트랜잭션에 남는다. 근거 없는 기한·조건은 `NEEDS_REVIEW`로 남는다. HR은 서버 인증 actor로 업무 상태를 바꿀 수 있다.

## References
- `apps/backend/hr_ops/service.py`(`confirm`, `view`, `scoped_cases`), `persistence.py`, `api.py`, `data_policy.py`(`project`)
- `migrations/versions/0003_outbox_durability.py`(batch_alter 패턴), `tests/outbox/test_outbox_worker.py`(subprocess alembic 왕복 패턴), `tests/test_handoff.py`(fixture `client`·`payload`, `before_cursor_execute` 실패 주입), `tests/auth/test_rbac_isolation.py`(`DEMO_PRINCIPALS` 다중 역할·tenant 패턴)
- `specs/contracts/domain-contracts.md` §1, §2.2, §2.7, §4
- `policies/data-classification.json`

## Dependencies
- F-001(#34), F-020(#33) Closed(2026-11-29 조회). 현재 head는 0003(F-028)이다.

## Scope
Claude(문서·정책):
- 이 Plan, Feature Spec, `policies/data-classification.json`, `specs/contracts/domain-contracts.md`, `docs/verification.md`, `docs/implementation-status.md`, `docs/traceability-matrix.md`

Codex(코드·테스트):
- 신규:
  - `apps/backend/hr_ops/tasks.py`
  - `migrations/versions/0004_task_instance.py`(`down_revision="0003"`)
  - `tests/tasks/test_task_engine.py`, `tests/tasks/test_task_api.py`, `tests/tasks/test_task_migration.py`
- 수정:
  - `apps/backend/hr_ops/persistence.py`, `service.py`, `api.py`
  - `apps/frontend/src/main.tsx`(`due_on: string|null`, null이면 "미정(검토 필요)"로 표시. 한 줄 수준)
- 기존 테스트 수정 허용 3건:
  - `tests/test_handoff.py:34`: 기대값을 `due_on is None and status == 'NEEDS_REVIEW'`로 바꾼다(D1).
  - `tests/outbox/test_outbox_worker.py:33`, `tests/outbox/test_outbox_postgres.py:35`: 제거된 컬럼 인자 `tasks=[]`만 지운다.
- 기존 migration 테스트 추가 수정 허용 2건(Change Log 참조). 둘 다 대상 revision을 고정하는 수정이며 assertion은 지우지 않는다.
  - `tests/auth/test_rbac_isolation.py::test_F_022_AC_01_migration_backfill_and_roundtrip`: 0002 스키마를 검증하는 첫 `migrate('upgrade', 'head')`를 `migrate('upgrade', '0002')`로 바꾼다. 마지막 `downgrade 0001 → upgrade head` 왕복은 그대로 둔다.
  - `tests/outbox/test_outbox_worker.py::test_F_028_AC_02_migration_backfill_roundtrip_and_metadata`: 반복문 안의 `migrate('upgrade', 'head')`를 `migrate('upgrade', '0003')`로 바꾼다. version 기대값 `'0003'`과 나머지 assertion은 유지한다. 반복문 안의 `migrate('check')`는 마지막 `migrate('upgrade', 'head')` 뒤로 옮긴다. 0003에서는 ORM(0004)과 스키마가 달라 check가 성립하지 않으므로, head에서 metadata 일치를 계속 검증한다.
- 수정 금지: `contracts.py`, `auth.py`, `worker.py`, `scripts/`, `compose.yaml`, `.github/`, 위 3건 외 기존 테스트

## Design
### 데이터 (0004)
| 테이블 | 컬럼 | 타입 | null | 비고 |
|---|---|---|---|---|
| task_instance | id | String(36) PK | N | |
| | tenant_id | String(80) | N | |
| | case_id | FK onboarding_case | N | |
| | template_id, policy_version | String(80) | N | UNIQUE `(case_id, template_id, policy_version)` |
| | status | String(20) | N | `PENDING`·`IN_PROGRESS`·`EVIDENCE_FOUND`·`COMPLETED`·`NEEDS_REVIEW`·`BLOCKED` |
| | due_on | Date | Y | |
| | completed_at | DateTime(tz) | Y | |
| | review_reason | String(40) | Y | `DUE_RULE_UNKNOWN`·`CONDITION_UNKNOWN`·`MANUAL` |
| | hold_from_status | String(20) | Y | NEEDS_REVIEW·BLOCKED에 들어가기 직전 상태 |
| | updated_at | DateTime(tz) | N | |
| audit_record | from_status, to_status | String(20) | Y | 계약 §2.7 선택 필드 |
| | policy_version | String(80) | Y | |
| | target_type | String(40) | Y | |
| | target_id | String(36) | Y | |
| onboarding_case | tasks | | | backfill 후 제거 |

- backfill 규칙:
  - 각 JSON 항목 `{id, status, due_on}`을 `template_id`·`status`·`due_on`에 그대로 옮긴다. 기존 값을 재해석하지 않는다.
  - `policy_version`은 `"g1-provisional"`로 채운다.
- downgrade: `tasks` JSON을 재구성한 뒤 테이블과 컬럼을 제거한다.
- SQLite 호환을 위해 `batch_alter_table`을 쓴다. ORM은 `alembic check`와 차이가 없어야 한다.

### 함수 (`tasks.py`)
| 대상 | 시그니처 | 책임 |
|---|---|---|
| enum | `TaskStatus`, `ReviewReason`, `Applicability(APPLIES, UNKNOWN, NOT_APPLICABLE)` | 계약 값 |
| `TaskSpec` | frozen(`template_id`, `policy_version`, `applicability`, `due_on: date\|None`) | 생성 입력. 적용 판정은 F-008 소유다 |
| `Actor` | frozen(`subject_id`, `role: str`). `SYSTEM_ACTOR=Actor("system","SYSTEM")` | `role != "SYSTEM"`이면 사람이다 |
| `initial_state` | `(spec) -> (TaskStatus, ReviewReason\|None) \| None` | NOT_APPLICABLE이면 None(생성 안 함). UNKNOWN이면 NEEDS_REVIEW/CONDITION_UNKNOWN(삭제 금지). APPLIES이고 기한이 null이면 NEEDS_REVIEW/DUE_RULE_UNKNOWN. 나머지는 PENDING |
| `is_allowed` | `(frm, to, *, human: bool, hold_from) -> bool` | §2.2 전이표를 구현하는 순수 함수. 규칙은 아래와 같다 |
| `create_tasks` | `(session, *, tenant_id, case_id, specs, now) -> list[TaskInstance]` | 유일 키로 이미 있는 행은 바꾸지 않고 반환한다(중복 0). 입력에 같은 template가 중복되면 ValueError |
| `transition` | `(session, *, tenant_id, task_id, from_status, to_status, actor, now, reason=None, completed_at=None) -> TaskInstance` | tenant 필터로 조회하고 없으면 `TaskNotFound`. 처리 규칙은 아래와 같다 |
| `task_view` | `(task) -> dict` | `{id: template_id, task_id, status, due_on, review_reason, policy_version}` |

`is_allowed` 규칙:
- 사람과 시스템 모두: `PENDING→IN_PROGRESS`, COMPLETED를 뺀 상태 → `NEEDS_REVIEW`·`BLOCKED`, `COMPLETED→NEEDS_REVIEW`
- 시스템만: `IN_PROGRESS→EVIDENCE_FOUND`, `EVIDENCE_FOUND→COMPLETED`
- 사람만: `NEEDS_REVIEW`·`BLOCKED`에서 `hold_from`(없으면 PENDING)으로 복귀. 단 복귀 대상이 COMPLETED이면 거부한다(원칙 7, F-040 소관)

`transition` 처리:
- 현재 상태가 이미 `to_status`이면 감사 없이 그대로 반환한다(재전송).
- 현재 상태가 `from_status`와 다르면 `TransitionConflict`
- `is_allowed`가 거짓이면 `TransitionRejected`
- `due_on`이 null인 상태로 NEEDS_REVIEW를 벗어나려 하면 `TransitionRejected`
- COMPLETED로 가려면 `completed_at`이 있어야 한다.
- 갱신은 `WHERE status=from_status` 조건부 UPDATE로 한다. 0행이면 Conflict
- NEEDS_REVIEW·BLOCKED로 들어갈 때 `hold_from_status`와 `review_reason`(기본 MANUAL)을 설정하고, 벗어날 때 지운다.
- 같은 세션에서 `audit_record`(from·to·policy_version·`target_type="task_instance"`·target_id·actor·actor_role·payload_hash)를 기록한다. payload_hash는 전이 내용의 §1 규칙 hash다.

### 전이 감사 hash
- `TaskTransitionRecord`(Pydantic, `frozen=True`, `extra="forbid"`)를 `tasks.py`에 둔다. 필드는 모두 필수다. null은 값으로 넣고 생략하지 않는다.

| 필드 | 타입 | 값 |
|---|---|---|
| tenant_id | str | task의 tenant_id |
| case_id | str | task의 case_id |
| task_id | str | task의 id |
| template_id | str | task의 template_id |
| policy_version | str | task의 policy_version |
| from_status | TaskStatus | 전이 전 상태 |
| to_status | TaskStatus | 전이 후 상태 |
| review_reason | ReviewReason \| None | NEEDS_REVIEW·BLOCKED로 들어갈 때 설정한 값. 그 외에는 None |
| completed_at | datetime \| None | COMPLETED로 갈 때만 값. 그 외에는 None |
| actor | str | `Actor.subject_id` |
| actor_role | str | `Actor.role` |
| occurred_at | datetime | 주입한 `now`(UTC aware) |

- `payload_hash`는 계약 §1 규칙을 그대로 쓴다: `sha256(json.dumps(record.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()`. 기존 `service.confirm`의 hash 계산과 같은 방식이다.
- hash만 audit에 저장하고 record 원문은 저장하지 않는다. 재전송(no-op)일 때는 record를 만들지 않는다.

### 서비스·API
- `service.confirm`: JSON 대신 `create_tasks`(ON-01~03, APPLIES, due_on=None, `POLICY_VERSION="g1-provisional"`)를 같은 트랜잭션에서 호출한다. 감사는 기존 case 감사 1건만 유지한다(생성은 전이가 아니다).
- `service.view`: `tasks`를 `task_instance`에서 template_id 순으로 읽어 `task_view` 목록으로 만든다.
- `POST /api/cases/{case_id}/tasks/{task_id}/transitions`:
  - 권한: HR만(D2).
  - body는 `TaskTransitionRequest(extra=forbid)`이고 필드는 `from_status`, `to_status`, `reason?`다. actor·역할 필드가 있으면 422다.
  - 범위 밖 case·task는 404다. Conflict·Rejected는 409이고 문구는 고정이다.
  - 응답은 `api_task_view`로 projection한다.

## Steps
1. Codex가 AC별 실패 테스트를 먼저 쓰고(RED) 최소 구현 후 `uv run pytest`와 `apps/frontend`의 `npm run build`를 실행한다.
2. Claude가 `git diff main...HEAD`를 리뷰하고 `ecc:python-reviewer`로 독립 리뷰를 1회 받는다.
3. Claude가 검증 명령을 직접 실행하고 문서를 갱신한다.

## Security and Privacy
- actor는 서버 인증 principal에서만 정한다. body의 actor·role·승인 필드는 422(`extra=forbid`)로 거부한다.
- task 조회는 principal의 `tenant_id`로 먼저 거른다. 범위 밖이면 존재를 드러내지 않고 404로 응답한다.
- 응답은 `api_task_view`·`api_case_view` purpose로 projection한다. 오류 문구는 고정하고 입력을 반사하지 않는다.
- 외부 호출은 없다. 합성 fixture만 쓴다.

## Test Plan
테스트 이름에는 `F_003_AC_0n`을 넣는다. 데이터는 합성 fixture만 쓰고, 시각 `now`는 주입한다.

| AC | 케이스 | 기대 |
|---|---|---|
| AC-01 | 전이표: 6×6×{사람, 시스템} 전체 행렬 | `is_allowed`가 §2.2 표와 일치 |
| AC-01 | API 정상: PENDING→IN_PROGRESS→NEEDS_REVIEW→IN_PROGRESS | 200. 전이마다 audit 1건(from·to·policy_version·actor=`demo-hr`·role HR) |
| AC-01 | 거부: 사람의 EVIDENCE_FOUND·COMPLETED, 잘못된 from, LEADER·BUDDY 토큰, 타 tenant task, body의 actor 필드 | 409 / 409 / 403 / 404 / 422. 상태·audit 불변 |
| AC-01 | 원자성: audit INSERT 실패 주입(`before_cursor_execute`) | 상태 롤백, audit 0 |
| AC-01 | 경쟁: 같은 from으로 두 번 전이 | 두 번째는 재전송이면 200 반환·audit 추가 없음, 다른 to면 409 |
| AC-02 | 생성: APPLIES+null 기한 / UNKNOWN / NOT_APPLICABLE / APPLIES+기한 | NEEDS_REVIEW(DUE) / NEEDS_REVIEW(COND) / 미생성 / PENDING |
| AC-02 | 중복: 같은 specs로 `create_tasks` 2회, 같은 HireConfirmedEvent 재전송 | task 수 불변(3), 중복 0 |
| AC-02 | 불변식: due_on null인 NEEDS_REVIEW를 PENDING으로 복귀 | 409 |
| AC-02 | 유일성: 같은 키 직접 INSERT | IntegrityError |
| AC-02 | migration: 0003 스키마에 JSON tasks 행을 넣고 upgrade head → downgrade 0003 → upgrade head | backfill 값 보존, 왕복 성공, `alembic check` 차이 없음 |
| AC-03 | 기록 | Claude가 `docs/verification.md`에 PASS/FAIL/NOT RUN을 적는다 |

기존 `tests/`는 Scope에 적은 3건 외에는 수정하지 않고 통과해야 한다.

## Failure and Recovery
- 전이 도중 실패하면 상태와 audit를 함께 롤백한다. 클라이언트는 같은 `from_status`·`to_status`로 다시 보낸다. 이미 반영됐으면 200으로 그대로 반환한다.
- 0004는 downgrade로 `tasks` JSON을 재구성해 되돌린다. 코드는 revert로 되돌린다.

## Out of Scope
- Feature Spec과 같다.

## Risks and Open Questions
- R1: 공유 계약·테이블이 바뀐다(`audit_record` 선택 컬럼, `onboarding_case.tasks` 제거, task 보조 필드 2개). Plan 승인을 계약 변경 승인으로 본다.
- R2: 기존 테스트 3건을 수정한다. 1건은 D1에 따른 기대값 변경이고, 2건은 제거된 인자 삭제다.
- R3: 시스템 전용 COMPLETED 경로에는 증거 검증이 없다. F-010이 evidence `VERIFIED` 확인을 추가하기 전에는 호출자가 없다. Spec에 F-010 선행 조건으로 적는다.
- R4: `COMPLETED→NEEDS_REVIEW`에서 `completed_at`은 보존한다. 정정 규칙은 F-040이 정한다.
- Q1: `policy_version="g1-provisional"`은 임시 라벨이다. F-008이 catalog 버전으로 교체한다.
- Q2: LEADER·BUDDY 전이 권한의 업무 근거가 없어 HR만 허용한다(D2).
- Q3: 이관된 legacy 행의 +2일 기한은 보존한다. 재검토는 F-009가 한다.
- 범위 제외: 기한·진행률·overdue 계산(F-009), ON-01~56 catalog(F-008), evidence(F-010), case 상태 전이, audit `action`·`recorded_at` 보강(F-043)

## Approval
- 승인자 / 시각 / 조건: Product Owner / 2026-11-29 16:42 KST / 세션 Plan 승인(ExitPlanMode). 사람 결정 두 가지를 포함한다.
  - D1: 근거 없는 ON-01~03 기한은 `due_on=null`, `NEEDS_REVIEW(DUE_RULE_UNKNOWN)`로 둔다.
  - D2: 사람의 전이 API는 HR만 쓴다.
- 공유 계약 변경(R1)과 기존 테스트 3건 수정(R2)을 함께 승인했다.

## Change Log
- 2026-11-29: Codex 질문(전이 감사 hash 대상)에 답해 Design에 `TaskTransitionRecord` 필드를 명시했다. 계약 §1 hash 규칙을 적용한 세부이며 범위·계약·보안 변경은 아니다.
- 2026-11-29: Codex 질문(기존 migration 테스트 충돌)에 답했다. F-022·F-028 migration 테스트가 자기 revision을 `head`로 가리켜 0004 추가 후 실패했다. 대상 revision을 `0002`·`0003`으로 고정하는 수정 2건을 허용했다. `check`는 head로 옮겨 유지한다. 검증 범위는 줄지 않으며, 승인된 0004·컬럼 제거에 따른 필연적 조정이므로 재승인 대상이 아니다.
- 2026-11-29: Claude 리뷰와 독립 리뷰(ecc:python-reviewer, CRITICAL 0·HIGH 2·MEDIUM 5·LOW 3)를 반영했다.
  - 수정 지시: (a) 보류 상태끼리 전이할 때 기존 `hold_from_status` 보존. (b) `due_on` null 불변식을 "보류 상태 밖으로 나가는 전이 거부"로 넓힘. (c) `hold_from` 7가지 값 전체의 전이 행렬을 독립 리터럴 기대값으로 검증. (d) API 거부 직후 상태 불변 확인. (e) migration downgrade 커서 선수집, null 기한 행·task 0개 case 검증.
  - 계약 정정: 사람의 `EVIDENCE_FOUND` 복귀 허용을 계약 문구에 명시(M2). COMPLETED 정정 task가 갇히는 문제를 Spec Q4에 기록(M3).
  - 수용(변경 없음): M1 재전송 판정은 상태·audit를 바꾸지 않는 no-op이라 그대로 둔다. L1(사람이 시스템 사유 지정), L2(role 문자열로 시스템 판정), L3(`create_tasks` 동시 호출 경쟁, 현재는 `confirm`의 event 유일성으로 차단)는 PR 남은 문제에 적는다.

## Implementation Log
Codex가 작성한다: 변경 파일, 실행 명령과 PASS/FAIL, 질문, 모델 전환 기록.

### 2026-11-29 Codex
- 변경 파일: `tests/tasks/test_task_engine.py` (AC-01 전이 행렬과 AC-02 초기 상태의 RED 테스트 초안), 이 Implementation Log.
- 실행: `uv run pytest tests/tasks/test_task_engine.py -q` — FAIL (예상된 RED: `hr_ops.tasks` 모듈이 아직 없음).
- 질문 / 중단: `transition`의 `payload_hash`는 “전이 내용의 §1 규칙 hash”라고 되어 있으나, §1은 검증된 Pydantic 모델의 `model_dump(mode="json")`를 해시하도록 정하고 있고 Plan은 해시 대상 모델과 필드(예: tenant/case/task ID, actor, reason, completed_at, now 포함 여부)를 지정하지 않는다. 감사 해시 계약을 추측할 수 없으므로 모델과 정확한 필드·기본값을 명시해 달라. 구현과 나머지 AC 테스트는 보류한다.
- 전체 `uv run pytest` 및 프론트엔드 `npm run build`: NOT RUN (구현 전 중단).

### 2026-11-29 Codex — 재개 및 중단
- 전이 감사 hash 계약 보충을 확인하고 구현했다. 변경 파일: `apps/backend/hr_ops/tasks.py`, `persistence.py`, `service.py`, `api.py`, `migrations/versions/0004_task_instance.py`, `apps/frontend/src/main.tsx`, `tests/tasks/test_task_engine.py`, `test_task_api.py`, `test_task_migration.py`, 허용된 세 기존 테스트(`tests/test_handoff.py`, `tests/outbox/test_outbox_worker.py`, `tests/outbox/test_outbox_postgres.py`).
- `uv run pytest tests/tasks -q` — PASS (4 passed; 이후 엔진 경계 테스트 추가).
- `uv run pytest` — FAIL (211 passed, 3 failed, 1 skipped). 기존 `tests/auth/test_rbac_isolation.py::test_F_022_AC_01_migration_backfill_and_roundtrip`은 `head`에 삭제된 `onboarding_case.tasks` 컬럼이 있다고 가정한다. `tests/outbox/test_outbox_worker.py::test_F_028_AC_02_migration_backfill_roundtrip_and_metadata`의 두 parameter는 `head` revision이 `0003`이라고 가정한다. 승인된 0004 및 컬럼 제거와 양립하지 않는다.
- `apps/frontend`의 `npm run build` — PASS.
- 질문 / 중단: 위 기존 마이그레이션 테스트의 기대값과 대상 revision을 0004에 맞게 조정해야 하지만 Plan은 명시된 세 줄 이외 기존 테스트 수정을 금지하고 기존 테스트 전체 통과를 요구한다. 해당 테스트 수정 범위와 검증 방법을 Plan에서 명시해 달라. 기존 테스트를 임의로 변경하거나 약화하지 않았다. 전체 PASS 전이므로 구현 완료가 아니다.

### 2026-11-29 Codex — migration 테스트 조정 및 검증
- 변경 파일: `tests/auth/test_rbac_isolation.py`의 F-022 migration 테스트는 첫 upgrade 대상을 0002로 고정했다. `tests/outbox/test_outbox_worker.py`의 F-028 migration 테스트는 반복 upgrade 대상을 0003으로 고정하고 `alembic check`를 최종 head upgrade 뒤로 옮겼다. 기존 assertion은 유지했다.
- `uv run pytest` — PASS: 214 passed, 1 skipped, 2 warnings. PostgreSQL outbox 테스트는 skip되었다.
- `apps/frontend`에서 `npm run build` — PASS.
- 남은 질문: 없음. Claude의 독립 리뷰·검증 및 문서 갱신과 사람의 최종 수용은 별도 단계다.

### 2026-11-29 Codex — 1차 리뷰 수정
- 변경 파일: `apps/backend/hr_ops/tasks.py`, `migrations/versions/0004_task_instance.py`, `tests/tasks/test_task_engine.py`, `tests/tasks/test_task_api.py`, `tests/tasks/test_task_migration.py`. 보류 상태 간 원래 복귀 상태를 유지하고, 기한이 null이면 보류 밖 전이를 거부한다. 전이 행렬·보류 연쇄·API 거부 직후 상태·null 기한 및 빈 case의 migration 왕복을 검증하고 downgrade case ID를 먼저 수집한다.
- `uv run pytest tests/tasks/test_task_engine.py -q` — FAIL (예상된 RED: 보류 연쇄가 원래 복귀 상태를 보존하지 못함).
- `uv run pytest tests/tasks -q` — PASS (7 passed).
- 최종 `uv run pytest` — PASS (215 passed, 1 skipped, 2 warnings). PostgreSQL outbox 테스트는 skip되었다.
- 남은 질문: 없음. 프론트엔드 변경이 없는 이번 리뷰 수정에서 빌드는 재실행하지 않았다.
