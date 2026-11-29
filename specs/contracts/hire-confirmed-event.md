# HireConfirmedEvent v1 · G0 핵심 계약
계약 상태: F-020(#33)에서 v1을 확정했다. 실연동과 조직별 권한 매핑은 아직 정하지 않았다. 공통 규칙(ID·시각·오류·hash)과 다른 엔티티는 [domain-contracts.md](domain-contracts.md)를 따른다.

## 조건
최종합격은 별개 사건이다. 지원자가 입사 의사를 확정하고 HR이 근거를 검토한 뒤에만 이 이벤트를 승인한다.
입사일은 입사확정일 이전일 수 없다. buddy_id/laptop_required는 null 허용한다.
source_refs는 source register의 불투명 참조만 받으며 메일 원문·자유문·주소를 받지 않는다.

## 입력 allowlist
schema_version=1, event_type=HireConfirmedEvent, event_id(UUID), candidate_id, employee_id,
confirmed_on, start_on, team_id, leader_id, employment_type(permanent/contract),
work_mode(hybrid/office/remote), probation_months, experienced, buddy_id?, laptop_required?, source_refs[].
모든 ID는 영문/숫자/하이픈의 불투명 식별자다. 이름·개인 이메일은 이 초기 이벤트에서 제외했다.
연락처 등은 추후 승인된 전용 입력 저장소로 분리한다. onboarding accommodation 자유문도 정제 경계 확정까지 제외한다.
연봉·처우·면접 점수·레퍼런스 원문·제공자 이름·이력서·수습 확인 원문은 extra=forbid로 거부한다.

## 승인과 전달
POST /api/hire-confirmations는 demo HR 토큰 소유자를 server actor demo-hr로 식별한다.
입력 payload hash + actor + case를 audit에 결합한다. 현재는 이 직접 승인 endpoint만 구현했다.
실행 승인의 expiry/revoke/reapproval은 F-012에서 구현한다. HR 도메인 승인 기록(`hire_confirmation`)은 F-006이 분리한다.
GET /api/cases, GET /api/cases/{id}, POST /api/mock-worker/tick도 같은 demo 인증이 필요하다.
인증 실패 403, 계약 오류 422(본문 값 미노출), 충돌 409. 같은 이벤트/동일 payload 재수신은 같은 case 200.
같은 지원자에 다른 event_id는 자동 갱신하지 않고 409/검토 대상으로 남긴다.

## 생산자·소비자 경계 (F-020)
- 생산자는 F-006이다. 서버 인증 HR actor가 근거를 승인한 뒤에만 이벤트를 만든다. actor와 승인 여부는 payload가 아니라 `hire_confirmation`에 기록한다.
- 소비자는 F-007이다. 받은 payload를 `HireConfirmedEvent` 모델(`extra=forbid`, `frozen`)로 다시 검증하고, case·event·outbox·audit를 한 트랜잭션에 저장한다.
- 요청에 `hr_approved`·`actor` 같은 자체 승인 필드가 있으면 422로 거부한다. 무시하고 넘어가지 않는다.
- `schema_version`은 1만 받는다. 다른 값은 422다. 버전을 올릴 때는 이 문서와 `.schema.json`을 함께 바꾸고 소비자 Plan의 재승인을 받는다.

## payload hash
`sha256(json.dumps(event.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()`. 검증된 모델을 정규화한 값이 대상이고 요청 바이트가 아니다. 그래서 키 순서나 공백만 다른 재전송은 같은 hash가 된다. 같은 event_id에 hash가 다르면 409다.

## 계약 테스트
`tests/contracts/test_hire_confirmed_event_contract.py`가 다음을 고정한다.
- `.schema.json`과 모델 사이의 drift
- allowlist 16개 필드
- 금지 필드 422와 값 무반사
- 미지원 버전 422
- 동일 payload 재수신 시 200, 같은 키·다른 내용 409
- 서버 actor와 hash 규칙

## EARS
- WHEN 최종합격 통보만 관측된다 THE SYSTEM SHALL 입사확정 이벤트나 온보딩을 생성하지 않는다.
- WHEN 인증된 HR이 유효한 이벤트를 승인한다 THE SYSTEM SHALL case/event/outbox/audit를 원자적으로 저장한다.
- WHEN 동일 event_id와 동일 payload가 다시 온다 THE SYSTEM SHALL 기존 case를 반환하고 outbox를 늘리지 않는다.
- WHEN 동일 event_id의 내용이 바뀐다 THE SYSTEM SHALL 409를 반환하고 기존 데이터를 유지한다.
- WHEN 허용되지 않은 필드가 온다 THE SYSTEM SHALL 입력을 거부하고 오류에 입력 값을 반사하지 않는다.

ON-01~03 기한은 입사확정+2일이다. 초기 구현은 이 세 가지의 PENDING task만 생성한다.
56개 전체 생성 및 역사적 v3 판 선택은 아직 구현하지 않았다.
