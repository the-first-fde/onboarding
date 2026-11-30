# F-002 Plan · 데이터팩 import 및 검증
상태: Implemented
파일 이름: `specs/plans/F-002-plan.md`. 작성 규칙은 `docs/development-workflow.md`의 One Plan·Six Steps를 따른다. 구현 코드는 쓰지 않는다(시그니처와 책임만).

## Metadata
- Feature ID: F-002
- GitHub Issue: #37
- Feature Spec: ../features/F-002-datapack-import.md
- Branch: feat/F-002-datapack-import

## Goal
운영자가 CLI로 데이터팩 manifest를 import하면, 등록된 DP-03 체크리스트 양식 CSV를 결정론적으로 검증한다. 오류가 없는 파일만 정규화된 record로 저장된다. 그 밖의 파일은 원문을 남기지 않는 코드·건수 보고서와 함께 거부되거나 격리된다.

## References
- Spec: `specs/features/F-002-datapack-import.md`
- 계약: `specs/contracts/domain-contracts.md` §2.8(datapack), §4(0005)
- 정책:
  - `policies/datapack-sources.json`: 등록 원천, kind 스키마, 한도, 금지 헤더 별칭, 민감 값 패턴
  - `policies/data-classification.json`: `forbidden` 키
- 근거: `docs/source-register.md` DP-03(헤더 12열만 확인)

## Dependencies
- F-001·F-020·F-027이 닫혔다(2026-11-30 조회).
- migration head는 `0004`(F-003)다.

## Scope
Claude(문서·정책):
- 이 Plan과 Feature Spec
- `policies/datapack-sources.json`
- `specs/contracts/domain-contracts.md`
- `docs/verification.md`, `docs/implementation-status.md`, `docs/traceability-matrix.md`
- `data/README.md`

Codex(코드·테스트):
- 신규:
  - `apps/backend/hr_ops/datapack.py`
  - `migrations/versions/0005_datapack_import.py`(`revision="0005"`, `down_revision="0004"`)
  - `tests/datapack/test_datapack_import.py`
  - `tests/datapack/test_datapack_migration.py`
- 수정: `apps/backend/hr_ops/persistence.py`. 모델 2개만 추가한다.
- 수정 금지:
  - `api.py`, `contracts.py`, `auth.py`, `worker.py`, `tasks.py`, `data_policy.py`, `service.py`
  - `policies/`, `workflows/`, `scripts/`, `compose.yaml`, `.github/`, 기존 테스트
  - 실제 데이터팩 폴더 `FF_HR*`. 읽기도 금지한다.

## Design
### 입력
manifest(JSON 파일). Pydantic 모델이며 `extra="forbid"`, frozen이다.
| 필드 | 타입 | 규칙 |
|---|---|---|
| pack_id | str | `^[A-Za-z0-9-]{1,80}$` |
| pack_version | str | `^[A-Za-z0-9.-]{1,40}$` |
| as_of | date | |
| files | list[FileEntry] | 1개 이상. `(source_ref, version)` 중복 금지 |
| FileEntry.path | str | manifest가 있는 디렉터리 기준 상대 경로 |
| FileEntry.source_ref | str | `^[A-Za-z0-9-]{1,80}$` |
| FileEntry.kind | str | |
| FileEntry.version | str | `^[A-Za-z0-9.-]{1,40}$` |

pack 루트는 manifest 파일의 디렉터리다.

manifest 허용 위치(재승인 2026-11-30): `import_pack`은 manifest 경로를 읽기 전에 `resolve()`한다. 결과가 `DATAPACK_ROOT` 환경변수(없으면 현재 작업 디렉터리)를 `resolve()`한 경로 아래가 아니면 `ManifestInvalid`로 거부하고 파일을 열지 않는다(CLI exit 1). 경로 검사는 정규화된 문자열 비교(`os.path.realpath` + `os.path.commonpath`)로 하여 Sonar `pythonsecurity:S8707`(Path Traversal)이 sanitizer로 인식하게 한다.

### 파일 검증 순서
결정론적 순서이고, 파일 하나 안에서 all-or-nothing이다.
1. `source_ref`가 registry에 없으면 `SOURCE_UNREGISTERED`, 등록된 kind와 다르면 `KIND_MISMATCH`다. 둘 다 파일을 열지 않고 `QUARANTINED`로 둔다.
2. 경로를 NFC로 정규화하고 `resolve()`한다.
   - pack 루트 밖이면 `PATH_OUTSIDE_PACK`(`REJECTED`)이다. symlink로 루트를 벗어나는 경우와 절대 경로를 포함한다.
   - 파일이 없으면 `FILE_MISSING`(`REJECTED`)이다.
