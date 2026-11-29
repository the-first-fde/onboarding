# F-022. 인증·RBAC 및 tenant/case 격리

## Metadata
- Feature ID: F-022
- GitHub Issue: #36 `[FEAT-022] 인증·RBAC 및 tenant/case 격리`
- Parent Epic: #22 `[EPIC-01] Project Foundation & SDD`
- Priority: P0
- Milestone: M0 · Project Foundation
- Track: Core

## Objective
서버가 토큰으로 정한 actor·역할·tenant만으로 권한을 판단한다. HR·리더·버디가 허용된 case만 보게 한다.

## Why
현행 demo 인증은 토큰 하나를 비교하고 모든 case를 반환한다. tenant·역할 개념이 없어 케이스 간 유출 0(PRD 성공 조건)과 원칙 6(격리)을 검증할 수 없다. F-047·F-006·F-010·F-011·F-012가 이 경계 위에서 동작한다.

## Requirements
- THE SYSTEM SHALL 요청 actor를 서버 설정의 principal(`subject_id`, `role`, `tenant_id`)로만 결정한다. 역할은 `HR`, `LEADER`, `BUDDY`다.
- THE SYSTEM SHALL case 조회에 tenant·역할·배정 조건을 SQL 조회 조건으로 적용한다. 조회 후 걸러내지 않는다.
- WHEN HR이 HireConfirmedEvent를 승인하면 THE SYSTEM SHALL case·event·outbox·audit에 HR의 `tenant_id`를 저장하고, event의 `leader_id`·`buddy_id`로 `case_access` 행을 같은 트랜잭션에 만든다.
- IF 인증이 없거나 역할이 부족하면 THEN THE SYSTEM SHALL DB에 접근하지 않고 403 고정 문구를 반환한다.
- IF 대상 case가 다른 tenant이거나 배정 밖이면 THEN THE SYSTEM SHALL 존재를 드러내지 않고 404 고정 문구를 반환한다.
- IF 다른 tenant가 이미 저장된 `event_id`를 보내면 THEN THE SYSTEM SHALL hash가 같아도 기존 case를 반환하지 않고 409를 반환한다.
- IF principal 설정이 잘못되면 THEN THE SYSTEM SHALL 토큰 값을 출력하지 않고 앱 시작을 거부한다.

## Acceptance Criteria
- F-022-AC-01: WHEN 권한 없는 actor가 다른 tenant/case를 조회·변경하면 THE SYSTEM SHALL 저장소 조회 전에 거부하고 유출 0건을 검증한다.
- F-022-AC-02: WHEN body에 HR 승인 권한을 자체 선언하면 THE SYSTEM SHALL 이를 무시하고 서버 인증 actor와 역할로만 권한을 판단한다.
- F-022-AC-03: WHEN 정상·거부·중복·실패 경계를 합성 fixture로 검증하면 THE SYSTEM SHALL 예상/실제 결과와 PASS/FAIL/NOT RUN을 기록하고 미검증 결과를 성공으로 표시하지 않는다.

## 권한 표
| 엔드포인트 | HR | LEADER·BUDDY | 인증 없음 |
|---|---|---|---|
| `POST /api/hire-confirmations` | 자기 tenant에 생성 | 403 | 403 |
| `GET /api/cases` | 자기 tenant 전체 | 자기 `case_access` 행이 있는 case | 403 |
| `GET /api/cases/{id}` | 자기 tenant, 밖이면 404 | 배정 case, 밖이면 404 | 403 |
| `POST /api/mock-worker/tick` | 허용 | 403 | 403 |

## Do Not Touch
- `compose.yaml`, Dockerfile, `.github/`, `apps/frontend/`
- `contracts.py`의 `HireConfirmedEvent`, `worker.tick()` 시그니처
- 기존 테스트 파일. 기존 테스트는 그대로 통과해야 한다(`DEMO_HR_TOKEN` 하위 호환).

## Out of Scope
- 실제 SSO·OIDC·세션, 토큰 발급·만료
- 총무(GA) 등 추가 역할, 역할별 응답 필드 축소(F-047), case 배정 변경 API(buddy 사후 지정 포함)
- worker의 tenant별 처리
- Agent·RAG·로그의 tenant 필터(F-042·F-043 등)

## Dependencies
- 선행: F-001(#34), F-020(#33) Done
- 외부 조건: PostgreSQL 검증에는 Docker가 필요하다.

## Verification
| AC | 검증 방법 | 기대 결과 |
|---|---|---|
| F-022-AC-01 | `tests/auth/test_rbac_isolation.py` | 거부 경로 SQL 0건, 다른 tenant·배정 밖 404, 유출 문자열 없음 |
| F-022-AC-02 | 같은 테스트, 수동 curl | body·헤더·query의 역할 주장 무시, audit에 서버 principal 기록 |
| F-022-AC-03 | `docs/verification.md` | 예상/실제와 PASS/FAIL/NOT RUN |

## Open Questions
- Q1: 리더·버디 접근 범위를 event의 `leader_id`·`buddy_id`로 정한다. 제품 제안값이고 회사 규칙 근거는 없다.
- Q2: `candidate_id`·`employee_id`는 계약대로 전역 유일이다. 다른 tenant의 같은 candidate는 409로 존재가 드러날 수 있다. 합성 단일 조직 MVP에서는 수용한다.
- Q3: 총무(GA) 역할은 이벤트에 대응 필드가 없어 제외한다.

## References
- `specs/constitution.md` 원칙 2·3·6, `specs/prd.md`(문제와 사용자, 확인 필요)
- `specs/contracts/domain-contracts.md` §1 격리·actor·오류 계약, §4 revision 0002
- `specs/architecture.md`(tenant/case/role 필터는 저장소 조회 전)
- 현행 구현: `apps/backend/hr_ops/api.py` `hr_actor`, `service.py` `confirm`
