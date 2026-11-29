# F-020 Plan · Architecture·Domain Contract 확정
상태: Approved

## Metadata
- Feature ID: F-020
- GitHub Issue: #33
- Feature Spec: ../features/F-020-domain-contracts.md
- Branch: feat/F-020-domain-contracts

## Goal
후속 Feature가 `specs/contracts/domain-contracts.md` 하나를 기준으로 엔티티와 상태를 만든다. HireConfirmedEvent 경계는 계약 테스트가 깨지면 바로 드러난다.

## References
- `specs/contracts/domain-contracts.md`(이 Feature에서 작성)
- `specs/contracts/hire-confirmed-event.md`·`.schema.json`
- `specs/architecture.md`, ADR 0001·0002
- 현행 구현: `apps/backend/hr_ops/contracts.py`의 `HireConfirmedEvent`, `apps/backend/hr_ops/service.py`의 `confirm`, `apps/backend/hr_ops/api.py`의 `create_app`
- 기존 테스트 패턴: `tests/test_handoff.py`(fixture `client`·`payload`, `count()`)

## Dependencies
- F-019(#21) Done 확인. 운영 코드 변경이 없어 다른 Feature와 충돌하지 않는다.

## Scope
Claude(문서):
- `specs/features/F-020-domain-contracts.md`, `specs/plans/F-020-plan.md`
- `specs/contracts/domain-contracts.md`(신규), `specs/contracts/hire-confirmed-event.md`, `specs/architecture.md`
- `docs/traceability-matrix.md`, `docs/verification.md`

Codex(테스트만):
- `tests/contracts/__init__.py`(필요할 때만)
- `tests/contracts/test_hire_confirmed_event_contract.py`
- `tests/contracts/test_migration_heads.py`

`apps/`, `migrations/`, `data/`, 기존 테스트 파일은 수정하지 않는다.

## Design
| 대상 | 시그니처 | 책임 |
|---|---|---|
| `test_hire_confirmed_event_contract.py` | 테스트 함수 여러 개. 이름에 `F-020-AC-02`를 넣는다(예: `test_F_020_AC_02_schema_file_matches_model`) | 아래 Test Plan의 AC2 케이스. fixture는 `tests/test_handoff.py`와 같은 방식(임시 sqlite, `DEMO_HR_TOKEN`, `data/fixtures/hire-confirmed.json`)으로 이 파일 안에 정의한다 |
| `test_migration_heads.py` | `test_F_020_AC_03_single_alembic_head()` | `alembic.ini`와 `alembic.script.ScriptDirectory`로 head가 정확히 1개인지 확인한다. 저장소 루트 기준 절대 경로를 쓰고 DB에 접속하지 않는다 |

## Steps
1. 계약 문서를 작성한다(Claude, 완료 후 핸드오프).
2. Codex가 AC2·AC3 테스트를 쓰고 `uv run pytest`를 실행한다. 운영 코드가 바뀌지 않으므로 테스트는 처음부터 통과해야 한다. 실패하면 계약과 구현이 어긋났다는 뜻이다. 이때 코드를 고치지 말고 Implementation Log에 적고 멈춘다.
3. Claude가 리뷰하고, 독립 리뷰를 1회 받고, 검증 결과를 기록한다.

## Security and Privacy
- 합성 fixture만 쓴다. 금지 필드 테스트 값은 `SENSITIVE-MARKER` 같은 표식 문자열로 한다.
- 응답 본문에 값과 필드명이 없는지 단언한다.

## Test Plan
| AC | 케이스 | 입력(합성) | 기대 | 검증 방법 |
|---|---|---|---|---|
| F-020-AC-02 | 정상: drift | `HireConfirmedEvent.model_json_schema()`와 `specs/contracts/hire-confirmed-event.schema.json` | `properties` 키 집합, `required`, `additionalProperties=false`가 같다 | unit |
| F-020-AC-02 | 정상: allowlist | 모델 필드 집합 | `domain-contracts.md` §3과 `hire-confirmed-event.md`의 16개 필드와 같다(테스트에 상수로 둔다) | unit |
| F-020-AC-02 | 거부: 금지 필드 | `salary`, `offer_amount`, `interview_score`, `reference_text`, `resume`, `hr_approved`, `actor`에 각각 표식 값 | 422, 응답에 표식 값과 키 없음, `HandoffEvent` 0건 | integration(TestClient) |
| F-020-AC-02 | 실패: 미지원 버전 | `schema_version=2` | 422, 저장 0건 | integration |
| F-020-AC-02 | 중복: 동일 payload | 같은 요청 2회 | 같은 case id, `Outbox` 1건 | integration |
| F-020-AC-02 | 중복: 동일 키 다른 payload | `event_id`는 같고 `team_id`가 다름 | 409, 저장된 `HandoffEvent.payload`와 `payload_hash` 불변 | integration |
| F-020-AC-02 | 경계: actor·hash | 정상 요청 | `AuditRecord.actor == "demo-hr"`. `payload_hash == sha256(json.dumps(HireConfirmedEvent(**fixture).model_dump(mode="json"), sort_keys=True).encode()).hexdigest()` | integration |
| F-020-AC-02 | 중복: 키 순서 | fixture를 키 역순으로 직렬화한 raw JSON(`content=`, `Content-Type: application/json`)을 두 번째 요청으로 전송 | 200, 같은 case id, `HandoffEvent`·`Outbox`·`AuditRecord` 각 1건 | integration |
| F-020-AC-02 | 중복: 같은 candidate 다른 event | `event_id`만 새 UUID | 409, `OnboardingCase` 1건 | integration |
| F-020-AC-02 | 거부: 날짜 역전 | `start_on`이 `confirmed_on`보다 이전 | 422, 저장 0건 | integration |
| F-020-AC-03 | migration | `migrations/versions/` | head 1개 | unit |

동일 payload 재수신 케이스는 `Outbox` 외에 `HandoffEvent`·`AuditRecord`도 각 1건인지 단언한다.

## Failure and Recovery
- 테스트만 추가하므로 revert하면 끝난다. 계약과 구현이 어긋나면 운영 코드를 고치지 않고 소유 Feature의 Issue로 넘긴다.

## Out of Scope
- 운영 코드·migration 변경, 새 테이블, 인증·outbox 내구성 구현

## Risks and Open Questions
- R1: 계약을 과하게 확정하면 후속 설계가 묶인다. 그래서 필수 필드와 경계만 확정하고, 소유 Feature가 확장할 수 있게 둔다.
- Q1~Q3: Feature Spec 참조.

## Approval
- 승인자 / 시각 / 조건: Product Owner / 2026-11-29 KST / 세션 Plan 승인. 조건 없음. Q1~Q3은 제품 제안값과 후속 Feature 소관으로 둔다.

## Change Log
- 2026-11-29: 독립 리뷰(CRITICAL 0, HIGH 1, MEDIUM 5, LOW 3)를 반영했다.
  - 계약 문서: approval 소비 시점, actor 확인, proposal 교체 시 승인 무효화, outbox 키, audit 선택 필드, tenant_id migration 의존을 보강했다.
  - Test Plan: 키 순서, 같은 candidate·다른 event, 날짜 역전 케이스를 추가하고 재수신 건수 단언을 강화했다.
  - 테스트 케이스를 추가하는 것일 뿐 범위·데이터 계약·아키텍처 변경은 없다. 계약 문서 보강은 승인된 AC-01 범위 안이다.

## Implementation Log
- 2026-11-29 Codex: AC2 계약 테스트와 AC3 단일 migration head 테스트를 추가했다.
- 변경 파일: `tests/contracts/test_hire_confirmed_event_contract.py`, `tests/contracts/test_migration_heads.py`, 이 Plan의 Implementation Log.
- `uv run pytest tests/contracts -q`: PASS (14 passed, 경고 2건).
- `uv run pytest`: PASS (142 passed, 경고 2건: Starlette TestClient 및 Alembic 설정 deprecation).
- `npm run build` (`apps/frontend`): N/A — 프론트엔드 변경 없음.
- 남은 질문: 없음. 문서 독립 리뷰와 `docs/verification.md` 기록은 Plan의 Claude 담당 단계로 남는다.
- 2026-11-29 Codex 추가: 키 순서 변경 재수신, 같은 candidate의 다른 event, 날짜 역전 테스트와 동일 payload 재수신 건수 단언을 반영했다. 변경 파일: `tests/contracts/test_hire_confirmed_event_contract.py`, 이 Implementation Log.
- `uv run pytest`: PASS (145 passed, 경고 2건: Starlette TestClient 및 Alembic 설정 deprecation). 남은 질문 없음.
