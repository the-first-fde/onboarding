# Domain Contracts v1
계약 상태: F-020(#33)에서 확정한 MVP 기준이다.
- 각 엔티티의 테이블·migration은 소유 Feature가 만든다. 이 문서는 필수 필드와 Feature 사이 경계만 고정한다.
- 소유 Feature는 필드를 추가할 수 있다. 다만 아래 필드의 이름·의미·유일성·상태를 바꾸거나 지우려면 소유 Feature Plan의 재승인과 이 문서의 Change Log가 필요하다.
- 현재 구현된 테이블은 `handoff_event`, `onboarding_case`, `outbox`, `mock_receipt`, `audit_record`(migration 0001)뿐이다. 나머지는 계약만 있다.

## 1. 공통 규칙
| 항목 | 규칙 |
|---|---|
| ID | 외부 참조 ID(`candidate_id`, `team_id`, `source_ref` 등)는 `^[A-Za-z0-9-]{1,80}$` 형식의 불투명 식별자다. 내부 PK는 UUID 문자열(36자)이다. 이름·이메일을 ID로 쓰지 않는다 |
| timestamp(`*_at`) | timezone-aware UTC ISO-8601이다. naive datetime은 저장하지 않는다 |
| 업무 날짜(`*_on`) | 달력 날짜(`date`)다. Asia/Seoul 기준으로 해석한다(제품 제안값, 회사 규칙 근거 없음). 기한 계산은 날짜 단위로 한다 |
| 격리 | case-scoped 레코드는 모두 `tenant_id`와 `case_id`를 가진다. 조회 전에 tenant·case·role 필터를 적용한다(원칙 6). `tenant_id` 컬럼은 F-022 migration에서 추가한다 |
| actor | 승인·상태 변경의 actor는 서버 인증 계층이 정한다. 요청 body에 actor나 승인 여부 필드가 있으면 계약 위반(422)이다 |
| principal | 서버가 토큰으로 정하는 `(subject_id, role, tenant_id)`다. 역할은 `HR`, `LEADER`, `BUDDY`다. body·query·다른 헤더의 역할 주장은 읽지 않는다(F-022) |
| case 접근 | HR은 자기 tenant의 case 전체, LEADER·BUDDY는 `case_access`에 자기 행이 있는 case만 본다. `case_access`는 case 생성 트랜잭션에서 event의 `leader_id`·`buddy_id`로 만든다(제품 제안값, F-022 Q1) |
| payload hash | `sha256(json.dumps(<Pydantic model>.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()`이다. 기본 구분자와 `ensure_ascii=True`를 쓴다. 해시 대상은 검증을 통과한 모델이고 원본 요청 바이트가 아니다 |
| 정책 버전 | 규칙을 적용해 생긴 레코드는 `policy_version`을 가진다. 정책은 `effective_from`, `recorded_at`, `version`으로 replay 시점을 구분한다(원칙 8) |
| 트랜잭션 | 상태 변경, outbox 적재, audit 기록은 한 DB 트랜잭션이다(원칙 9) |

### 오류 계약
| HTTP | 의미 | 본문 |
|---|---|---|
| 403 | 인증 실패 또는 역할 부족 | `{"detail": <고정 문구>}` |
| 404 | 대상 없음. 다른 tenant·권한 밖 case도 존재를 드러내지 않도록 404로 응답한다 | 고정 문구 |
| 409 | 같은 키에 다른 내용이 오거나, 상태 전이가 충돌하거나, 사람 검토가 필요한 중복 | 고정 문구 |
| 422 | 계약 위반(허용되지 않은 필드·타입·값·버전) | 고정 문구. 입력 값과 필드명을 반사하지 않는다 |

같은 키·같은 내용이 다시 오면 오류가 아니라 기존 결과를 반환한다(200).

## 2. 엔티티 계약
| 엔티티 | 테이블 | 소유 | 생산 | 소비 |
|---|---|---|---|---|
| case | `onboarding_case` | F-007 | F-007 | F-008, F-010, F-015, F-042, F-047 |
| task | `task_instance` | F-003 | F-008(ON 체크리스트) | F-009, F-010, F-015, F-047 |
| evidence | `evidence_record`, `task_evidence_link` | F-010 | F-010, F-024(관측 adapter) | F-015, F-042, F-018 |
| proposal | `action_proposal` | F-012 | F-011(agent) | F-012, F-047 |
| HR 승인 | `hire_confirmation` | F-006 | F-006 | F-007 |
| 실행 승인 | `approval` | F-012 | F-012 | F-028(worker) |
| outbox | `outbox`, `mock_receipt` | F-028 | F-007, F-012 | F-028 worker |
| audit | `audit_record` | F-043 | 모든 상태 변경 Feature | F-043, F-047 |

### 2.1 case
| 필드 | 타입 | null | 의미 |
|---|---|---|---|
| id | uuid | N | 내부 PK |
| tenant_id | id | N | F-022(0002)에서 추가. 승인한 HR principal의 tenant |
| candidate_id, employee_id | id | N | 각각 유일하다 |
| event_id | uuid | N | 생성 근거 HireConfirmedEvent. 유일하다 |
| status | enum | N | `ACTIVE`, `NEEDS_REVIEW` |
| created_at | timestamp | N | |

- 상태 전이: `ACTIVE ↔ NEEDS_REVIEW`. 취소·입사일 변경은 F-035(Post-MVP)의 확장점이다.
- 유일성: candidate당 온보딩 case는 하나다. 같은 candidate에 다른 `event_id`가 오면 409다.
- case는 HireConfirmedEvent 소비로만 생긴다. 최종합격 이벤트로는 만들지 않는다(원칙 2).
- 업무 생성·기한 계산에 필요한 입력(`start_on`, `team_id`, `employment_type` 등)은 case에 복제하지 않는다. `event_id`로 `handoff_event.payload`에서 읽는다.
- 현행 `onboarding_case.tasks` JSON은 임시 구조다. F-003이 `task_instance`로 옮긴다. 현행 코드는 근거 확인 없이 `due_on = confirmed_on + 2일`을 채운다. 이 값은 legacy 계약(ON-01~03)의 임시값이므로 §2.2 규칙에 맞춰 F-003·F-009가 재검토한다.

### 2.2 task
| 필드 | 타입 | null | 의미 |
|---|---|---|---|
| id | uuid | N | |
| tenant_id, case_id | id, uuid | N | |
| template_id | id | N | 예: `ON-07` |
| policy_version | string | N | 예: `onboarding-v3.2` |
| status | enum | N | 아래 상태 |
| due_on | date | Y | 근거 없는 기한은 null이고 status는 `NEEDS_REVIEW`(F-003-AC2) |
| completed_at | timestamp | Y | 증거로 확인된 실제 완료 시각 |
| updated_at | timestamp | N | |

- 상태: `PENDING`, `IN_PROGRESS`, `EVIDENCE_FOUND`, `COMPLETED`, `NEEDS_REVIEW`, `BLOCKED`
- 허용 전이:
  - `PENDING → IN_PROGRESS → EVIDENCE_FOUND → COMPLETED`
  - `COMPLETED`를 뺀 모든 상태에서 `NEEDS_REVIEW` 또는 `BLOCKED`로 갈 수 있다.
  - `NEEDS_REVIEW`나 `BLOCKED`에서는 사람 actor만 이전 상태로 되돌린다.
  - `COMPLETED`에서는 `NEEDS_REVIEW`로만 갈 수 있다(증거 정정, F-040).
- `OVERDUE`는 저장하지 않는다. `due_on`과 조회 기준일로 계산하는 파생 속성이다.
- 유일성: `(case_id, template_id, policy_version)`
- 보조 필드(F-003 추가): `review_reason`(`DUE_RULE_UNKNOWN`, `CONDITION_UNKNOWN`, `MANUAL`, null 허용)은 `NEEDS_REVIEW`·`BLOCKED`의 사유다. `hold_from_status`(null 허용)는 그 상태에 들어가기 직전 상태이고 사람 복귀의 대상이다. 복귀 대상이 없으면 `PENDING`이다.
- `IN_PROGRESS → EVIDENCE_FOUND`와 `EVIDENCE_FOUND → COMPLETED`는 시스템 actor만 한다. 사람은 `NEEDS_REVIEW`·`BLOCKED`에서 `hold_from_status`로만 되돌린다. 이 복귀에는 `EVIDENCE_FOUND`도 포함된다(이미 확인된 증거 상태로의 복귀다). 단 `COMPLETED`로는 되돌릴 수 없다(원칙 7). `due_on`이 null이면 `NEEDS_REVIEW`·`BLOCKED` 밖으로 나가지 못한다.
- 전이마다 actor, 이전·이후 상태, `policy_version`을 audit에 남긴다(F-003-AC1). 체크 표시만으로는 `COMPLETED`가 되지 않는다(원칙 7).

### 2.3 evidence
| 필드 | 타입 | null | 의미 |
|---|---|---|---|
| id | uuid | N | |
| tenant_id, case_id | | N | |
| source_ref | id | N | source register의 불투명 참조. 원문은 저장하지 않는다 |
| kind | enum | N | 소유 Feature(F-010)가 정한다 |
| occurred_at | timestamp | Y | 실제 사건 시각. 모르면 null |
| observed_at | timestamp | N | 시스템이 발견한 시각 |
| verified_at | timestamp | Y | 사람이나 규칙이 검증한 시각 |
| verification_status | enum | N | `UNVERIFIED`, `VERIFIED`, `REJECTED` |
| dedup_key | string | N | `(case_id, source_ref, kind)`에서 만든다. 유일하다 |

- `task_evidence_link`의 필드: `task_id`, `evidence_id`, `linked_at`, actor. `(task_id, evidence_id)`가 유일하다.
- `completed_at`은 evidence가 아니라 task에 둔다. 증거가 `VERIFIED`이고 완료 조건을 충족할 때만 채운다.
- replay와 조회는 기준 시각 이후에 `observed_at`된 증거를 제외한다(원칙 8, F-010-AC2, F-018).
- 검증 상태(`verification_status`)와 실행 상태(task·outbox status)는 따로 둔다.

### 2.4 proposal
| 필드 | 타입 | null | 의미 |
|---|---|---|---|
| id | uuid | N | |
| tenant_id, case_id | | N | |
| run_id | id | N | agent 실행 추적 ID(F-043) |
| action_type | enum | N | 서버 allowlist에 있는 실행 종류만 |
| payload | json | N | action_type별 Pydantic 계약(`extra=forbid`) |
| payload_hash | sha256 | N | §1 규칙 |
| evidence_refs | id[] | N | 근거 evidence id. 비어 있을 수 없다 |
| status | enum | N | `PROPOSED`, `APPROVED`, `REJECTED`, `SUPERSEDED` |
| created_at | timestamp | N | |

- LLM(F-011)은 proposal만 만든다. 상태·실행·승인은 Python이 통제한다(원칙 4).
- payload를 바꾸면 새 proposal이 생기고 이전 proposal은 `SUPERSEDED`가 된다. 같은 트랜잭션에서 이전 proposal에 걸린 `PENDING`·`APPROVED` approval을 `REVOKED`로 바꾼다(원칙 5).

### 2.5 approval
두 종류를 분리한다. HR 도메인 승인은 사람이 사실을 확정하는 일이다. 실행 승인은 시스템 동작을 허가하는 일이다(F-006-AC2).

`hire_confirmation` (소유 F-006)
| 필드 | 타입 | null | 의미 |
|---|---|---|---|
| id | uuid | N | |
| tenant_id | id | N | |
| event_id | uuid | N | 생산한 HireConfirmedEvent. 유일하다 |
| actor | id | N | 서버 인증 HR actor |
| evidence_refs | id[] | N | 입사의사·필수 확인 근거 |
| confirmed_at | timestamp | N | 승인 시각 |
| payload_hash | sha256 | N | 이벤트 payload hash |

`approval` (소유 F-012)
| 필드 | 타입 | null | 의미 |
|---|---|---|---|
| id | uuid | N | |
| tenant_id, case_id | | N | |
| proposal_id | uuid | N | |
| actor | id | N | 서버 인증 actor |
| scope | enum | N | 승인한 `action_type` |
| payload_hash | sha256 | N | proposal의 hash와 같아야 한다 |
| expires_at | timestamp | N | |
| status | enum | N | `PENDING`, `APPROVED`, `REJECTED`, `EXPIRED`, `REVOKED`, `CONSUMED` |
| decided_at, consumed_at | timestamp | Y | |

- 허용 전이:
  - `PENDING → APPROVED | REJECTED | EXPIRED`
  - `APPROVED → CONSUMED | EXPIRED | REVOKED`
- 소비 시점은 실행 요청(outbox 적재)이다. 외부 호출 시점이 아니다.
  - 실행 요청은 다음을 모두 확인한다. 하나라도 실패하면 outbox를 만들지 않고 거부하며 audit에 남긴다(F-012-AC2).
    - status가 `APPROVED`이다.
    - 현재 시각이 `expires_at` 이전이다.
    - `payload_hash`가 실행할 payload의 hash와 같다.
    - case와 scope가 실행 내용과 일치한다.
    - 요청 actor가 승인 actor와 같다.
  - 통과하면 같은 트랜잭션에서 approval을 `CONSUMED`로 바꾸고 `approval_id`를 가진 outbox를 만든다.
- 승인 1건은 outbox 1건에만 쓴다. 이미 `CONSUMED`된 승인으로 다시 요청하면 409다.
- worker의 재시도는 승인을 다시 소비하지 않는다. worker는 외부 호출 전에 두 가지만 다시 확인한다. 실패하면 호출 없이 `dead`로 보내고 audit에 남긴다.
  - outbox의 `approval_id`가 가리키는 approval이 `CONSUMED`이다. 소비 후 `REVOKED`로 바뀐 approval은 실행하지 않는다.
  - 그 approval의 `payload_hash`가 outbox payload의 hash와 같다.
  - 만료는 소비 시점에 이미 확인했으므로 재시도 때는 보지 않는다. 그래서 대기·재시도가 길어져도 정상 건이 거부되지 않는다.
- 허용 전이 보충: `CONSUMED → REVOKED`는 사람이 실행을 취소할 때만 쓴다. 이미 `succeeded`인 outbox는 되돌리지 않는다.
- 현행 `POST /api/hire-confirmations`는 HR 승인과 소비를 한 요청에서 처리하는 G1 임시 구조다. F-006이 `hire_confirmation`을 분리한다.

### 2.6 outbox
| 필드 | 타입 | null | 의미 |
|---|---|---|---|
| id | uuid | N | |
| tenant_id, case_id | | N | |
| action_type | enum | N | |
| idempotency_key | string | N | 승인이 있는 action은 `<case_id>:<action_type>:<approval_id>`, 승인이 없는 시스템 action(F-007 초기 준비 요청)은 `<case_id>:<action_type>`이다. 유일하다. 수신처에도 그대로 전달한다 |
| approval_id | uuid | Y | 실행 승인이 필요한 action이면 필수 |
| status | enum | N | `pending`, `processing`, `succeeded`, `failed`, `dead` |
| attempts | int | N | |
| next_attempt_at, lease_until | timestamp | Y | |
| last_error | string | Y | 마지막 실패의 예외 종류만. 메시지·payload는 넣지 않는다 |
| created_at | timestamp | N | |

- 허용 전이:
  - `pending → processing → succeeded | failed`
  - `failed → processing`(backoff 후 재시도)
  - `failed → dead`(재시도 한도 초과)
  - `lease_until`이 지난 `processing`은 다시 가져갈 수 있다.
- 전달은 최소 1회(at-least-once)이고 중복은 수신처 idempotency로 막는다. mock receipt는 outbox당 하나다(`mock_receipt.outbox_id` PK, `mock_receipt.idempotency_key` 유일).
- worker는 `attempts`를 fencing 값으로 쓴다. 성공·실패 기록은 claim 때의 `attempts`와 같고 `processing`일 때만 반영한다.
- 재시도 한도·backoff·lease 값은 기술 기본값이다(F-028 Q1). `failed`가 한도에 닿으면 `dead`(DLQ)다.
- outbox status만 소문자다. 현행 코드와 0001 데이터의 값을 그대로 유지하기 위해서다. 대문자로 바꾸려면 F-028 migration에서 데이터까지 함께 옮겨야 한다.
- F-028(0003)이 기존 `action` 컬럼을 `action_type`으로 바꾸고, `case_id` 유일을 없애고 유일성 키를 `idempotency_key`로 옮겼다. approval 재확인은 F-012가 구현한다.

### 2.7 audit
- 필수 필드: `id`, `tenant_id`, `case_id`, `actor`, `actor_role`, `action`, `payload_hash`, `recorded_at`(timestamp)
- `tenant_id`·`actor_role`은 F-022(0002)에서 추가했다.
- 선택 필드(해당할 때 반드시 채운다):
  - `from_status`, `to_status`, `policy_version`: 상태 전이(F-003-AC1)
  - `run_id`, `trace_id`: agent 실행(F-043-AC1)
  - `target_type`, `target_id`: 대상 엔티티(task·approval·outbox 등)
- 상태 변경과 같은 트랜잭션에 기록한다. 거부된 입력의 원문·값은 기록하지 않는다(F-027-AC2, F-043-AC2).
- 현행 `audit_record.recorded_at`은 문자열 컬럼이고 `action`이 없다. 보강은 F-043이 한다.

### 2.8 datapack (F-002)
- 원천 등록·kind 스키마·한도의 기계 판독 원본은 [`policies/datapack-sources.json`](../../policies/datapack-sources.json)이다. 미등록 `source_ref`는 파일을 열지 않고 격리한다.
- `datapack_import` 필수 필드: `id`, `tenant_id`, `pack_id`, `source_ref`, `kind`, `version`, `content_hash`(sha256, 열지 않은 파일은 null), `status`, `row_count`, `accepted_count`, `error_counts`, `errors`, `actor`, `imported_at`
- `datapack_record` 필수 필드: `id`, `tenant_id`, `import_id`, `record_key`, `payload`(kind의 정규 키만)
- 상태: `ACCEPTED`, `REJECTED`, `QUARANTINED`. 생성 후 바뀌지 않는다. 파일 단위 all-or-nothing이며, record는 `ACCEPTED`에만 있다.
- 유일성:
  - `datapack_import`: `(tenant_id, source_ref, version, content_hash)`. 같은 입력을 재전송하면 기존 결과를 반환한다.
  - `datapack_record`: `(import_id, record_key)`
- 같은 `(tenant_id, source_ref, version)`에 `ACCEPTED`가 있는데 content_hash가 다르면 충돌이다. 아무것도 바꾸지 않는다. `ACCEPTED`는 `(tenant_id, source_ref, version)`당 최대 1건이다(부분 유일 인덱스).
- `errors`에는 행 번호·오류 코드·정규 열 키만 둔다. 셀 값·원본 헤더·경로 문자열은 저장하지 않는다(원칙 3).
- `audit_record`는 `case_id`가 필수라서 import 감사에 쓰지 않는다. `datapack_import` 행이 import 감사를 맡는다. 통합은 F-043이 한다.
- 소비: F-008이 `ACCEPTED` record를 catalog로 읽는다. record를 검색·모델에 연결하는 Feature는 `data-classification`에 분류를 추가한다.

### 2.9 source event (F-023)
- 입력: `SourceObservation`(`extra="forbid"`). 원문·자유 텍스트·사람 이름·연락처 필드가 없다. 필드와 값 목록은 `specs/plans/F-023-plan.md` Design이 정한다.
- `source_identity` 필수 필드: `id`, `tenant_id`, `source_system`, `source_id`, `canonical_id`, `created_at`
  - `(tenant_id, source_system, source_id)`가 유일하다. 매핑은 만든 뒤 바뀌지 않는다.
- `canonical_event` 필수 필드: `id`, `tenant_id`, `canonical_subject_id`, `event_type`, `occurred_on`(null 허용), `status`, `review_reason`(null 허용), `created_at`
- `source_event` 필수 필드: `id`, `tenant_id`, `source_system`, `source_event_id`, `event_type`, `subject_source_id`, `channel_ref`(null 허용), `occurred_at`(null 허용), `observed_at`, `source_ref`, `payload_hash`, `canonical_event_id`, `recorded_at`
  - `(tenant_id, source_system, source_event_id)`가 유일하다.
  - 같은 키·같은 hash는 기존 결과를 반환하고, 다른 hash는 `SOURCE_EVENT_CONFLICT`로 거부하며 아무것도 바꾸지 않는다.
- `source_event_alias`: `same_as`로 예고된 다른 채널의 사건 키 → `canonical_event_id`다. 도착 순서와 무관하게 병합하기 위해 둔다. `(tenant_id, source_system, source_event_id)`가 유일하다.
- 상태: `NORMALIZED`, `NEEDS_REVIEW`(사유: `IDENTITY_CONFLICT`, `LINK_MISMATCH`, `POSSIBLE_DUPLICATE`). 생성 후 바꾸지 않는다. 해소 절차는 후속 Feature가 정한다.
- 병합 규칙(2026-11-30 Product Owner 결정):
  - 신원은 명시 링크(`subject_links`)로만 병합한다. 이름·이메일 등 속성으로 추정하지 않는다.
  - 사건은 명시 링크(`same_as`)로만 병합한다. 링크 없이 다른 채널에서 같은 (canonical 지원자, event_type, occurred_on)이 오면 `POSSIBLE_DUPLICATE`로 둔다.
- ATS 매핑이 없는 것은 오류나 검토 사유가 아니다(F-023-AC-02).
- 관측 처리는 case·outbox·HireConfirmedEvent를 만들지 않는다(원칙 2).
- `audit_record`는 쓰지 않는다. `source_event`의 `recorded_at`·`payload_hash`가 수집 기록이다.
- 소비:
  - F-024 adapter가 생산한다.
  - F-004·F-010은 `NORMALIZED` canonical event를 읽는다. `NEEDS_REVIEW`는 제외하거나 검토 대상으로 표시한다.
  - source ID를 검색·모델·로그에 연결하는 Feature는 `data-classification`에 분류(RESTRICTED)를 추가한다.

## 3. HireConfirmedEvent 경계
상세 필드는 [hire-confirmed-event.md](hire-confirmed-event.md)를 본다. 필드 등급·보관·삭제·목적별 allowlist는 [data-classification.md](data-classification.md)(F-027)를 본다.

| 단계 | 책임 Feature | 규칙 |
|---|---|---|
| 생산 | F-006 | 서버 인증 HR actor가 입사의사·필수 확인 근거를 승인한 뒤에만 생산한다. 최종합격 통보로는 생산하지 않는다 |
| 전송 | F-006 → F-007 | allowlist 16개 필드만 전송한다. actor와 승인 여부는 payload에 넣지 않고 `hire_confirmation`에 둔다 |
| 소비 | F-007 | `HireConfirmedEvent` 모델로 allowlist를 재검증한다. case·event·outbox·audit를 한 트랜잭션에 저장한다 |
| 중복 | F-007 | 같은 `event_id`·같은 hash면 기존 case(200)를 반환한다. 같은 `event_id`·다른 hash면 409이고 데이터를 바꾸지 않는다 |
| 거부 | F-007 | 필드 추가(금지 필드·자체 승인 플래그 포함), 미지원 `schema_version`, `start_on < confirmed_on`은 422이고 값을 반사하지 않는다 |

계약 테스트: `tests/contracts/test_hire_confirmed_event_contract.py`

## 4. Alembic revision 순서
공통 DB migration을 동시에 고치지 않도록 revision 번호를 미리 배정한다.

| revision | Feature | 내용 |
|---|---|---|
| 0001 | (legacy G1) | 현행 5개 테이블 |
| 0002 | F-022 | `tenant_id`(기존 4개 테이블), `audit_record.actor_role`, `case_access` |
| 0003 | F-028 | outbox 내구성 필드, `idempotency_key` |
| 0004 | F-003 | `task_instance`, `onboarding_case.tasks` 이관 |
| 0005 | F-002 | `datapack_import`, `datapack_record` |
| 0006 | F-010 | `evidence_record`, `task_evidence_link` |
| 0007 | F-006 | `hire_confirmation` |
| 0008 | F-012 | `action_proposal`, `approval` |
| 0009 | F-023 | `source_identity`, `canonical_event`, `source_event`, `source_event_alias` |

- `tenant_id`는 revision 순서에 의존하지 않게 한다.
  - 새 테이블을 만드는 migration(0003 이후)은 자기 테이블에 `tenant_id`(String(80), NOT NULL)를 직접 정의한다.
  - 0002(F-022)는 0001의 기존 테이블에만 `tenant_id`를 추가하고 합성 기본값으로 채운다.
  - 그래서 F-002·F-003은 F-022보다 먼저 머지되어도 된다.
- 배정 순서와 다르게 머지될 수 있다. 그때는 늦게 머지하는 PR이 머지 전에 `down_revision`을 현재 head로 고친다. 번호는 파일명 접두어일 뿐 적용 순서를 보장하지 않는다.
- head는 항상 1개다. `tests/contracts/test_migration_heads.py`가 이를 검사한다.
- 표에 없는 Feature가 migration을 만들어야 하면 0009부터 쓰고 이 표에 추가한다.

## Change Log
- 2026-11-29: v1 작성(F-020).
- 2026-11-29: 독립 리뷰를 반영했다.
  - approval 소비 시점을 실행 요청(outbox 적재)으로 정했다. 요청 actor 확인을 추가하고, worker 재시도 규칙을 정했다.
  - proposal이 SUPERSEDED되면 연결된 approval을 REVOKED로 바꾸게 했다.
  - outbox `idempotency_key`에 `approval_id`를 넣었다.
  - audit 선택 필드를 추가했다.
  - `tenant_id` migration 의존을 없앴다.
  - case 입력 위치, task 전이 문구, outbox 소문자 사유를 명시했다.
- 2026-11-29: F-022 Plan 승인에 따라 principal·case 접근 규칙, `case_access`, `audit_record.actor_role`을 추가했다. 0002 내용을 구체화했다.
- 2026-11-29: F-027 Plan 승인에 따라 데이터 분류 계약(`data-classification.md`) 참조를 §3에 추가했다.
- 2026-11-29: F-028 Plan 승인에 따라 outbox `last_error`, `mock_receipt.idempotency_key`, fencing 규칙을 추가했다. `action`→`action_type`, `case_id` 유일 제거를 반영했다.
- 2026-11-29: F-003 Plan 승인에 따라 task 보조 필드(`review_reason`, `hold_from_status`)와 사람·시스템 전이 구분을 추가했다. 0004에서 `onboarding_case.tasks` JSON을 `task_instance`로 옮기고 컬럼을 제거한다. `audit_record`에 선택 필드 `from_status`·`to_status`·`policy_version`·`target_type`·`target_id`를 추가한다.
- 2026-11-30: F-002 Plan 승인에 따라 §2.8 datapack 계약(`datapack_import`·`datapack_record`, 상태·유일성·충돌 규칙)을 추가했다. 0005 내용을 구체화했다.
- 2026-11-30: F-023 Plan 승인에 따라 §2.9 source event 계약(`source_identity`·`canonical_event`·`source_event`·`source_event_alias`, 병합·충돌 규칙)을 추가하고 §4에 0009를 배정했다.
