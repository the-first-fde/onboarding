# 검증 기록 · 2026-11-27 KST
## 실제 수행한 검사
| 검사 | 결과 | 범위 |
|---|---|---|
| 실제 저장소에서 uv sync --frozen --offline --group dev | PASS | uv.lock, Python 3.12.4, 새 .venv |
| 실제 저장소에서 uv run --frozen pytest -q | PASS | 16 passed, 4.80s |
| npm ci --offline / npm run build | PASS | 실제 frontend 경로, TypeScript + Vite 빌드 |
| Alembic upgrade head + alembic check | PASS | 별도 임시 SQLite DB; schema 차이 없음 |
| docker compose config --quiet | PASS | 설정 문법/서비스 의존성만 |
| PostgreSQL/pgvector/Compose 실행 | NOT RUN | Docker daemon/socket 없음 |
| 브라우저 전체 E2E | NOT RUN | 화면 빌드와 API 테스트까지만 |
| 실제 Claude SDK/MCP/외부 API/RAG/전체 56업무 eval | NOT RUN | 현재 미구현 |

테스트는 인증 없는 생성 차단, 민감/비허용 필드와 원문 반사 차단, 합격 통보 거부,
입사확정 승인과 null 허용, ON-01~03 확정+2일, 중복/충돌, case/event/outbox/audit 원자성,
worker 재시작/중복 방지/receipt 실패 롤백, real adapter 차단, 56 업무 정의와 합성 replay 시점을 검사했다.
HTTP TestClient 의존성에서 httpx 사용 관련 deprecation warning 1건이 있었다. 테스트 실패는 아니다.
SQLite 테스트는 PostgreSQL 동시성/격리 검증을 대신하지 않는다.

## 보존 확인
- .github/의 상대 경로+SHA-256+심볼릭 링크 대상 manifest가 변경 전과 동일했다.
- Git HEAD / 현재 브랜치 / index 엔트리 / remote가 변경 전과 동일했다.
- commit/stage/push/force push/remote 수정 없음. 기존 파일과 환경은 저장소 옆 비공개 백업으로 이동 보존했다.
- 기존 원본 데이터팩 폴더·zip은 원위치에 남겼고 새 .gitignore에서 제외됨을 확인했다.
- AGENTS.md는 새 .gitignore 예외로 이전 local exclude를 상쇄한다. .git/info/exclude 자체는 보존했다.

## 남은 제한
G0 문서는 초안이며 조직별 승인자·일반 기한 규칙·정식 연동 계약은 미확정이다.
G1~G2는 합성 데이터용 초기 수직 흐름만 구현했다. 56개 전체 업무 생성, 정책 소급 migration,
증거 진단·정식 RBAC·장기 승인·SDK·Wiki/RAG는 미완료다.
보존한 .github의 이전 CI/Notion sync 및 Git hooks는 이전 경로를 참조하므로 새 구조와 호환되지 않을 수 있다.

## F-059 Notion Sync Issue Field · 2026-11-28 KST
| 검사 | 결과 | 범위 |
|---|---|---|
| `uv run --locked pytest -q` | PASS | 128 passed(collaboration 112 포함), F-059-AC-01~07 mock 테스트 |
| Gitleaks `dir` (scripts·tests·specs·docs) | PASS | no leaks found |
| GitHub 원본 조회(읽기 전용) | PASS | Organization Issue Field Priority 75/75 설정(P0 54·P1 18·P2 3), Project Priority 0/74 |
| GitHub App 토큰 dry-run(`workflow_dispatch dry_run=true`) | NOT RUN | 사람 승인 필요. `issueFieldValues` 읽기 권한 확인 대상 |
| 단일 Issue·전체 실제 동기화, Priority 누락 0 확인 | NOT RUN | 사람 승인과 Notion DB 속성 추가 필요 |

## F-019 Feature ID 대응표·G0 검토 · 2026-11-29 KST
문서 전용 변경. AC5는 이 표 자체로 충족한다. 검사 스크립트는 저장소 밖(세션 scratchpad)에서 실행했다.
| AC | 케이스 | 예상 | 실제 | 결과 |
|---|---|---|---|---|
| F-019-AC1 | 정상: legacy AC 36개 대응 | 36/36 행, 빈 대응 0 | 36행, 빈 대응 0, 중복 행 0 | PASS |
| F-019-AC1 | 거부: 대응 없는 AC | 사유 표기 | 대응 없음 0, Post-MVP 3·부분 1은 비고와 Q1~Q3에 기록 | PASS |
| F-019-AC2 | 중복·누락: F-001~059 | 중복 0, 누락 0 | 중복 0, 누락 0(59행) | PASS |
| F-019-AC2 | 정상: GitHub 메타데이터 일치 | Priority·Blocked by가 Issue와 일치 | 조직 Issue Field P0 38·P1 18·P2 3, Issue 본문 Priority·의존성 절, GraphQL `blockedBy` 관계를 각각 대조해 59건 불일치 0 | PASS |
| F-019-AC3 | 이력 보존 | 37개 파일 rename으로 인식 | `git diff -M --name-status` R 37건, legacy AC 본문 diff 0 | PASS |
| F-019-AC3 | 실패: 깨진 링크 | 0 | 상대 링크·legacy 내부 경로 56개 중 깨짐 0, 구 경로 잔존 참조 0 | PASS |
| F-019-AC4 | 거부: 미승인 항목 확정 표기 | 사람 승인 근거 없는 항목은 `미승인` | 목표 수치·업무 규칙·P0 범위·제외 범위 `미승인`, 실행 순서 `승인`(세션 결정), 검토자 `확정`(Q2) | PASS |
| - | `uv run pytest` | 코드 변경 없음 | 해당 없음 | N/A |
| - | 독립 리뷰(별도 컨텍스트 문서 일관성) | CRITICAL/HIGH 0 | CRITICAL/HIGH 0, MEDIUM 2·LOW 3 모두 반영 | PASS |
