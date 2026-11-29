# Development Workflow
이 문서는 Spec-Driven Development(SDD) 개발 절차의 원본이다. `AGENTS.md`·`CLAUDE.md`는 요약과 참조만 두고, 절차가 바뀌면 이 문서를 먼저 고친다. Issue·Status 관리는 [issue-management.md](issue-management.md)가 정한다.

## 1. SDD
SDD는 코드보다 요구사항과 완료 조건을 먼저 명세로 정하고, 그 명세로 계획·구현·검증하는 방법이다. 에이전트는 모호한 요청을 바로 코드로 옮기지 않고, 명세와 계획을 확인한 뒤 승인된 범위만 구현한다.

```text
Customer Problem → Constitution → PRD → Feature Spec → Implementation Plan
→ Human Approval → Implementation → Verification → Commit / PR → Human Acceptance
```

| Document / Step | 책임 | 위치 |
|---|---|---|
| Constitution | 프로젝트 공통 원칙(제품 1~12, 개발 D1~D10) | `specs/constitution.md` |
| PRD | 고객 문제, 제품 목표, 요구사항, 범위 | `specs/prd.md` |
| Architecture | 시스템 구조, 기술 경계, 데이터 계약 | `specs/architecture.md`, `specs/contracts/` |
| ADR | 주요 기술·아키텍처 선택 근거 | `specs/adr/` |
| Feature Spec | 기능 하나의 요구사항과 완료 조건 | `specs/features/F-NNN-<slug>.md` |
| Implementation Plan | 기능 하나의 구현·검증 방법 | `specs/plans/F-NNN-plan.md` |
| Implementation | 승인된 Spec·Plan의 코드 구현 | `apps/`, `tests/` 등 |
| Verification | 구현이 Spec을 충족하는지 확인 | Plan의 Implementation Log, `docs/verification.md`, PR |
| Commit / PR | 검증된 변경과 근거 기록 | Git, GitHub PR |

상위 문서와 Feature Spec이 충돌하면 임의로 하나를 골라 구현하지 않고 충돌 내용을 보고한다.