3. 크기가 `limits.max_bytes`를 넘으면 읽지 않고 `FILE_TOO_LARGE`(`REJECTED`)다. UTF-8(BOM 허용) 디코딩이나 CSV 파싱이 실패하면 `ENCODING_INVALID`(`REJECTED`)다. 행 수가 `limits.max_rows`를 넘으면 `FILE_TOO_LARGE`다.
4. 헤더를 NFC로 정규화하고 앞뒤 공백을 지운다.
   - 다음에 해당하면 `HEADER_FORBIDDEN`이고 `QUARANTINED`로 두며 행 검사를 하지 않는다.
     - 헤더가 `data-classification.json`의 `forbidden` 키다(소문자 비교).
     - 헤더가 `forbidden_header_aliases` 중 하나다.
   - kind `columns`에 없는 헤더는 `HEADER_UNKNOWN`이다. 원문 대신 개수만 기록한다.
   - 필수 키에 대응하는 헤더가 없으면 `HEADER_MISSING`이다(`column_key` 기록).
   - 같은 헤더가 반복되면 `HEADER_DUPLICATE`다.
   - 이 셋은 모두 `REJECTED`이고 행 검사를 하지 않는다.
5. 행 검사. 행 번호는 헤더를 1로 두어 데이터 첫 행이 2다. 셀 값은 앞뒤 공백을 지운다.
   - 필수 키 값이 비어 있으면 `REQUIRED_MISSING`(`column_key`)이다.
   - `id_key` 값이 `id_pattern`에 맞지 않으면 `ID_INVALID`다.
   - 이미 나온 ID면 `ID_DUPLICATE`다. 두 번째 행부터 표시한다.
   - `execution_state` 키에 값이 있으면 `EXECUTION_STATE_PRESENT`(`column_key`)다.
   - 셀이 `sensitive_value_patterns` 중 하나와 맞으면 `SENSITIVE_VALUE`(`column_key`)다. 이 오류가 1건이라도 있으면 파일이 `QUARANTINED`가 된다.
   - 그 밖의 오류만 있으면 `REJECTED`다.
6. 오류가 0건이면 `ACCEPTED`다. record payload는 정규 키 → 값이다. 빈 값은 빈 문자열로 둔다. `execution_state` 키는 payload에서 뺀다.

`content_hash`는 파일 바이트의 sha256이다. 열지 않은 파일(1단계 격리)은 null이다.

### 상태와 오류 코드
- import 상태: `ACCEPTED`, `REJECTED`, `QUARANTINED`
- 오류 코드:
  - `SOURCE_UNREGISTERED`, `KIND_MISMATCH`
  - `PATH_OUTSIDE_PACK`, `FILE_MISSING`, `FILE_TOO_LARGE`, `ENCODING_INVALID`
  - `HEADER_FORBIDDEN`, `HEADER_UNKNOWN`, `HEADER_MISSING`, `HEADER_DUPLICATE`
  - `REQUIRED_MISSING`, `ID_INVALID`, `ID_DUPLICATE`, `EXECUTION_STATE_PRESENT`, `SENSITIVE_VALUE`
- 위 코드들은 `str` Enum이다.
- manifest 자체의 오류(`MANIFEST_INVALID`)와 버전 충돌(`VERSION_CONFLICT`)은 예외로 처리한다. 해당 파일을 저장하지 않는다.

### 보고서
`ImportReport`(Pydantic, frozen, `extra="forbid"`):
- `import_id`(str | None)
- `source_ref`, `kind`, `version`
- `status`
- `duplicate`(bool, 재전송이면 true)
- `row_count`, `accepted_count`
- `error_counts`(dict[code, int])
- `errors`(list[`RowError`])

`RowError`의 필드는 `row`(int | None, 파일 수준이면 None), `code`, `column_key`(정규 키 | None)다. `HEADER_UNKNOWN`은 `column_key=None`이고 개수만큼 기록한다. 셀 값, 원본 헤더 문자열, 경로 문자열은 어떤 필드에도 넣지 않는다.

