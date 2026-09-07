# 5분 시연 — A 메인 → B 확장

## 시작 전

`python scripts/run_demo.py --scenario all`로 offline 완주를 확인하고 Streamlit을 엽니다. 화면의 초안 표시와 DEMO_MOCK/PUBLIC_PRIMARY 구분을 먼저 확인합니다. 기본 시나리오는 A입니다.

## 1. 제품 소개 (30초)

“숙련공의 개인 이력을 평가하는 서비스가 아닙니다. 기존 조직에서 승인되어 쓰던 기준과 이번 프로젝트의 기준을 동일한 작업 대상에서 비교하고, 달라지는 작업만 근거와 함께 알려줍니다.”

## 2. Scenario A — US Navy MRO (2분)

`WP-A`, `WELD-301`, 연결된 용접 WorkScope를 선택합니다. P&ID/Isometric/WPS/BOM 출처, revision, material/thickness provenance를 펼칩니다. Baseline은 Korea Commercial / Yard A이고 Target은 US Navy **MRO** / **DEMO Contract WI-17**입니다. 국가만으로 규격을 자동 확정하지 않는다는 점을 설명합니다.

Analyze Differences를 실행합니다. 다섯 analyzer의 결과와 실제 LlamaIndex Node metadata를 보여줍니다. 예열 40→65 °C, 검사 10→100%, QA 기록/hold point 변경을 확인합니다. 이 수치는 가상 WPS/SOP 시연값이며 실제 해군 일반 요구사항으로 설명하면 안 됩니다.

카드 한 개를 **Baseline → Target → Difference → Why → Before → During → After → Evidence** 순서로 읽습니다. Evidence의 source ID, clause, page, revision을 원문 sample 문서와 대조합니다. RED는 승인 또는 Hold Point 확인이 필요합니다.

WPS의 자격 적용 조건과 공식 NAVSEA/DFARS 계약 적용성 항목이 Engineer Review로 가는 것을 보여줍니다. 외부 팀 sample plugin 제안은 출처 없는 검토 후보로 남습니다. “API key 없이도 여기까지 실제 graph와 검색이 실행되었습니다.”

## 3. Scenario B — 연료 변경으로 확장 (1분)

Scenario B로 전환하면 이전 결과가 지워집니다. `WP-B / PIPE-101`, LNG baseline → Ammonia target을 선택해 다시 분석합니다. 검사·가스프리·PPE·secondary containment 절차 차이를 확인합니다. 공식 IMO 지침은 기국/선급/설계 적용성 검토로 남습니다.

필요하면 DETECTOR-401로 바꿔 gas detection과 PPE/인계 요구사항을 확인합니다. “같은 엔진이 발주처·회사 변경뿐 아니라 연료·설계 조건 변화에도 적용됩니다.”

## 4. 근거와 확장 (1분)

Engineer Review Queue와 JSON 다운로드를 보여줍니다. SourceDocument checksum이 바뀌거나 대상 연결 confidence가 낮으면 작업조건을 확정하지 않습니다. 온라인 연결은 요약 설명을 바꾸며 수치와 작업 행동 카드는 그대로 근거에 고정됩니다.

팀원은 AnalysisTask→AnalysisContribution Python/HTTP contract로 참가합니다. 외부 모듈은 참고 의견이고 규격 승인 권한이 없습니다. 원본 P&ID parser는 future adapter 경계에 추가할 수 있습니다.

## 예상 질문

- **왜 LlamaIndex와 LangGraph 둘 다 쓰나요?** LlamaIndex는 metadata가 붙은 문서 근거 검색, LangGraph는 병렬 분석·실패 격리·근거 대조·검토 분기를 맡습니다.
- **실제 현장에 바로 적용할 수 있나요?** 이 시연은 DEMO_MOCK 절차와 공개 자료 요약입니다. 실제 승인 Profile/WPS/SOP, 계약 적용성, 선급·QA 검증이 필요합니다.
- **새로운 값을 LLM이 만들면요?** 수치 비교와 행동 카드는 code와 검증 근거에서 생성합니다. LLM 요약은 숫자를 허용하지 않으며 응답 검증 실패 시 offline으로 돌아갑니다.
- **기존 원문 parser가 있나요?** 원문 CAD/영상 추출은 제외했습니다. 이미 통합된 JSON을 받는 adapter와 schema가 구현되어 있습니다.
