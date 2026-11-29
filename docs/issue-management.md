# Issue Management
이 문서는 GitHub Issue·Project 관리 절차의 원본이다. GitHub가 프로젝트 관리의 Single Source of Truth이고, Notion은 GitHub 정보를 동기화해 보여주는 곳이다. 개발 절차는 [development-workflow.md](development-workflow.md)를 따른다.

| 항목 | 값 |
|---|---|
| Repository | `the-first-fde/onboarding` (PUBLIC) |
| Project | Organization `the-first-fde`의 "HR AX" (number `1`) |
| Milestones | `M0 · Project Foundation`, `M1 · Core Engine`, `M2 · Recruitment to Onboarding`, `M3 · Evidence-driven Onboarding`, `M4 · Agentic Intelligence SPRINT 2`, `M5 · Integration & Evaluation`, `Post-MVP` |

## 1. Issue Types
```text
Epic
├── Feature
├── Feature
└── Task
```
| Type | 책임 | 제목 형식 |
|---|---|---|
| Epic | 주요 개발 영역과 목표. 하위 Issue로 진행률을 판단한다 | `[EPIC-NN] ...` |
| Feature | 독립적으로 구현·검증할 수 있는 기능 | `[FEAT-NNN] ...` (본문 Feature ID `F-NNN`) |
| Task | 인프라·명세·조사·평가·테스트 작업 | Issue 본문의 작업 식별자를 따른다 |
| Bug | 기존 기능의 결함 수정 | 관련 Feature ID를 본문에 적는다 |