### 데이터 (0005)
| 테이블 | 컬럼 | 타입 | null | 비고 |
|---|---|---|---|---|
| datapack_import | id | String(36) PK | N | |
| | tenant_id | String(80) | N | |
| | pack_id | String(80) | N | |
| | source_ref | String(80) | N | |
| | kind | String(80) | N | |
| | version | String(40) | N | |
| | content_hash | String(64) | Y | 열지 않은 파일은 null |
| | status | String(20) | N | |
| | row_count | Integer | N | |
| | accepted_count | Integer | N | |
| | error_counts | JSON | N | |
| | errors | JSON | N | `RowError` 목록 |
| | actor | String(80) | N | |
| | imported_at | DateTime(tz) | N | |
| datapack_record | id | String(36) PK | N | |
| | tenant_id | String(80) | N | |
| | import_id | FK datapack_import.id | N | |
| | record_key | String(80) | N | |
| | payload | JSON | N | 정규 키만 |

제약:
- `datapack_import`: unique `(tenant_id, source_ref, version, content_hash)`(`uq_datapack_import_content`)
- `datapack_record`: unique `(import_id, record_key)`(`uq_datapack_record_key`)
- `datapack_import`: 부분 유일 인덱스 `uq_datapack_import_accepted` `(tenant_id, source_ref, version)` WHERE `status='ACCEPTED'`(SQLite·PostgreSQL `*_where`). 동시 import에서도 같은 버전의 ACCEPTED가 2건이 되지 않게 한다. 위반(`IntegrityError`)은 `VersionConflict`로 바꾸고 전체 롤백한다.
- downgrade는 두 테이블을 지운다.

### 중복·충돌
트랜잭션 하나 안에서 판정한다.
- 같은 tenant·source_ref·version·content_hash 행이 있으면 그 행의 보고서를 `duplicate=true`로 반환하고 아무것도 추가하지 않는다. content_hash가 null인 격리 건은 매번 새 시도로 기록한다.
- 같은 tenant·source_ref·version에 `ACCEPTED` 행이 있는데 content_hash가 다르면 `VersionConflict`다. 해당 manifest 전체를 롤백한다.

### 함수·CLI
| 대상 | 시그니처 | 책임 |
|---|---|---|
| registry | `load_source_registry(path: Path = SOURCES_PATH) -> SourceRegistry` | 정책 JSON 검증. 다음 중 하나라도 실패하면 `RegistryError`로 fail closed한다: 키 누락, 타입 오류, `required`·`execution_state`·`id_key`가 `columns` 값에 없음, 정규식 컴파일 실패 |
| 검증 | `validate_file(registry, forbidden: frozenset[str], entry: FileEntry, pack_root: Path) -> ValidationResult` | 1~6단계. DB가 없는 순수 함수다(파일 읽기만). `ValidationResult`는 status, content_hash, row_count, errors, records를 담는다 |
| manifest | `load_manifest(path: Path) -> Manifest` | JSON·스키마 검증. 실패하면 `ManifestInvalid`이고, 메시지는 고정 문구(값 반사 없음)다 |
| 서비스 | `import_pack(session, tenant_id: str, actor: str, manifest_path: Path, now: datetime) -> list[ImportReport]` | manifest의 파일별로 검증하고 중복을 판정한 뒤, import·record를 저장하고 commit한다. 예외가 나면 전체를 롤백한다 |
| CLI | `main(argv: list[str] \| None = None) -> int` | `PYTHONPATH=apps/backend uv run python -m hr_ops.datapack <manifest> --tenant <id> [--actor <id>]`. `DATABASE_URL`은 기존 settings 방식으로 읽는다. 보고서 목록을 JSON으로 stdout에 출력한다. 종료 코드: 모두 ACCEPTED면 0, 하나라도 REJECTED·QUARANTINED면 2, manifest 오류·버전 충돌이면 1(고정 문구 stderr) |

- 로그는 `logging`으로 남긴다. 파일마다 `import_id`, `status`, `row_count`, `accepted_count`, `error_counts`만 기록한다.
- tenant·actor 인자는 `^[A-Za-z0-9-]{1,80}$`로 검증한다.

## Steps
1. 테스트를 먼저 쓴다(RED). 합성 fixture는 각 테스트의 `tmp_path`에 manifest·CSV를 만든다.
2. registry·manifest·`validate_file`을 구현한다.
3. persistence 모델 2개와 migration 0005를 만든다.
4. `import_pack`과 CLI를 구현한다.
5. `uv run pytest`가 전체 통과해야 한다. 실패하면 Implementation Log에 기록한다.

