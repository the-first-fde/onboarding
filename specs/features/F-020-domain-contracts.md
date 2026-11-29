# F-020. Architecture·Domain Contract 확정

## Metadata
- Feature ID: F-020
- GitHub Issue: #33 `[FEAT-020] Architecture·Domain Contract 확정`
- Parent Epic: #22 `[EPIC-01] Project Foundation & SDD`
- Priority: P0
- Milestone: M0 · Project Foundation
- Track: Foundation

## Objective
case·task·evidence·proposal·approval·outbox의 소유 Feature, 스키마, 오류, 시간 모델을 `specs/contracts/domain-contracts.md` 한 곳에 확정한다. HireConfirmedEvent의 생산자 F-006과 소비자 F-007 사이 경계는 계약 테스트로 고정한다. 병렬 Feature들이 DB를 고칠 때 쓸 Alembic revision 순서도 정한다.

## Why
PRD의 Golden Path(입사확정 → 온보딩 case → 업무 → 증거 → 실행 제안 → 승인 → 실행)는 여러 Feature가 같은 엔티티를 나눠 만든다. 계약이 없으면 F-022·F-028·F-002·F-003이 같은 테이블과 상태를 서로 다르게 정의한다. 그러면 합격과 입사확정의 분리, allowlist, 승인 결합 같은 constitution 원칙 2·3·5·9가 Feature 경계에서 깨진다.

## Requirements
- THE SYSTEM SHALL 각 핵심 엔티티에 소유 Feature 하나를 두고, 다른 Feature는 그 계약을 읽기만 한다.
- THE SYSTEM SHALL 모든 timestamp를 timezone-aware UTC로 다루고, 업무 날짜(`*_on`)는 달력 날짜로 분리한다.
- THE SYSTEM SHALL 오류 응답에 입력 값과 필드명을 반사하지 않는다.
- THE SYSTEM SHALL Alembic migration head를 항상 하나로 유지한다.

## Acceptance Criteria
- F-020-AC-01: WHEN 계약을 검토하면 THE SYSTEM SHALL case/task/evidence/proposal/approval/outbox의 소유자·스키마·오류·시간 모델을 명시한다.
  - 엔티티마다 소유 Feature, 생산·소비 Feature, 필수 필드, 유일성 키, 상태와 허용 전이, 시간 필드, 오류 코드를 적는다.
- F-020-AC-02: WHEN HireConfirmedEvent를 검증하면 THE SYSTEM SHALL allowlist·동일 키 상이 payload 거부·생산자 F-006과 소비자 F-007 경계를 문서와 계약 테스트로 고정한다.
  - 계약 테스트는 다음을 확인한다.
    - JSON Schema 파일과 Pydantic 모델이 일치한다(drift 0).
    - 필드 집합이 allowlist와 같다.
    - 금지 필드와 자체 승인 플래그는 422이고 값을 반사하지 않는다.
    - 미지원 `schema_version`은 422다.
    - 동일 payload를 재수신하면 같은 case를 반환한다.
    - 동일 `event_id`에 다른 payload가 오면 409이고 기존 데이터는 바뀌지 않는다.
    - audit actor는 서버 actor다.
    - `payload_hash`는 문서의 정규화 규칙으로 계산한 값이다.
- F-020-AC-03: WHEN 정상·거부·중복·실패 경계를 합성 fixture로 검증하면 THE SYSTEM SHALL 예상/실제 결과와 PASS/FAIL/NOT RUN을 기록하고 미검증 결과를 성공으로 표시하지 않는다.
  - Alembic head가 1개인지 검사하는 테스트를 포함한다.
  - 결과는 `docs/verification.md`에 남긴다.

## Do Not Touch
- `apps/` 운영 코드, `migrations/versions/`
- `tests/test_handoff.py`, `tests/collaboration/`
- `.github/`
- GitHub Issue 본문·Priority·Milestone

## Out of Scope
- 새 테이블·migration 작성. 각 소유 Feature가 맡는다.
- 인증·RBAC 구현(F-022), outbox lease·backoff·DLQ(F-028), 데이터 분류표(F-027)

## Dependencies
- 선행 Feature·Issue: F-019(#21) Done
- 외부 조건: 없음. 합성 fixture `data/fixtures/hire-confirmed.json`만 사용한다.

## Verification
| AC | 검증 방법 | 기대 결과 |
|---|---|---|
| F-020-AC-01 | 문서 리뷰(독립 리뷰 1회) | 6개 엔티티 모두 소유·스키마·오류·시간 항목이 있다 |
| F-020-AC-02 | `tests/contracts/test_hire_confirmed_event_contract.py` | 모든 케이스 PASS |
| F-020-AC-03 | `tests/contracts/test_migration_heads.py`, `docs/verification.md` | head 1개, 결과 기록 |

## Open Questions
- Q1: 업무 날짜를 Asia/Seoul 달력으로 해석하는 것은 제품 제안값이다. 회사 규칙 근거는 없다.
- Q2: MVP의 tenant 모델(단일 합성 tenant인지)은 F-022에서 확정한다.
- Q3: 금지 필드의 전체 분류는 F-027이 정한다. 이 계약은 현행 `extra=forbid` allowlist만 고정한다.

## References
- `specs/constitution.md` 원칙 2·3·4·5·7·9
- `specs/architecture.md`
- ADR 0001·0002
- `specs/contracts/hire-confirmed-event.md`·`.schema.json`
- `docs/feature-id-map.md`: LF-002-AC1의 생산·소비 경계 비고. legacy 근거는 "없음"이다.
- 현행 구현: `apps/backend/hr_ops/contracts.py`, `apps/backend/hr_ops/service.py`(`confirm`)
