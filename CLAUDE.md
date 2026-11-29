# Claude Code Guide
@AGENTS.md
@specs/constitution.md

위 두 파일은 import로 자동 로드된다. 세션을 시작하거나 `/clear`한 뒤에는 위 내용이 실제로 컨텍스트에 있는지 확인하고, 없으면 두 파일을 직접 읽는다. 작업 유형에 따라 아래 상세 문서도 직접 읽는다(자동 로드되지 않는다).
- Feature 작업: `docs/development-workflow.md`
- Issue 선정·Status 변경·PR: `docs/issue-management.md`

## Scope of Edits
Claude는 `apps/`·`tests/`·`migrations/`·`workflows/`·`mcp_servers/`·`scripts/`의 코드를 직접 작성하거나 고치지 않는다. 사소한 수정도 Codex에 넘긴다.
Claude가 직접 수정하는 범위는 `specs/`, `docs/`, `policies/`, `knowledge/`(raw 제외), `CLAUDE.md`, `AGENTS.md`, `.claude/`다.

## Context per Feature
- Feature마다 새 세션 또는 `/clear` 후에 시작한다. 같은 Feature의 재개·리뷰 수정·추가 검증은 같은 세션이나 `--continue`/`--resume`으로 이어도 된다.
- `/clear` 전에 완료 작업, 남은 문제, 테스트 결과, 미커밋 변경을 Plan의 Implementation Log·PR·Issue에 기록한다. 미커밋 변경이 있으면 지우지 말고 커밋하거나 보고한다.
- 대화 중 다른 Feature 요청이나 범위 밖 변경이 나오면 섞지 않는다. Issue 후보나 Open Questions로 남기고 새 세션에서 진행한다.
- 이전 Feature의 가정을 이어 쓰지 않는다. 오래 남길 판단은 문서와 Git에 남긴다.

## Feature Flow
`docs/development-workflow.md`의 Six Steps를 따른다. Claude Code에서의 실행 방법:

1. Clear: `git status`·브랜치·worktree를 확인하고 최신 `main`에서 `feat/F-NNN-<slug>`를 만든다.
2. Plan: Plan Mode(`EnterPlanMode`)에서 Issue·Spec·Constitution·Architecture·ADR·Dependency를 읽고 계획을 세운다. Plan Mode에서는 파일을 쓰지 않는다.
3. Judge: Size·Direction·Readiness·Scope·Risk를 점검한다. DoR이 안 되면 구현하지 않고 부족한 조건을 보고한다.
4. Approve: `ExitPlanMode`로 계획 요약·Scope·위험·Open Questions를 제시하고 사람의 승인을 받는다. 승인 후 Spec·Plan 파일을 쓰고 Plan의 Approval에 승인 내용을 적은 뒤 상태를 `Approved`로, Project Status를 `In progress`로 바꾼다.
5. Verify: Codex에 핸드오프하고(아래), Implementation Log와 `git diff main...HEAD`로 AC 충족·Scope 준수·constitution 위반(allowlist, 합격≠입사확정, 결정론, 격리)을 리뷰한다. 필요하면 `ecc:python-reviewer`·`ecc:security-reviewer`를 쓴다. 지적 사항은 `codex exec resume --last`로 전달하고, 최대 3회 왕복 후에도 남으면 PR "남은 문제"에 적는다. 검증 명령을 직접 실행하고 결과를 `docs/verification.md`에 남긴다.
6. Commit: diff를 확인하고 `type(F-NNN): 요약`으로 커밋, `git push -u origin <branch>`, `gh pr create`(제목 `[FEAT-NNN] ...`, 본문 `Refs #N`, `.github/pull_request_template.md` 형식). Project Status를 `In review`로 바꾸고 Feature Development Report로 보고한다.

- 커밋·push·PR 생성·Status 변경(`Done` 제외)은 위 흐름 안에서 사용자 확인 없이 수행한다(전역 지침의 "요청 시에만 커밋/push"를 이 저장소에 한해 대체한다). 머지는 하지 않는다.
- PR이 머지되고 사람이 완료를 승인하면 `Done`으로 바꾸고, `docs/issue-management.md`의 Dependency 해소 절차로 다음 후보를 제안한다. 다음 Feature 구현은 자동으로 시작하지 않는다.
- 아키텍처 변경·의존성 추가는 같은 브랜치에 ADR(Proposed)을 함께 쓴다.