## Security and Privacy
- 테스트 fixture의 셀 값에는 합성 marker(예: `SYNTHETIC-MARKER-7f3a`)를 넣는다. 그 뒤 보고서 JSON, `datapack_import` 행 전체, caplog, capsys에 marker가 없는지 확인한다(거부·격리 파일 기준).
- ACCEPTED record의 payload에는 양식 정의 텍스트가 저장된다. 이 텍스트를 검색·모델에 연결하는 Feature가 분류를 추가한다(F-013·F-042). 이번 Feature에는 모델 입력 경로가 없다(N/A).
- `audit_record`는 `case_id` FK가 필수라서 쓰지 않는다. `datapack_import`의 actor·content_hash·imported_at이 import 감사 기록이다. 통합 감사는 F-043이 맡는다.
- 실제 `FF_HR*` 폴더는 테스트·구현·검증 어디에서도 읽지 않는다.

## Test Plan
| AC | 케이스 | 입력(합성) | 기대 | 검증 방법 |
|---|---|---|---|---|
| F-002-AC-01 | 정상 | DP-03 헤더 12열, ON-01~03 3행, BOM 포함, NFD 헤더 | ACCEPTED, record 3, payload에 `completed`·`completed_on` 없음 | integration |
| F-002-AC-01 | 행 오류 | 필수 빈 값 1행, `ON-1` 1행, 중복 ID 1행, 완료 값 1행 | REJECTED, `error_counts` 각 1, 행 번호 정확, record 0 | unit |
| F-002-AC-01 | 헤더 오류 | `완료 기준` 누락 / 미지 열 2개 / 헤더 중복 | REJECTED, `HEADER_MISSING(column_key)` / `HEADER_UNKNOWN` 2건 / `HEADER_DUPLICATE` | unit |
| F-002-AC-01 | manifest | 추가 필드, 빈 files, 잘못된 JSON, 중복 `(source_ref, version)` | `ManifestInvalid`, DB 0행 | unit |
| F-002-AC-01 | registry | 필수 키가 columns에 없음, 잘못된 정규식 | `RegistryError` | unit |
| F-002-AC-02 | 금지 헤더 | `salary`·`연봉` 열(marker 값) | QUARANTINED, `HEADER_FORBIDDEN`, record 0, marker 미노출 | integration |
| F-002-AC-02 | 민감 값 | 셀 이메일·전화·주민번호 형식(합성) | QUARANTINED, `SENSITIVE_VALUE(column_key)`, marker 미노출 | integration |
| F-002-AC-02 | 미등록 원천 | `DP-99` / DP-03 + 다른 kind | QUARANTINED, content_hash null, 파일 열지 않음(존재하지 않는 경로로 확인) | unit |
| F-002-AC-02 | 경로 | `../x.csv`, 절대 경로, 루트 밖 symlink | REJECTED `PATH_OUTSIDE_PACK` | unit |
| F-002-AC-02 | manifest 위치 | `DATAPACK_ROOT` 밖 manifest(`../`, 절대 경로, root 밖 symlink) / 환경변수 없음 + cwd 아래 | `ManifestInvalid`·DB 0행·CLI exit 1 / 정상 | unit·integration |
| F-002-AC-02 | 크기·인코딩 | 한도를 낮춘 registry, 비 UTF-8 바이트 | `FILE_TOO_LARGE`, `ENCODING_INVALID` | unit |
| F-002-AC-03 | 재전송 | 같은 manifest 2회 | 2회차 `duplicate=true`, import·record 행 수 불변 | integration |
| F-002-AC-03 | 충돌 | ACCEPTED 뒤 같은 version·다른 내용 | `VersionConflict`, 행 수 불변 | integration |
| F-002-AC-03 | 재시도 | REJECTED 뒤 내용을 고쳐 같은 version으로 재import | 새 ACCEPTED 1건 | integration |
| F-002-AC-03 | 실패 복구 | record flush 중 예외(monkeypatch) | 두 테이블 0행, 재실행 시 ACCEPTED | integration |
| F-002-AC-03 | CLI | 정상 / 거부 / manifest 오류 | 종료 코드 0 / 2 / 1, stdout JSON에 marker 없음 | integration |
| F-002-AC-03 | migration | SQLite `upgrade 0004 → head → check → downgrade 0004 → upgrade head` | 테이블 생성·삭제, 차이 없음 | integration |

기존 테스트는 수정하지 않고 통과해야 한다. migration head 1개는 `tests/contracts/test_migration_heads.py`로 확인한다.

## Failure and Recovery
- 저장 중 실패하면 manifest 전체가 롤백된다. 같은 명령을 다시 실행하면 된다. 이미 저장된 동일 입력은 `duplicate`로 반환된다.
- 거부·격리 파일은 원천을 고쳐 다시 import한다. hash가 달라지므로 새 시도로 기록된다.
- 0005는 downgrade로 테이블을 지운다. 코드는 revert로 되돌린다.

