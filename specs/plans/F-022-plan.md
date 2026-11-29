# F-022 Plan · 인증·RBAC 및 tenant/case 격리
상태: Approved

## Metadata
- Feature ID: F-022
- GitHub Issue: #36
- Feature Spec: ../features/F-022-auth-rbac-isolation.md
- Branch: feat/F-022-auth-rbac-isolation

## Goal
서버 principal(`subject_id`, `role`, `tenant_id`)로만 권한을 정하고, case 조회를 tenant·역할·배정 조건의 SQL로 제한한다.

## References
- `apps/backend/hr_ops/api.py`(`hr_actor`, 엔드포인트 4개), `service.py`(`confirm`, `view`), `persistence.py`, `worker.py`(`tick`, 변경 없음)
- `migrations/versions/0001_handoff.py`, `migrations/env.py`
- `specs/contracts/domain-contracts.md` §1, §2.7, §4
- 기존 테스트: `tests/test_handoff.py`(fixture `client`·`payload`, `count()`), `tests/contracts/test_migration_heads.py`, `tests/scaffold/test_startup.py`(subprocess alembic 패턴)

## Dependencies
- F-001(#34), F-020(#33) Done

## Scope
Claude(문서):
- 이 Plan, Feature Spec, `specs/contracts/domain-contracts.md`
- `README.md`, `docs/scaffold-assessment.md`, `docs/implementation-status.md`, `docs/verification.md`, `docs/traceability-matrix.md`

Codex(코드·테스트):
- 신규 `apps/backend/hr_ops/auth.py`
- 수정 `apps/backend/hr_ops/api.py`, `service.py`, `persistence.py`
- 신규 `migrations/versions/0002_tenant_rbac.py`
- 신규 `tests/auth/test_rbac_isolation.py`(`tests/auth/__init__.py`는 필요할 때만)

수정 금지: `compose.yaml`, Dockerfile, `.github/`, `apps/frontend/`, `contracts.py`, `worker.py`, 기존 테스트 파일.

## Design
| 대상 | 시그니처 | 책임 |
|---|---|---|
| `auth.Role` | `StrEnum`: `HR`, `LEADER`, `BUDDY` | 역할 값 |
| `auth.Principal` | frozen dataclass(`subject_id`, `role`, `tenant_id`) | 서버가 정한 요청 주체. 토큰은 담지 않는다 |
| `auth.DEFAULT_TENANT` | `"tenant-demo"` | 하위 호환 principal과 0002 backfill 값 |
| `auth.load_principals` | `(env: Mapping[str, str]) -> dict[str, Principal]`(토큰 → principal) | `DEMO_PRINCIPALS`(JSON 배열: `token`, `subject_id`, `role`, `tenant_id`)를 읽는다. 없으면 `DEMO_HR_TOKEN`이 있을 때 `HR`/`demo-hr`/`DEFAULT_TENANT` 하나를 만든다. 둘 다 없으면 빈 dict(모든 요청 403). 형식 오류·알 수 없는 역할·빈 토큰·중복 토큰·ID 형식(`^[A-Za-z0-9-]{1,80}$`) 위반이면 `ValueError("invalid DEMO_PRINCIPALS")`. 메시지에 값을 넣지 않는다 |
| `auth.authenticate` | `(authorization: str \| None, principals) -> Principal` | `Bearer <token>`을 모든 등록 토큰과 `secrets.compare_digest`로 비교한다. 실패하면 `HTTPException(403, "authorization required")` |
| `auth.require_role` | `(*roles: Role) -> Callable` FastAPI dependency | 인증 후 역할이 없으면 `HTTPException(403, "role not permitted")`. DB에 접근하지 않는다 |
| `api.create_app` | 시그니처 유지 | lifespan 이전(앱 생성 시) `load_principals(os.environ)`. 승인·tick은 `require_role(HR)`, case 조회는 모든 역할. `hr_actor` 제거. body·query·다른 헤더는 권한 판단에 쓰지 않는다 |
| `service.confirm` | `(factory, event, principal) -> dict` | 기존 로직 유지. 새 행에 `principal.tenant_id`를 저장하고 audit에 `actor=subject_id`, `actor_role`. `case_access`에 `leader_id`→LEADER, `buddy_id`(있을 때)→BUDDY를 같은 트랜잭션으로 만든다. 기존 `event_id`가 다른 tenant이면 hash가 같아도 `Conflict`. IntegrityError 재시도 경로에도 같은 tenant 조건을 적용한다 |
| `service.scoped_cases` | `(principal) -> Select[OnboardingCase]` | HR: `tenant_id == principal.tenant_id`. LEADER·BUDDY: 같은 tenant이고 `case_access`(subject_id, role)와 join. 단건 조회는 이 select에 `id` 조건을 더한다 |
| `persistence` | 모델 | `HandoffEvent`·`OnboardingCase`·`Outbox`·`AuditRecord`에 `tenant_id` String(80) NOT NULL. `AuditRecord.actor_role` String(20) NOT NULL. 신규 `CaseAccess`(`case_access`: `id`, `tenant_id`, `case_id` FK, `subject_id` String(80), `role` String(20), `(case_id, subject_id, role)` 유일) |
| `0002_tenant_rbac.py` | `revision="0002"`, `down_revision="0001"` | 위 컬럼 추가(`batch_alter_table`), 기존 행은 `tenant-demo`·`HR`로 채운 뒤 NOT NULL. `case_access` 생성. downgrade는 역순 제거. `mock_receipt`는 `outbox_id`로 종속되어 변경하지 않는다 |

오류 문구는 고정이다. 404는 기존 `"case not found"`를 유지한다.

## Test Plan
principal은 테스트 안에서 `DEMO_PRINCIPALS`로 정의한다. tenant `tenant-a`·`tenant-b`, HR A·HR B, fixture의 `leader_id`와 같은 LEADER, 다른 LEADER, BUDDY(fixture에 `buddy_id`를 넣은 변형). 테스트 이름에 `F_022_AC_01`·`F_022_AC_02`를 넣는다.

| AC | 케이스 | 입력(합성) | 기대 | 검증 방법 |
|---|---|---|---|---|
| AC-01 | 거부: 다른 tenant 단건 | HR B가 HR A의 case id로 `GET /api/cases/{id}` | 404, 본문에 A case id·candidate_id 없음 | integration |
| AC-01 | 거부: 다른 tenant 목록 | HR B `GET /api/cases` | 200, `[]` | integration |
| AC-01 | 거부: 배정 밖 | 다른 LEADER 단건·목록 | 404 / `[]` | integration |
| AC-01 | 거부: 역할 부족 | LEADER·BUDDY의 승인·tick | 403, SQL 실행 0건(engine `before_cursor_execute` 카운트), case 0건 | integration |
| AC-01 | 거부: 인증 없음·틀린 토큰 | 헤더 없음, `Bearer wrong` | 403, SQL 0건 | integration |
| AC-01 | 정상: 배정 | fixture의 LEADER, BUDDY(buddy_id 있는 변형) | 단건 200, 목록에 그 case만 | integration |
| AC-01 | 정상: buddy 없음 | `buddy_id=null` | `case_access`에 BUDDY 행 없음, BUDDY 목록 `[]` | integration |
| AC-01 | 중복: 다른 tenant 재전송 | HR B가 HR A와 같은 payload | 409, 본문에 A case id 없음, 각 테이블 건수 불변 | integration |
| AC-01 | 중복: 같은 tenant 재전송 | HR A 재전송 | 200, 같은 case id, `case_access` 건수 불변 | integration |
| AC-01 | 실패: 설정 오류 | `DEMO_PRINCIPALS`에 잘못된 JSON·알 수 없는 역할·중복 토큰 | `create_app` 또는 `load_principals`가 실패, 메시지에 토큰 문자열 없음 | unit |
| AC-01 | 정상: migration | 임시 SQLite에 0001 적용, 0001 스키마로 행 삽입, `upgrade head` | 기존 행 `tenant_id='tenant-demo'`, `actor_role='HR'`. `downgrade 0001` 후 다시 `upgrade head` 성공 | subprocess(alembic) |
| AC-02 | 거부: body 자체 선언 | LEADER 토큰 + body에 `hr_approved: true` 또는 `actor: "hr"` | 403 또는 422, case 0건 | integration |
| AC-02 | 거부: 헤더·query 주장 | LEADER 토큰 + `X-Role: HR`, `?role=HR` | 403, case 0건 | integration |
| AC-02 | 정상: audit | HR A 승인 | audit `actor`=HR A subject_id, `actor_role="HR"`, case·event·outbox·audit `tenant_id="tenant-a"` | integration |

기존 `tests/test_handoff.py`·`tests/contracts/`·`tests/scaffold/`는 수정 없이 통과해야 한다.

## Steps
1. Codex가 실패하는 테스트를 먼저 쓰고 구현한 뒤 `uv run pytest`를 실행한다.
2. Claude가 리뷰하고 독립 리뷰(`ecc:security-reviewer`)를 1회 받는다.
3. Claude가 문서를 갱신하고 수동 재현 결과를 기록한다.

## Security and Privacy
- 합성 principal·토큰만 쓴다. 테스트 토큰은 `synthetic-` 접두사로 한다.
- 오류 응답·시작 실패 메시지에 토큰, 다른 tenant의 id·candidate_id를 넣지 않는다.
- 권한 판단은 서버 principal만 쓴다.

## Failure and Recovery
- 0002 downgrade로 스키마를 되돌릴 수 있다. 코드 변경은 revert로 되돌린다.
- 하위 호환 principal 덕분에 compose·frontend는 바뀌지 않는다.

## Out of Scope
- Feature Spec과 같다.

## Risks and Open Questions
- R1: 공유 계약에 `case_access`·`actor_role`을 추가한다. Plan 승인을 계약 변경 승인으로 본다.
- R2: 0002가 공통 테이블을 바꾼다. F-028(0003)·F-003(0004)는 이 PR 머지 후 `down_revision`을 맞춘다.
- R3: tick은 모든 tenant의 outbox를 처리한다. 결과는 건수뿐이라 유출은 없다. tenant별 처리는 F-028에서 검토한다.
- Q1~Q3: Feature Spec 참조.

## Approval
- 승인자 / 시각 / 조건: Product Owner / 2026-11-29 KST / 세션 Plan 승인. 조건 없음. 공유 계약 변경(R1) 포함. PostgreSQL 검증은 Docker 미기동 시 NOT RUN.

## Change Log
- 2026-11-29: 독립 리뷰(ecc:security-reviewer, CRITICAL 0·HIGH 2)를 반영했다.
  - 빈 `DEMO_PRINCIPALS` 배열을 설정 오류로 본다. Design의 "형식 오류" 범위 안이다.
  - 테스트를 보강했다: 조회 경로 SQL 0건, 역할 주장 뒤 case 0건·조회 범위 불변, 재전송·candidate 충돌 건수 불변, migration 후 유일 제약 유지.
  - HIGH 1(candidate·employee 전역 유일로 인한 존재 노출·선점)은 계약 변경이 필요하므로 Q2로 수용하고 PR 남은 문제에 적는다.
  - tick의 tenant 비구분은 R3 그대로 둔다. 범위·계약 변경은 없다.

## Implementation Log

- 구현 상태: implemented (Codex 범위). Claude 문서 갱신 및 독립 리뷰는 미수행.
- 변경 파일: `apps/backend/hr_ops/auth.py`, `api.py`, `service.py`, `persistence.py`, `migrations/versions/0002_tenant_rbac.py`, `tests/auth/test_rbac_isolation.py`, 이 Implementation Log.
- TDD: `uv run pytest tests/auth/test_rbac_isolation.py -q` 초기 실행 FAIL (3 failed, 1 passed: 신규 인증 미구현); 구현 후 PASS (4 passed). 이후 migration·buddy 경계 추가.
- 최종 검증: `uv run pytest` PASS (156 passed, 경고 2건). SQLite 0001 데이터 backfill 및 downgrade/upgrade 포함.
- PostgreSQL 검증: NOT RUN (Docker 환경 확인 및 실행하지 않음). 프론트엔드 build: N/A (프론트엔드 변경 없음). 수동 curl: NOT RUN (Claude 검증 단계).
- 남은 질문: 없음. Feature Spec Q1~Q3는 기존 Open Questions로 유지.
- 리뷰 반영: `auth.py`의 빈 `DEMO_PRINCIPALS` 거부 및 문자열 스타일, `service.py` import 간격을 수정하고 `tests/auth/test_rbac_isolation.py`에 인증 없는 조회, 자체 선언 및 역할 주장, 재전송·candidate 충돌의 건수 불변, buddy 재전송, migration 유일 제약 검증을 추가했다. 기존 테스트는 삭제하거나 약화하지 않았다.
- 리뷰 반영 TDD: `uv run pytest tests/auth/test_rbac_isolation.py -q` FAIL (빈 배열 거부 미구현 1건, 5 passed); 수정 후 `uv run pytest` PASS (156 passed, 경고 2건).
- 남은 질문: 없음. PostgreSQL 및 수동 curl 검증 상태는 위 기록과 동일하게 NOT RUN.
