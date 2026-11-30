# F-002 Plan · 데이터팩 import 및 검증
상태: Approved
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
| CLI | `main(argv: list[str] \| None = None) -> int` | `uv run python -m hr_ops.datapack <manifest> --tenant <id> [--actor <id>]`. `DATABASE_URL`은 기존 settings 방식으로 읽는다. 보고서 목록을 JSON으로 stdout에 출력한다. 종료 코드: 모두 ACCEPTED면 0, 하나라도 REJECTED·QUARANTINED면 2, manifest 오류·버전 충돌이면 1(고정 문구 stderr) |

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

## Implementation Log
Codex가 작성한다: 변경 파일, 실행 명령과 PASS/FAIL, 질문, 모델 전환 기록.
