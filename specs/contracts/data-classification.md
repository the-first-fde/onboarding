# 데이터 분류·개인정보 allowlist 계약 v1
상태: F-027 Plan 승인으로 확정. 등급·목적별 allowlist·보관·삭제 값은 제품 제안값이다. 회사·법무 규칙 근거는 없다(Q1, Q2).
기계 판독 원본: [`policies/data-classification.json`](../../policies/data-classification.json). 이 문서와 JSON이 다르면 JSON을 기준으로 하고 이 문서를 고친다.

## 1. 등급
| 등급 | 뜻 | 사용 범위 |
|---|---|---|
| `ALLOWED` | 온보딩 업무에 필요한 필드 | 목적별 allowlist 안에서 사용 |
| `RESTRICTED` | 사람 식별자(`candidate_id`, `employee_id`, `leader_id`, `buddy_id`) | 저장과 권한 범위 안의 API 응답(F-022)에만 사용. 로그·검색 색인·모델 입력에는 넣지 않는다 |
| `FORBIDDEN` | 아래 §2 목록 | 어떤 목적에서도 받지 않는다. API는 422, 투영 경계는 거부 |

분류표에 없는 키는 `FORBIDDEN`과 같게 다룬다(fail closed).

## 2. FORBIDDEN 목록
| 범주 | 키 | 근거 |
|---|---|---|
| 연봉·처우 | `salary`, `offer_amount`, `compensation` | constitution 원칙 3, `hire-confirmed-event.md` 거부 목록 |
| 면접 점수·평가 | `interview_score`, `interview_notes` | 원칙 3 |
| 레퍼런스 | `reference_text`, `reference_provider` | 원칙 3, `hire-confirmed-event.md` |
| 이력서 | `resume` | `hire-confirmed-event.md` |
| 수습 확정 원문 | `probation_confirmation_text` | `hire-confirmed-event.md` |
| 편의 제공 자유 텍스트 | `accommodation_text` | `hire-confirmed-event.md`(정제 경계 확정 전 제외, Q3) |
| 연락처·신원 | `name`, `personal_email`, `phone`, `address`, `resident_registration_number` | `hire-confirmed-event.md`(이름·개인 이메일 제외, 연락처는 별도 승인 저장소) |
| 자기 승인 주장 | `hr_approved`, `actor`, `role` | F-020 계약, F-022(서버 principal만 사용) |

목록에 없는 다른 키도 `extra="forbid"`와 fail closed 규칙으로 거부된다. 목록은 테스트와 리뷰가 반드시 확인할 최소 집합이다.

## 3. 필드 분류
`HireConfirmedEvent` 16개 필드와 응답·로그에 쓰는 파생 필드를 모두 분류한다. 보관 등급과 삭제 방법은 JSON의 `fields`에 있다.

| 필드 | 등급 | 보관 | 삭제 |
|---|---|---|---|
| `schema_version`, `event_type`, `team_id`, `confirmed_on`, `start_on`, `employment_type`, `work_mode`, `probation_months`, `experienced`, `laptop_required`, `source_refs` | ALLOWED | `CASE_LIFETIME` | `DELETE` |
| `event_id` | ALLOWED | `AUDIT_PERIOD` | `DELETE` |
| `candidate_id`, `employee_id`, `leader_id`, `buddy_id` | RESTRICTED | `CASE_LIFETIME` | `PSEUDONYMIZE` |
| `id`(case PK), `tasks`, `execution_status`, `status` | ALLOWED | `CASE_LIFETIME` | `DELETE` |
| `case_id` | ALLOWED | `AUDIT_PERIOD` | `DELETE` |
| `adapter_mode`, `processed` | ALLOWED | `NOT_STORED` | `NOT_STORED` |

`source_refs`는 불투명 참조만 담는다. 참조 대상의 원문은 저장하지 않는다(`domain-contracts.md`).

## 4. 보관·삭제
| 보관 등급 | 기간 | 상태 |
|---|---|---|
| `CASE_LIFETIME` | case 종료 후 일정 기간 | 기간 확인 필요(Q2) |
| `AUDIT_PERIOD` | 감사 보관 기간 | 기간 확인 필요(Q2) |
| `NOT_STORED` | 해당 없음 | 저장하지 않는 응답·계산 값 |

- 삭제 방법: `DELETE`는 행 또는 값 삭제, `PSEUDONYMIZE`는 사람 식별자를 되돌릴 수 없는 값으로 바꾸는 것이다. audit hash 사슬을 깨지 않기 위해 사람 식별자는 가명화를 기본으로 한다(제안값).
- 자동 만료·삭제 작업은 구현하지 않았다(deferred). 기간이 확인되기 전에는 어떤 데이터도 자동 삭제하지 않는다.

## 5. 목적별 allowlist
| 목적 | 허용 필드 | 소비 위치 |
|---|---|---|
| `handoff_storage` | 16개 이벤트 필드 전체 | F-007 저장(`handoff_event.payload`) |
| `api_case_view` | `id`, `candidate_id`, `employee_id`, `tasks`, `execution_status`, `adapter_mode` | case 조회 API(F-022 범위 조회 뒤). 역할별 축소는 F-047 |
| `log` | `event_id`, `case_id`, `processed`, `status` | 서버 로그. 사람 식별자 없음 |
| `search_index` | `case_id`, `team_id`, `confirmed_on`, `start_on`, `employment_type`, `work_mode`, `source_refs` | 검색 색인(F-042·F-013에서 연결) |
| `model_context` | `search_index` 필드 + `probation_months`, `experienced`, `laptop_required` | 모델 입력(F-042·F-011에서 연결). architecture의 "가명 case id·허용 필드·증거 ref" |

## 6. 경계 규칙
| 경계 | 규칙 | 구현 |
|---|---|---|
| API 입력 | allowlist 밖 키·금지 키·자유 텍스트 ID는 422. 응답에 키·값을 넣지 않는다 | `HireConfirmedEvent`(F-020), `api.py` |
| API 오류 | 처리되지 않은 예외는 고정 문구 500. 요청 값·DB URL·traceback을 응답에 넣지 않는다 | F-027 |
| 로그 | `log` 목적으로 투영한 값만 남긴다 | F-027 |
| 검색·모델 | 소비자는 `project(record, purpose)`를 거친 값만 쓴다. FORBIDDEN·미분류 키가 있으면 거부한다 | 경계 함수만 F-027. 실제 연결은 소비 Feature |
| 저장 | allowlist를 통과한 모델만 저장한다. audit에는 hash만 둔다 | F-007, F-020 |

`project()`는 최상위 키 기준 allowlist다. 값 안쪽(`tasks`, `source_refs` 같은 목록·중첩 값)의 원문은 검사하지 않는다. 값 수준 정제는 F-013(정제)·F-042(context 조립)에서 다룬다.

## 7. 변경 규칙
- 이벤트 계약에 필드를 추가하는 Feature는 같은 PR에서 이 문서와 JSON에 분류를 추가한다. 분류가 없으면 계약 동기화 테스트가 실패한다.
- 등급을 낮추거나(예: RESTRICTED → ALLOWED) 목적에 RESTRICTED 필드를 넣으려면 해당 Feature Plan의 재승인이 필요하다.

## Open Questions
- Q1: 목적별 allowlist와 사람 식별자의 RESTRICTED 등급은 제품 제안값이다.
- Q2: 보관 기간과 삭제·가명화 방법은 법무·회사 규칙 확인이 필요하다.
- Q3: 편의 제공 정보는 정제 경계가 정해질 때까지 FORBIDDEN이다.

## Change Log
- 2026-11-29: v1 작성(F-027).
