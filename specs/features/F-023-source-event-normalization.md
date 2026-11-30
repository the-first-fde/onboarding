# F-023. Source Event·ID 정규화

## Metadata
- Feature ID: F-023
- GitHub Issue: #38 `[FEAT-023] Source Event·ID 정규화`
- Parent Epic: #23 `[EPIC-02] Data Integration`
- Priority: P0
- Milestone: M1 · Core Engine
- Track: Data

## Objective
ATS·Notion·메일·mock 채널의 관측(source observation)을 원천 그대로 보존한다. 채널별 source ID는 tenant 안에서 canonical 지원자 ID와 canonical 사건 ID로 결정론적으로 매핑한다. 같은 관측을 재수집하거나 다른 채널에서 같은 사건이 관측되어도 중복 사건을 만들지 않는다. 실행 진입점은 서비스 함수 하나이고, 호출자는 F-024 adapter다.

## Why
PRD 첫 사용자 흐름 1단계에 따르면 adapter가 지원자와 결과 통보의 근거를 관측한다. 채널마다 같은 사건이 따로 들어오면 후속 업무와 증거가 중복된다(PRD 성공 조건 "중복 생성 0"). 포털 A 지원자는 ATS에 없고 Notion에만 있다(DP-01). ATS에 없다는 사실만으로 오류로 단정하면 정상 지원자를 놓친다(LF-001-AC2). 사건의 출처·시각을 보존해야 HR이 근거를 대조할 수 있다(원칙 1, 7, 8). 이름·이메일로 사람을 맞추지 않는다(원칙 3, `domain-contracts.md` §1 ID 규칙).

## Requirements
- THE SYSTEM SHALL 관측을 `SourceObservation` 계약(`extra="forbid"`)으로만 받는다. 원문·자유 텍스트·사람 이름·연락처는 받지 않는다.
- THE SYSTEM SHALL source event를 `(tenant_id, source_system, source_event_id)`로 식별한다. 같은 키에 같은 payload hash가 오면 기존 결과를 반환한다. 다른 hash가 오면 아무것도 바꾸지 않고 `SOURCE_EVENT_CONFLICT`로 거부한다.
- THE SYSTEM SHALL source 지원자 ID를 `(tenant_id, source_system, source_id)`당 canonical 지원자 ID 하나로 매핑한다. 한 번 만든 매핑은 바꾸지 않는다.
- WHERE 관측이 다른 채널의 지원자 ID를 명시적으로 참조(`subject_links`)하는 경우 THE SYSTEM SHALL 같은 canonical 지원자로 묶는다. 링크가 없으면 묶지 않는다.
- IF 링크가 서로 다른 canonical 지원자를 가리키면 THEN THE SYSTEM SHALL 병합하지 않는다. 해당 사건을 `NEEDS_REVIEW`(`IDENTITY_CONFLICT`)로 둔다.
- WHERE 관측이 다른 채널의 같은 사건을 명시적으로 참조(`same_as`)하는 경우 THE SYSTEM SHALL 도착 순서와 무관하게 하나의 canonical 사건으로 묶는다.
- IF 링크 없이 다른 채널에서 같은 (canonical 지원자, event_type, 발생일)의 사건이 이미 있으면 THEN THE SYSTEM SHALL 병합하지 않는다. 새 사건을 `NEEDS_REVIEW`(`POSSIBLE_DUPLICATE`)로 둔다.
- THE SYSTEM SHALL ATS 매핑이 없는 것을 오류나 검토 사유로 만들지 않는다.
- THE SYSTEM SHALL 관측 처리에서 온보딩 case·outbox·HireConfirmedEvent를 만들지 않는다(원칙 2).
- THE SYSTEM SHALL 조회 전에 `tenant_id` 필터를 적용하고, 한 관측의 모든 쓰기를 한 트랜잭션에 저장한다(원칙 6, 9).

