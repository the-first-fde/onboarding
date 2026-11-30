# F-002. 데이터팩 import 및 검증

## Metadata
- Feature ID: F-002
- GitHub Issue: #37 `[FEAT-002] 데이터팩 import 및 검증`
- Parent Epic: #23 `[EPIC-02] Data Integration`
- Priority: P0
- Milestone: M1 · Core Engine
- Track: Data

## Objective
데이터팩 원천 파일은 manifest로 받는다. 등록된 원천과 kind 스키마로 검증하고, 검증을 모두 통과한 파일만 정규화된 record로 적재한다. 이번 Feature가 지원하는 kind는 DP-03 온보딩 체크리스트 양식(`onboarding_checklist_template`) 하나다. 실행 진입점은 서비스 함수와 운영자 CLI다.

## Why
PRD의 목표는 근거 없는 업무 생성 0건이다. 현재 ON-01~56 정의(`workflows/onboarding-v3.2.json`)는 수동으로 정규화한 것이고, 출처·버전·필수 필드·중복을 검증하는 경로가 없다(원칙 1, 8). 후속 Feature들(F-008 catalog 적재, F-023 Source Event 정규화, F-013 wiki 검수)도 검증된 원천 입력을 전제로 한다. 민감 필드나 미확인 원천은 업무와 모델 입력에 들어가기 전에 막아야 한다(원칙 3, D6).

## Requirements
- THE SYSTEM SHALL manifest를 `DATAPACK_ROOT`(없으면 현재 작업 디렉터리) 아래에서만 읽는다. 밖이면 열지 않고 거부한다.
- THE SYSTEM SHALL `policies/datapack-sources.json`에 등록된 `source_ref`·kind만 읽는다. 미등록 원천은 파일을 열지 않고 격리한다.
- THE SYSTEM SHALL kind 스키마(헤더 매핑, 필수 키, ID 패턴, 실행 상태 열)로 헤더와 각 행을 결정론적으로 검증한다.
- THE SYSTEM SHALL 파일 단위 all-or-nothing으로 적재한다. 오류가 하나도 없는 파일만 `ACCEPTED`로 두고 record를 저장한다.
- THE SYSTEM SHALL 행별 오류를 행 번호·오류 코드·정규 열 키로만 보고한다. 셀 값과 미지 헤더 원문은 보고서·로그·stdout·DB에 넣지 않는다.
- THE SYSTEM SHALL `(tenant_id, source_ref, version, content_hash)`로 import의 중복 여부를 판정한다. 같은 입력을 재전송하면 새 행을 만들지 않는다.
- THE SYSTEM SHALL import 결과와 record를 한 트랜잭션에 저장한다(원칙 9).

## Acceptance Criteria
- F-002-AC-01: WHEN synthetic 데이터팩을 적재하면 THE SYSTEM SHALL manifest 스키마·등록 출처·버전·헤더·필수 필드·ID 형식·중복 ID를 검증하고, 행별 오류 수를 코드별로 보고한다. 오류가 없는 파일만 `ACCEPTED`이고 record 수가 행 수와 같다.
- F-002-AC-02: IF 금지 헤더·민감 값 패턴·미등록 원천·pack 루트 밖 경로·`DATAPACK_ROOT` 밖 manifest가 있으면 THEN THE SYSTEM SHALL 해당 파일을 `QUARANTINED` 또는 `REJECTED`로 두고 record를 0건 저장한다. 셀 원문은 보고서·로그·stdout·DB에 전달하지 않는다.
- F-002-AC-03: WHEN 정상·거부·중복·실패 경계를 합성 fixture로 검증하면 THE SYSTEM SHALL 예상/실제 결과와 PASS/FAIL/NOT RUN을 기록한다. 같은 입력을 재import하면 추가 행이 0건이다. 같은 버전에 다른 내용이 오면 변경 0건으로 거부한다. 저장 중 실패하면 롤백한다. 미검증 결과는 성공으로 표시하지 않는다.

## Do Not Touch
- `.github/`, `.git/`, `compose.yaml`, `scripts/`
- `apps/backend/hr_ops/api.py`, `contracts.py`, `auth.py`, `worker.py`, `tasks.py`, `data_policy.py`
- `workflows/onboarding-v3.2.json`(catalog 교체는 F-008)
- 실제 데이터팩 `FF_HR*`, `knowledge/raw`, `.env`·비밀값

## Out of Scope
- DP-03 외 kind(수습평가·근태·개인 예시·Markdown 문서). 미등록이므로 격리된다.
- HTTP API 업로드와 RBAC(필요하면 별도 Feature)
- ON-01~56의 56개 완전성 검사, catalog 적용, 업무 생성(F-008)
- record의 검색 색인·모델 입력 연결과 그 분류(F-013, F-042)
- 실제 데이터팩 실행(사람 승인 필요, 이번 검증에서는 NOT RUN)
- 통합 감사 로그(F-043)

## Dependencies
- 선행 Feature·Issue: F-001(#34), F-020(#33), F-027(#42). 모두 닫혔다.
- 외부 조건: 없다. 합성 fixture만 쓴다.

## Verification
| AC | 검증 방법 | 기대 결과 |
|---|---|---|
| F-002-AC-01 | `tests/datapack/test_datapack_import.py` unit·integration | 정상 파일 ACCEPTED·record 수 일치, 오류 코드별 건수 일치 |
| F-002-AC-02 | 같은 파일 + caplog·capsys·DB 조회 | QUARANTINED/REJECTED, record 0, 합성 marker 값 미노출 |
| F-002-AC-03 | 재import·충돌·rollback·migration 왕복·CLI 종료 코드 | 추가 행 0, 변경 0, 롤백, `alembic check` 차이 없음 |

## Open Questions
- Q1: "양식 kind에는 실행 상태(`완료`, `완료일`) 값이 없어야 한다"는 규칙과 필수 키 선택은 제품 제안값이다. 회사 규칙 근거가 없다. 기준일(`due_rule`)이 비어 있는 행은 거부하지 않는다. 기한 판단은 F-003·F-009의 `NEEDS_REVIEW` 규칙에 맡긴다.
- Q2: 파일 크기 1 MiB, 행 1,000개 한도는 기술 기본값이다.
- Q3: 민감 값 패턴(이메일·전화·주민번호)은 보조 검출이다. 완전성을 보장하지 않는다.

## References
- `specs/constitution.md` 원칙 1, 3, 4, 8, 9, D6
- `specs/contracts/domain-contracts.md` §2.8, §4(0005)
- `specs/contracts/data-classification.md`, `policies/data-classification.json`(`forbidden`)
- `docs/source-register.md` DP-03(헤더 구조만 확인. 행 원문은 복사하지 않았다)
