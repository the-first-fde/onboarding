# HR Agentic Operations System — Agent Guide
모든 개발 에이전트(Claude Code, Codex 등)가 따르는 공통 지침이다. 사용자 지시와 `specs/constitution.md`를 먼저 읽는다.
이 저장소(`the-first-fde/onboarding`)는 PUBLIC 개인 프로젝트다. 팀은 별도 저장소에서 작업하고 이 저장소는 열람만 한다. 공개되면 안 되는 내용은 커밋하지 않는다.

## Detailed Guides
상세 절차의 원본은 아래 두 문서다. 이 파일과 `CLAUDE.md`는 요약만 둔다.
- `docs/development-workflow.md`: SDD, 1+1+1+1+1, Feature Spec·EARS, 6걸음, Git·병렬 작업, 보고 형식
- `docs/issue-management.md`: Issue 계층, Status lifecycle, DoR/DoD, 전환 권한, Dependency, gh CLI, PR, Notion Sync

## Roles
- Claude: 요구사항 분석, 작업 선정, Feature Spec·Plan·ADR·계약, 리뷰, 검증, 커밋·PR, Issue Status 관리
- Codex: 승인된 Plan의 구현과 테스트 코드 작성(아래 "Codex Rules")
- 사람: 구현 착수(Plan) 승인, PR 리뷰·머지, 최종 완료 승인

## Development Rules
- SDD를 따른다: Constitution → PRD → Feature Spec → Plan → Human Approval → Implementation → Verification → Commit/PR → Human Acceptance. 승인된 Spec·Plan 없이 기능 코드를 쓰지 않는다.
- 1 Feature + 1 File + 1 Conversation + 1 Plan + 1 Commit을 작업 단위로 쓴다. 한 작업에서 다른 Feature를 구현하지 않고, 관련 없는 리팩터링을 하지 않는다. 파일 수·대화 횟수·계획 수정·물리적 커밋 수를 하나로 제한하는 뜻은 아니다(상세는 workflow 문서).
- Feature ID의 기준은 GitHub Issue다(`[FEAT-NNN]` = `F-NNN`). Spec은 `specs/features/F-NNN-<slug>.md`, Plan은 `specs/plans/F-NNN-plan.md`다. 구 로컬 명세는 `specs/legacy/`의 `LF-001`~`LF-018`로 보존했으며 번호가 같아도 다른 기능이다. 대응은 `docs/feature-id-map.md`를 본다.
- 상위 문서와 Spec이 충돌하거나 Spec이 모호하면 추측하지 말고 보고한다. 미확인 회사 규칙은 Open Questions로 남긴다.
- 시작할 때 git 상태, 현재 브랜치·worktree, 관련 Issue·Spec·계약·근거·선행 조건을 확인한다.

## Approval Boundaries
- 구현 착수는 사람이 Plan을 승인한 뒤에만 한다. 범위·데이터 계약·보안 정책·아키텍처가 바뀌면 다시 승인받는다.
- 에이전트는 자기 결과를 최종 승인하지 않는다. Issue를 `Done`으로 바꾸는 것은 사람의 명시적 완료 승인 뒤에만 한다.
- `main` 직접 커밋, force push, 이력 rewrite, PR 머지, 브랜치 삭제, 외부 메시지 전송은 하지 않는다.
- `.github/`과 `.git/`은 별도 Feature 없이 수정하지 않는다. Issue Type·Project field·Label·Workflow를 임의로 만들거나 지우지 않는다.

## Git and Parallel Work
- Branch: `feat|fix|docs|test|refactor/F-NNN-<slug>`, Feature에 속하지 않는 지침·설정은 `chore/<slug>`. 최신 `main`에서 만든다.
- Commit: `type(F-NNN): 한국어 요약`. PR 제목 `[FEAT-NNN] ...`, 본문에 `Refs #N`(`Closes`·`Fixes`·`Resolves` 금지). PR은 squash merge한다.
- Feature마다 독립 브랜치나 worktree를 쓰고, 같은 Issue를 여러 에이전트가 중복 구현하지 않는다. 다른 에이전트·사용자의 변경을 덮어쓰거나 지우지 않는다.
- 공통 DB migration, 핵심 schema, 공통 계약·인터페이스는 동시에 고치지 않는다.