## Codex Handoff
- 실행: `codex exec -m gpt-6.1-terra -c model_reasoning_effort=medium -s workspace-write --add-dir ~/.cache/uv -C <repo> "<프롬프트>" < /dev/null`
  - `--add-dir ~/.cache/uv`: 샌드박스가 uv 캐시 쓰기를 막아 `uv run`이 실패하는 것을 피한다
  - `< /dev/null`: 백그라운드 실행 시 stdin 대기("Reading additional input from stdin...")로 멈추는 것을 피한다
- 프롬프트: "`AGENTS.md`를 따르고 `specs/plans/F-NNN-plan.md`와 연결된 Feature Spec만 기준으로 구현하라"만 쓴다. 명세 내용을 복사하지 않는다
- 실행 전 Plan 상태가 `Approved`이고 현재 브랜치가 Plan의 Branch와 같은지 확인한다
- 재개: `codex exec resume --last -m <모델> -c model_reasoning_effort=medium -c sandbox_mode="workspace-write" -c 'sandbox_workspace_write.writable_roots=["<uv 캐시 절대 경로>"]' "<지적 사항>" < /dev/null`
  - `resume`은 `-s`·`--add-dir`·`-C`를 받지 않으므로 저장소 디렉터리에서 실행한다
- Log에 전환 조건이 기록되면 `-m gpt-6.1-sol`로 같은 Plan을 다시 실행하고 전환 시점·사유를 Log에 남긴다
- Codex가 Log에 질문을 남기고 멈추면, 승인 범위 안에서 명세로 답할 수 있는 것은 Plan을 보강해 재개하고, 범위·계약·보안이 바뀌거나 회사 규칙 판단이 필요하면 사람에게 올린다

## GitHub Issue and Status
- `docs/issue-management.md`를 따른다. `gh`를 우선 쓰고, Sub-issue·Blocked by·조직 Issue Field(Priority)는 `gh api graphql`로 조회한다.
- Project·Item·Field·Option ID는 매번 조회한다. Status를 바꾸기 전후 값을 실제로 조회해 확인한다.
- 작업 선정은 Dependency → DoR → Priority → Milestone → Critical Path → 병렬 가능성 순서로 하고, 제안과 착수를 구분한다.

## Human Checkpoints
아래에서는 멈추고 사람에게 묻는다. 그 외에는 판단 근거를 Plan·PR에 남기고 진행한다.
- 구현 착수(Plan) 승인, 범위·데이터 계약·보안·아키텍처 변경의 재승인
- 최종 완료 승인(`Done`), `Done`에서 다른 상태로 되돌리기
- 실제 HR 원본·`.env`·비밀키·실제 외부 시스템(ATS/Notion/메일/Slack 등)에 접근하거나 전송해야 할 때
- 업무 규칙 근거가 없어 결과 동작이 갈리는 결정(추정으로 구현하지 않는다)
- `main` 직접 변경, force push, 머지, 브랜치·태그 삭제, 원격 저장소 설정 변경
- 현재 Feature 범위를 벗어나는 변경이나 constitution 자체의 변경
- 권한 거부·sandbox 차단을 우회해야만 진행 가능한 경우(우회하지 않고 필요한 규칙 문자열을 안내한다)

## Product Runtime Boundary
개발용 Claude Code와 제품 내부 Claude Agent SDK 런타임을 분리한다.
현재 SDK·MCP·RAG는 설계/경계만 있으며 실행 구현을 가장하지 않는다.
SDK를 연결할 때는 single agent + domain skills, 구조화 출력, 도구 allowlist,
PreToolUse 권한 검사, PostToolUse 결과 검증, 서버 승인 게이트 및 비용 한도를 함께 구현한다.
현재 mock 모드 외 실행은 금지되어 있다. Hook만으로 권한을 보장할 수 없다.

## Hooks and Permissions
- ECC hook 중 알림·제안성 hook은 `.claude/settings.json`의 `ECC_DISABLED_HOOKS`로 끈다. 차단성 안전 hook(`pre:bash:block-no-verify`, `pre:bash:commit-quality`, `pre:config-protection`)은 유지한다
- hook이 차단하면 우회(`--no-verify`, 설정 완화)하지 않고 원인을 고친다. 반복적으로 개발을 막는 hook은 끌 ID와 사유를 사용자에게 제안한다

## Verification Commands
- `uv run pytest`
- `npm run build` (`apps/frontend`)