- Parent/Sub-issue는 작업 계층이다. Blocking Dependency(`Blocked by`)는 구현 선행 관계다. 둘을 섞지 않는다.
- Feature ID의 기준은 Issue다. 로컬 legacy Spec(`specs/features/F-001.md`~`F-018.md`)과의 대응은 F-019(#21)에서 정한다.

## 2. Fields
| 정보 | 위치 | 비고 |
|---|---|---|
| Status | Project field `Status` | `Backlog`, `Ready`, `In progress`, `In review`, `Done` |
| Priority | Organization Issue Field `Priority` | `P0`, `P1`, `P2`. Project의 `Priority` field는 옵션이 없어 쓰지 않는다 |
| Effort | Organization Issue Field `Effort` | `High`, `Medium`, `Low` |
| Track | Project field `Track` | `Foundation`, `Core`, `Data`, `Recruitment`, `Handoff`, `Onboarding`, `Agent`, `Evidence`, `Knowledge`, `Frontend`, `Evaluation`, `DevOps` |
| Size | Project field `Size` | `XS`~`XL` |
| Feature ID | Issue 제목·본문 | Project의 `Feature ID` field는 현재 비어 있다 |
| Milestone | Repository milestone | 날짜 설정을 바꾸지 않는다 |
| Blocked | `status:blocked` label | 외부 승인·데이터·권한 부족에만 쓴다 |

이름과 대소문자는 GitHub에 등록된 값을 그대로 쓴다. 위 값은 2026-11-28에 조회했으며, 쓰기 전에 다시 조회한다.

## 3. Status Lifecycle
| Status | 의미 | 전환 기준 |
|---|---|---|
| Backlog | 개발 대기 | 등록됐지만 착수 조건 미충족 |
| Ready | 개발 준비 완료 | Definition of Ready 충족 |
| In progress | 개발 중 | 사람이 Plan을 승인하고 구현에 착수 |
| In review | 리뷰·검증 중 | 구현과 자체 검증 완료, PR 생성 |
| Done | 완료 | Definition of Done 충족과 사람의 최종 승인 |
| Status 없음 | 상태 미지정 | 정상 개발 상태로 쓰지 않는다 |

```text
Backlog → (DoR) → Ready → (Plan Approval) → In progress → (Implementation / Self Verification)
→ In review → (DoD / Human Approval) → Done → (GitHub Automation) → Closed
```
- 별도의 Verification 상태는 없다. 코드 리뷰, AC 검증, 통합 테스트, 최종 수용 검증은 모두 `In review`에 포함한다.
- 리뷰·검증이 실패하면 `In review` → `In progress`로 되돌린다.

## 4. Definition of Ready
모두 충족해야 `Ready`로 바꾼다.
- [ ] 독립적인 Feature ID 또는 작업 식별자가 있다.
- [ ] 관련 Feature Spec이 있고 확정됐다.
- [ ] 요구사항이 명확하다.
- [ ] Acceptance Criteria를 검증할 수 있다.
- [ ] 선행 Issue와 Blocking Dependency가 해결됐다.
- [ ] 필요한 데이터·도구·접근 권한이 있다.
- [ ] 구현 범위와 Out of Scope가 명확하다.
- [ ] 공통 아키텍처·데이터 계약과 충돌하지 않는다.
- [ ] Feature 하나의 단위로 구현·검증할 수 있다.

명세 작성이 목적인 Task는 그 Task에 맞는 수용 기준을 적용한다. "작성할 명세가 이미 있어야 한다" 같은 순환 조건을 만들지 않는다. Priority는 중요도이고 Ready는 착수 가능 여부다. P0라는 이유만으로 Ready로 바꾸지 않는다.

## 5. Definition of Done
모두 충족해야 `Done`으로 바꾼다. 해당 없는 항목은 이유를 적고 N/A로 표시한다. 문서·조사 작업은 그 성격에 맞는 검증 기준을 적용한다.
- [ ] 승인된 Feature Spec의 기능을 구현했다.
- [ ] Plan을 지켰거나 변경 이유를 기록했다.
- [ ] 모든 Acceptance Criteria를 검증했다.
- [ ] 필요한 Unit·Integration·E2E·보안 테스트를 통과했다.
- [ ] 기존 기능의 Regression을 확인했다.
- [ ] 코드 리뷰 지적 사항을 해결했다.
- [ ] 관련 문서와 명세를 최신화했다.
- [ ] Feature ID와 Issue의 추적성을 유지했다.
- [ ] 테스트 결과와 검증 증거를 기록했다.
- [ ] 필요한 PR이 머지됐다.
- [ ] 사람이 최종 완료를 승인했다.

에이전트는 자기 구현 결과를 스스로 최종 승인하지 않는다.

## 6. Status Transition Authority
| 전환 | 에이전트가 수행할 수 있는 조건 |
|---|---|
| Status 없음 → Backlog | 관리 대상 신규 Issue에 Status가 없음을 확인 |
| Backlog → Ready | DoR과 Dependency 검증 완료 |
| Ready → In progress | 사람의 구현 착수(Plan) 승인 |
| In progress → In review | 구현과 자체 테스트 완료, PR 생성 |
| In review → In progress | 리뷰 또는 검증 실패 |
| In review → Done | DoD 충족과 사람의 명시적 완료 승인 |
| Done → Closed | GitHub Automation에 맡긴다 |
| Done → 다른 상태 | 사람의 승인 필요 |

- 바꾸기 전후의 값을 실제 GitHub에서 조회한다. API 호출이 성공했다고 상태가 바뀌었다고 단정하지 않는다.
- Project의 `Auto-close issue` 자동화는 Status가 `Done`이 되면 Issue를 닫는다. 최종 승인 전에는 `Done`으로 바꾸지 않는다.

## 7. Selecting the Next Issue
작업 전에 Project를 조회해 Priority, Milestone, Status, Feature ID, Track, Parent Issue, Blocking Dependency, 다른 에이전트·개발자의 진행 작업(Assignee, `In progress`), 브랜치·worktree 충돌 가능성을 확인한다.

선정 순서:
1. Dependency 충족 여부
2. Definition of Ready 충족 여부
3. Priority (P0: MVP 필수·핵심 개발, P1: 운영 가능성·완성도, P2: 고도화·장기 확장)
4. Milestone
5. Critical Path에 미치는 영향
6. 병렬 개발 가능성

Issue 번호나 등록 순서만으로 정하지 않는다. 다음 Issue를 제안하는 것과 구현을 시작하는 것은 다르다. 구현은 사람의 Plan 승인 뒤에만 시작한다.

## 8. Dependencies and Blocked
선행 관계 예:
```text
F-003 공통 Task Engine (#43) ─┐
F-006 입사확정 검증 (#53)   ─┼→ F-007 자동 온보딩 handoff 소비 (#54)
F-028 Transactional outbox (#44) ─┘
```
- 선행 작업의 필수 계약과 구현이 검증되지 않았으면 후행 Issue를 `Ready`로 바꾸지 않는다.
- Issue 간 차단은 GitHub Issue Dependency(`Blocked by`)로 관리한다.
- 외부 승인·데이터 부족·접근 권한 부족은 `status:blocked` label로 관리하고, 원인과 해결 조건을 Issue 댓글로 남긴다. 해결되면 label을 지운다.
- 진행 중인 Issue가 막혀도 Status를 무조건 바꾸지 않고 차단 사유를 따로 관리한다. Blocked Status나 중복 Project field를 만들지 않는다.

Issue 하나가 최종 완료되면:
1. 그 Issue에 의존하는 Issue를 조회한다.
2. 남은 Blocking Dependency를 확인한다.
3. DoR을 다시 검증한다.
4. 착수 가능한 Issue를 `Ready`로 바꾼다.
5. 다음 후보를 Priority·Milestone 기준으로 제안한다.

Dependency 해소와 새 기능 구현 착수는 별개다.

## 9. GitHub CLI
`gh`를 우선 쓰고, 지원하지 않는 기능은 `gh api`(REST/GraphQL)를 쓴다.

```bash
gh auth status
gh issue list -R the-first-fde/onboarding
gh issue view <number> -R the-first-fde/onboarding
gh project field-list 1 --owner the-first-fde
gh project item-list 1 --owner the-first-fde
gh project item-edit --project-id <id> --id <item-id> --field-id <field-id> --single-select-option-id <option-id>
gh pr create / gh pr view / gh pr checks
gh api graphql   # Sub-issue, Blocked by, Organization Issue Field
```

- 인증 계정, 대상 저장소, Organization·Project 권한을 먼저 확인한다.
- Project ID, Item ID, Field ID, Option ID는 매번 API로 조회한다. 추측하지 않는다.
- 조직 Issue Field(Priority·Effort)와 Project custom field를 구분하고, 조직 Issue Field는 지원되는 API를 확인한 뒤 쓴다.
- 바꾸기 전후 상태를 조회한다. 실패한 호출을 성공으로 간주하지 않는다. 다시 시도하기 전에 실제 상태를 확인해 중복 변경을 막는다.
- 인증 범위를 넓히지 않는다. 토큰과 비밀값을 출력하거나 파일에 적지 않는다.
- 기존 Issue의 Priority·Milestone·Track·Label을 정당한 이유 없이 바꾸지 않는다. Issue Type, Project field, Label, Workflow를 임의로 만들거나 지우지 않는다.

## 10. Pull Requests
- 제목에 Feature ID를 넣는다: `[FEAT-NNN] ...`.
- 본문은 `.github/pull_request_template.md` 형식으로 쓰고 구현 내용, 변경 범위, 테스트 결과, AC 충족 여부, NOT RUN 항목을 적는다.
- Issue는 `Refs #N` 또는 `Related to #N`으로 연결한다. `Closes`·`Fixes`·`Resolves`는 쓰지 않는다(최종 승인 전 자동 종료 방지).
- PR을 만들 때 메타데이터를 함께 지정한다. 값은 연결된 Issue에서 가져온다.
  - Assignee: PR 작성자(`--assignee @me`)
  - Labels: 연결된 Issue의 label과 같게 지정한다. `status:blocked`는 옮기지 않는다
  - Milestone: 연결된 Issue의 Milestone
  - Project: PR은 Project에 추가하지 않는다. Issue가 Project의 추적 단위이며, PR 카드를 따로 두면 Status가 중복된다
  - Reviewer: 작성자 외 리뷰어가 있을 때만 지정한다
  - Issue에 Milestone·label이 없으면 PR에서 비워 두고 본문 "남은 문제"에 적는다
- 리뷰를 요청하기 전에 자체 검증을 끝낸다. PR 연결이나 머지만으로 Issue를 완료 처리하지 않는다.
- PR이 여러 개 필요한 Issue는 관련 작업 전체를 검증한 뒤 Done을 요청한다.

## 11. Epics
- 하위 Issue의 상태로 Epic 진행률을 판단한다. Sub-issue 하나가 끝났다고 Epic을 Done으로 바꾸지 않는다.
- 하위 Issue의 범위와 Epic의 Definition of Done을 따로 검증한다. 필수 하위 Issue가 남아 있으면 완료 처리하지 않는다.
- P1·P2 후속 범위가 포함된 Epic은 MVP 완료와 Epic 전체 완료를 구분한다.
- Epic도 사람의 최종 승인 없이 Done으로 바꾸지 않는다.

## 12. Notion Sync
GitHub Issue·Project 정보는 `.github/workflows/notion-sync.yml`과 `scripts/collaboration/`이 Notion으로 단방향 동기화한다(Issue 이벤트 시, 15분 주기). 상세는 [collaboration-integration-guide.md](collaboration-integration-guide.md).
- Notion에서 Issue 상태를 바꾸지 않는다. Project Status 이름과 대소문자를 유지한다(동기화가 `Backlog`, `Ready`, `In progress`, `In review`, `Done`만 인식한다).
- `.github` workflow와 동기화 코드는 별도 Feature 없이 고치지 않는다.
- GitHub 상태 변경 성공과 Notion 동기화 성공을 구분한다. 확인하지 않은 동기화 결과를 성공으로 보고하지 않는다. 실패하면 원인을 조사해 보고한다.
- 공개 저장소에 실제 고객사 내부 자료, 인사 개인정보, 인증 정보, 데이터팩 원문을 적지 않는다.