## Security and Privacy
- 실제 `.env`, 비밀키, 토큰, HR 원본을 출력·커밋·모델 전송하지 않는다. `knowledge/raw`와 로컬 데이터팩(`FF_HR*`)은 Git 제외다.
- 합격과 입사확정을 분리한다. HR 승인 이벤트만 온보딩을 생성한다. 필드 allowlist를 우회하지 않는다.
- Python 결정론적 엔진이 상태·기한·정책·실행을 통제한다. LLM은 증거 해석과 실행안만 제안한다.
- 운영 권한은 서버에서 강제한다. 개발용 셸·파일·Git 도구를 제품 에이전트에 제공하지 않는다.

## Verification
- 가상 데이터로 정상·거부·중복·재전송·재시작 경계를 검증한다. `uv run pytest`와 `apps/frontend`의 `npm run build`를 실행한다.
- PASS / FAIL / NOT RUN / N/A와 scaffold / implemented / deferred를 구분한다. 실행하지 않은 검증을 PASS로 적지 않고, Spec 전체를 구현했다고 주장하지 않는다.

## Codex Rules
너는 구현 담당이다. Claude가 승인된 `specs/plans/F-NNN-plan.md`(Plan)와 연결된 `specs/features/F-NNN-<slug>.md`(Feature Spec)로 작업을 전달한다.

- 이번 작업의 Plan 하나만 기준으로 삼는다. Plan 상태가 `Approved`가 아니면 구현하지 않고 Log에 적고 멈춘다. Plan의 Scope에 적힌 파일만 수정한다.
- TDD: Plan의 AC별 테스트 케이스를 먼저 실패하는 테스트로 쓰고, 최소 구현 후 리팩터한다. 테스트 이름에 AC ID(예: `F-007-AC-01`)를 남긴다.
- 기존 테스트를 약하게 만들거나 삭제하지 않는다. 필요하면 Implementation Log에 사유를 적고 멈춘다.
- Python 명령은 항상 `uv run`으로 실행한다. 필요하지 않은 추상화는 만들지 않고, 주석은 WHY가 불명확할 때만 쓴다.
- 명세와 코드가 충돌하거나 명세가 모호하면 추측하지 말고 Implementation Log에 질문을 남기고 멈춘다.
- `specs/`에서는 Plan의 Implementation Log 섹션만 수정한다. `docs/`, `CLAUDE.md`, `AGENTS.md`, `.claude/`는 수정하지 않는다.

### Forbidden
- 커밋, push, PR 생성, 브랜치 생성·전환·머지, GitHub Issue·Project 변경. Plan의 Branch에서만 작업하고 다르면 Log에 적고 멈춘다.
- Scope 밖 수정, Plan에 없는 의존성 추가, 린터·포매터·테스트 설정 완화
- 실제 외부 API·DB·메일 호출, 실제 HR 데이터 사용

### Model Switch (terra → sol)
아래 중 하나에 해당하면 Implementation Log에 상황을 기록하고 작업을 중단한다. Claude가 sol로 같은 Plan을 이어서 실행한다.
- Plan의 지시나 완료 조건을 놓쳤다
- 같은 테스트 실패를 2회 연속 해결하지 못했다
- Scope 밖 수정이 반복된다

### Done Criteria
- `uv run pytest`가 통과한다. 프론트엔드를 바꿨으면 `apps/frontend`에서 `npm run build`가 통과한다.
- Implementation Log에 변경 파일, 실행한 명령과 PASS/FAIL, 남은 질문을 기록한다.
