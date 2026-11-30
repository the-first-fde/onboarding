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

## F-022 인증·RBAC·tenant/case 격리 · 2026-11-29 KST
| AC | 검사 | 예상 | 실제 | 결과 |
|---|---|---|---|---|
| F-022-AC-01 | `tests/auth/test_rbac_isolation.py` 격리·재전송 | 다른 tenant HR·배정 밖 LEADER는 404·빈 목록, 본문에 case id·candidate_id 없음. 배정 LEADER·BUDDY는 자기 case만. 다른 tenant 재전송·같은 candidate는 409, 5개 테이블 건수 불변 | 모두 일치 | PASS |
| F-022-AC-01 | 같은 파일, 거부 경로 SQL 실행 수 | 인증 없음·틀린 토큰(승인·tick·조회), LEADER·BUDDY의 승인·tick은 403이고 SQL 0건 | 0건 | PASS |
| F-022-AC-01 | 같은 파일, 설정 오류 | 빈 배열·잘못된 JSON·알 수 없는 역할·중복 토큰이면 시작 거부, 메시지에 토큰 없음 | 일치 | PASS |
| F-022-AC-01 | 같은 파일, migration 0001→0002(SQLite) | 기존 행 `tenant-demo`·`HR`로 채움, candidate 유일 제약 유지, downgrade 후 재적용 성공 | 일치 | PASS |
| F-022-AC-01 | migration 0002를 PostgreSQL에 적용 | 같은 결과 | 실행 안 함 | NOT RUN (Docker daemon 미기동) |
| F-022-AC-02 | 같은 파일, 역할 자체 선언 | LEADER 토큰에 body `hr_approved`·`actor`, `X-Role: HR`, `?role=HR`를 붙여도 403/422, case 0건. 조회 범위도 바뀌지 않음 | 일치 | PASS |
| F-022-AC-02 | 같은 파일, audit | `actor`=HR principal의 `subject_id`, `actor_role=HR`, 4개 테이블 `tenant_id`=토큰의 tenant | 일치 | PASS |
| F-022-AC-03 | 이 표 | 예상/실제와 PASS/FAIL/NOT RUN 기록 | 기록 | PASS |
| 전체 | `uv run pytest` | 전부 통과, 기존 테스트 무수정 | 156 passed, 경고 2건 | PASS |
| 전체 | `npm run build`(`apps/frontend`) | 성공 | 성공 | PASS |
| 독립 리뷰 | ecc:security-reviewer | CRITICAL 0 | CRITICAL 0, HIGH 2, MEDIUM·LOW는 테스트 보강·스타일. HIGH 2(migration 제약 유지 검증)와 테스트 공백은 반영했다. HIGH 1(candidate 전역 유일)은 Plan Q2로 수용하고 남은 문제로 둔다 | PASS |

수동 재현 결과(uvicorn, scratchpad 임시 SQLite, `alembic upgrade head` 후, 합성 principal 4개).
| 요청 | 예상 | 실제 |
|---|---|---|
| HR A 승인 | 200 | 200 |
| HR B가 A case 단건 / 목록 | 404 / `[]` | 404 / `[]` |
| HR B가 같은 payload 재전송 | 409, A case 비노출 | 409, 고정 문구 |
| 배정 LEADER / 다른 LEADER 단건 | 200 / 404 | 200 / 404 |
| LEADER 승인 + `X-Role: HR` + `?role=HR` | 403 | 403 |
| LEADER tick / HR A tick | 403 / 200 | 403 / 200(`processed=1`) |
| 토큰 없음 | 403 | 403 |
| 잘못된 `DEMO_PRINCIPALS`로 앱 생성 | 실패, 토큰 비노출 | `ValueError: invalid DEMO_PRINCIPALS` |

제한 사항:
- 실제 SSO·토큰 만료는 없다. principal은 환경변수의 합성 값이다.
- `candidate_id`·`employee_id`는 전역 유일이다. 다른 tenant가 같은 ID로 승인하면 409로 존재가 드러나고, 먼저 등록해 다른 tenant의 승인을 막을 수 있다. 합성 단일 조직 MVP에서는 수용한다(Q2). 다중 tenant 운영 전에 `(tenant_id, …)` 복합 유일로 바꾸는 계약 변경이 필요하다.
- mock worker tick은 모든 tenant의 outbox를 처리한다(응답은 건수뿐). tenant별 처리는 F-028에서 검토한다.
- 역할별 응답 필드 축소는 없다(F-047).