## Acceptance Criteria
- F-023-AC-01: WHEN 같은 source event를 재수집하면 THE SYSTEM SHALL 기존 결과를 반환하고 행을 추가하지 않는다(0건). source ID와 canonical ID의 매핑은 유지한다. 명시 링크로 연결된 다른 채널의 관측은 같은 canonical 지원자·사건으로 묶는다. 같은 ID에 다른 내용이 오면 변경 없이 거부한다.
- F-023-AC-02: WHEN ATS에 없는 포털 관측(Notion 원천)을 수집하면 THE SYSTEM SHALL 원천(`source_system`, `source_ref`, `occurred_at`, `observed_at`)을 보존하고 `NORMALIZED`로 둔다. ATS 누락을 오류나 검토 사유로 만들지 않는다. 최종합격 통보 관측으로는 온보딩 case·outbox를 만들지 않는다.
- F-023-AC-03: WHEN 정상·거부·중복·실패 경계를 합성 fixture로 검증하면 THE SYSTEM SHALL 예상/실제 결과와 PASS/FAIL/NOT RUN을 기록한다. 경계는 계약 위반 거부, 재수집, 내용 충돌, 신원 충돌, 의심 중복, tenant 격리, 저장 실패 rollback이다. 미검증 결과는 성공으로 표시하지 않는다.

## Do Not Touch
- `.github/`, `.git/`, `compose.yaml`, `scripts/`, `policies/`, `workflows/`
- `apps/backend/hr_ops/api.py`, `contracts.py`, `auth.py`, `worker.py`, `tasks.py`, `data_policy.py`, `service.py`, `datapack.py`
- 실제 데이터팩 `FF_HR*`, `knowledge/raw`, `.env`·비밀값

## Out of Scope
- mock adapter와 fixture 세트(F-024), 실제 ATS·Notion 연동(F-025, F-026)
- 채용 case 생성(F-004), evidence 변환(F-010), HireConfirmedEvent 생산(F-006)
- HTTP API, 운영 UI, `NEEDS_REVIEW` 해소(사람의 병합·분리)
- 이름·이메일 등 속성 기반 신원 추정
- 통합 감사 로그(F-043)

## Dependencies
- 선행 Feature·Issue: F-002(#37) CLOSED(2026-11-30 조회)
- 외부 조건: 없다. 합성 fixture만 쓴다.

## Verification
| AC | 검증 방법 | 기대 결과 |
|---|---|---|
| F-023-AC-01 | `tests/source_events/test_source_event_normalization.py` | 재수집 시 행 변화 0, 링크 병합(정순·역순), 충돌 시 변경 0, IDENTITY_CONFLICT·POSSIBLE_DUPLICATE |
| F-023-AC-02 | 같은 파일 | Notion·PORTAL-A 관측이 NORMALIZED이고 review_reason은 null, 원천 필드 보존, case·outbox 0건 |
| F-023-AC-03 | 같은 파일 + `test_source_event_migration.py` | 계약 위반 ValidationError·저장 0·값 미반사, tenant 격리, rollback, migration 왕복·`alembic check` |

## Open Questions
- Q1: `source_system`(`ATS`, `NOTION`, `MAIL`, `MOCK`)과 `event_type`(`APPLICATION_SUBMITTED`, `FINAL_RESULT_NOTIFIED`, `OFFER_REPLY_RECEIVED`) 목록, 링크 상한 10은 제품 제안값이다. 회사 규칙 근거가 없다.
- Q2: 의심 중복 판정에 쓰는 발생일은 `occurred_at`의 Asia/Seoul 날짜다. 이 기준은 제안값이다. `occurred_at`이 null이면 의심 중복을 판정하지 않는다.
- Q3: source ID 필드의 데이터 분류는 이번에 추가하지 않는다. 검색·모델·로그에 연결하는 Feature가 RESTRICTED로 추가한다.
- Q4: `NEEDS_REVIEW` 해소 절차는 후속 Issue 후보다.
- 결정 기록(2026-11-30 Product Owner): 신원은 명시 링크로만 병합한다. 사건은 링크로 병합하고, 링크 없는 의심 중복은 검토로 보낸다. 같은 ID에 다른 내용이 오면 거부한다.

## References
- `specs/constitution.md` 원칙 1, 2, 3, 6, 7, 8, 9
- `specs/prd.md` 첫 사용자 흐름 1~2, 성공 조건
- `specs/architecture.md` 관측 adapter → 정규화 + 근거 저장
- `specs/contracts/domain-contracts.md` §1, §2.9, §4(0009)
- `docs/source-register.md` DP-01(포털 A ATS 미등재), DP-02
- legacy: `LF-001-AC2`(`docs/feature-id-map.md`)
