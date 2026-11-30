# F-003. 공통 Task Engine

## Metadata
- Feature ID: F-003
- GitHub Issue: #43 `[FEAT-003] 공통 Task Engine`
- Parent Epic: #24 `[EPIC-03] Workflow & Event Engine`
- Priority: P0
- Milestone: M1 · Core Engine
- Track: Core

## Objective
`onboarding_case.tasks`의 임시 JSON을 `task_instance` 테이블(계약 §2.2)로 옮긴다. 업무의 생성·상태 전이·감사를 결정론적 엔진 하나로 처리한다. 근거 없는 기한·조건은 추정하지 않고 `NEEDS_REVIEW`로 남긴다.

## Why
PRD 성공 조건은 "업무 생성·기한·조건 정확도 100%, 근거 없는 완료 0, 중복 생성 0"이다. 현행 JSON 구조에는 문제가 세 가지 있다.
- 전이 규칙·감사·유일성이 없다.
- 근거 없는 `confirmed_on + 2일` 기한을 채운다(원칙 1, 4, 7 위반).

F-007·F-008·F-009·F-010이 이 엔진 위에서 업무를 만들고 갱신한다.

## Requirements
- THE SYSTEM SHALL 업무 상태를 계약 §2.2의 허용 전이로만 바꾼다. 전이 판정은 테스트 가능한 순수 함수로 한다.
- THE SYSTEM SHALL 상태 전이마다 actor·actor_role·이전/이후 상태·`policy_version`·대상 task를 audit에 남긴다. 상태 변경과 audit는 같은 트랜잭션이다.
- THE SYSTEM SHALL 업무를 `(case_id, template_id, policy_version)` 유일 키로 만든다. 같은 입력이 다시 와도 기존 업무를 바꾸지 않고 반환한다.
- WHERE 기한 근거가 없으면 THE SYSTEM SHALL `due_on`을 null로 두고 `NEEDS_REVIEW(DUE_RULE_UNKNOWN)`로 만든다.
- WHERE 적용 조건을 알 수 없으면 THE SYSTEM SHALL 업무를 삭제·생략하지 않는다. `NEEDS_REVIEW(CONDITION_UNKNOWN)`로 만든다.
- THE SYSTEM SHALL `EVIDENCE_FOUND`·`COMPLETED`로의 전이를 시스템 actor에만 허용한다. 사람의 체크 표시로는 완료되지 않는다(원칙 7).
- WHILE `due_on`이 null이면 THE SYSTEM SHALL `NEEDS_REVIEW`·`BLOCKED` 밖으로 나가는 전이를 거부한다.
- THE SYSTEM SHALL 사람의 상태 전이 API를 HR 역할에만 허용한다. 대상 case·task는 principal의 tenant 안에서 조회한다(원칙 6).

## Acceptance Criteria
- F-003-AC-01: WHEN 업무 상태가 전이되면 THE SYSTEM SHALL 허용 전이·정책 버전·actor·감사 기록을 트랜잭션으로 보존한다. IF 허용되지 않은 전이·충돌·권한 밖 요청이면 THEN THE SYSTEM SHALL 상태와 audit를 바꾸지 않고 409/403/404/422로 거부한다.
- F-003-AC-02: WHEN 조건·기한 규칙을 알 수 없으면 THE SYSTEM SHALL 추정 완료·삭제 없이 `NEEDS_REVIEW`로 남긴다. 같은 입력이 다시 와도 중복 생성이 0건임을 검증한다.
- F-003-AC-03: WHEN 정상·거부·중복·실패 경계를 합성 fixture로 검증하면 THE SYSTEM SHALL 예상/실제 결과와 PASS/FAIL/NOT RUN을 기록한다. 미검증 결과는 성공으로 표시하지 않는다.

## Do Not Touch
- `.github/`, `.git/`, `compose.yaml`, `scripts/`
- `apps/backend/hr_ops/contracts.py`, `auth.py`, `worker.py`
- 실제 HR 원본, `knowledge/raw`, 실제 외부 시스템, `.env`·비밀값

## Out of Scope
- 기한·진행률·overdue 계산(F-009)
- ON-01~56 catalog와 적용 판정(F-008)
- evidence 저장·검증(F-010)
- 완료 정정(F-040)
- case 상태 전이
- audit `action`·`recorded_at` 보강(F-043)
- LEADER·BUDDY의 전이 권한

## Dependencies
- 선행 Feature·Issue: F-001(#34), F-020(#33) Closed. 0003(F-028)이 현재 head다.
- F-010 선행 조건: 시스템 전용 `COMPLETED` 경로는 evidence `VERIFIED` 확인 없이 열려 있다. F-010이 확인을 추가하기 전에는 어떤 코드도 이 경로를 호출하지 않는다.
- 외부 조건: 없음(합성 fixture, SQLite). PostgreSQL smoke는 로컬 Docker가 있을 때만 실행한다.

## Verification
| AC | 검증 방법 | 기대 결과 |
|---|---|---|
| F-003-AC-01 | unit: 전이 행렬 전체. integration: 전이 API 정상·거부·권한·tenant·audit 실패 주입·재전송 | 계약 표와 일치. 거부 시 상태·audit 불변. 성공 시 전이당 audit 1건 |
| F-003-AC-02 | unit: 생성 규칙 4종. integration: 이벤트 재전송·create 반복·유일 키·due null 복귀 거부·migration 왕복 | 중복 0. unknown 업무 보존. backfill 값 보존 |
| F-003-AC-03 | `docs/verification.md` 표 | 실행 결과별 PASS/FAIL/NOT RUN |

## Open Questions
- Q1: `policy_version="g1-provisional"`은 임시 라벨이다. F-008이 catalog의 실제 버전으로 교체한다.
- Q2: LEADER·BUDDY가 업무 상태를 바꿀 수 있는지에 대한 업무 근거가 없다. HR만 허용한다(사람 결정 D2).
- Q3: migration으로 옮긴 legacy 행의 `confirmed_on + 2일` 기한은 값을 보존한다. 재검토는 F-009가 한다.
- Q4: `COMPLETED → NEEDS_REVIEW` 때 `completed_at`은 보존한다. 이 task는 사람이 되돌릴 수 없고 `BLOCKED`로만 갈 수 있다. 정정·재완료 규칙은 F-040이 정한다.

## References
- `specs/prd.md` 성공 조건, `specs/architecture.md`(업무 상태)
- `specs/contracts/domain-contracts.md` §1(오류·actor·payload hash), §2.2(task), §2.7(audit), §4(0004)
- `policies/data-classification.json`(`api_case_view`, `api_task_view`)
- legacy: `LF-004-AC1` → F-003-AC-02, `LF-004-AC2` → F-003-AC-02(`docs/feature-id-map.md`)
