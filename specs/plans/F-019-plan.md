# F-019 Plan · Constitution·PRD 확정 및 Feature ID 대응표
상태: Approved

## Metadata
- Feature ID: F-019
- GitHub Issue: #21
- Feature Spec: ../features/F-019-spec-alignment.md
- Branch: feat/F-019-spec-alignment
- 구현 담당: Claude (산출물이 `specs/`·`docs/` 문서뿐이라 Codex 위임 대상 아님)

## Goal
이후 모든 Feature 명세·Plan·브랜치가 GitHub FEAT ID 하나만 기준으로 삼는다. legacy AC는 새 ID 명세 작성 시 입력 자료로 재사용된다.

## References
- `specs/constitution.md`, `specs/prd.md`, `specs/architecture.md`
- legacy: `specs/legacy/features/LF-001.md`~`LF-018.md`, `specs/legacy/plans/` (이동 전 `specs/features/F-001.md`~`F-018.md`, `specs/plans/F-001.md`~`F-018.md`, `G0-G2.md`)
- `docs/traceability-matrix.md`, `docs/source-register.md`, `docs/implementation-status.md`
- GitHub Issue #21~#90 본문의 의존성·Priority·Milestone

## Dependencies
- 선행 Feature 없음. PR #92 머지 여부와 무관하게 진행 가능(파일 충돌 없음, `docs/traceability-matrix.md`만 양쪽에서 수정 → 나중 머지 쪽이 rebase).

## Scope
- 신규 `docs/feature-id-map.md`: legacy AC → 새 ID 대응표, 새 ID 001~059 목록
- 이동 `specs/features/F-0{01..18}.md` → `specs/legacy/features/LF-0NN.md` (`git mv`, 본문 상단에 legacy 표시 1줄과 대응 새 ID만 추가)
- 이동 `specs/plans/F-0{01..18}.md`, `G0-G2.md` → `specs/legacy/plans/` (같은 방식)
- 수정 `docs/traceability-matrix.md`: 새 ID 기준 표로 교체, legacy 열 추가
- 수정 `specs/prd.md`: `## G0 검토` 섹션 추가(P0 범위·제외·목표 수치·검토자·승인 상태)
- 신규 `specs/legacy/README.md`
- 수정 legacy 경로 참조: `AGENTS.md`, `docs/development-workflow.md`, `docs/issue-management.md`, `docs/implementation-status.md`
- 수정 `docs/verification.md`: F-019 검사 결과

## Design
| 산출물 | 구조 | 책임 |
|---|---|---|
| `docs/feature-id-map.md` §1 | 표: legacy ID · AC ID · AC 요지 · 새 Feature ID · 대응 유형(동일/분할/부분/Post-MVP) · 비고 | AC1 |
| `docs/feature-id-map.md` §2 | 표: 새 ID · Issue # · 제목 · Milestone · Priority · 선행 ID · legacy 근거 | AC2 |
| `specs/legacy/` | legacy 원문 보존소. 새 작업의 기준 아님을 README 1줄로 명시 | AC3 |
| PRD `## G0 검토` | 항목 · 내용 · 근거 · 승인 상태(`승인`/`미승인`) · 검토자 | AC4 |

## Steps
1. legacy 36개 AC를 새 Issue AC와 의미 대조해 §1 작성 (초안은 아래 "대응 초안")
2. GitHub에서 001~059 메타데이터를 받아 §2 작성
3. `git mv`로 legacy 이동, 내부 링크 수정
4. PRD G0 섹션 작성, 사람 답변(Open Questions)을 반영
5. 정합성 검사 실행 후 `docs/verification.md` 기록
6. Codex 위임 없음 → 독립 리뷰는 별도 컨텍스트 리뷰 에이전트(문서 일관성) 1회

