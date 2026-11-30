# F-023 Plan · Source Event·ID 정규화
상태: Implemented
파일 이름: `specs/plans/F-023-plan.md`. 작성 규칙은 `docs/development-workflow.md`의 One Plan·Six Steps를 따른다. 구현 코드는 쓰지 않는다(시그니처와 책임만).

## Metadata
- Feature ID: F-023
- GitHub Issue: #38
- Feature Spec: ../features/F-023-source-event-normalization.md
- Branch: feat/F-023-source-event-normalization

## Goal
adapter(F-024)가 채널 관측을 `normalize_observation`에 넘기면 다음이 이루어진다.
- 원천이 `source_event`로 보존된다.
- source 지원자 ID는 canonical 지원자 ID로, 관측은 canonical 사건으로 결정론적으로 매핑된다.
- 재수집은 행을 추가하지 않는다.
- 명시 링크가 있는 다른 채널 관측은 하나로 묶이고, 링크 없는 의심 중복은 `NEEDS_REVIEW`로 남는다.

## References
- Spec: `specs/features/F-023-source-event-normalization.md`
- 계약: `specs/contracts/domain-contracts.md` §1(ID·timestamp·payload hash), §2.9(source event), §4(0009)
- 근거: `docs/source-register.md` DP-01, DP-02. legacy `LF-001-AC2`

