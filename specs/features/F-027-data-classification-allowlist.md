# F-027. 데이터 분류·개인정보 allowlist

## Metadata
- Feature ID: F-027
- GitHub Issue: #42 `[FEAT-027] 데이터 분류·개인정보 allowlist`
- Parent Epic: #23 `[EPIC-02] Data Integration`
- Priority: P0
- Milestone: M0 · Project Foundation
- Track: Data

## Objective
입력·저장·응답 필드를 허용·제한·금지로 분류하고, 보관·삭제 정책과 목적별 allowlist를 정한다. 금지 필드와 원문이 API·로그·검색·모델 경계를 넘지 않게 한다.

## Why
금지 필드 목록이 테스트 파라미터에만 있다. 분류표·보관·삭제 정책·목적별 allowlist가 없다. 그래서 F-002·F-013·F-025·F-042·F-045가 어떤 필드를 어디로 보내도 되는지 판단할 근거가 없다. 원칙 3(최소 정보)과 PRD의 민감 필드 거부를 검증 가능한 계약으로 고정한다.

## Requirements
- THE SYSTEM SHALL 필드 분류·보관·삭제·목적별 allowlist를 `policies/data-classification.json` 하나로 정의하고, 앱 시작 때 형식을 검증한다.
- THE SYSTEM SHALL `HireConfirmedEvent`의 모든 필드에 분류가 있게 한다. 분류가 빠지면 테스트가 실패한다.
- WHEN 레코드를 목적별로 투영하면 THE SYSTEM SHALL 그 목적의 allowlist 필드만 남긴다.
- IF 투영 대상에 FORBIDDEN 키나 분류표에 없는 키가 있으면 THEN THE SYSTEM SHALL 키·값을 담지 않은 고정 문구로 거부한다.
- IF 처리되지 않은 예외가 나면 THEN THE SYSTEM SHALL 요청 값·DB URL·traceback을 응답에 담지 않고 고정 문구 500을 반환한다.
- IF 정책 파일 형식이 틀리면 THEN THE SYSTEM SHALL 앱 시작을 거부한다.

## Acceptance Criteria
- F-027-AC-01: WHEN 입력 필드를 분류하면 THE SYSTEM SHALL 허용·제한·금지·보관·삭제 정책과 목적별 allowlist를 명시한다.
- F-027-AC-02: WHEN 금지 필드·원문이 들어오면 THE SYSTEM SHALL API·로그·검색·모델 경계에서 차단하고 synthetic 유출 테스트 0건을 달성한다.
- F-027-AC-03: WHEN 정상·거부·중복·실패 경계를 합성 fixture로 검증하면 THE SYSTEM SHALL 예상/실제 결과와 PASS/FAIL/NOT RUN을 기록하고 미검증 결과를 성공으로 표시하지 않는다.

## Do Not Touch
- `contracts.py`의 필드 정의, migration, `compose.yaml`, `.github/`, `apps/frontend/`
- Dockerfile은 정책 파일 복사 한 줄(`COPY policies policies`)만 추가한다.
- 기존 테스트 파일. 모두 그대로 통과해야 한다.

## Out of Scope
- 자동 보관 만료·삭제 작업, 가명화 실행
- 실제 검색 색인·모델 호출 연결(F-042·F-043), 원문 정제 파이프라인(F-013)
- 데이터팩 import 분류 적용(F-002), 역할별 응답 필드 축소(F-047)
- `HireConfirmedEvent` 필드 추가·삭제

## Dependencies
- 선행: F-019(#21), F-020(#33) Done
- 후속: F-002(#37), F-013(#72), F-025(#40), F-026(#41), F-042(#73), F-045(#70), F-054(#85)

## Verification
| AC | 검증 방법 | 기대 결과 |
|---|---|---|
| F-027-AC-01 | `tests/privacy/test_data_classification.py`, `specs/contracts/data-classification.md` | 모든 필드에 등급·보관·삭제 값, 계약 필드와 분류표 일치 |
| F-027-AC-02 | 같은 테스트 | 금지 키·원문 422, DB·응답·로그·투영 결과에 marker 0건 |
| F-027-AC-03 | `docs/verification.md` | 예상/실제와 PASS/FAIL/NOT RUN |

## Open Questions
- Q1: 목적별 allowlist와 사람 식별자의 RESTRICTED 등급은 제품 제안값이다. 회사 규칙 근거는 없다.
- Q2: 보관 기간과 삭제·가명화 방법은 법무·회사 규칙 확인이 필요하다. 기간 값은 `UNCONFIRMED`로 둔다.
- Q3: 편의 제공 정보는 정제 경계가 정해질 때까지 FORBIDDEN이다.

## References
- `specs/constitution.md` 원칙 3·6, `specs/architecture.md`(LLM 입력 범위), `specs/prd.md` G1
- `specs/contracts/hire-confirmed-event.md`, `specs/contracts/domain-contracts.md` §2.7·§3
- `specs/contracts/data-classification.md`, `policies/data-classification.json`
- `specs/features/F-020-domain-contracts.md` Q3
