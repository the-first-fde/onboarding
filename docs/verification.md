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

## F-020 도메인 계약·HireConfirmedEvent 경계 · 2026-11-29 KST
운영 코드·migration 변경 없음. 계약 문서와 계약 테스트(`tests/contracts/`)만 추가했다.
| AC | 케이스 | 예상 | 실제 | 결과 |
|---|---|---|---|---|
| F-020-AC-01 | 6개 엔티티 소유·스키마·오류·시간 | 누락 0 | `specs/contracts/domain-contracts.md` §1·§2에 case/task/evidence/proposal/approval/outbox(+audit) 기재, 독립 리뷰 지적 반영 | PASS |
| F-020-AC-02 | drift·allowlist | schema 파일 = 모델, 16필드 | 일치 | PASS |
| F-020-AC-02 | 거부: 금지 필드 7종·미지원 버전·날짜 역전 | 422, 무반사, 저장 0 | 일치 | PASS |
| F-020-AC-02 | 중복: 동일 payload·키 순서만 다른 payload | 같은 case, event·outbox·audit 각 1 | 일치 | PASS |
| F-020-AC-02 | 중복: 같은 event_id 다른 payload, 같은 candidate 다른 event_id | 409, 기존 데이터 불변 | 일치 | PASS |
| F-020-AC-02 | 경계: 서버 actor·hash 규칙 | `demo-hr`, 문서 규칙 hash | 일치 | PASS |
| F-020-AC-03 | Alembic head | 1개 | 1개(0001) | PASS |
| - | `uv run pytest` | 전체 통과 | 145 passed, 경고 2(Starlette·Alembic deprecation) | PASS |
| - | PostgreSQL 경로(Compose) | - | Docker 미기동 | NOT RUN |
| - | `npm run build` | 프론트엔드 변경 없음 | - | N/A |
| - | 독립 리뷰(별도 컨텍스트) | CRITICAL 0 | CRITICAL 0, HIGH 1·MEDIUM 5·LOW 3 모두 문서·테스트에 반영 | PASS |
계약의 대부분(task·evidence·proposal·approval·outbox 내구성)은 계약만 있고 구현은 소유 Feature 몫이다. 이 표는 그 구현을 검증한 결과가 아니다.

## F-001 Scaffold 검증 · 2026-11-29 KST
| AC | 검사 | 예상 | 실제 | 결과 |
|---|---|---|---|---|
| F-001-AC-01 | `tests/scaffold/test_startup.py` 5건 | health 200·본문 일치, 비 mock 시작 거부, 스키마 없음 exit 1·고정 문구, migration 후 `processed=0` 2회, 대기 작업 `processed=1→0` | 모두 일치 | PASS |
| F-001-AC-01 | README 순서 수동 재현(macOS, 임시 SQLite) | 아래 표 | 아래 표 | PASS |
| F-001-AC-01 | `docker compose up --build`(db·migrate·api·worker·frontend) | 5개 서비스 기동, `/health` 200 | 실행 안 함 | NOT RUN (Docker daemon 미기동) |
| F-001-AC-02 | `docs/scaffold-assessment.md` | 구성 요소별 상태·근거·담당 Feature | 작성 | PASS(문서 리뷰) |
| F-001-AC-03 | 이 표 | 예상/실제와 PASS/FAIL/NOT RUN 기록 | 기록 | PASS |
| 전체 | `uv run pytest` | 전부 통과 | 150 passed, 경고 2건(리뷰 반영 후 재실행) | PASS |
| 독립 리뷰 | ecc:python-reviewer | CRITICAL·HIGH 0 | MEDIUM 1·LOW 3. MEDIUM과 LOW 1건 반영, 나머지 2건은 범위 밖·중복 아님 | PASS |
| 전체 | `npm run build`(`apps/frontend`) | 성공 | 성공 | PASS |

수동 재현 결과. 실행 위치는 저장소 루트이고, `DATABASE_URL`은 scratchpad의 임시 SQLite다.
| 단계 | 예상 | 실제 |
|---|---|---|
| migration 전 worker | exit 1, 고정 문구 | exit 1, 고정 문구 |
| `uv run alembic upgrade head` | exit 0 | exit 0 |
| `GET /health` | 200, `{"status":"ok","mode":"synthetic-mock","full_service":false}` | 같음 |
| frontend proxy 경유 이벤트 승인 | 200 | 200 |
| worker 2회 | `processed=1`, `processed=0`, exit 0 | 같음 |
| Vite dev `/` | 200 | 200 |
| proxy `/api/cases`(토큰 있음/없음) | 200 / 403 | 200 / 403 |

제한 사항:
- PostgreSQL·Compose 경로는 검증하지 않았다.
- 브라우저 E2E는 없다.
- `/health`는 DB 연결을 확인하지 않는다.
- `--loop` 실행 중 일시적인 DB 오류가 나도 worker가 exit 1로 끝난다. 재시도는 F-028에서 다룬다.
- PostgreSQL에서 스키마가 없을 때 나는 `ProgrammingError` 경로는 아직 실행하지 않았다(NOT RUN).