## Out of Scope
- Feature Spec과 같다.

## Risks and Open Questions
- R1: 공통 계약에 테이블 2개와 정책 파일이 추가된다. Plan 승인을 계약 변경 승인으로 본다.
- R2: ACCEPTED record에 양식 자유 텍스트(title, completion_criterion, notes)가 저장된다. 비개인 업무 정의로 한정된 kind이고 민감 값 패턴으로 보조 검사한다. 하지만 패턴이 모든 개인정보를 잡지는 못한다(Spec Q3).
- Q1~Q3: Spec Open Questions와 같다.

## Approval
- 승인자: 저장소 소유자(사용자) / 2026-11-30 KST / 조건:
  - kind는 DP-03 체크리스트 양식 하나로 한정한다.
  - 진입점은 서비스 함수와 CLI만 둔다(API 없음).
  - 실제 데이터팩 실행은 NOT RUN으로 둔다.

## Change Log
- 2026-11-30: 최초 작성·승인.
- 2026-11-30: Sonar가 `commonpath` 비교를 sanitizer로 인식하지 않아 검사 형태를 `realpath(join(root, path))` + `startswith(root + os.sep)`로 바꿨다. 허용 범위는 같다. 상대 경로는 `DATAPACK_ROOT` 기준으로 해석한다(미설정 시 cwd이므로 기존과 같다).
- 2026-11-30: 재승인(사용자). PR #103에서 Sonar Quality Gate가 `pythonsecurity:S8707`(CLI 인자 manifest 경로) 1건으로 실패했다. manifest를 `DATAPACK_ROOT`(기본 cwd) 아래로 제한한다(보안 경계 변경).
- 2026-11-30: 리뷰 반영(Claude). 동시 import 경합으로 같은 버전에 ACCEPTED가 2건 생길 수 있어 부분 유일 인덱스 `uq_datapack_import_accepted`를 추가했다. 계약 §2.8 충돌 규칙을 DB에서 강제하는 보강이라 범위는 바뀌지 않는다. CLI 명령은 README와 같이 `PYTHONPATH=apps/backend` 전제로 표기한다(Codex 질문에 대한 답).

## Implementation Log
Codex가 작성한다: 변경 파일, 실행 명령과 PASS/FAIL, 질문, 모델 전환 기록.

### 2026-11-30 Codex 실행 기록 — 중단
- 상태: **미완료 / 모델 전환 필요**. Plan의 모든 AC별 테스트 케이스를 먼저 작성해야 하는 지시를 놓치고 일부 RED 테스트만 작성한 후 모델과 migration을 추가했다. AGENTS.md의 Model Switch 규칙에 따라 중단한다. 후속 담당자는 나머지 테스트를 먼저 작성하고 이어서 구현해야 한다.
- 변경 파일: `tests/datapack/test_datapack_import.py` (일부 테스트), `apps/backend/hr_ops/persistence.py` (모델 2개), `migrations/versions/0005_datapack_import.py` (신규), 이 Implementation Log.
- `uv run pytest tests/datapack/test_datapack_import.py -q`: **FAIL (RED)** — 아직 `hr_ops.datapack` 모듈이 없어 수집 단계에서 `ModuleNotFoundError` 발생.
- `uv run pytest`: **NOT RUN**. migration 왕복·CLI·나머지 AC 검증: **NOT RUN**. 실제 데이터팩 실행: **NOT RUN**.
- 질문: 없음. 구현 및 검증은 아직 완료되지 않았다.

### 2026-11-30 모델 전환 (Claude 기록)
- 전환: `gpt-6.1-terra` → `gpt-6.1-sol`
- 사유: terra가 "Plan의 지시나 완료 조건을 놓쳤다" 조건을 Log에 기록하고 중단했다. 테스트를 일부만 작성했고 `hr_ops.datapack`이 없다.
- 처리: terra의 미커밋 변경(일부 테스트, persistence 모델, 0005)은 그대로 두고 sol이 같은 Plan으로 이어서 진행한다.