## 대응 초안 (검토용, 확정 아님)
| legacy | 주제 | 새 ID 후보 |
|---|---|---|
| F-001 | 채용 관측·출처 정규화 | F-023, F-002, F-005(합격≠온보딩) |
| F-002 | HR 입사확정 핸드오프 | F-006, F-027(AC2 민감필드), F-020 |
| F-003 | 온보딩 case·업무 생성 | F-007(AC1 중복), F-008(AC2 조건부 보류) |
| F-004 | 기한·조건·상태 엔진 | F-009, F-003 |
| F-005 | ON-01~56 정의 | F-008 |
| F-006 | 증거·시간 모델 | F-010 |
| F-007 | 누락·절차·권한 진단 | F-015 |
| F-008 | 정책 버전·소급 | F-017(Post-MVP), F-030 |
| F-009 | Claude 단일 Agent | F-011, F-043(AC2 한도) |
| F-010 | 승인·권한 게이트 | F-012, F-022 |
| F-011 | Outbox·Worker | F-028 |
| F-012 | Adapters | F-024(AC1), F-045(AC2) |
| F-013 | LLM Wiki | F-013 |
| F-014 | Context·RAG | F-042(AC1), F-014(AC2) |
| F-015 | 운영 Console | F-047, F-048, F-049 |
| F-016 | 감사·비용 | F-043, F-027(AC2) |
| F-017 | Replay·Evals | F-018, F-046 |
| F-018 | 통합·제출 | F-056, F-055, F-021 |

## Security and Privacy
- 문서만 변경. 데이터팩 원문·개인정보를 인용하지 않고 파일명·절 번호만 참조한다.

## Test Plan
| AC | 케이스 | 입력 | 기대 | 검증 방법 |
|---|---|---|---|---|
| F-019-AC1 | 정상 | legacy AC 36개 | 36/36 대응 또는 사유 표기 | 표 행 수 대조(grep) |
| F-019-AC1 | 거부 | 대응 칸 빈 행 | 0건 | grep |
| F-019-AC2 | 중복 | §2 ID 열 | 중복 0, 001~059 누락 0 | `sort \| uniq -d`, 범위 대조 |
| F-019-AC2 | 정상 | GitHub 메타데이터 | Issue 번호·Priority 일치 | `gh issue list` 출력과 diff |
| F-019-AC3 | 실패 | 내부 상대 링크 | 깨진 링크 0 | 링크 대상 존재 검사 스크립트(scratchpad) |
| F-019-AC3 | 이력 | 이동 파일 | `git log --follow` 이력 유지 | git |
| F-019-AC4 | 거부 | 미승인 항목 | `확정` 표기 0 | 리뷰 |
| F-019-AC5 | 기록 | 위 결과 | verification.md에 PASS/FAIL/NOT RUN | 리뷰 |

## Failure and Recovery
- 문서 PR이므로 문제 시 revert PR. legacy 이동은 `git mv`라 되돌리기 쉽다.

## Out of Scope
- 새 Feature(F-001 등) 전용 Spec 작성 — 각 Feature 착수 시 작성
- Issue Priority·Milestone·AC 수정
- F-020 계약 확정

## Risks and Open Questions
- R1: 대응표가 1:N이라 새 Spec 작성 시 legacy AC 누락 위험 → §1을 새 Spec의 References 필수 항목으로 둔다.
- Q1~Q3: Feature Spec의 Open Questions 참조.

## Approval
- 승인자: Product Owner / 2026-11-29 KST / 조건: Q1 `specs/legacy/`로 이동, Q2 최종 검토자는 Product Owner 1인, Q3 목표 수치는 `미승인` 유지

## Change Log
- 2026-11-29: Scope에 legacy README와 legacy 경로를 언급하는 지침 문서 3개를 명시했다(PR #92 머지로 생긴 참조). 범위·계약 변경 없음.
- 2026-11-29: 독립 리뷰 반영. 대응 유형을 실제 대응 결과에 맞춰 `동일/분할/부분/Post-MVP`로 정했다(대응 없는 AC가 0이라 `범위 밖`이 불필요, 병합 사례 없음). PRD G0의 P0 범위·제외 범위는 PR 머지 시 승인으로 낮췄다.

## Implementation Log