## Dependencies
- F-002(#37) CLOSED(2026-11-30 조회).
- 현재 migration head는 `0005`(F-002)다. 0006~0008은 배정만 되어 있고 아직 없다.

## Scope
Claude(문서):
- 이 Plan과 Feature Spec
- `specs/contracts/domain-contracts.md`
- `docs/verification.md`, `docs/implementation-status.md`, `docs/traceability-matrix.md`

Codex(코드·테스트):
- 신규:
  - `apps/backend/hr_ops/source_events.py`
  - `migrations/versions/0009_source_event.py`(`revision="0009"`, `down_revision="0005"`)
  - `tests/source_events/test_source_event_normalization.py`
  - `tests/source_events/test_source_event_migration.py`
- 수정: `apps/backend/hr_ops/persistence.py`. 모델 4개만 추가한다.
- 수정 금지:
  - `api.py`, `contracts.py`, `auth.py`, `worker.py`, `tasks.py`, `data_policy.py`, `service.py`, `datapack.py`
  - `policies/`, `workflows/`, `scripts/`, `compose.yaml`, `.github/`, 기존 테스트
  - 실제 데이터팩 폴더 `FF_HR*`. 읽기도 금지한다.

## Design
### 입력 계약 `SourceObservation`
Pydantic 모델이고 `extra="forbid"`, frozen이다.
| 필드 | 타입 | 규칙 |
|---|---|---|
| schema_version | Literal["1"] | |
| source_system | `SourceSystem`(StrEnum) | `ATS`, `NOTION`, `MAIL`, `MOCK` |
| source_event_id | str | `^[A-Za-z0-9-]{1,80}$` |
| event_type | `SourceEventType`(StrEnum) | `APPLICATION_SUBMITTED`, `FINAL_RESULT_NOTIFIED`, `OFFER_REPLY_RECEIVED`. 입사확정에 해당하는 값은 두지 않는다(원칙 2) |
| subject_source_id | str | ID 패턴. 해당 채널 안의 지원자 ID |
| channel_ref | str \| None | ID 패턴. 지원 경로(예: `PORTAL-A`) |
| occurred_at | AwareDatetime \| None | 실제 사건 시각. 모르면 null |
| observed_at | AwareDatetime | 시스템이 발견한 시각 |
| source_ref | str | ID 패턴. 원문 위치를 가리키는 불투명 참조 |
| subject_links | tuple[SourceKey, ...] | 최대 10개, 기본 빈 값. 다른 채널의 지원자 ID다 |
| same_as | tuple[SourceKey, ...] | 최대 10개, 기본 빈 값. 다른 채널의 같은 사건 ID다 |

- `SourceKey`(frozen, `extra="forbid"`)는 `source_system`과 `source_id`(ID 패턴)로 이루어진다.
- 검증 규칙(model_validator):
  - 링크의 `source_system`이 관측의 `source_system`과 같으면 거부한다.
  - 한 목록 안의 중복 키를 거부한다.
- `payload_hash`는 `domain-contracts.md` §1 규칙을 따른다. `model_dump(mode="json", exclude={"observed_at"})` + `sort_keys=True` + sha256이다. `observed_at`은 수집 시각이고 사건 내용이 아니라서 hash에서 뺀다. 재수집 때 발견 시각만 다르면 duplicate이고, 저장된 `observed_at`은 처음 발견한 시각으로 남는다(원칙 7).
- 거부는 `ValidationError`다. 호출자에게 값·필드명을 반사하는 메시지를 만들지 않는다.

### 상태와 사유
- `CanonicalEventStatus`: `NORMALIZED`, `NEEDS_REVIEW`
- `ReviewReason`: `IDENTITY_CONFLICT`, `POSSIBLE_DUPLICATE`, `LINK_MISMATCH`
- 둘 다 StrEnum이다.
- `NEEDS_REVIEW`이면 사유가 반드시 있고, `NORMALIZED`이면 사유는 null이다.
- 사유가 여러 개 해당하면 `IDENTITY_CONFLICT` > `LINK_MISMATCH` > `POSSIBLE_DUPLICATE` 순으로 하나만 기록한다.
- 생성 후 상태 변경은 이번 범위 밖이다(Spec Q4).

### 데이터 (0009)
| 테이블 | 컬럼 | 타입 | null | 비고 |
|---|---|---|---|---|
| source_identity | id | String(36) PK | N | |
| | tenant_id | String(80) | N | |
| | source_system | String(20) | N | |
| | source_id | String(80) | N | |
| | canonical_id | String(36) | N | canonical 지원자 UUID |
| | created_at | DateTime(tz) | N | |
| canonical_event | id | String(36) PK | N | |
| | tenant_id | String(80) | N | |
| | canonical_subject_id | String(36) | N | |
| | event_type | String(40) | N | |
| | occurred_on | Date | Y | `occurred_at`의 Asia/Seoul 날짜 |
| | status | String(20) | N | |
| | review_reason | String(40) | Y | |
| | created_at | DateTime(tz) | N | |
| source_event | id | String(36) PK | N | |
| | tenant_id | String(80) | N | |
| | source_system | String(20) | N | |
| | source_event_id | String(80) | N | |
| | event_type | String(40) | N | |
| | subject_source_id | String(80) | N | |
| | channel_ref | String(80) | Y | |
| | occurred_at | DateTime(tz) | Y | |
| | observed_at | DateTime(tz) | N | |
| | source_ref | String(80) | N | |
| | payload_hash | String(64) | N | |
| | canonical_event_id | FK canonical_event.id | N | |
| | recorded_at | DateTime(tz) | N | |
| source_event_alias | id | String(36) PK | N | |
| | tenant_id | String(80) | N | |
| | source_system | String(20) | N | |
| | source_event_id | String(80) | N | `same_as`로 예고된 키 |
| | canonical_event_id | FK canonical_event.id | N | |

제약:
- `source_identity`: unique `(tenant_id, source_system, source_id)`(`uq_source_identity_key`). index `(tenant_id, canonical_id)`
- `source_event`: unique `(tenant_id, source_system, source_event_id)`(`uq_source_event_key`)
- `source_event_alias`: unique `(tenant_id, source_system, source_event_id)`(`uq_source_event_alias_key`)
- `canonical_event`: index `(tenant_id, canonical_subject_id, event_type, occurred_on)`(의심 중복 조회용)
- downgrade는 네 테이블을 FK 역순으로 지운다.

### 함수 (`apps/backend/hr_ops/source_events.py`)
| 시그니처 | 책임 |
|---|---|
| `normalize_observation(session: Session, tenant_id: str, observation: SourceObservation) -> NormalizationResult` | 아래 1~4를 한 트랜잭션에서 수행하고 commit한다. 예외가 나면 rollback한다. `IntegrityError`(동시 재수집)가 나면 rollback 후 1단계만 다시 판정한다. 그래도 기존 행이 없으면 예외를 그대로 올린다 |
| `_find_existing(session, tenant_id, observation, payload_hash) -> NormalizationResult \| None` | 1. `source_event`를 키로 조회한다. 같은 hash면 기존 결과를 `duplicate=True`로 반환한다. 다른 hash면 `SourceEventConflict`를 낸다. 쓰기는 하지 않는다 |
| `_resolve_subject(session, tenant_id, observation) -> tuple[str, bool]` | 2. 자기 키(`source_system`, `subject_source_id`)와 `subject_links`의 기존 매핑을 조회한다. 서로 다른 canonical_id가 0개면 새 UUID를 만들고 모든 키를 매핑한다. 1개면 그 ID를 쓰고 매핑이 없는 키를 추가한다. 2개 이상이면 자기 키의 매핑(없으면 새 UUID를 만들어 자기 키만 매핑)을 쓰고 링크 키는 매핑하지 않는다. 반환값은 `(canonical_subject_id, identity_conflict)`이다 |
| `_resolve_event(session, tenant_id, observation, canonical_subject_id, identity_conflict) -> CanonicalEvent` | 0. `identity_conflict`이면 3·4단계와 alias 기록을 하지 않는다. 기존 사건에 합류하지 않고, 기존 사건·alias를 바꾸지 않는다. 새 canonical_event를 `NEEDS_REVIEW(IDENTITY_CONFLICT)`로 만든다. 3. 후보를 모은다. 후보는 자기 키의 `source_event_alias`가 가리키는 canonical_event와 `same_as` 키의 기존 `source_event`·alias가 가리키는 canonical_event다. 후보가 하나이고 그 canonical_subject_id·event_type이 같으면 합류한다. 다르거나 후보가 둘 이상이면 새 canonical_event를 `NEEDS_REVIEW(LINK_MISMATCH)`로 만든다. 4. 후보가 없으면 같은 (tenant, canonical_subject_id, event_type, occurred_on)의 canonical_event 중 다른 `source_system`의 source_event가 붙은 것이 있는지 본다. 있으면 새 `NEEDS_REVIEW(POSSIBLE_DUPLICATE)`, 없으면 새 `NORMALIZED`다. occurred_on이 null이면 4단계 검사를 하지 않는다. 끝으로 아직 `source_event`도 alias도 없는 `same_as` 키를 이 canonical_event로 alias에 기록한다 |
| `NormalizationResult`(Pydantic, frozen, `extra="forbid"`) | `source_event_id`(내부 PK), `canonical_event_id`, `canonical_subject_id`, `status`, `review_reason`, `duplicate` |
| `SourceEventConflict(Exception)` | 고정 메시지 `SOURCE_EVENT_CONFLICT` |

- 모든 쿼리는 `tenant_id` 조건을 포함한다.
- 이 모듈은 ID·값을 로그에 남기지 않는다.
- `onboarding_case`·`outbox`·`handoff_event`에 쓰지 않는다.
- HTTP API·CLI는 만들지 않는다.

## Steps
1. 아래 Test Plan의 테스트를 먼저 실패 상태로 작성한다(RED).
2. `persistence.py`에 모델 4개를 추가하고 migration `0009`를 작성한다.
3. `source_events.py`를 구현해 테스트를 통과시킨다(GREEN). 그다음 정리한다.
4. `uv run pytest`, `uv run ruff check .`, 임시 SQLite에서 `alembic upgrade head` + `alembic check`를 실행하고 Implementation Log에 적는다.

## Security and Privacy
- allowlist: `extra="forbid"`라서 금지 키(`salary`, `name`, `personal_email`, `interview_score` 등)와 미지 키를 거부한다. 원문·자유 텍스트 필드는 없다. ID 필드는 불투명 ID 패턴만 허용한다.
- 격리: `tenant_id`는 호출자(서버 측 adapter)가 넘긴다. 모든 조회·유일성 키에 포함한다. 다른 tenant의 같은 source ID는 별도 canonical이다.
- 원칙 2: 어떤 event_type도 case·outbox·HireConfirmedEvent를 만들지 않는다.
- 감사: `audit_record`는 `case_id`가 필수라서 쓰지 않는다. `source_event`의 `recorded_at`·`payload_hash`가 수집 기록이다. 통합은 F-043이 한다.
- 외부 전송 없음.

## Test Plan
fixture는 모두 합성 ID다(예: `ATS-APP-001`, `NTN-PAGE-001`). 테스트 이름에 AC ID를 넣는다.
| AC | 케이스 | 입력(합성) | 기대 | 검증 방법 |
|---|---|---|---|---|
| F-023-AC-01 | 재수집 | 같은 ATS 관측 2회 | 두 번째 duplicate=True, 같은 ID 반환, 4개 테이블 행 수 변화 0 | integration(SQLite) |
| F-023-AC-01 | 늦은 재수집 | 같은 관측, `observed_at`만 나중 | duplicate=True, 행 변화 0, 저장된 observed_at은 처음 값 | integration |
| F-023-AC-01 | 링크 병합 정순 | ATS 관측 → `subject_links`·`same_as`로 ATS를 가리키는 Notion 관측 | canonical 지원자 1개, canonical_event 1개, source_event 2개, 둘 다 NORMALIZED | integration |
| F-023-AC-01 | 링크 병합 역순 | Notion(링크 포함) 먼저 → ATS 관측 | 위와 같음(alias 경유) | integration |
| F-023-AC-01 | 내용 충돌 | 같은 키, 다른 occurred_at | SourceEventConflict, 행·값 변화 0 | integration |
| F-023-AC-01 | 신원 충돌 | ATS-A·NOTION-B가 각각 다른 canonical인 상태에서, MAIL 관측이 둘 다 링크 | IDENTITY_CONFLICT, 기존 매핑 불변, 링크 키 매핑 추가 0 | integration |
| F-023-AC-01 | 신원 충돌 + same_as | 위 신원 충돌 관측이 `same_as`로 A의 기존 NORMALIZED 사건을 가리킴 | 기존 사건 상태·alias 불변, 새 canonical_event NEEDS_REVIEW(IDENTITY_CONFLICT) | integration |
| F-023-AC-01 | 링크 불일치 | `same_as`가 다른 event_type의 사건을 가리킴 | 새 canonical_event NEEDS_REVIEW(LINK_MISMATCH) | integration |
| F-023-AC-01 | 의심 중복 | 같은 canonical 지원자, 같은 타입·날짜, 다른 채널, `same_as` 없음 | 새 canonical_event NEEDS_REVIEW(POSSIBLE_DUPLICATE), 병합 0 | integration |
| F-023-AC-01 | 같은 채널 별개 사건 | 같은 ATS, 다른 source_event_id, 같은 타입·날짜 | 별개 NORMALIZED 2건 | integration |
| F-023-AC-02 | 포털 관측 | NOTION, `channel_ref=PORTAL-A`, ATS 링크 없음 | NORMALIZED, review_reason null, source_system·source_ref·occurred_at·observed_at 보존 | integration |
| F-023-AC-02 | 최종합격 통보 | FINAL_RESULT_NOTIFIED | onboarding_case·outbox·handoff_event 0건 | integration |
| F-023-AC-03 | 계약 위반 | extra 키, `salary`·`name`, naive datetime, 잘못된 ID, `HIRE_CONFIRMED` 타입, 같은 채널 링크, 링크 11개, 목록 내 중복 | ValidationError, 합성 marker 값이 메시지·로그에 없음, 저장 0 | unit + caplog |
| F-023-AC-03 | tenant 격리 | 두 tenant에 같은 키 | canonical 서로 다름, 한쪽 재수집이 다른 쪽에 영향 없음 | integration |
| F-023-AC-03 | 저장 실패 | flush 중 예외 주입(monkeypatch) | rollback, 4개 테이블 행 0 | integration |
| F-023-AC-03 | 동시 재수집 | 첫 insert가 IntegrityError가 되도록 같은 키를 다른 세션에 선커밋 | duplicate 또는 SourceEventConflict, 행 중복 0 | integration |
| F-023-AC-03 | migration | 임시 SQLite에서 upgrade head → downgrade 0005 → upgrade | 테이블·제약 생성·삭제, `alembic check` 차이 없음, head 1개(기존 `test_migration_heads.py`) | integration |

## Failure and Recovery
- 한 관측은 all-or-nothing이다. 실패하면 rollback되고, 같은 관측을 다시 보내면 처음부터 판정한다(idempotent).
- 내용 충돌은 상태를 바꾸지 않는다. 원천 정정 절차는 범위 밖이다.
- `NEEDS_REVIEW` 사건은 후속 소비자(F-004, F-010)가 제외하거나 검토 대상으로 표시한다. 해소는 후속 Issue다.

## Out of Scope
- mock adapter·fixture 세트(F-024), 실제 연동(F-025, F-026), 채용 case(F-004), evidence(F-010), HTTP API, UI, NEEDS_REVIEW 해소, 데이터 분류 추가(Spec Q3), 통합 audit(F-043)
- PostgreSQL 동시성 실측(SQLite만 검증하고 NOT RUN으로 기록한다)

## Risks and Open Questions
- Spec Q1~Q4를 따른다.
- 0006~0008을 쓰는 Feature가 먼저 머지되면 `down_revision`을 현재 head로 고친다(`domain-contracts.md` §4).
- canonical 지원자는 별도 테이블 없이 `source_identity.canonical_id`로만 존재한다. F-004가 채용 case와 연결할 때 필요하면 테이블을 추가한다.

## Approval
- 승인자: 저장소 소유자(사용자) / 2026-11-30 KST / 조건:
  - 신원은 명시 링크(`subject_links`)로만 병합하고, 링크 충돌은 IDENTITY_CONFLICT로 둔다.
  - 사건은 `same_as`로 병합하고, 링크 없는 다른 채널의 같은 (지원자, 타입, 날짜)는 POSSIBLE_DUPLICATE로 둔다.
  - 같은 source event ID에 다른 내용이 오면 거부하고 변경하지 않는다.
  - 진입점은 서비스 함수만 둔다(API·CLI 없음).

## Change Log
- 2026-11-30: 최초 작성·승인.
- 2026-11-30: Codex 질문에 답했다(Claude). 신원 충돌 관측이 `same_as`로 기존 사건에 합류할 수 있는 경우를 정했다. 이때 합류하지 않고 새 `NEEDS_REVIEW(IDENTITY_CONFLICT)` 사건을 만든다. alias도 기록하지 않는다. 승인 조건 D1("충돌 시 병합하지 않음")과 "생성 후 상태 불변"을 따른 명확화라 범위는 바뀌지 않는다. Test Plan에 해당 케이스를 추가했다.
- 2026-11-30: 리뷰 반영(Claude). `payload_hash`에 `observed_at`이 포함되어 있었다. 이 때문에 나중에 재수집하면 발견 시각만 달라도 충돌로 거부되어 AC-01에 어긋났다. hash에서 `observed_at`을 빼고 처음 발견 시각을 보존하도록 했다. AC를 충족하기 위한 수정이라 범위는 바뀌지 않는다. Plan Verification의 `uv run ruff check .`는 ruff가 프로젝트 의존성에 없으므로 N/A로 둔다. 저장소 검증 명령은 `uv run pytest`다.

## Implementation Log

### 2026-11-30 구현 착수 검토 (Codex)
- 변경 파일: 이 Implementation Log만 수정. 기능 코드·테스트는 작성하지 않음.
- 질문: 기존 canonical 사건에 합류할 수 있는 관측에서 `identity_conflict=True`이면 어떻게 처리해야 하는가? 예를 들어 자기 지원자 키가 canonical A에 매핑되고 `subject_links`가 A와 B를 가리키며 `same_as`가 A의 기존 `NORMALIZED` 사건을 가리키는 경우, `_resolve_event`는 일치하는 후보에 합류하도록 지시하지만 동시에 사유를 `IDENTITY_CONFLICT`로 덮으라고 한다. 기존 사건의 상태는 생성 후 바꿀 수 없고, Feature Spec은 해당 사건을 `NEEDS_REVIEW(IDENTITY_CONFLICT)`로 두도록 요구한다. 기존 사건을 변경하지 않고 새 검토 사건을 만들어야 하는지 명확한 결정이 필요하다.
- 검증: `git status --short --branch`, `git worktree list`, Plan·Feature Spec·constitution·관련 계약 및 migration 목록 확인 PASS. `uv run pytest`, `uv run ruff check .`, migration 왕복 및 `alembic check` NOT RUN (명세 충돌로 구현 전 중단). PostgreSQL 동시성 NOT RUN (Plan 범위 밖).

### 2026-11-30 구현 및 검증 (Codex)
- 구현(implemented): `apps/backend/hr_ops/source_events.py`, `apps/backend/hr_ops/persistence.py`의 모델 4개, `migrations/versions/0009_source_event.py`. 신원 충돌 시 새 검토 사건만 만들고 alias는 추가하지 않는다.
- 테스트: `tests/source_events/test_source_event_normalization.py`, `tests/source_events/test_source_event_migration.py`. 합성 입력으로 AC-01~03의 재수집·명시 링크·충돌·격리·rollback·동시 재수집·migration 왕복을 검증했다.
- RED: `uv run pytest -q tests/source_events` FAIL (구현 전 모델 import 오류). 구현 후 같은 명령 PASS (20 passed). 중간 테스트에서 SQLite 쓰기 잠금과 테스트 데이터 격리 문제가 발생하여 선행 커밋 시점과 시나리오를 수정했다.
- 전체 검증: `uv run pytest -q` PASS (305 passed, 1 skipped). 임시 SQLite `uv run alembic upgrade head` 및 `uv run alembic check` PASS; downgrade 0005와 재업그레이드는 테스트에서 PASS.
- `uv run ruff check .` NOT RUN (ruff 실행 파일이 없음; 명령 실행 실패). `uv run --offline --with ruff ruff check .`도 캐시 부재로 실행 불가. 프론트엔드 변경 없음: build N/A. PostgreSQL 동시성 실측 NOT RUN (Plan 범위 밖).
- 남은 질문: 없음. 최종 승인·머지는 사람이 수행한다.

### 2026-11-30 늦은 재수집 리뷰 수정 (Codex)
- 변경 파일: `apps/backend/hr_ops/source_events.py`, `tests/source_events/test_source_event_normalization.py`, 이 Implementation Log. `observed_at`을 payload hash에서 제외하고 최초 관측 시각은 보존한다.
- RED: `uv run pytest -q tests/source_events/test_source_event_normalization.py::test_F_023_AC_01_late_replay_preserves_first_observation` FAIL (변경 전 `SOURCE_EVENT_CONFLICT` 재현).
- GREEN: `uv run pytest -q` PASS (306 passed, 1 skipped, 9 warnings). 늦은 재수집 시 duplicate, 동일 ID, 행 수 불변 및 최초 `observed_at` 보존을 확인했다.
- `ruff` N/A (Change Log 및 사용자 지시). 남은 질문 없음.