## F-027 데이터 분류·개인정보 allowlist · 2026-11-29 KST
| AC | 검사 | 예상 | 실제 | 결과 |
|---|---|---|---|---|
| F-027-AC-01 | `tests/privacy/test_data_classification.py` 정책·계약 | 모든 필드에 등급·보관·삭제 값, `handoff_storage` = `HireConfirmedEvent` 필드, RESTRICTED 4개, FORBIDDEN과 fields 겹침 없음 | 일치 | PASS |
| F-027-AC-01 | 같은 파일, 정책 오류 | 알 수 없는 등급·보관·삭제, 겹침, 미분류 필드, `log`·`search_index`·`model_context`에 RESTRICTED, 필수 purpose 누락, fields 값 형식 오류, 깨진 JSON, 파일 없음이면 고정 문구로 거부. 앱 생성도 실패 | 일치 | PASS |
| F-027-AC-02 | 같은 파일, API 거부 | FORBIDDEN 18개 키와 ID 필드 원문(자유 텍스트·이메일 형태)은 422, 응답에 키·marker 없음, 5개 테이블 건수 불변 | 일치 | PASS |
| F-027-AC-02 | 같은 파일, 저장·로그 | 거부 뒤 정상·중복(200)·충돌(409) 동안 caplog·stdout·stderr와 SQLite 파일 바이트·테이블 dump에 marker 0건, 로그에 사람 식별자 값 0건 | 0건 | PASS |
| F-027-AC-02 | 같은 파일, 500 | marker·DB URL을 담은 예외 → `{"detail": "internal error"}`, 응답·로그에 marker 없음, `raise_server_exceptions=True`에서도 예외 미전파 | 일치 | PASS |
| F-027-AC-02 | 같은 파일, 투영 | `model_context`·`search_index`에 RESTRICTED 필드 없음. FORBIDDEN·미분류 키·알 수 없는 purpose는 거부, 오류에 키·값 없음. `handoff_storage`는 16개 필드 그대로, 입력 불변 | 일치 | PASS |
| F-027-AC-02 | 실제 검색 색인·모델 호출 경계 | 소비자가 `project`를 거침 | 연결 코드 없음 | NOT RUN (F-042·F-043에서 연결) |
| F-027-AC-03 | 이 표 | 예상/실제와 PASS/FAIL/NOT RUN 기록 | 기록 | PASS |
| 전체 | `uv run pytest` | 전부 통과 | 178 passed, 경고 2건 | PASS |
| 전체 | `npm run build`(`apps/frontend`) | 성공 | 성공 | PASS |
| 전체 | Compose 이미지 빌드(`COPY policies`) | 컨테이너에서 정책 로드 | 실행 안 함 | NOT RUN (Docker daemon 미기동). 머지 뒤 실행 결과는 아래 수정 작업 표 |
| 독립 리뷰 | ecc:security-reviewer | CRITICAL 0 | CRITICAL 0, HIGH 1(500 traceback 유출), MEDIUM 3. 모두 반영 | PASS |

수동 재현 결과(실제 uvicorn, scratchpad 임시 SQLite, `confirm`이 marker·DB URL 형태 문자열을 담은 예외를 던지게 바꿈).
| 단계 | 예상 | 실제 |
|---|---|---|
| 수정 전(`exception_handler(Exception)`만) | 응답 500 고정 | 응답은 고정, stderr traceback에 marker·DB URL 2건 → FAIL |
| 수정 후(HTTP 미들웨어 변환) | 응답 500 고정, stdout·stderr에 marker·DB URL·traceback 0건 | 0건 |

제한 사항:
- `project`는 최상위 키만 검사한다. 값 안쪽 원문 검사는 F-013·F-042에서 다룬다.
- 보관 기간은 `UNCONFIRMED`이고 자동 만료·삭제·가명화는 구현하지 않았다.
- 기존 테스트 `test_database_failure_rolls_back_entire_handoff`는 기대값을 예외 전파에서 500 고정 응답으로 바꿨다. 롤백 검증은 유지했다(Plan Change Log).
- ruff는 개발 의존성에 없어 실행하지 않았다(N/A).

