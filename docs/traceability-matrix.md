# 추적성 매트릭스

Feature ID는 GitHub Issue 기준(`[FEAT-NNN]` = `F-NNN`)이다. `legacy` 열은 `specs/legacy/`의 구 로컬 명세이며 AC 단위 대응은 `docs/feature-id-map.md`를 본다. 상태는 2026-11-29 기준이고, 부분 구현은 해당 Feature의 AC 전체 충족을 뜻하지 않는다.

| Feature | Issue | legacy | 근거 | 계약/구현 | 검증 | 상태 |
|---|---|---|---|---|---|---|
| F-001 | #34 | LF-018 | Constitution/N-01~03 | `apps/`, `compose.yaml`, `docs/scaffold-assessment.md` | tests/scaffold/, CI verify | 완료(#34 Done), Compose NOT RUN |
| F-002 | #37 | 없음 | DP-03(헤더) | `hr_ops/datapack.py`, `policies/datapack-sources.json`, migration 0005, CLI `python -m hr_ops.datapack` | tests/datapack/ | 구현(검토 대기): DP-03 양식 kind 검증·격리·재전송·충돌. 실데이터 실행 NOT RUN |
| F-003 | #43 | LF-004 | DP-03/04/05 | `hr_ops/tasks.py`, migration 0004, `POST /api/cases/{id}/tasks/{task_id}/transitions` | tests/tasks/ | 구현(검토 대기): 허용 전이·audit 트랜잭션·NEEDS_REVIEW·중복 0. 기한 계산은 F-009 |
| F-004 | #47 | LF-001 | DP-01/02 | - | - | 미착수 |
| F-005 | #48 | 없음 | - | - | - | 미착수 |
| F-006 | #53 | LF-002 | DP-01/02 | `hr_ops` contracts/service/api | tests/test_handoff.py | 부분 구현(legacy G1) |
| F-007 | #54 | LF-002, LF-003 | DP-01/02 | `hr_ops` service/persistence | tests/test_handoff.py | 부분 구현: case+ON-01~03+outbox 원자 저장, 중복 409 |
| F-008 | #57 | LF-003, LF-004, LF-005 | DP-01/02, DP-03/04/05 | `workflows/onboarding-v3.2.json` | tests/test_handoff.py | 정의만: 56 업무 catalog, 생성은 ON-01~03 |
| F-009 | #58 | LF-004, LF-017 | Constitution/N-01~03, DP-03/04/05 | - | - | 미착수 |
| F-010 | #62 | LF-006 | DP-03/04/05 | - | - | 미착수 |
| F-011 | #66 | LF-009 | Constitution/N-01~03 | - | - | 미착수 |
| F-012 | #67 | LF-010, LF-016 | Constitution/N-01~03 | - | - | 미착수 |
| F-013 | #72 | LF-013 | Constitution/N-01~03 | - | - | 미착수 |
| F-014 | #74 | LF-014 | Constitution/N-01~03 | - | - | 미착수 |
| F-015 | #63 | LF-007 | DP-03/04/05 | - | - | 미착수 |
| F-016 | #68 | LF-009 | Constitution/N-01~03 | - | - | 미착수 |
| F-017 | #76 | LF-008 | DP-03/04/05 | - | - | 미착수 |
| F-018 | #83 | LF-006, LF-017 | Constitution/N-01~03, DP-03/04/05 | - | - | 미착수 |
| F-019 | #21 | 없음 | - | `docs/feature-id-map.md` | docs/verification.md | 진행 중(#21) |
| F-020 | #33 | 없음 | Constitution 2·3·5·9 | `specs/contracts/domain-contracts.md`, `hire-confirmed-event.md` | tests/contracts/ | 계약 확정 |
| F-021 | #35 | LF-018 | Constitution/N-01~03 | `.github/workflows/ci.yml` | CI verify | scaffold |
| F-022 | #36 | 없음 | Constitution 6, PRD 문제와 사용자 | `hr_ops/auth.py`, `service.scoped_cases`, migration 0002 | tests/auth/ | 검증 완료(PR 리뷰 중), PostgreSQL NOT RUN |
| F-023 | #38 | LF-001 | DP-01/02 | `hr_ops/source_events.py`, migration 0009, `specs/contracts/domain-contracts.md` §2.9 | tests/source_events/ | 구현(검토 대기): 재수집 idempotency, 명시 링크 병합, 충돌·의심 중복 NEEDS_REVIEW, ATS 미등재 정상. adapter(F-024)·PostgreSQL 동시성 NOT RUN |
| F-024 | #39 | LF-012 | Constitution/N-01~03 | `hr_ops/worker.py` mock | tests/test_handoff.py | 부분 구현: mock receipt, real adapter 차단 |
| F-025 | #40 | 없음 | - | - | - | 미착수 |
| F-026 | #41 | 없음 | - | - | - | 미착수 |
| F-027 | #42 | LF-002, LF-016 | Constitution/N-01~03, DP-01/02 | `specs/contracts/data-classification.md`, `policies/data-classification.json`, `specs/contracts/hire-confirmed-event*` | tests/privacy/test_data_classification.py, tests/test_handoff.py | 검증 완료(PR 리뷰 중). 검색·모델 실제 연결·자동 삭제는 deferred |
| F-028 | #44 | LF-011 | Constitution/N-01~03 | `hr_ops/worker.py`, migration 0003 | tests/outbox/, tests/test_handoff.py | 구현(검토 대기): lease·SKIP LOCKED·fencing·backoff·DLQ·수신처 idempotency key. worker 전이 audit 미구현(F-043) |
| F-029 | #45 | 없음 | - | - | - | 미착수 |
| F-030 | #46 | LF-008 | DP-03/04/05 | - | - | 미착수 |
| F-031 | #49 | 없음 | - | - | - | 미착수 |
| F-032 | #50 | 없음 | - | - | - | 미착수 |
| F-033 | #51 | 없음 | - | - | - | 미착수 |
| F-034 | #52 | 없음 | - | - | - | 미착수 |
| F-035 | #55 | 없음 | - | - | - | 미착수 |
| F-036 | #56 | 없음 | - | - | - | 미착수 |
| F-037 | #59 | 없음 | - | - | - | 미착수 |
| F-038 | #60 | LF-005 | DP-03/04/05 | - | - | 미착수 |
| F-039 | #61 | 없음 | - | - | - | 미착수 |
| F-040 | #64 | 없음 | - | - | - | 미착수 |
| F-041 | #65 | 없음 | - | - | - | 미착수 |
| F-042 | #73 | LF-006, LF-014 | Constitution/N-01~03, DP-03/04/05 | - | - | 미착수 |
| F-043 | #69 | LF-009, LF-016 | Constitution/N-01~03 | - | - | 미착수 |
| F-044 | #71 | 없음 | - | - | - | 미착수 |
| F-045 | #70 | LF-010 | Constitution/N-01~03 | - | - | 미착수 |
| F-046 | #75 | 없음 | - | - | - | 미착수 |
| F-047 | #77 | LF-015 | Constitution/N-01~03 | `apps/frontend` | npm run build | 초기 화면: demo 토큰, 업무 3개 |
| F-048 | #78 | LF-015 | Constitution/N-01~03 | - | - | 미착수 |
| F-049 | #79 | LF-015 | Constitution/N-01~03 | - | - | 미착수 |
| F-050 | #80 | 없음 | - | - | - | 미착수 |
| F-051 | #81 | 없음 | - | - | - | 미착수 |
| F-052 | #82 | 없음 | - | - | - | 미착수 |
| F-053 | #84 | 없음 | - | - | - | 미착수 |
| F-054 | #85 | 없음 | - | - | - | 미착수 |
| F-055 | #86 | LF-011, LF-018 | Constitution/N-01~03 | - | - | 미착수 |
| F-056 | #87 | LF-018 | Constitution/N-01~03 | - | - | 미착수 |
| F-057 | #88 | LF-018 | Constitution/N-01~03 | - | - | 미착수 |
| F-058 | #89 | 없음 | - | - | - | 미착수 |
| F-059 | #90 | 없음 | - | `scripts/collaboration` | tests/collaboration | Done(#90) |
