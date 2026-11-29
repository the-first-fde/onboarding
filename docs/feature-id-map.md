# Feature ID 대응표
상태: F-019(#21) 산출물. PR에서 사람이 검토한 뒤 확정한다. 새 Feature Spec을 쓸 때 이 표의 legacy AC를 References에 적고 옮긴다.

## 기준
- Canonical Feature ID는 GitHub Issue `[FEAT-NNN]` = `F-NNN`이다(001~059).
- legacy 로컬 명세는 `LF-NNN`으로 부르고 `specs/legacy/`에 원문 그대로 보존한다. 번호가 같아도 새 `F-NNN`과 다른 기능이다.
- 대응은 AC 문장의 의미로 판단했다. 유형: `동일`(같은 조건·응답), `분할`(여러 새 AC에 나뉨), `부분`(일부만 대응, 나머지는 비고에 적음), `Post-MVP`(대응 Feature가 Post-MVP milestone).
- Priority는 조직 Issue Field, 의존성은 Issue의 Blocked by 관계 기준이다(2026-11-29 조회, Issue 본문 의존성과 59건 모두 일치).

## 1. legacy AC → 새 Feature
| legacy AC | 요지 | 새 Feature AC | 유형 | 비고 |
|---|---|---|---|---|
| LF-001-AC1 | 최종합격 통보는 채용 사건만, 온보딩 미생성 | F-004-AC2 | 동일 | F-005-AC2(자동 합격 거부)와 함께 검증 |
| LF-001-AC2 | ATS에 없는 포털 지원자는 Notion 원천 사용, ATS 누락 단정 금지 | F-023-AC2 | 동일 | |
| LF-002-AC1 | HR 승인 시 case·outbox 같은 트랜잭션 | F-006-AC1, F-007-AC1 | 분할 | 생산(F-006)과 소비(F-007) 경계는 F-020-AC2 |
| LF-002-AC2 | 연봉·면접 점수 필드는 422, 원문 미응답 | F-006-AC2, F-027-AC2 | 분할 | |
| LF-003-AC1 | 동일 이벤트 재전송 시 기존 case 반환, 업무 중복 없음 | F-007-AC2 | 동일 | |
| LF-003-AC2 | 버디·노트북 미확정 값 유지, 조건부 업무 보류 | F-008-AC2 | 동일 | |
| LF-004-AC1 | 첫 주 일반 규칙 없으면 기한 추정 없이 NEEDS_REVIEW | F-009-AC2, F-003-AC2 | 분할 | |
| LF-004-AC2 | 노트북 null이면 장비 업무 삭제 금지 | F-008-AC2, F-003-AC2 | 분할 | |
| LF-005-AC1 | ON-01~56 catalog 중복·누락·source 참조 검사 | F-008-AC1 | 동일 | |
| LF-005-AC2 | OJT 기준 없으면 기준 수립 요청, 완료 차단 | F-038-AC2 | Post-MVP | MVP 미구현: 기준 수립 요청 생성은 없고 F-003-AC2·F-009-AC2의 NEEDS_REVIEW로 완료 차단만 보장(Q1) |
| LF-006-AC1 | ON-38 늦게 발견한 완료 근거: 실제 완료일·관측일 구분 | F-010-AC1 | 동일 | |
| LF-006-AC2 | replay 시점 이후 관측 근거는 현재 컨텍스트에서 제외 | F-010-AC2, F-018-AC1, F-042-AC2 | 분할 | |
| LF-007-AC1 | ON-07 서류 하나만 확인되면 미완료·누락 종류 표시 | F-015-AC1 | 동일 | 부분 서류는 F-015-AC2에도 언급 |
| LF-007-AC2 | ON-24 접근 실패: 리더·버디 혼선 검토 요청, 권한 자동 확대 금지 | F-015-AC2 | 동일 | |
| LF-008-AC1 | v3.2 변경 승인 시 영향 case·추가/수정 task·버전 이력 | F-017-AC1, F-030-AC1 | Post-MVP | MVP는 단일 template 버전 고정(Q2) |
| LF-008-AC2 | 진행 중 입사자는 소급 대상·재기한 승인, 완료 증거 보존 | F-017-AC2, F-030-AC2 | Post-MVP | Q2 |
| LF-009-AC1 | 증거 부족 시 근거없음·필요한 확인 출력 | F-016-AC2, F-011-AC1 | 분할 | 구조화 출력 스키마는 F-011 |
| LF-009-AC2 | 도구·비용 한도 초과 시 중단, run 종료 사유 기록 | F-011-AC2, F-043-AC2 | 분할 | |
| LF-010-AC1 | 승인 후 payload 변경 시 승인 무효, 실행 거부 | F-012-AC2 | 동일 | |
| LF-010-AC2 | 미승인 외부 실행은 호출 전 차단, 감사 기록 | F-012-AC2, F-045-AC1 | 분할 | F-045는 Post-MVP. MVP는 F-012에서 보장 |
| LF-011-AC1 | 같은 outbox 재처리 시 mock receipt 하나 | F-028-AC2 | 동일 | |
| LF-011-AC2 | 커밋 전 실패 시 case·outbox·audit 함께 롤백 | F-028-AC1, F-055-AC1 | 분할 | |
| LF-012-AC1 | mock 모드는 네트워크 호출 없이 로컬 receipt | F-024-AC1 | 동일 | |
| LF-012-AC2 | 실제 adapter 선택 시 미구현 오류, mock 성공 위장 금지 | F-024-AC2 | 동일 | |
| LF-013-AC1 | draft 문서 색인 거부 | F-013-AC2 | 동일 | |
| LF-013-AC2 | sources·effective_from 없으면 검수 실패 | F-013-AC1 | 동일 | |
| LF-014-AC1 | 다른 case 문서는 모델 입력 전 제외 | F-042-AC2, F-014-AC1 | 분할 | |
| LF-014-AC2 | 시점에 유효한 근거 없으면 근거없음, 낡은 규정 사용 금지 | F-014-AC2 | 동일 | 오래된 규정 평가는 F-046-AC2 |
| LF-015-AC1 | demo HR 승인 후 case·ON-01~03 화면 표시 | F-048-AC1, F-049-AC1 | 분할 | ON-01~03 한정은 새 AC에서 ON-01~56 전체로 확장 |
| LF-015-AC2 | API 실패 시 성공 대신 오류 상태 | F-047-AC1, F-048-AC2, F-049-AC2 | 분할 | |
| LF-016-AC1 | 승인 커밋 시 actor·payload hash·case 결합 audit | F-012-AC1, F-043-AC1 | 분할 | HR 입사확정 승인 audit는 F-006-AC1 |
| LF-016-AC2 | 민감 입력 거부 시 로그에 원문 미기록 | F-027-AC2, F-043-AC2 | 분할 | |
| LF-017-AC1 | 관측시각순 replay, 미래 이벤트 제외, 중복에도 동일 결과 | F-018-AC1, F-018-AC2 | 분할 | |
| LF-017-AC2 | ON-49 기준 없으면 임의 완료 0건 | F-018-AC2, F-009-AC2 | 부분 | ON-49 고유 판정 근거 미확정(Q3) |
| LF-018-AC1 | 새 환경 compose 시작 시 migration 후 API·worker·UI 준비 | F-056-AC1, F-021-AC2, F-001-AC1 | 분할 | |
| LF-018-AC2 | DB·외부 API 중단 시 실패 상태·복구 절차 공개 | F-055-AC1, F-055-AC2, F-057-AC2 | 분할 | |

합계: legacy AC 36개 중 대응 없음 0개. `Post-MVP` 3개(LF-005-AC2, LF-008-AC1, LF-008-AC2), `부분` 1개(LF-017-AC2).

legacy 공통 계약 `specs/contracts/hire-confirmed-event.md`·`.schema.json`은 legacy가 아니다. 현행 계약으로 유지하고 F-020에서 확정한다.

## 2. 새 Feature ID 목록
| ID | Issue | 제목 | Milestone | Priority | 선행(Blocked by) | legacy 근거 |
|---|---|---|---|---|---|---|
| F-001 | #34 | 프로젝트 scaffold 검증·보완 | M0 | P0 | F-019, F-020 | LF-018 |
| F-002 | #37 | 데이터팩 import 및 검증 | M1 | P0 | F-001, F-020, F-027 | 없음 |
| F-003 | #43 | 공통 Task Engine | M1 | P0 | F-001, F-020 | LF-004 |
| F-004 | #47 | 지원자 접수·채용 case | M2 | P0 | F-002, F-022 | LF-001 |
| F-005 | #48 | 채용 단계 workflow | M2 | P0 | F-003, F-004 | 없음 |
| F-006 | #53 | 입사확정 검증·HR 도메인 승인 | M2 | P0 | F-005, F-022 | LF-002 |
| F-007 | #54 | 자동 온보딩 handoff 소비 | M2 | P0 | F-006, F-028, F-003 | LF-002, LF-003 |
| F-008 | #57 | ON-01~56 체크리스트 생성 | M3 | P0 | F-007, F-003, F-002 | LF-003, LF-004, LF-005 |
| F-009 | #58 | 기한·진행률 계산 | M3 | P0 | F-008 | LF-004, LF-017 |
| F-010 | #62 | 증거 수집·검증과 시간 모델 | M3 | P0 | F-003, F-023, F-022 | LF-006 |
| F-011 | #66 | Claude Agent Runtime·Markdown prompts·Skills | M4 | P0 | F-010, F-042, F-022 | LF-009 |
| F-012 | #67 | 실행 제안·Approval Gateway | M4 | P0 | F-011, F-022 | LF-010, LF-016 |
| F-013 | #72 | HR LLM Wiki 검수 파이프라인 | M4 | P0 | F-002, F-027 | LF-013 |
| F-014 | #74 | LangChain RAG pipeline | M4 | P0 | F-013, F-042 | LF-014 |
| F-015 | #63 | 업무 상태 불일치 탐지 | M3 | P0 | F-010, F-005, F-009 | LF-007 |
| F-016 | #68 | Agent 기반 예외 해결 | M4 | P0 | F-011, F-012, F-015, F-014 | LF-009 |
| F-017 | #76 | 정책 진화·승인된 소급 적용 | Post-MVP | P1 | F-013, F-030, F-008, F-012 | LF-008 |
| F-018 | #83 | Event Replay·미래 정보 누출 검증 | M5 | P0 | F-007, F-009, F-015, F-024 | LF-006, LF-017 |
| F-019 | #21 | Constitution·PRD 확정 및 ID 대응표 검토 | M0 | P0 | 없음 | 없음 |
| F-020 | #33 | Architecture·Domain Contract 확정 | M0 | P0 | F-019 | 없음 |
| F-021 | #35 | 개발 환경·CI 검증 | M0 | P0 | F-001 | LF-018 |
| F-022 | #36 | 인증·RBAC 및 tenant/case 격리 | M0 | P0 | F-001, F-020 | 없음 |
| F-023 | #38 | Source Event·ID 정규화 | M1 | P0 | F-002 | LF-001 |
| F-024 | #39 | Mock adapters와 synthetic fixtures | M1 | P0 | F-023 | LF-012 |
| F-025 | #40 | Notion·Workspace 읽기 연동 | Post-MVP | P1 | F-023, F-024, F-022, F-027 | 없음 |
| F-026 | #41 | ATS·추가 채널 읽기 연동 | Post-MVP | P1 | F-023, F-024, F-022, F-027 | 없음 |
| F-027 | #42 | 데이터 분류·개인정보 allowlist | M0 | P0 | F-019, F-020 | LF-002, LF-016 |
| F-028 | #44 | Transactional outbox·worker 내구성 | M1 | P0 | F-001, F-020 | LF-011 |
| F-029 | #45 | Scheduler·background jobs | Post-MVP | P1 | F-003, F-028 | 없음 |
| F-030 | #46 | Workflow template 버전 관리 | Post-MVP | P1 | F-003, F-008 | LF-008 |
| F-031 | #49 | 리더 검토·결과 통보 | Post-MVP | P1 | F-005, F-012, F-045 | 없음 |
| F-032 | #50 | 면접 일정 조율 | Post-MVP | P1 | F-005, F-029, F-045 | 없음 |
| F-033 | #51 | JD·공고·다이렉트 소싱 | Post-MVP | P2 | F-005, F-026, F-012, F-045 | 없음 |
| F-034 | #52 | 채용 지표 분석 | Post-MVP | P2 | F-005, F-023, F-022 | 없음 |
| F-035 | #55 | 입사일 변경·입사 취소 | Post-MVP | P1 | F-007, F-009, F-012 | 없음 |
| F-036 | #56 | 실제 Notion 직원 DB 동기화 | Post-MVP | P1 | F-007, F-025, F-012, F-045 | 없음 |
| F-037 | #59 | 환영·계정·장비 요청 | Post-MVP | P1 | F-008, F-012, F-045 | 없음 |
| F-038 | #60 | OJT·교육 후속 확인 | Post-MVP | P1 | F-008, F-010, F-040 | LF-005 |
| F-039 | #61 | 30/60/90일 업무·온보딩 종료 | Post-MVP | P1 | F-008, F-009, F-010, F-040 | 없음 |
| F-040 | #64 | 증거 검토·정정 workflow | M3 | P0 | F-010, F-022 | 없음 |
| F-041 | #65 | 지속 모니터링 | Post-MVP | P1 | F-015, F-029, F-040 | 없음 |
| F-042 | #73 | Case Context Assembler | M4 | P0 | F-020, F-022, F-027 | LF-006, LF-014 |
| F-043 | #69 | Agent 관측·감사·비용 추적 | M4 | P0 | F-011, F-012, F-028 | LF-009, LF-016 |
| F-044 | #71 | Subagents·병렬 실행 | Post-MVP | P2 | F-011, F-012, F-043 | 없음 |
| F-045 | #70 | 외부 쓰기 adapter | Post-MVP | P1 | F-012, F-024, F-028, F-027 | LF-010 |
| F-046 | #75 | RAG 평가·회귀 기준선 | M4 | P0 | F-014 | 없음 |
| F-047 | #77 | 운영 UI shell·권한 경계 | M1 | P0 | F-001, F-022 | LF-015 |
| F-048 | #78 | 채용·입사확정 handoff UI | M2 | P0 | F-047, F-005, F-006, F-007 | LF-015 |
| F-049 | #79 | 온보딩·증거 UI | M3 | P0 | F-047, F-008, F-009, F-015, F-040 | LF-015 |
| F-050 | #80 | Agent·승인 console | M4 | P0 | F-047, F-012, F-016, F-043 | 없음 |
| F-051 | #81 | 운영 dashboard | Post-MVP | P1 | F-049, F-050, F-043 | 없음 |
| F-052 | #82 | 지식·workflow 관리 UI | Post-MVP | P1 | F-047, F-013, F-030, F-017 | 없음 |
| F-053 | #84 | E2E 통합 시나리오 검증 | M5 | P0 | F-018, F-048, F-049, F-050, F-046 | 없음 |
| F-054 | #85 | 보안 평가 | M5 | P0 | F-022, F-027, F-012, F-014, F-049, F-050 | 없음 |
| F-055 | #86 | 장애·복구 평가 | M5 | P0 | F-028, F-024, F-018 | LF-011, LF-018 |
| F-056 | #87 | Synthetic demo 배포·재현 | M5 | P0 | F-021, F-053, F-054, F-055 | LF-018 |
| F-057 | #88 | 고객 가치 측정·운영 가이드 | M5 | P0 | F-053, F-054, F-055, F-056 | LF-018 |
| F-058 | #89 | 실제 고객 환경 배포 | Post-MVP | P1 | F-056, F-057, F-045, F-036 | 없음 |
| F-059 | #90 | Notion Sync: Organization Issue Field Priority와 계층 필드 동기화 | M0 | P1 | 없음(기존 `scripts/collaboration` 동기화 위에서 변경). | 없음 |

합계: 59개(F-001~059), 중복 0, 누락 0. Priority P0 38 · P1 18 · P2 3.

## 3. 미해결 질문
- Q1: OJT 완료 기준 수립 요청(LF-005-AC2)은 Post-MVP F-038에만 있다. MVP에서는 NEEDS_REVIEW로 완료를 막는 것까지만 보장한다. MVP에 요청 생성까지 넣을지는 F-008·F-009 착수 시 다시 판단한다.
- Q2: 정책 버전·소급 적용(LF-008)은 Post-MVP F-017·F-030이다. MVP는 `workflows/onboarding-v3.2.json` 한 버전만 적용하는 것으로 가정하며, 이는 F-008 Spec에서 확인한다.
- Q3: ON-49는 원천에 완료 기준이 없다(`docs/source-register.md` DP-04 "ON-49 기준 부재"). F-009·F-018에서 근거 없음으로 처리한다.