머지 뒤 Compose 검증과 결함 수정(`fix/F-027-dockerignore-policies`, 2026-11-29 KST). `.dockerignore`가 allowlist 방식이라 `policies/`가 빌드 컨텍스트에서 빠져 있었다.
| 검증 | 예상 | 실제 | 결과 |
|---|---|---|---|
| 수정 전 `docker compose build api`(main `dcd0930`) | 빌드 성공 | `COPY policies policies`에서 "/policies": not found | FAIL |
| 수정 후 `docker compose build`(api·migrate·worker·frontend) | 4개 이미지 빌드 | 4개 Built | PASS |
| 수정 후 컨테이너 안 `load_policy(POLICY_PATH)` | 정책 로드 | `/app/policies/data-classification.json` 로드 | PASS |
| 수정 후 `docker compose up -d --wait api worker` | migrate 종료 코드 0, api·worker healthy, `/health` 200 | 일치(`mode: synthetic-mock`) | PASS |
| `uv run pytest` | 전부 통과 | 178 passed, 경고 2건 | PASS |
| Compose에서 hire API 호출 | - | 실행 안 함 | NOT RUN (pytest 경계 검증으로 대신함) |

## F-021 개발 환경·CI 검증 · 2026-11-29 KST
로컬 macOS, Docker 29.9.3. smoke는 격리된 `COMPOSE_PROJECT_NAME`으로 실행했고 종료 후 컨테이너·볼륨 잔존 0을 확인했다.
| AC | 케이스 | 예상 | 실제 | 결과 |
|---|---|---|---|---|
| F-021-AC-01 | `uv run pytest -q` | 전체 통과 | 191 passed, 경고 2(기존 Starlette·Alembic deprecation) | PASS |
| F-021-AC-01 | `npm ci --ignore-scripts && npm run build` | 빌드 성공 | 성공 | PASS |
| F-021-AC-01 | CI `verify`·`postgres-smoke`(PR #100, run 46235380505) | 두 job 성공, summary에 결과 표 기록 | `verify` success(31s, Verification summary 단계 성공), `postgres-smoke` success(37s, 로그에 S1~S8 PASS 표) | PASS |
| F-021-AC-02 | S1 새 PostgreSQL DB migration → `/health` | migrate exit 0, 200 | 일치 | PASS |
| F-021-AC-02 | S2 인증 POST → GET case | 200, 같은 case | 일치 | PASS |
| F-021-AC-02 | S3 worker 단발 | exit 0, `processed=1` | 일치 | PASS |
| F-021-AC-03 | S4 중복: 같은 이벤트 재전송 → worker | 같은 case, `processed=0` | 일치 | PASS |
| F-021-AC-03 | S5 재시작: migrate 재실행 | exit 0 | 일치 | PASS |
| F-021-AC-03 | S6 거부: 인증 없는 POST | 403(기존 인증 계약) | 403 | PASS |
| F-021-AC-02 | S7 worker `DATABASE_URL=` | exit 1, 변수 이름만, `demo:demo` 없음 | 일치 | PASS |
| F-021-AC-02 | S8 API principal 변수 빈 값 | 0이 아닌 exit, 이름만, 토큰·DB 자격 없음 | exit 1, 일치 | PASS |
| F-021-AC-02 | 단위·subprocess: DB URL 없음/빈 값, principal 없음/빈 값, 잘못된 URL 마커 비반사, worker·alembic traceback 없음 | 고정 문구 | `tests/devenv/test_settings.py` 일치 | PASS |
| F-021-AC-03 | Docker 없음(실패하는 `docker` shim) | S1~S8 NOT RUN, exit 2, `--require-docker`면 exit 1 | 일치 | PASS |
| F-021-AC-03 | `render_table`·`exit_code`·케이스 예외 격리 | NOT RUN을 PASS로 표시하지 않음 | `tests/devenv/test_smoke_report.py` 일치 | PASS |
| - | 시스템 `/usr/bin/python3`(3.9.6)로 smoke | README 안내 경로 동작 | 2차 리뷰에서 import 오류 발견 → `from __future__ import annotations`로 수정 후 S1~S8 PASS | PASS |
| - | README 로컬 SQLite 절차(`DATABASE_URL` export, `uvicorn --factory`) | health 200, worker exit 0, URL 없으면 거부 | 일치 | PASS |
| - | Smoke 소요 시간 | 20분 이내 | 로컬 약 40초(이미지 캐시 있음), CI job 37초 | PASS |
| - | Gitleaks | no leaks | CI `verify`의 Gitleaks 단계 성공(로컬 바이너리 없음) | PASS |
SQLite 테스트와 smoke 1회 왕복은 PostgreSQL 동시성 검증(F-028)을 대신하지 않는다. worker loop 서비스와 frontend 컨테이너는 smoke 대상이 아니다.

## F-028 Transactional outbox·worker 내구성 · 2026-11-29 KST
로컬 macOS, Docker. PostgreSQL 검증은 일회용 `pgvector/pgvector:pg16` 컨테이너(합성 자격, 127.0.0.1)에서 실행하고 종료했다. 시각은 `now`를 주입해 결정론적으로 판정했다.
| AC | 케이스 | 예상 | 실제 | 결과 |
|---|---|---|---|---|
| F-028-AC-01 | 저장 경로 INSERT별 실패(handoff_event·onboarding_case·outbox·audit_record·case_access) | 500, 5개 테이블 0건, 재전송 시 정상 저장 | 일치 | PASS |
| F-028-AC-01 | worker receipt INSERT 실패 | receipt 0, `failed`·attempts 1·next_attempt_at=T0+2s·`last_error`=클래스명 | 일치 | PASS |
| F-028-AC-02 | 정상·중복·재시작(새 factory) | tick 1 → 0, receipt 1 | 일치 | PASS |
| F-028-AC-02 | crash 후 lease 유효(T0+10s)/만료(T0+61s) | 0건 / 재처리 1건, attempts 2, receipt 1 | 일치 | PASS |
| F-028-AC-02 | crash 5회 반복(poison) | `dead`·`LeaseExpired`, receipt 0, 이후 tick 0 | 일치(리뷰 MEDIUM 반영 후) | PASS |
| F-028-AC-02 | stale worker fencing | 이전 claim의 complete/fail 무효, receipt 1 | 일치 | PASS |
| F-028-AC-02 | backoff(T0+1s 0건, T0+2s 성공), 5회 실패 DLQ | `dead`, 이후 미처리, 예외 메시지 미저장 | 일치 | PASS |
| F-028-AC-02 | 수신처 idempotency·`idempotency_key` 유일 | receipt 1 유지 / IntegrityError | 일치 | PASS |
| F-028-AC-02 | `mode="notion"` | `RuntimeError`, SQL 0건 | 일치 | PASS |
| F-028-AC-02 | migration(SQLite): 0002 데이터 → head → 0002 → head, ORM 일치 | backfill·왕복 성공 | 일치 | PASS |
| F-028-AC-02 | migration(PostgreSQL 16): upgrade head → `alembic check` → downgrade 0002 → upgrade head | 차이 없음, 왕복 성공 | 일치 | PASS |
| F-028-AC-02 | PostgreSQL `FOR UPDATE SKIP LOCKED`(`F028_POSTGRES_URL`) | 다른 세션이 잠근 행은 claim 0건, 해제 후 1건 | 일치 | PASS |
| F-028-AC-02 | CI의 PostgreSQL 잠금 테스트 | env 없음으로 skip | skip | NOT RUN |
| F-028-AC-03 | `uv run pytest -q` | 전체 통과 | 208 passed, 1 skipped(PostgreSQL 잠금, env 없음), 경고 2(기존 deprecation) | PASS |
| F-028-AC-03 | compose smoke S1~S8(`--require-docker`) | 8/8 PASS | 8/8 PASS | PASS |
| - | `npm run build`(frontend 변경 없음) | 빌드 성공 | 성공 | PASS |

- 첫 smoke에서 S3·S4·S7이 FAIL이었다. 원인은 smoke가 `up --build api`로 api·migrate만 다시 빌드하고 worker는 `--no-deps`로 기존 이미지(변경 전 코드)를 쓰기 때문이었다. `docker compose build worker` 후 8/8 PASS. CI는 새 러너에서 이미지를 새로 빌드하므로 영향이 없다. smoke 스크립트 수정은 범위 밖이라 Issue 후보로 남긴다.
- worker 상태 전이 audit, approval 재확인, 실제 adapter, 다중 프로세스 부하 검증은 하지 않았다(F-043·F-012·F-045·F-055).

## F-003 공통 Task Engine · 2026-11-29 KST
| AC | 케이스(합성 fixture) | 예상 | 실제 | 결과 |
|---|---|---|---|---|
| F-003-AC-01 | 전이 행렬: hold_from 7가지 값 × from 6 × to 6 × {사람, 시스템}. 기대값은 계약 표에서 도출한 리터럴 집합 | `is_allowed`가 표와 일치 | 일치 | PASS |
| F-003-AC-01 | API 정상: PENDING→IN_PROGRESS→NEEDS_REVIEW→IN_PROGRESS | 200, 전이당 audit 1건(from·to·`policy_version`·actor `hr`·role HR) | audit 3건, 필드 일치 | PASS |
| F-003-AC-01 | API 거부: 사람의 EVIDENCE_FOUND·COMPLETED, 잘못된 from, LEADER·BUDDY, 타 tenant HR, body `actor` | 409 / 409 / 403 / 404 / 422, 거부 직후 상태 불변 | 일치 | PASS |
| F-003-AC-01 | audit INSERT 실패 주입 | 500, 상태 롤백, audit 추가 0 | 일치 | PASS |
| F-003-AC-01 | 같은 전이 재전송 / 다른 to | 200·audit 추가 없음 / 409 | 일치 | PASS |
| F-003-AC-01 | 시스템 전이 IN_PROGRESS→EVIDENCE_FOUND→COMPLETED, `completed_at` 누락 | 누락 시 거부, 있으면 성공. audit hash가 `TaskTransitionRecord` §1 규칙과 일치 | 일치 | PASS |
| F-003-AC-02 | 생성 규칙: APPLIES+기한 null / UNKNOWN / NOT_APPLICABLE / APPLIES+기한 | NEEDS_REVIEW(DUE_RULE_UNKNOWN) / NEEDS_REVIEW(CONDITION_UNKNOWN) / 미생성 / PENDING | 일치 | PASS |
| F-003-AC-02 | `create_tasks` 반복·같은 HireConfirmedEvent 재전송·입력 중복·유일 키 직접 INSERT | 같은 task 반환(중복 0), ValueError, IntegrityError | 일치 | PASS |
| F-003-AC-02 | 기한 null task의 보류 밖 전이(NEEDS_REVIEW·BLOCKED → PENDING) | 409, 상태 불변 | 일치 | PASS |
| F-003-AC-02 | 보류 상태 연쇄(IN_PROGRESS→NEEDS_REVIEW→BLOCKED→NEEDS_REVIEW→IN_PROGRESS) | 원래 복귀 대상 유지 | 일치(리뷰 지적 반영 후) | PASS |
| F-003-AC-02 | migration(SQLite): 0003 JSON tasks(기한 있음·null, task 0개 case) → head → `alembic check` → 0003 → head | 값 보존, 왕복 성공, ORM 일치 | 일치 | PASS |
| F-003-AC-02 | migration(PostgreSQL 16, 임시 컨테이너): 같은 순서 | 값 보존, `alembic check` 차이 없음, 왕복 성공 | 일치 | PASS |
| F-003-AC-03 | `uv run pytest -q` | 전체 통과 | 215 passed, 1 skipped(F-028 PostgreSQL 잠금, env 없음), 경고 2(기존 deprecation) | PASS |
| F-003-AC-03 | compose smoke S1~S8(`--require-docker`, api·worker 이미지 재빌드 후) | 8/8 PASS | 8/8 PASS | PASS |
| - | `npm run build`(`main.tsx` 기한 null 표시) | 빌드 성공 | 성공 | PASS |
| - | 브라우저에서 "미정(검토 필요)" 표시 확인 | 표시 | 실행 안 함 | NOT RUN |

- 사람 결정 D1에 따라 새 case의 ON-01~03은 `due_on=null`·`NEEDS_REVIEW(DUE_RULE_UNKNOWN)`로 만든다. migration으로 옮긴 legacy 행의 `+2일` 기한은 보존한다(Spec Q3).
- 시스템 전용 COMPLETED 경로에는 evidence 확인이 없다. 아직 호출하는 코드가 없고 F-010에서 확인을 추가한다(Plan R3).
- 반영하지 않은 독립 리뷰 지적(M1, L1~L3)은 Plan Change Log에 적었다.


## F-002 데이터팩 import 및 검증 · 2026-11-30 KST
로컬 macOS. 테스트는 `tmp_path`에 만든 합성 manifest·CSV만 쓴다. PostgreSQL 검증은 일회용 `pgvector/pgvector:pg16` 컨테이너(합성 자격, 127.0.0.1)에서 실행하고 종료했다.
| AC | 케이스(합성 fixture) | 예상 | 실제 | 결과 |
|---|---|---|---|---|
| F-002-AC-01 | DP-03 헤더 12열·3행, BOM·NFD 헤더 | ACCEPTED, record 3, 실행 상태 키 없음 | 일치 | PASS |
| F-002-AC-01 | 필수 빈 값·`ON-1`·중복 ID·완료 값 | REJECTED, 코드별 1건, 행 번호 정확, record 0 | 일치 | PASS |
| F-002-AC-01 | 헤더 누락·미지 열 2개·헤더 중복 | REJECTED, `HEADER_MISSING(column_key)`·`HEADER_UNKNOWN` 2건(원문 없음)·`HEADER_DUPLICATE` | 일치 | PASS |
| F-002-AC-01 | manifest 추가 필드·빈 files·잘못된 JSON·중복 `(source_ref, version)`, registry 키·정규식 오류 | `ManifestInvalid` / `RegistryError`, DB 0행 | 일치 | PASS |
| F-002-AC-02 | 금지 헤더(`salary`, `연봉`), 민감 값(이메일·전화·주민번호 형식) | QUARANTINED, record 0, marker가 보고서·DB import 행·caplog·stdout에 없음 | 일치 | PASS |
| F-002-AC-02 | 미등록 `DP-99`·kind 불일치 | 파일을 열지 않고 QUARANTINED, content_hash null | 일치 | PASS |
| F-002-AC-02 | `../`·절대 경로·루트 밖 symlink, 크기·행 한도, 비 UTF-8 | `PATH_OUTSIDE_PACK` / `FILE_TOO_LARGE` / `ENCODING_INVALID` | 일치 | PASS |
| F-002-AC-02 | `DATAPACK_ROOT` 밖 manifest(`../`·절대 경로·root 밖 symlink), 미설정 시 cwd 기준 | 파일을 열기 전에 `ManifestInvalid`, DB 0행, CLI exit 1 / cwd 아래 정상 | 일치(Sonar S8707 대응, 재승인 후) | PASS |
| F-002-AC-03 | 같은 manifest 재import, 새 연결로 재시작 후 재import | `duplicate=true`, 행 수 불변 | 일치 | PASS |
| F-002-AC-03 | ACCEPTED 뒤 같은 version·다른 내용 / 조회를 우회한 부분 유일 인덱스 위반 | `VersionConflict`, manifest 전체 롤백, 행 수 불변 | 일치(리뷰 지적 반영 후) | PASS |
| F-002-AC-03 | REJECTED 뒤 수정 재import, tenant 분리, record flush 실패 주입 | 새 ACCEPTED / tenant별 독립 / 두 테이블 0행 후 재실행 성공 | 일치 | PASS |
| F-002-AC-03 | CLI 정상·거부·manifest 오류 | 종료 코드 0 / 2 / 1, stdout·stderr에 marker 없음 | 일치 | PASS |
| F-002-AC-03 | CLI 수동 실행(`PYTHONPATH=apps/backend`, 임시 SQLite, 합성 1행) 2회 | ACCEPTED·exit 0, 2회차 같은 `import_id` | 일치 | PASS |
| F-002-AC-03 | migration(SQLite): 0004 → head → check → 0004 → head → check | 인덱스 포함 왕복, 차이 없음 | 일치 | PASS |
| F-002-AC-03 | migration(PostgreSQL 16): upgrade head → check → downgrade 0004 → upgrade head → check | 왕복 성공, 차이 없음, 부분 인덱스 `WHERE status='ACCEPTED'` 존재 | 일치 | PASS |
| F-002-AC-03 | `uv run pytest -q` | 전체 통과 | 285 passed, 1 skipped(F-028 PostgreSQL 잠금, env 없음), 경고 2(기존 deprecation) | PASS |
| - | 실제 데이터팩(DP-03) 실행 | - | 사용자 결정으로 실행 안 함 | NOT RUN |
| - | `npm run build` | 프론트엔드 변경 없음 | - | N/A |

- 필수 열, 완료 값 거부, 1 MiB/1,000행 한도는 제품·기술 제안값이다(Spec Q1, Q2). 민감 값 패턴은 보조 검출이다(Q3).
- 동시 import 경합은 부분 유일 인덱스로 막는다. 실제 병렬 실행 테스트는 하지 않았고, 인덱스 위반 경로만 검증했다.

## F-023 Source Event·ID 정규화 · 2026-11-30 KST
로컬 macOS, SQLite. 테스트 입력은 모두 합성 ID(`ATS-APP-001` 등)다.
| AC | 케이스(합성 fixture) | 예상 | 실제 | 결과 |
|---|---|---|---|---|
| F-023-AC-01 | 같은 관측 2회 / 같은 ID·다른 `occurred_at` | duplicate=true, 행 변화 0 / `SourceEventConflict`, 변경 0 | 일치 | PASS |
| F-023-AC-01 | 같은 관측, `observed_at`만 나중 | duplicate=true, 저장된 observed_at은 처음 값 | 일치(리뷰 지적 반영 후) | PASS |
| F-023-AC-01 | ATS → `subject_links`·`same_as` 포함 Notion, 역순 도착 | canonical 지원자 1개, 사건 1개, source_event 2개 | 일치 | PASS |
| F-023-AC-01 | 링크가 서로 다른 canonical을 가리킴(+`same_as`로 기존 사건 참조) | 새 사건 NEEDS_REVIEW(IDENTITY_CONFLICT), 기존 매핑·사건·alias 불변 | 일치 | PASS |
| F-023-AC-01 | `same_as` 대상의 타입 불일치 / 링크 없는 다른 채널 같은 (지원자, 타입, 날짜) / 같은 채널 다른 ID | LINK_MISMATCH / POSSIBLE_DUPLICATE / 별개 NORMALIZED 2건 | 일치 | PASS |
| F-023-AC-02 | NOTION·`PORTAL-A`, ATS 링크 없음, FINAL_RESULT_NOTIFIED | NORMALIZED, review_reason null, 원천 필드 보존, case·outbox·handoff_event 0건 | 일치 | PASS |
| F-023-AC-03 | extra·금지 키, naive datetime, 잘못된 ID, `HIRE_CONFIRMED`, 같은 채널 링크, 링크 11개, 목록 중복 | ValidationError, marker 값 미반사, 저장 0 | 일치(9개 경우) | PASS |
| F-023-AC-03 | tenant 격리 / flush 실패 주입 / 다른 세션 선커밋 후 재수집 | 별도 canonical / 4개 테이블 0행 / 중복 행 0 | 일치 | PASS |
| F-023-AC-03 | migration(SQLite): upgrade head → downgrade 0005 → upgrade, `alembic check`, heads | 왕복 성공, 차이 없음, head `0009` 1개 | 일치 | PASS |
| F-023-AC-03 | `uv run pytest -q` | 전체 통과 | 306 passed, 1 skipped(F-028 PostgreSQL 잠금, env 없음) | PASS |
| - | PostgreSQL 동시성·migration | - | 실행 안 함 | NOT RUN |
| - | `uv run ruff check .` | ruff가 프로젝트 의존성에 없음 | - | N/A |
| - | `npm run build` | 프론트엔드 변경 없음 | - | N/A |

- source_system·event_type 목록, 링크 상한 10, 의심 중복의 Asia/Seoul 날짜 기준은 제품 제안값이다(Spec Q1, Q2).
- 신원·사건 병합 규칙은 2026-11-30 Product Owner 결정을 따른다.