### Feature ID
- Feature ID의 기준은 GitHub Issue다. Issue 제목은 `[FEAT-NNN]`, 본문의 Feature ID는 `F-NNN`이며 같은 번호를 가리킨다.
- 구 로컬 명세 F-001~018은 F-019(#21)에서 `specs/legacy/`의 `LF-001`~`LF-018`로 옮겼다. 번호가 같아도 GitHub의 F-NNN과 의미가 다르다. legacy 파일을 새 Feature의 명세로 쓰지 않는다. `docs/feature-id-map.md`에서 대응 AC를 찾아 새 Spec의 References에 `LF-NNN-ACn`으로 출처를 적고 옮긴다.

## 2. 1+1+1+1+1 원칙
```text
1 Feature + 1 File + 1 Conversation + 1 Plan + 1 Commit
```
기능 하나를 명세 파일 하나, 독립 대화 컨텍스트 하나, 계획 하나, 논리적 커밋 단위 하나로 관리한다. 목적은 컨텍스트 오염·요구사항 혼합·범위 확장을 막고, 기능별 검증·추적·복구를 가능하게 하며, 여러 에이전트의 충돌을 줄이는 것이다. 파일 수·대화 횟수·계획 수정 횟수·물리적 커밋 수를 무조건 하나로 제한하는 규칙이 아니다.

### One Feature
- 한 작업은 독립적으로 구현·검증할 수 있는 Feature 또는 Task 하나다. 보통 GitHub Sub-issue 하나와 Feature ID 하나에 대응한다.
- Epic 전체를 한 번에 구현하지 않는다. 현재 Issue의 Acceptance Criteria로 범위를 제한한다.
- 추가 기능이 필요하면 별도 Issue나 Spec 변경안으로 제안한다. 관련 없는 리팩터링은 하지 않는다.
- 같은 Feature에 필요한 변경이면 여러 파일을 바꿔도 된다. 예: F-007(Hiring Handoff) 작업 중 F-014(RAG)나 F-016을 구현하지 않는다.

### One File
- Feature마다 요구사항을 대표하는 Spec 파일이 하나 있다: `specs/features/F-NNN-<slug>.md`.
- 구현 코드를 파일 하나에 쓰라는 뜻이 아니다. Python·TypeScript·YAML·Markdown·테스트 파일 여러 개를 바꿀 수 있다.
- 같은 요구사항을 Issue 본문, Spec, Plan에 서로 다른 표현으로 중복 정의하지 않는다. 요구사항의 원본은 Spec이고, Issue는 요약과 Spec 링크를, Plan은 구현 방법을 담는다.

### One Conversation
- Feature마다 독립된 에이전트 컨텍스트에서 작업한다. 새 Feature는 `/clear` 또는 새 세션에서 시작한다.
- 컨텍스트를 비우기 전에 완료한 작업, 남은 문제, 테스트 결과, 변경 사항을 Plan의 Implementation Log·PR·Issue에 기록한다. 미기록 변경을 잃지 않는다.
- 새 세션에서는 Constitution, Feature Spec, 관련 Architecture·ADR, Issue를 다시 읽는다. 이전 Feature의 가정이나 임시 판단을 자동으로 이어 쓰지 않는다.
- 같은 Feature의 재개·리뷰 수정·추가 검증을 위한 후속 대화는 허용한다. 대화 횟수를 제한하는 규칙이 아니라 Feature별 컨텍스트를 격리하는 규칙이다.
- 오래 남겨야 할 지식은 대화 기록이 아니라 프로젝트 문서와 Git에 남긴다.

### One Plan
- 구현 전에 Feature마다 Plan 하나를 쓴다: `specs/plans/F-NNN-plan.md`(`specs/plans/TEMPLATE.md` 기준).
- 사람의 승인 전에는 구현을 시작하지 않는다.
- 구현 중 계획이 바뀌면 같은 Plan을 고치고 Change Log에 이유를 남긴다. 범위·데이터 계약·보안 정책·아키텍처가 바뀌면 다시 승인받는다.
- 최초 계획을 고칠 수 없다는 뜻이 아니라, Feature당 기준 계획을 하나로 유지한다는 뜻이다.

### One Commit
| 대상 | 형식 |
|---|---|
| Branch | `feat/F-007-hiring-handoff` |
| Commit | `feat(F-007): 채용 → 온보딩 handoff 소비 구현` (`type(F-NNN): 한국어 요약`) |
| Pull Request | `[FEAT-007] 채용 → 온보딩 자동 핸드오프`, 본문에 `Refs #54` |

- 서로 다른 Feature의 변경을 한 커밋에 섞지 않는다. 커밋 전에 diff를 검토하고 관련 테스트를 실행한다.
- 브랜치 안에서는 테스트 작성·구현·리뷰 수정을 커밋 여러 개로 나눠도 된다. PR은 squash merge하여 `main`에 Feature당 커밋 하나를 남기고, 리뷰 이력은 PR에 남는다.
- 이미 push한 커밋을 rewrite하거나 force push하지 않는다.
- 비밀값, 인증 정보, 개인정보, 고객사 원본 자료를 커밋하지 않는다.

### Example
| 산출물 | 값 |
|---|---|
| Feature | F-007 Hiring Handoff |
| GitHub Issue | #54 `[FEAT-007] 자동 온보딩 handoff 소비` |
| Specification | `specs/features/F-007-hiring-handoff.md` |
| Conversation | F-007 전용 Claude Code 세션 |
| Implementation Plan | `specs/plans/F-007-plan.md` |
| Branch | `feat/F-007-hiring-handoff` |
| Commit | `feat(F-007): ...` |
| Pull Request | `[FEAT-007] ...` + `Refs #54` |

## 3. Feature Spec
`specs/features/TEMPLATE.md`를 복사해 쓴다. 필수 구성은 다섯 가지다: 무엇을 구현하는가(Objective), 왜 필요한가(Why), 완료 조건(Acceptance Criteria), 건드리지 말 것(Do Not Touch), 선행 조건(Dependencies). Metadata에는 Feature ID, GitHub Issue, Parent Epic, Priority, Milestone, Track을 적는다. 이미 Spec이 있으면 먼저 읽고 고친다.

## 4. EARS
요구사항과 Acceptance Criteria는 EARS(Easy Approach to Requirements Syntax)로 쓴다.

| Type | 형식 | 예시 |
|---|---|---|
| Ubiquitous | `THE SYSTEM SHALL ...` | THE SYSTEM SHALL 업무 완료 판단의 근거를 기록한다. |
| Event-driven | `WHEN [event] THE SYSTEM SHALL [response].` | WHEN HR 담당자가 입사 확정을 승인하면 THE SYSTEM SHALL HireConfirmedEvent를 저장한다. |
| State-driven | `WHILE [state] THE SYSTEM SHALL [response].` | WHILE 승인 요청이 대기 상태이면 THE SYSTEM SHALL 외부 시스템 변경 작업을 실행하지 않는다. |
| Optional | `WHERE [condition] THE SYSTEM SHALL [response].` | WHERE 경력직 온보딩 절차가 적용되는 경우 THE SYSTEM SHALL 경력직 필수 업무를 생성한다. |
| Unwanted | `IF [condition] THEN THE SYSTEM SHALL [response].` | IF 동일한 HireConfirmedEvent가 재수신되면 THEN THE SYSTEM SHALL 입사자와 온보딩 Case를 중복 생성하지 않는다. |

Acceptance Criteria 규칙:
- 각 기준에 `F-NNN-AC-01` 형식의 ID를 붙인다. 테스트 이름에도 이 ID를 남긴다.
- 관찰·테스트할 수 있어야 하고 모호한 표현을 쓰지 않는다.
- 정상뿐 아니라 실패, 중복 실행, 권한 부족, 데이터 누락을 포함한다.
- 확인되지 않은 고객 정책이나 수치를 확정하지 않는다. Open Questions로 남긴다.
- 기준마다 검증 방법을 하나 이상 연결한다. 실행하지 않은 검증은 PASS가 아니다.

## 5. Six Steps
역할: Claude는 분석·명세·계획·리뷰·검증·Git/PR·Status를, Codex는 구현과 테스트 코드를, 사람은 계획 승인·PR 리뷰·머지·최종 완료 승인을 맡는다.

### Step 1. Clear
- 이전 Feature의 상태와 검증 결과가 기록됐는지 확인하고 `/clear` 또는 새 세션으로 시작한다.
- `git status`, 현재 브랜치, worktree를 확인하고 최신 `main`에서 Feature 브랜치를 만든다.
- 현재 Feature에 필요한 문서만 다시 읽는다.

### Step 2. Plan
- GitHub Issue, Feature Spec, Constitution, Architecture, ADR, Dependency, Acceptance Criteria를 확인한다.
- Spec이 없거나 legacy만 있으면 새 Spec을 먼저 쓴다.
- Plan에 변경 대상 파일(Scope), 구현 단계, 데이터·API 변경, 보안·개인정보 영향, AC별 검증 방법, 실패·복구 전략, 제외 항목, 위험을 적는다.

### Step 3. Judge
| 기준 | 질문 |
|---|---|
| Size | 독립적으로 구현·검증할 수 있는 크기인가? 크면 구현 전에 나눈다 |
| Direction | 고객 요구사항과 구현 방향이 맞는가? |
| Readiness | 데이터·권한·도구·선행 작업이 준비됐는가? |
| Scope | 현재 Feature 범위를 벗어나지 않는가? |
| Risk | 공통 계약·보안 정책·아키텍처에 영향을 주는가? |

### Step 4. Approve
- 사람에게 Plan 요약, 위험, Open Questions를 보고하고 구현 착수 승인을 받는다. 승인 내용(승인자, 시각, 조건)은 Plan의 Approval 섹션에 적는다.
- 승인 후 GitHub Project Status를 `In progress`로 바꾸고 Plan 상태를 `Approved`로 바꾼다.
- 승인 범위 밖의 작업은 시작하지 않는다. 계획 승인은 기능 완료 승인이 아니다.

### Step 5. Verify
- 승인된 Plan으로 구현한다(Codex 핸드오프는 `CLAUDE.md`).
- 테스트를 작성·실행하고 결과를 Acceptance Criteria와 대조한다. 실제 변경과 Plan의 Scope를 비교한다.
- 검증 증거를 Plan의 Implementation Log와 `docs/verification.md`에 남긴다. 미충족 요구사항을 숨기거나 완료로 적지 않는다.

### Step 6. Commit
- diff를 확인해 관련 없는 변경이 없는지 보고, Feature 단위로 커밋·push하고 PR을 만든다.
- Project Status를 `In review`로 바꾼다.
- 사람이 리뷰·머지하고 최종 완료를 승인하면 `Done`으로 바꾼다. 리뷰·검증이 실패하면 `In progress`로 되돌린다.
- 현재 Feature가 끝나도 다음 Feature 구현을 자동으로 시작하지 않는다. 다음 후보는 제안만 한다.

## 6. Git and Parallel Work
브랜치 이름:
```text
feat/F-NNN-<slug>    fix/F-NNN-<slug>    docs/F-NNN-<slug>
test/F-NNN-<slug>    refactor/F-NNN-<slug>
chore/<slug>         # Feature에 속하지 않는 지침·설정
```
- Feature마다 독립 브랜치 또는 worktree를 쓴다. 같은 Issue를 여러 에이전트가 중복 구현하지 않는다(Issue Assignee와 Status로 확인).
- 공통 데이터 계약·API 계약을 먼저 확정한다. 공통 DB migration, 핵심 schema, 공통 인터페이스는 동시에 고치지 않는다.
- 다른 에이전트나 사용자의 변경을 덮어쓰거나 지우지 않는다. 충돌이 나면 기존 변경의 의도부터 확인한다.
- `main` 직접 커밋, force push, PR 머지, 브랜치 삭제는 하지 않는다.

## 7. Feature Development Report
Feature 작업이 끝나면 아래 형식으로 보고한다. 실행하지 않은 테스트, 확인하지 않은 결과, 완료되지 않은 요구사항을 PASS로 적지 않는다.

```markdown
# Feature Development Report

## Identification
- Feature ID:
- GitHub Issue:
- Parent Epic:
- Branch:
- Pull Request:

## Status
- Previous Status:
- Current Status:

## Specification
- Feature Spec:
- Implementation Plan:
- Approved Scope:

## Implementation
- 구현 내용:
- 변경된 파일:
- 계획 변경 사항:

## Verification
| Acceptance Criteria | Result | Evidence |
|---|---|---|
| F-NNN-AC-01 | PASS / FAIL / NOT RUN / N/A | |

## Test Results
- Unit Test:
- Integration Test:
- E2E Test:
- Security Test:
- Regression Test:

## Git
- Commit:
- Pull Request:
- Review:
- Merge:

## Remaining Issues
- 미완료 사항:
- Blocking Dependency:
- 위험 및 확인 사항:
- 사람의 승인이 필요한 사항:

## Next Features
- 새롭게 Ready가 된 Issue:
- 추천 다음 Issue:
- 추천 이유:
```
