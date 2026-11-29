# F-019 · Constitution·PRD 확정 및 Feature ID 대응표
- GitHub Issue: #21 (Parent #22 EPIC-01) · Priority P0 · Milestone M0 · Track Foundation
- Plan: ../plans/F-019-plan.md

## 목적
GitHub 백로그의 FEAT-001~059를 Canonical Feature ID로 정하고, 기존 로컬 명세 F-001~018(이하 legacy)의 AC·계약 지식을 새 ID에 의미 기준으로 연결한다. 같은 번호로 다른 기능을 구현하는 일을 막는다.

## 배경
legacy 18개 명세는 번호가 같아도 새 백로그와 의미가 다르다(예: legacy F-001 "채용 관측과 출처 정규화" ↔ 새 F-001 "프로젝트 scaffold"). 새 백로그 전용 Feature Spec은 F-059를 빼면 아직 없다.

## 완료 조건 (EARS)
- F-019-AC1: WHEN 대응표를 검토하면 THE SYSTEM SHALL legacy 18개 명세의 AC 36개 각각을 하나 이상의 새 Feature ID에 연결하고, 대응이 없거나 범위 밖인 AC는 사유와 함께 표시한다.
- F-019-AC2: WHEN 새 Feature ID 001~059를 대조하면 THE SYSTEM SHALL 각 ID의 Issue 번호·Milestone·Priority·legacy 근거(없으면 "없음")를 기록하고 ID 중복·누락이 0건임을 보인다.
- F-019-AC3: WHEN legacy 명세 파일을 정리하면 THE SYSTEM SHALL 원문과 git 이력을 보존한 채 새 명세 파일명 규칙(`F-NNN-<slug>.md`)과 충돌하지 않는 위치로 옮기고, 저장소 안의 기존 참조 링크를 끊지 않는다.
- F-019-AC4: WHEN G0 검토 항목을 PRD에 적으면 THE SYSTEM SHALL P0 범위·제외 범위·목표 수치·최종 검토자를 명시하고, 사람이 승인하지 않은 항목은 `미승인`으로 표시한다.
- F-019-AC5: WHEN 정합성 검사를 실행하면 THE SYSTEM SHALL 정상(전부 대응)·거부(대응 누락)·중복(ID 중복)·실패(깨진 링크) 경우별 예상/실제 결과를 PASS/FAIL/NOT RUN으로 `docs/verification.md`에 기록한다.

Issue #21 AC와의 대응: Issue AC1 = 이 문서 AC1·AC2, Issue AC2 = AC4, Issue AC3 = AC5, AC3(legacy 이동)은 Issue 구현 체크리스트 항목에서 나왔다. Issue AC1의 "F-001~058"은 F-059 추가 전 문구이며 이 문서는 001~059를 대상으로 한다(Issue 본문 보정은 PR에서 제안만 한다).

## 건드리지 말 것
- `apps/`, `tests/`, `migrations/`, `workflows/`, `mcp_servers/`, `.github/`
- GitHub Issue의 Priority·Milestone·AC 본문(변경이 필요하면 제안만 한다)
- legacy 명세의 AC 문구(옮기기만 하고 고치지 않는다)
- 실제 HR 원본·데이터팩 내용

## 선행 조건
없음. PR #92(SDD 지침)가 먼저 머지되면 그 템플릿을 따른다.

## Open Questions
- Q1 (해결): legacy 파일은 `specs/legacy/`로 옮긴다.
- Q2 (해결): G0 최종 검토자는 Product Owner 1인이다(개인 프로젝트).
- Q3 (해결): PRD 목표 수치는 `미승인`으로 둔다.
