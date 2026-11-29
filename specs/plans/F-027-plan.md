# F-027 Plan · 데이터 분류·개인정보 allowlist
상태: Approved

## Metadata
- Feature ID: F-027
- GitHub Issue: #42
- Feature Spec: ../features/F-027-data-classification-allowlist.md
- Branch: fix/F-027-dockerignore-policies (현재 수정 작업). 최초 구현은 feat/F-027-data-classification-allowlist(PR #98, 머지됨)

## Goal
`policies/data-classification.json`을 런타임 정책으로 읽어 목적별 투영 경계(`project`)를 만들고, API 500 경로와 로그에서 금지 값·원문이 새지 않게 한다.

## References
- `specs/contracts/data-classification.md`(이 Feature의 계약), `policies/data-classification.json`
- `apps/backend/hr_ops/contracts.py`(`HireConfirmedEvent`, 변경 없음), `api.py`(`validation_error` 422 처리), `service.py`(`confirm`, `view`)
- 기존 테스트: `tests/contracts/test_hire_confirmed_event_contract.py`(`ALLOWLIST`, marker 패턴, `client`·`payload`·`count()`), `tests/auth/test_rbac_isolation.py`(5개 테이블 `counts()`), `data/fixtures/hire-confirmed.json`

## Dependencies
- F-019(#21), F-020(#33) Done

## Scope
Claude(문서):
- 이 Plan, Feature Spec, `specs/contracts/data-classification.md`, `policies/data-classification.json`
- `specs/contracts/domain-contracts.md`, `policies/README.md`
- `docs/implementation-status.md`, `docs/traceability-matrix.md`, `docs/verification.md`

Codex(코드·테스트):
- 신규 `apps/backend/hr_ops/data_policy.py`
- 수정 `apps/backend/hr_ops/api.py`
- 수정 `apps/backend/Dockerfile`: `COPY policies policies` 한 줄만 추가한다(아래 판단 기록)
- 신규 `tests/privacy/test_data_classification.py`(`tests/privacy/__init__.py`는 필요할 때만)
- 수정 `.dockerignore`: `!policies/`, `!policies/**` 두 줄만 추가한다(Change Log 2026-11-29 수정 작업). 이번 수정 작업에서는 이 파일만 바꾼다

수정 금지:
- `policies/data-classification.json`(Claude 소유. 내용이 테스트와 맞지 않으면 Log에 적고 멈춘다)
- `contracts.py`, `service.py`, `persistence.py`, migration, `compose.yaml`, `.github/`, `apps/frontend/`
- 기존 테스트 파일

## Design
| 대상 | 시그니처 | 책임 |
|---|---|---|
| `data_policy.POLICY_PATH` | `Path` 상수: `Path(__file__).resolve().parents[3] / "policies" / "data-classification.json"` | 저장소 루트와 컨테이너(`/app`) 양쪽에서 같은 상대 위치다 |
| `data_policy.PolicyError` | `ValueError` 하위 클래스 | 메시지는 고정 문구 `"invalid data policy"`·`"record not permitted for purpose"`만 쓴다. 키·값을 넣지 않는다 |
| `data_policy.DataPolicy` | frozen dataclass(`fields: Mapping[str, FieldRule]`, `forbidden: frozenset[str]`, `purposes: Mapping[str, frozenset[str]]`) | 읽은 정책 |
| `data_policy.FieldRule` | frozen dataclass(`tier`, `retention`, `deletion`) | 필드 하나의 분류 |
| `data_policy.load_policy` | `(path: Path = POLICY_PATH) -> DataPolicy` | JSON을 읽고 검증한다. 검증 항목: `tier`가 `tiers` 안에 있음, `retention`이 `retention_classes` 키 안에 있음, `deletion`이 `deletion_methods` 안에 있음, `forbidden`과 `fields` 키가 겹치지 않음, `purposes`의 모든 필드가 `fields`에 있고 FORBIDDEN이 아님, `log`·`search_index`·`model_context`에 RESTRICTED 필드가 없음. 파일이 없거나 형식이 틀리면 `PolicyError("invalid data policy")`를 `from None`으로 던진다 |
| `data_policy.project` | `(policy: DataPolicy, record: Mapping[str, Any], purpose: str) -> dict[str, Any]` | 알 수 없는 purpose, FORBIDDEN 키, `fields`에 없는 키가 하나라도 있으면 `PolicyError("record not permitted for purpose")`를 던진다. 나머지는 purpose allowlist에 있는 키만 새 dict로 반환한다. 입력을 바꾸지 않는다. 값 안쪽(중첩 dict)은 검사하지 않는다. 최상위 키 기준이다 |
| `api.create_app` | 시그니처 유지 | 앱 생성 시 `load_policy()`를 호출하고 `app.state.data_policy`에 둔다. 실패하면 앱 생성이 실패한다. 처리되지 않은 `Exception`은 `{"detail": "internal error"}` 500으로 응답한다 |
| 서버 로그 | `logging.getLogger("hr_ops")` | 승인 성공·중복·충돌에서 `project(policy, {...}, "log")`로 만든 값만 남긴다(`event_id`, `case_id`, `status`). 500에서는 예외 클래스 이름만 남긴다. 예외 메시지·traceback·요청 값은 남기지 않는다 |

판단 기록:
- Dockerfile: 현행 이미지는 `policies/`를 복사하지 않는다. 시작 시 정책 로드(승인된 Design)를 컨테이너에서도 쓰려면 복사 한 줄이 필요하다. 승인된 Plan의 수정 금지 목록에는 Dockerfile이 없고, 빌드 대상 파일 하나를 추가할 뿐 동작 범위는 바뀌지 않는다. Compose 실행 검증은 Docker 미기동으로 NOT RUN이다.
- 500 경로(R2): Starlette `ServerErrorMiddleware`는 `Exception` 핸들러 실행 뒤 예외를 다시 던지고, uvicorn이 traceback을 기록할 수 있다. 테스트에서 로그 유출 0건을 맞추지 못하면 Codex가 원인을 Log에 적고 멈춘다. 다른 방식(예: 라우트 단 예외 변환)은 Claude가 정한다.

## Test Plan
marker는 `SENSITIVE-MARKER`, DB URL 형태 marker는 `postgresql://marker-user:marker-pass@marker-host/db`다. 테스트 이름에 `F_027_AC_01`·`F_027_AC_02`를 넣는다.

| AC | 케이스 | 입력(합성) | 기대 | 검증 방법 |
|---|---|---|---|---|
| AC-01 | 정상: 정책 로드 | 저장소 정책 파일 | 모든 필드에 tier·retention·deletion 값이 있음 | unit |
| AC-01 | 정상: 계약 동기화 | `HireConfirmedEvent.model_fields` | 모든 이벤트 필드가 `fields`에 있음. `handoff_storage` = 이벤트 필드 집합 | unit |
| AC-01 | 정상: 등급 | 정책 | RESTRICTED = `candidate_id`·`employee_id`·`leader_id`·`buddy_id`. FORBIDDEN ∩ fields = ∅ | unit |
| AC-01 | 거부: 형식 오류 | tmp 파일: 알 수 없는 tier, 알 수 없는 retention, forbidden과 fields 겹침, purpose에 미분류 필드, `log`에 RESTRICTED 필드, JSON 깨짐, 파일 없음 | `PolicyError`, 메시지가 고정 문구이고 tmp 파일의 값을 담지 않음 | unit |
| AC-02 | 거부: API 금지 키 | FORBIDDEN 목록 각 키 = marker | 422 고정 문구, 응답에 키·marker 없음, 5개 테이블 건수 불변 | integration |
| AC-02 | 거부: ID 필드 원문 | `team_id`=`"SENSITIVE-MARKER 홍길동"`, `leader_id`=`"marker@example.com"` | 422, 응답에 marker 없음, 건수 불변 | integration |
| AC-02 | 정상: DB 유출 0 | 위 거부 요청 모두 보낸 뒤 정상 승인 1건 | SQLite 파일 전체 바이트와 모든 테이블 dump에 marker 없음 | integration |
| AC-02 | 로그 | 정상·거부·중복(200)·충돌(409) 요청 동안 `caplog`(DEBUG, 전체 logger)·`capsys` | marker 0건. 로그 레코드에 `candidate_id`·`employee_id`·`leader_id` 값 0건 | integration |
| AC-02 | 실패: 500 | `confirm`을 monkeypatch해 marker와 DB URL marker를 담은 예외를 던짐. `TestClient(raise_server_exceptions=False)` | 500 `{"detail": "internal error"}`, 응답·로그·stdout·stderr에 marker 0건 | integration |
| AC-02 | 모델/검색 | fixture 이벤트 + `case_id`로 `project(…, "model_context")`, `"search_index"` | RESTRICTED 필드 없음, allowlist 키만 남음 | unit |
| AC-02 | 거부: 투영 | 레코드에 FORBIDDEN 키 추가, 미분류 키 추가, 알 수 없는 purpose | `PolicyError`, 메시지에 키·값 없음 | unit |
| AC-02 | 정상: 저장 투영 | fixture 이벤트로 `project(…, "handoff_storage")` | 16개 필드 그대로, 입력 dict 불변 | unit |
| AC-02 | 중복 | 같은 payload 재전송 | 200 같은 case(기존 동작) | integration |
| AC-01 | 시작 실패 | `POLICY_PATH`를 깨진 tmp 파일로 monkeypatch 후 `create_app` | `PolicyError`, 메시지에 파일 값 없음 | unit |

## Steps
1. AC별 테스트를 먼저 쓰고 실패를 확인한다.
2. `data_policy.py`를 구현한다.
3. `api.py`에 정책 로드, 500 처리, 로그를 넣는다. Dockerfile에 한 줄 추가한다.
4. `uv run pytest` 전체를 통과시키고 Implementation Log를 쓴다.

## Security and Privacy
- 오류 메시지·로그·응답에 요청 값, 키 이름, DB URL, 토큰, traceback을 넣지 않는다.
- 정책 파일이 틀리면 열린 상태(fail open)로 시작하지 않는다.
- 테스트는 합성 marker만 쓴다.

## Failure and Recovery
- 정책 파일 손상: 앱이 시작하지 않는다. 파일을 고치고 다시 시작한다.
- 500: 고정 응답. 원인은 예외 클래스 이름으로만 추적한다.

## Out of Scope
- 자동 보관 만료·삭제·가명화 실행, 실제 검색 색인·모델 연결, 데이터팩 import 적용, 역할별 응답 축소
- worker 출력 변경(현재 고정 문구 2개로 유출 경로 없음)

## Risks and Open Questions
- Q1: 목적별 allowlist와 RESTRICTED 등급은 제품 제안값이다.
- Q2: 보관 기간·삭제 방법은 확인 필요다. JSON에 `UNCONFIRMED`로 둔다.
- Q3: 편의 제공 정보는 FORBIDDEN이다.
- R1: 새 공유 계약 `data-classification.md`를 만든다. Plan 승인을 계약 추가 승인으로 본다.
- R2: 500 경로의 uvicorn traceback(위 판단 기록).
- R3: `project`는 최상위 키만 검사한다. 중첩 값 안의 원문 검사는 F-013(정제)·F-042(context)에서 다룬다.

## Approval
- 승인자 / 시각 / 조건: Product Owner / 2026-11-29 KST / 세션 Plan 승인. 조건 없음. 새 공유 계약(R1) 포함. Dockerfile 한 줄 추가는 Plan 작성 중 확인한 필요 사항으로 판단 기록에 남겼다.

## Change Log
- 2026-11-29: R2 처리 방법을 정했다. 실제 uvicorn에서 `Exception` 핸들러만으로는 예외가 다시 던져져 stderr traceback에 marker와 DB URL이 남았다(수동 재현 2건). 처리되지 않은 예외는 HTTP 미들웨어에서 잡아 고정 500으로 바꾸고, 예외가 서버까지 전파되지 않게 한다. 검증: `TestClient(raise_server_exceptions=True)`로 요청해도 예외가 올라오지 않고 500이 반환되는지 확인하고, 실제 uvicorn 수동 재현을 다시 한다. 범위·계약 변경은 없다.

- 2026-11-29: 기존 테스트 `tests/test_handoff.py::test_database_failure_rolls_back_entire_handoff` 한 건의 기대값만 바꾸도록 허용한다. 이 테스트는 DB 예외가 클라이언트까지 전파되기를 기대하지만, 승인된 요구사항(처리되지 않은 예외 → 고정 500)과 충돌한다. `pytest.raises` 대신 500 고정 응답을 확인하고 롤백 검증(4개 테이블 0건)은 그대로 둔다. 검증을 약하게 하지 않는다. 다른 기존 테스트는 바꾸지 않는다.
- 2026-11-29: 독립 리뷰(ecc:security-reviewer, HIGH 1·MEDIUM 3)를 반영한다.
  - HIGH(500 traceback 유출)는 위 R2 처리로 해결했다.
  - `api_case_view`를 실제로 적용한다. case 조회 응답(`/api/cases`, `/api/cases/{id}`)을 `project(policy, view(...), "api_case_view")`로 만든다.
  - `load_policy`에서 필수 purpose 5개(`handoff_storage`, `api_case_view`, `log`, `search_index`, `model_context`)가 있는지 명시적으로 검사한다.
  - `project`가 최상위 키만 검사한다는 점을 계약 문서에 적었다(R3).
  - 테스트를 보강한다: `search_index`·`model_context`에 RESTRICTED 필드, 필수 purpose 누락, `fields` 값이 dict가 아닌 경우. 로그 검사 대상에 `buddy_id` 값도 넣는다.
- 2026-11-29: 머지 뒤 결함 수정(사람 승인: 세션에서 "F-027 수정 PR" 선택, #42는 Done 유지). `.dockerignore`가 allowlist 방식이라 `policies/`가 빌드 컨텍스트에서 빠졌다. 그래서 `COPY policies policies`가 실패하고 api·migrate·worker 이미지가 빌드되지 않는다(`docker compose build api` FAIL, "/policies": not found). `.dockerignore`에 `!policies/`, `!policies/**` 두 줄을 추가한다. 임시 빌드 컨텍스트에서 이 두 줄로 빌드와 컨테이너 안 `load_policy(POLICY_PATH)` 성공을 확인했다. 브랜치는 `fix/F-027-dockerignore-policies`다. 코드·테스트·계약 변경은 없다.

## Implementation Log

- 구현 상태: implemented (정책 로드·투영, API 고정 500 및 승인 로그, 이미지 정책 복사). 실제 검색·모델 연결과 보관·삭제 실행은 deferred.
- 변경 파일: `apps/backend/hr_ops/data_policy.py`, `apps/backend/hr_ops/api.py`, `apps/backend/Dockerfile`, `tests/privacy/test_data_classification.py`, 이 Implementation Log.
- TDD: `uv run pytest tests/privacy/test_data_classification.py -q` 초기 FAIL (정책 모듈 부재), 구현 후 PASS (13건).
- 전체 검증: `uv run pytest -q` PASS (169건, 경고 2건); `apps/frontend`에서 `npm run build` PASS. Docker Compose 실행 NOT RUN (Docker 환경 미검증).
- AC-01: 정책·계약 일치와 손상된 정책 거부 PASS. AC-02: 합성 금지 입력·투영·중복·충돌·TestClient 500 응답 및 캡처 로그 검사 PASS. AC-03: 이 로그에 실행 결과 기록; `docs/verification.md` 갱신은 Codex 범위 밖이므로 NOT RUN.
- 남은 질문/위험: R2의 실제 uvicorn 서버 로그와 traceback 유출 여부는 검증하지 않았다. Starlette의 일반 Exception 핸들러는 예외를 다시 전파할 수 있으므로 TestClient 결과만으로 서버 로그 유출 0을 보장하지 않는다. Claude 검토 필요. Q1~Q3은 미확인이다.

- 2026-11-29 R2 리뷰 반영: `api.py`의 일반 Exception 핸들러를 HTTP 미들웨어로 교체해 처리되지 않은 예외를 고정 500으로 변환하고 예외 클래스 이름만 기록했다. `test_F_027_AC_02_internal_error`에 예외 전파 설정을 켠 TestClient 검증을 추가했으며 신규 두 파일의 문자열을 큰따옴표로 통일했다.
- TDD: `uv run pytest tests/privacy/test_data_classification.py::test_F_027_AC_02_internal_error -q --tb=no` 변경 전 FAIL (예외 전파); 구현 후 같은 테스트 `-q` PASS (1건).
- 실제 uvicorn 합성 재현: PASS. localhost 임시 서버에서 고정 500, 예외 클래스 로그를 확인했고 stdout/stderr에서 marker·DB URL·traceback이 없었다. 최초 샌드박스 실행은 로컬 포트 권한 거부로 NOT RUN, 권한 확장 후 PASS.
- `uv run pytest`: FAIL (168 PASS, 1 FAIL). 기존 `tests/test_handoff.py::test_database_failure_rolls_back_entire_handoff`는 DB 오류의 `RuntimeError`가 TestClient 호출자에게 전파되기를 기대하지만 R2는 예외 전파 없이 500을 요구한다. 해당 테스트는 이 검증에서 롤백 assertion까지 도달하지 못했다. 기존 테스트 수정은 Plan에서 금지되어 있어 변경하지 않고 중단한다. Claude가 기존 롤백 검증을 유지하면서 새 500 계약에 맞추는 방법을 결정해야 한다.

- 2026-11-29 독립 리뷰 및 기존 테스트 충돌 반영: case 조회 두 경로에 `api_case_view` 투영을 적용하고 필수 purpose 5개를 명시적으로 검사했다. 정책 거부·buddy 로그·case 조회 투영 테스트를 보강했다. 허용된 기존 롤백 테스트 한 건은 고정 500을 확인하도록 변경했으며 4개 테이블 롤백 검증은 유지했다.
- 변경 파일: `apps/backend/hr_ops/api.py`, `apps/backend/hr_ops/data_policy.py`, `tests/privacy/test_data_classification.py`, `tests/test_handoff.py`의 지정된 테스트, 이 Implementation Log.
- TDD: `uv run pytest tests/privacy/test_data_classification.py tests/test_handoff.py::test_database_failure_rolls_back_entire_handoff -q --tb=no` 구현 전 FAIL (필수 purpose 누락 2건 및 case 조회 투영 1건; 20건 PASS).
- 전체 검증: `uv run pytest` PASS (178건, 경고 2건). 기존 DB 실패 테스트의 고정 500 및 4개 테이블 롤백 검증 PASS. 프런트엔드 변경 없음; 이번 수정의 프런트엔드 빌드 NOT RUN.

- 2026-11-29 머지 뒤 결함 수정: implemented. 변경 파일은 `.dockerignore`와 이 Implementation Log다. `.dockerignore`에 정책 디렉터리와 그 내용을 빌드 컨텍스트에 포함하는 두 줄을 추가했다.
- 검증: `docker compose build api` PASS (`COPY policies policies` 성공); 빌드된 이미지에서 `load_policy(POLICY_PATH)` PASS; `uv run pytest` PASS (178건, 경고 2건). 수정 전 빌드 재현은 샌드박스의 Docker 설정 디렉터리 쓰기 거부로 NOT RUN이며, 결함 재현 결과는 위 Change Log에 기록되어 있다. 프런트엔드 변경이 없어 빌드 N/A. 남은 질문 없음.