### 2026-11-30 Codex 후속 실행 기록
- 상태: 코드 **implemented**, 합성 AC 검증 **PASS**. 단, 아래 CLI 실행 명령과 저장소 import 경로의 불일치가 남아 있어 최종 완료로 판단하지 않고 중단한다. Plan의 Scope·설계·정책·기존 테스트는 변경하지 않았다.
- 기존 미커밋 모델 2개·migration·테스트를 보존하고 이어서 작업했다. 누락된 Test Plan 케이스를 먼저 추가하고 `hr_ops.datapack` 미구현으로 인한 RED를 확인한 뒤 구현했다.
- 변경 파일:
  - `apps/backend/hr_ops/datapack.py`: frozen manifest·registry·보고서 모델, fail-closed 정책 검증, 파일 검증 순서·민감 값 격리·원문 없는 오류, 정규 record 생성, manifest 단위 트랜잭션·재전송·충돌 판정, CLI.
  - `apps/backend/hr_ops/persistence.py`: 이전 실행의 모델 2개를 그대로 사용·검증했다.
  - `migrations/versions/0005_datapack_import.py`: 이전 실행의 0005를 그대로 사용·검증했다.
  - `tests/datapack/test_datapack_import.py`: 기존 테스트를 유지하고 AC별 정상·거부·격리·정책 오류·경로·한도·재전송·tenant 격리·충돌 전체 롤백·flush 실패 복구·CLI·DB 연결 재생성 후 재전송 테스트를 추가했다.
  - `tests/datapack/test_datapack_migration.py`: 0004 → head → check → 0004 → head → check 왕복.
  - 이 Plan의 Implementation Log.
- 실행 명령과 결과:
  - `uv run pytest tests/datapack -q` (구현 전): **FAIL (RED)** — `hr_ops.datapack` 모듈 없음.
  - `uv run pytest tests/datapack -q` (구현 후): **PASS**, 48 passed. migration 왕복과 `alembic check` 포함.
  - `uv run pytest`: **PASS**, 263 passed, 1 skipped, 2 warnings. skipped는 기존 F-028 PostgreSQL 잠금 테스트이며 `F028_POSTGRES_URL` 미설정으로 **NOT RUN**이다. 경고는 기존 Starlette/httpx 및 Alembic 설정 deprecation이다.
  - `uv run pytest tests/datapack/test_datapack_import.py -q`: **PASS**, 49 passed. 전체 테스트 수집 이후 추가한 재시작·행 오류 집계 테스트 2개도 포함한다.
  - `apps/frontend`에서 `npm run build`: **PASS**. 프론트엔드 소스 변경 없음.
  - `git diff --check`: **PASS**.
  - `uv run python -m hr_ops.datapack --help`: **FAIL** — 저장소 루트의 기본 환경에서 `hr_ops`를 import할 수 없다. pytest는 `pyproject.toml`의 pythonpath 설정으로 실행된다.
  - `PYTHONPATH=apps/backend uv run python -m hr_ops.datapack --help`: **PASS**. README의 기존 API·worker 명령도 동일한 PYTHONPATH 방식을 사용한다.
- AC별 결과:
  - F-002-AC-01: **PASS** — BOM/NFD 헤더·3개 정상 record·필수/ID/중복/실행 상태·헤더 오류·manifest·registry 검증, 코드별 집계.
  - F-002-AC-02: **PASS** — 금지 헤더·민감 값·미등록/kind 불일치·루트 이탈·크기/행 수/인코딩; 거부·격리 record 0 및 marker의 보고서·DB import 행·로그·stdout 미노출.
  - F-002-AC-03: **PASS** — 서비스/CLI 함수 합성 테스트·재전송·버전 충돌·manifest 전체 롤백·저장 실패 후 재실행·재시작·migration. 단, Plan에 적힌 환경 변수 없는 모듈 실행 명령은 위와 같이 **FAIL**이다.
- 남은 질문: CLI 명령에 README와 같은 `PYTHONPATH=apps/backend` 전제를 명시할지, 별도 승인된 Scope에서 패키징을 변경할지 Claude/사람의 확인이 필요하다. `pyproject.toml`·문서 수정은 이번 Codex Scope 밖이므로 수행하지 않았다.
- 실제 데이터팩·외부 API·운영 DB·메일 호출: **NOT RUN**. 실제 `FF_HR*` 폴더는 읽지 않았다. 모델 입력 경로: **N/A**.
- commit·push·PR 생성·브랜치 변경·Issue/Project 변경·Done 전환: 수행하지 않았다. 최종 수용은 사람에게 남긴다.

