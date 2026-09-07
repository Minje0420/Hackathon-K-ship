# 확인된 문제와 구현 범위

2026-09-07 공유 시점 기준입니다. 이 문서는 현재 구현의 제한을 기록하며 아래 문제를 수정했다는 의미가 아닙니다.

## DN100 ↔ NPS4 매핑 근거 연결

`WP-A / PIPE-101`, baseline `KR-COMMERCIAL`, target `US-NAVY-MRO`를 비교하면 `nominal_size`가 `HUMAN_REVIEW_REQUIRED`로 남습니다. `DEMO-MAPPING-NOMINAL-A` 근거가 이번 실행 검색 결과에 포함되지 않아 `NOT_RETRIEVED` 및 `NOT_IN_RUN_EVIDENCE`가 반환됩니다.

현재 매핑 카드는 `MAPPING` profile에 연결되어 있으나 graph의 검색은 선택한 baseline/target profile로 제한합니다. 규칙이 카드를 인용한 뒤 근거 검증 단계에서 제외되는 불일치입니다. 관련 위치는 `kship/graph/workflow.py`, `kship/rules/`, `data/requirements/`입니다. 수정 시 적용 가능한 매핑 근거를 실행 검색 결과에 포함하는 방식과 회귀 테스트를 함께 검토해야 합니다. 근거 검증을 건너뛰는 방식으로 처리하지 마세요.

## 현재 구현 범위

- 샘플 profile과 Requirement Card는 미리 작성한 데이터입니다. 원본 도면·규정 전체에서 일반적인 요구사항을 자동 추출·승인하는 시스템은 아닙니다.
- 수치 비교와 행동 지침은 정해진 규칙 및 근거 카드에 기반합니다. LLM은 선택적으로 쉬운 요약을 작성합니다.
- 기본 검색 임베딩은 deterministic hashing이며 학습된 의미 검색 모델은 선택 기능입니다.
- Engineer Review Queue는 검토 대상 표시 기능입니다. 담당자 배정·승인·완료 처리 전체 업무는 구현되지 않았습니다.
- 외부 plugin 연결은 실제 외부 검증을 완료한 서비스가 아닙니다.
- SAME/CHANGED/NEW/REVIEW 집계에는 검토가 필요한 후보가 포함될 수 있습니다. 개별 판정 상태와 근거를 확인해야 합니다.

이전 검증 기록의 120 passed / 1 skipped는 당시 테스트 결과입니다. 위 매핑 문제까지 해결되었다는 뜻은 아닙니다. 상세 기록은 [VALIDATION](../reports/VALIDATION.md)을 참고하세요.
