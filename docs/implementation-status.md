# 구현 상태
| 구성 | 상태 | 한계 |
|---|---|---|
| Constitution/PRD/Architecture/ADR | 확정(F-019) | 목표 수치·업무 규칙은 제품 제안값. 회사 승인 없음 |
| Feature ID 대응표(`docs/feature-id-map.md`) | 작성 | 새 Feature Spec은 `specs/features/`에 진행한 Feature만 있다. legacy 18개는 `specs/legacy/` |
| 도메인 계약(`specs/contracts/domain-contracts.md`) | 확정(F-020) | 계약만 확정. 대부분 엔티티는 테이블 미구현 |
| HireConfirmedEvent Pydantic allowlist | 구현 | 합성 ID만, 실원천 adapter 없음 |
| 데이터 분류·목적별 allowlist(F-027) | 부분 구현 | 정책 시작 검증, 목적별 투영(`project`), API 고정 500, 로그 투영. 검색·모델 실제 연결 없음(경계 함수만). 보관 기간 `UNCONFIRMED`, 자동 삭제 없음 |
| HR demo 승인 API와 audit hash | 구현 | 승인 만료·취소 없음 |
| demo 인증·RBAC·tenant/case 격리(F-022) | 부분 구현 | 합성 principal(HR·LEADER·BUDDY)과 SQL 범위 조회. 실제 SSO·토큰 만료 없음. PostgreSQL에서 migration 0002 NOT RUN |
| case + ON-01~03 + outbox transaction | 구현 | ON-04~56 생성/기한 엔진 없음 |
| 공통 Task Engine(F-003) | 구현 | `task_instance`, 허용 전이·전이 audit, NEEDS_REVIEW 규칙, HR 전이 API. 기한 계산(F-009)·catalog 적용(F-008)·evidence 확인(F-010) 없음. ON-01~03 기한은 근거가 없어 null |
| 데이터팩 import·검증(F-002) | 구현 | DP-03 체크리스트 양식 kind 하나, 서비스 함수·CLI(`PYTHONPATH=apps/backend`). 등록 원천·헤더·행 검증, 격리·거부, 재전송·버전 충돌. 실제 데이터팩 실행 NOT RUN, API 없음, catalog 적용은 F-008 |
| Source Event·ID 정규화(F-023) | 구현 | 서비스 함수 `normalize_observation`만 있다(API·CLI 없음). source↔canonical 매핑, 재수집 시 추가 0건, `subject_links`·`same_as` 명시 링크 병합(도착 순서 무관), IDENTITY_CONFLICT·LINK_MISMATCH·POSSIBLE_DUPLICATE는 NEEDS_REVIEW. 호출 adapter는 F-024이고 NEEDS_REVIEW 해소는 미구현 |
| DB mock worker receipt | 구현 | lease·SKIP LOCKED·fencing·지수 backoff·DLQ(`dead`)·`idempotency_key`(F-028). 실제 외부 실행 없음. 스키마 없으면 고정 문구로 exit 1(F-001) |
| ON-01~56 catalog | 정의 | 역사적 판/모호한 기한 미확정 |
| React/Tailwind console | 초기 구현 | demo 토큰, 3 업무 조회/승인만 |
| PostgreSQL/pgvector + Alembic + Compose | scaffold | Alembic은 SQLite에서 검증. Compose·PostgreSQL 기동은 NOT RUN |
| Claude SDK/skills/hooks/budget/정식 승인 | 설계·경계 문서 | 호출 안 함 |
| Wiki/RAG/context isolation | 설계 문서 | 색인·검색·모델 연결 안 함 |
| Replay/Evals | 작은 합성 입력/pytest + 시나리오 명세 | 전체 데이터팩 평가 안 함 |
| 수습평가/1on1/오프보딩 | 후속 | 초기 범위 제외 |

구성 요소별 근거와 담당 Feature는 [scaffold-assessment.md](scaffold-assessment.md)(F-001)를 본다.