### 2026-11-30 Codex 리뷰 지적 1건 반영
- 상태: **implemented / 검증 PASS**. Approved Plan의 리뷰 반영 Change Log·Design 제약과 사용자의 지시를 기준으로 수정했다. 최종 수용은 사람에게 남긴다.
- 변경 파일:
  - `apps/backend/hr_ops/persistence.py`: `DatapackImport`에 부분 유일 인덱스 `uq_datapack_import_accepted`를 추가했다. 키는 `(tenant_id, source_ref, version)`, 조건은 `status = 'ACCEPTED'`이며 `sqlite_where`·`postgresql_where`를 모두 지정했다.
  - `migrations/versions/0005_datapack_import.py`: 모델과 같은 부분 유일 인덱스를 생성한다. downgrade 시 테이블과 함께 제거된다.
  - `apps/backend/hr_ops/datapack.py`: `import_pack`에서 `IntegrityError`가 발생하면 manifest 전체를 rollback하고 고정 메시지의 `VersionConflict`로 변환한다. 원본 DB 예외는 노출하지 않는다.
  - `tests/datapack/test_datapack_import.py`: F-002-AC-03 테스트를 추가했다. 기존 ACCEPTED 조회 결과를 비워 사전 검사를 우회하고 다른 hash의 ACCEPTED 삽입을 실제 DB 인덱스로 차단한다. 앞서 같은 manifest에서 flush한 다른 version의 import·record도 롤백되어 기존 두 테이블의 행 수와 import ID가 유지되는지 확인한다. SQLite·PostgreSQL DDL에 유일 키와 WHERE 조건이 포함되는지도 확인한다.
  - `tests/datapack/test_datapack_migration.py`: F-002-AC-03 테스트를 추가했다. SQLite migration 후 인덱스 이름·unique·partial·열 순서·WHERE 조건을 확인하고, downgrade 제거·재upgrade 복원 및 양쪽 `alembic check`를 검증한다.
  - 이 Implementation Log. 기존 테스트를 삭제하거나 약화하지 않았다. 사용자가 수정한 계약·Plan 본문은 보존했다.
- 실행 명령과 결과:
  - `uv run pytest tests/datapack -q -k 'accepted_index'` (수정 전): **FAIL (RED)**, 3 failed, 50 deselected. 기존 조회를 우회하면 충돌이 발생하지 않고, 모델·migration에 인덱스가 없는 것을 확인했다.
  - `uv run pytest tests/datapack -q` (수정 후): **PASS**, 53 passed. SQLite migration 왕복·인덱스·`alembic check` 포함.
  - `uv run pytest`: **PASS**, 268 passed, 1 skipped, 2 warnings. skipped는 기존 F-028 PostgreSQL 잠금 테스트로 `F028_POSTGRES_URL` 미설정에 따른 **NOT RUN**이다. 기존 Starlette/httpx·Alembic deprecation 경고 2개는 유지된다.
  - `git diff --check`: **PASS**.
- CLI 질문: **해결됨**. 승인된 Plan·README의 `PYTHONPATH=apps/backend` 전제를 따른다. 추가 코드·패키징 변경 없음.
- 남은 질문: 없음. 실제 PostgreSQL DB 실행·동시 연결 경합 검증 및 실제 데이터팩 실행: **NOT RUN**. PostgreSQL 부분 인덱스는 DDL 컴파일만 검증했다. 프론트엔드 변경·빌드: 이번 리뷰 수정에서는 **N/A**(이전 실행의 빌드는 PASS).
- commit·push·PR·브랜치·Issue/Project 변경 없음. 실제 HR 데이터·외부 API·운영 DB·메일 호출 없음.

### 2026-11-30 Codex Sonar S8707 대응 — manifest 허용 위치
- 상태: **implemented / 로컬 검증 PASS**. 재승인된 Design 입력 절·Change Log·F-002-AC-02 manifest 위치 Test Plan과 사용자 지시를 기준으로 수정했다.
- 변경 파일:
  - `apps/backend/hr_ops/datapack.py`: `load_manifest`에서 `DATAPACK_ROOT`(미설정 시 cwd)와 입력 경로를 `os.path.realpath`로 정규화하고 `os.path.commonpath`로 포함 관계를 검사한다. 밖이면 파일을 열기 전에 고정 메시지의 `ManifestInvalid`를 발생시킨다. 검사를 통과한 정규화 문자열만 `open`에 전달한다. 직접 로더 호출과 서비스·CLI 경로 모두 같은 검사를 거친다. `import_pack`의 pack 루트도 실제 manifest 경로의 디렉터리를 사용한다.
  - `tests/datapack/test_datapack_import.py`: 기존 `setup_pack` fixture에서 monkeypatch로 `DATAPACK_ROOT=tmp_path`를 지정했다. 기존 검증은 유지하고 AC-02 manifest 위치 테스트 17개를 추가했다. 루트 밖 `../`·절대 경로·symlink·같은 접두사의 형제 디렉터리를 로더·서비스·CLI에서 거부하는지 확인한다. `builtins.open`과 `Path.open`이 호출되지 않는지, DB 두 테이블이 0행인지, CLI exit 1·고정 stderr인지 검증한다. 환경변수 없는 cwd 아래 상대/절대 경로 허용·cwd 밖 거부·정규화된 루트 및 내부 manifest symlink 허용도 확인한다.
  - 이 Implementation Log. 사용자가 변경한 Feature Spec·Plan 본문은 보존했고, `tests/datapack` 밖 기존 테스트와 기타 파일은 수정하지 않았다.
