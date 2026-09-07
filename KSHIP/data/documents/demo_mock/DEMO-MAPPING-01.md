# DEMO-MAPPING-01

DEMO_MOCK — 해커톤 시연을 위한 가상 문서. 실제 법규·NAVSEA·선급 규칙·승인 WPS가 아니며 생산 작업에 적용할 수 없습니다.

Revision: A
Effective date: 2026-09-01
Page: 1

## Clause 1 — nominal_size_mapping

Evidence ID: DEMO-MAPPING-NOMINAL-A

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

DEMO table approves only the DN100 to NPS 4 nominal label pairing. Schedule, OD, wall thickness and material are explicitly excluded.

Before: 대응표의 적용 범위와 제외 항목을 확인한다.

During: 호칭 대응을 공정·재료 승인으로 확대하지 않는다.

After: 별도 조건 검토 결과를 기록한다.

Structured value: {"DN100": "NPS 4"}

## Clause 2 — process_name_mapping

Evidence ID: DEMO-MAPPING-PROCESS-A

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

DEMO table links GTAW and TIG process names only; it does not approve WPS interchangeability.

Before: 대응표의 적용 범위와 제외 항목을 확인한다.

During: 호칭 대응을 공정·재료 승인으로 확대하지 않는다.

After: 별도 조건 검토 결과를 기록한다.

Structured value: {"GTAW": "TIG"}
