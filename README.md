# HR Operations · 개인 FDE 프로젝트
채용 → 입사확정 → 온보딩을 첫 도메인으로 삼는 독립 프로젝트다. 팀은 별도 저장소를 사용한다.
제출 마감: **2026-12-03 23:59 KST**.

## 현재 제공 범위
G0 명세 초안과 G1~G2의 작은 mock 수직 흐름을 제공한다. 승인된 입사확정 이벤트를 저장하면
온보딩 케이스와 outbox가 같은 트랜잭션으로 생성되고, DB worker가 mock 준비 요청을 기록한다.
실제 ATS/Notion/메일·인증·에이전트·RAG·56개 전체 업무 실행은 아직 구현하지 않았다.
React 운영 화면은 mock 이벤트 승인·케이스 조회의 시작점이다. 운영 배포용이 아니다.

## 시작
아래 순서대로 실행한다. 단계마다 health 확인 방법을 함께 적었다. 모든 명령은 저장소 루트에서 실행한다.
```sh
uv sync --group dev
uv run pytest
# DATABASE_URL은 API·worker·alembic 모두 필수다(기본값 없음). 로컬 SQLite 예:
export DATABASE_URL=sqlite:///./hr_ops.db
# 1) 스키마 초기화. worker보다 먼저 실행한다.
#    예전 순서(API 먼저)로 만든 hr_ops.db가 있으면 "table already exists"로 실패하니 합성 DB를 지우고 실행한다.
uv run alembic upgrade head
# 2) 터미널 1: 합성 데이터만 사용하는 로컬 API
DEMO_HR_TOKEN=local-demo-only PYTHONPATH=apps/backend uv run uvicorn --factory hr_ops.api:create_app --host 127.0.0.1 --port 8000
#    확인: curl http://127.0.0.1:8000/health
#    → {"status":"ok","mode":"synthetic-mock","full_service":false}
# 3) 터미널 2: worker(단발 실행, 필요하면 반복). 같은 DATABASE_URL을 export한다
PYTHONPATH=apps/backend uv run python -m hr_ops.worker
#    확인: exit 0, 출력 "worker processed=<N>"
#    스키마가 없으면 고정 오류 문구를 출력하고 exit 1로 끝난다
# 4) 터미널 3: frontend
cd apps/frontend
npm ci
npm run dev -- --host 127.0.0.1
#    확인: http://127.0.0.1:5173 응답, /api 요청은 8000으로 proxy된다
```
화면에 로컬 demo 토큰을 입력한다. `.env` 파일은 자동으로 읽지 않는다.
필수 환경변수(`DATABASE_URL`, API의 `DEMO_HR_TOKEN` 또는 `DEMO_PRINCIPALS`)가 없거나 비었으면 값을 출력하지 않고 변수 이름만 담은 문구로 시작을 거부한다.

**demo 인증(F-022).** 실제 SSO가 아니라 환경변수에 적은 합성 principal이다.
- `DEMO_HR_TOKEN`만 주면 `HR` 역할, `tenant-demo` tenant의 principal 하나로 동작한다.
- 여러 역할·tenant를 시험하려면 `DEMO_PRINCIPALS`에 JSON 배열을 준다. 항목은 `token`·`subject_id`·`role`(`HR`·`LEADER`·`BUDDY`)·`tenant_id`다. 이 값이 있으면 `DEMO_HR_TOKEN`은 무시한다.
- 형식이 틀리면 API가 시작되지 않는다.
- HR은 자기 tenant의 case 전체를 본다. LEADER·BUDDY는 이벤트의 `leader_id`·`buddy_id`가 자기 `subject_id`인 case만 본다.
- 승인과 worker tick은 HR만 할 수 있다. 권한 밖 case는 404로 응답한다.
SQLite는 개발 편의용이며 PostgreSQL 검증을 대신하지 않는다.
`/health`는 API 프로세스가 떠 있는지만 확인한다. DB 연결은 확인하지 않는다.

```sh
# 전체 로컬 compose 환경: DB + migration + API + worker + frontend
# localhost 포트만 노출; demo 자격만 사용
# 실행 전 Docker가 켜져 있어야 한다.
docker compose up --build
```
PostgreSQL 경로 smoke(새 DB migration → API·worker, 정상·거부·중복·실패 S1~S8)는 아래로 실행한다. 끝나면 `docker compose down -v`로 정리한다.
```sh
python3 scripts/smoke_compose.py
```
Compose는 Alembic 초기화를 사용한다. API의 SQLite 자동 테이블 생성은 테스트 편의 기능이다. 스키마 초기화는 Alembic으로 한다.
[명세](specs/prd.md) · [아키텍처](specs/architecture.md) · [핵심 계약](specs/contracts/hire-confirmed-event.md) ·
[구현 상태](docs/implementation-status.md) · [scaffold 평가](docs/scaffold-assessment.md) · [운영/복구](docs/operations-guide.md) · [검증 기록](docs/verification.md).

## 근거와 보존
실제 확인한 데이터팩의 경로·절과 Notion 학습 페이지는 [근거 목록](docs/source-register.md)에 기록했다.
원본 데이터팩은 기존 로컬 위치에 보존하고 Git에서 제외했다. 테스트는 합성 식별자만 쓴다.
CI(`.github/workflows/ci.yml`)의 `verify`는 PR마다 Gitleaks, `uv run pytest`, frontend build를 실행하고 결과를 job summary에 PASS/FAIL로 남긴다. `postgres-smoke`는 Compose PostgreSQL smoke를 실행한다.
변경은 Feature 브랜치와 PR로만 반영한다(`AGENTS.md`).