- TDD 및 실행 명령:
  - `uv run pytest tests/datapack/test_datapack_import.py -q -k manifest_location` (구현 전): **FAIL (RED)**, 14 failed, 3 passed, 51 deselected. 외부 manifest 읽기 시도·기본 cwd 이탈 허용·symlink pack 루트 처리를 확인했다.
  - `uv run pytest tests/datapack -q` (구현 후): **PASS**, 70 passed. 기존 AC 및 migration 왕복·`alembic check` 포함.
  - `uv run pytest`: **PASS**, 285 passed, 1 skipped, 2 warnings. 기존 F-028 PostgreSQL 잠금 테스트는 `F028_POSTGRES_URL` 미설정으로 **NOT RUN**이며 Starlette/httpx·Alembic deprecation 경고 2개는 유지된다.
  - `git diff --check`: **PASS**.
- SonarCloud PR #103 재분석·Quality Gate: **NOT RUN**. 요청된 sanitizer 형태를 구현했지만 Sonar의 실제 판정은 아직 확인하지 않았다.
- 남은 질문: 없음. 실제 데이터팩·외부 API·운영 DB·메일 호출: **NOT RUN**. 실제 `FF_HR*` 폴더는 읽지 않았다. 프론트엔드 변경·빌드: 이번 수정에서는 **N/A**.
- commit·push·PR·브랜치·Issue/Project 변경 없음. 최종 수용은 사람에게 남긴다.

### 2026-11-30 Codex Sonar S8707 후속 — 검사 패턴 변경
- 상태: **implemented / 로컬 검증 PASS**. 사용자의 이번 명시적 수정 지시를 기준으로, 기존 manifest 허용 위치 정책을 유지하면서 검사 형태를 변경했다. Plan 본문의 상태·Design·Change Log와 기존 테스트는 수정하지 않았다.
- 변경 파일:
  - `apps/backend/hr_ops/datapack.py`: `load_manifest`에서 `root = realpath(DATAPACK_ROOT 또는 cwd)`, `candidate = realpath(join(root, fspath(path)))`로 경로를 만들고, `candidate != root and not candidate.startswith(root + os.sep)`이면 파일을 열기 전에 `ManifestInvalid`로 거부한다. 통과한 `candidate`만 `open`에 전달한다. 기존 commonpath 비교를 제거했다. `import_pack`의 pack 루트 계산에도 동일한 root 기준 경로 결합을 적용하여 manifest와 CSV가 같은 실제 디렉터리를 기준으로 처리되게 했다.
  - 이 Implementation Log.
- 실행 명령과 결과:
  - `uv run pytest`: **PASS**, 285 passed, 1 skipped, 2 warnings. 기존 AC-02 manifest 경로 거부·파일 미열기·DB 0행·CLI exit 1 및 정상 경로 테스트를 변경 없이 통과했다. migration 왕복·`alembic check`도 포함한다.
  - skipped: 기존 F-028 PostgreSQL 잠금 테스트는 `F028_POSTGRES_URL` 미설정으로 **NOT RUN**. 기존 Starlette/httpx·Alembic deprecation 경고 2개 유지.
  - `git diff --check`: **PASS**.
- SonarCloud 재분석·Quality Gate: **NOT RUN**. 사용자가 지정한 sanitizer 패턴을 적용했으며 실제 Sonar 판정은 아직 확인하지 않았다.
- 남은 질문: 없음. 실제 데이터팩·외부 API·운영 DB·메일 호출: **NOT RUN**. 프론트엔드 변경·빌드: **N/A**.
- commit·push·PR·브랜치·Issue/Project 변경 없음. 최종 수용은 사람에게 남긴다.
