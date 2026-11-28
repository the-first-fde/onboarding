# Constitution v0.1
상태: 이번 요청에 따른 초기 기준. 사람의 최종 검토와 feature별 수용 검증은 별도다.

1. 근거 우선: 회사 업무 규칙은 확인된 파일·절·판·시점에 연결한다. 근거 없는 완료·기한·권한을 추정하지 않는다.
2. 사람의 판단: 채용 결정과 입사확정은 HR/리더의 일이다. 최종합격 통보를 입사확정으로 변환하지 않는다.
3. 최소 정보: 온보딩 handoff allowlist만 허용한다. 연봉·처우·면접 점수·레퍼런스 원문은 배제한다.
4. 결정론: 상태·기한·조건·정책·증거 검증·재실행은 Python이 통제하고 LLM은 분석/초안을 제안한다.
5. 승인: 실행 제안은 payload hash, actor, case, scope, expiry에 묶는다. 변경 시 승인을 무효화한다.
6. 격리: tenant/case/role/as-of를 조회 전 강제한다. 로그·벡터 검색·대화 기록에도 같은 경계를 적용한다.
7. 증거: occurred/observed/verified/completed 시각을 분리한다. 체크 표시만으로 업무가 끝났다고 단정하지 않는다.
8. 재현성: 이벤트·정책 버전·합성 fixtures로 Replay한다. 당시 알 수 없던 미래 증거는 제공하지 않는다.
9. 내구성: 상태·outbox·감사 로그는 한 DB 트랜잭션이다. 외부 실행은 최소 1회 전달 + 수신처 idempotency로 다룬다.
10. 기술: Python/FastAPI/Pydantic/SQLAlchemy/Alembic, React/TypeScript/Tailwind, PostgreSQL/pgvector, Docker Compose.
11. 단순화: Claude Agent SDK 단일 agent와 domain skills를 사용한다. LangChain은 RAG만, Cloudflare/LangGraph/OpenAI Agents SDK는 초기 제외다.
12. 검증: EARS 조건별 정상·거부·중복·실패 복구를 확인한다. 목표 수치와 측정 결과, scaffold와 구현을 분리한다.

## Development Principles
위 1~12는 제품의 동작 원칙이고, 아래 D1~D10은 개발 방식의 원칙이다. 상세 절차는 `docs/development-workflow.md`와 `docs/issue-management.md`가 정한다.

- D1. Spec Before Code: 승인된 Feature Spec과 Plan 없이 기능 코드를 쓰지 않는다. 모호한 요청은 명세로 먼저 바꾼다.
- D2. Feature Isolation: 1 Feature + 1 File + 1 Conversation + 1 Plan + 1 Commit 단위로 작업하고 다른 Feature를 섞지 않는다.
- D3. Evidence First: 업무 규칙·수치·정책은 원칙 1의 근거에 연결한다. 근거가 없으면 질문으로 남긴다.
- D4. Deterministic First: 원칙 4를 개발에도 적용한다. 판정·상태 전이는 테스트 가능한 코드로 구현하고 LLM 판단에 맡기지 않는다.
- D5. Human Authority: 구현 착수 승인, 최종 완료 승인, PR 머지는 사람이 한다. 에이전트는 자기 결과를 스스로 최종 승인하지 않는다.
- D6. Privacy by Design: 원칙 3·6을 저장소에도 적용한다. 공개 저장소에 실제 HR 데이터·고객 자료·인증 정보를 기록하지 않는다.
- D7. Traceable Execution: Feature ID로 Issue·Spec·Plan·Branch·Commit·PR을 서로 찾을 수 있게 한다.
- D8. Verification Before Completion: 실행하지 않은 검증을 PASS로 적지 않는다. PASS / FAIL / NOT RUN / N/A를 구분한다.
- D9. Recoverable by Default: Feature 단위 브랜치와 커밋으로 되돌릴 수 있게 하고, 이력 rewrite·force push를 하지 않는다.
- D10. Customer Value First: PRD의 고객 문제와 연결되지 않는 기능·리팩터링은 하지 않는다.

SDD 흐름: Constitution → PRD → Feature Spec → Plan → Human Approval → Implementation → Verification → Commit/PR → Human Acceptance.
commit·push·PR 생성은 CLAUDE.md의 개발 순서를 따르고, 머지는 사람이 PR 리뷰 후 수행한다. 소프트웨어 의존성은 잠금 파일로 고정하고 추가 이유를 ADR에 남긴다.
