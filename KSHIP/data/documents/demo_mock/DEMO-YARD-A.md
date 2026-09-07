# DEMO-YARD-A

DEMO_MOCK — 해커톤 시연을 위한 가상 문서. 실제 법규·NAVSEA·선급 규칙·승인 WPS가 아니며 생산 작업에 적용할 수 없습니다.

Revision: A
Effective date: 2026-09-01
Profile: KR-COMMERCIAL
Page: 1 (logical Markdown page)

## Clause 1 — preheat_temperature

Evidence ID: DEMO-KR-COMMERCIAL-PREHEAT-A

적용 조건: WELD / DEMO-CS-A / 3–12 mm / BUTT / 2G / GTAW 가상 조합

가상 DEMO-YARD-A의 BUTT/GTAW 용접은 최소 예열온도 40 °C를 요구한다. 이 값은 실제 WPS의 기술값이 아니다.

Before: 작업 전 선택된 DEMO WPS와 모재 온도 40 °C 이상 여부를 확인한다.

During: DEMO WPS에 기록된 조건을 유지하고 승인된 온도 확인 결과를 남긴다.

After: 예열 측정 기록과 검사자 확인을 작업 기록에 연결한다.

Structured value: {"value": 40, "unit": "degC"}

## Clause 2 — inspection_extent

Evidence ID: DEMO-KR-COMMERCIAL-NDT-A

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 검사계획은 해당 작업 묶음의 지정 용접부 RT 범위를 10%로 정한다. 실제 검사 종류·범위는 승인 문서로 재확인한다.

Before: 작업 전 DEMO 검사계획의 RT 범위 10%와 검사 대상 목록을 대조한다.

During: 승인된 검사 절차와 대상 식별자를 유지한다.

After: RT 결과, 추적번호, QA 판정 기록을 작업 묶음에 첨부한다.

Structured value: {"value": 10, "unit": "percent"}

## Clause 3 — hold_points

Evidence ID: DEMO-KR-COMMERCIAL-HOLD-A

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 승인 단계: Yard 내부 fit-up 확인.

Before: 착수 전에 해당 hold point의 승인 주체와 해제 기록을 확인한다.

During: 미해제 hold point에 도달하면 다음 단계로 진행하지 않는다.

After: hold point 해제 기록을 작업 결과와 함께 인계한다.

Structured value: ["Yard 내부 fit-up 확인"]

## Clause 4 — qa_records

Evidence ID: DEMO-KR-COMMERCIAL-QA-A

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 프로젝트의 완료 증빙은 'Yard 내부 작업일지 및 NDT 성적서'이다.

Before: 필요 기록 양식, 문서 revision, 작업 대상 식별자를 준비한다.

During: 각 작업과 검사 결과를 동일한 Object ID로 기록한다.

After: Yard 내부 작업일지 및 NDT 성적서의 누락 여부를 확인하고 승인 담당자에게 인계한다.

Structured value: "Yard 내부 작업일지 및 NDT 성적서"

## Clause 5 — wps_applicability

Evidence ID: DEMO-KR-COMMERCIAL-WPS-A

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 WPS 적용성은 모재, 3–12 mm 두께, BUTT, 2G, GTAW, DEMO-FILLER-A, Ar, 'DEMO Yard A 승인 조합', VT+RT를 함께 확인한다. WPS ID 또는 공정명이 같아도 대체 승인은 아니다.

Before: 모재·두께·이음·자세·공정·용가재·가스·자격·검사 조건 전체를 QA와 대조한다.

During: 확인된 WPS 조합을 유지하며 조건이 달라지면 작업을 중지하고 검토를 요청한다.

After: WPS applicability 확인표와 자격 확인 증빙을 저장한다.

Structured value: {"id": "DEMO-WPS-KR-COMMERCIAL", "base_material": "DEMO-CS-A", "thickness_min": 3, "thickness_max": 12, "joint_type": "BUTT", "position": "2G", "process": "GTAW", "filler": "DEMO-FILLER-A", "gas": "Ar", "qualification": "DEMO Yard A 승인 조합", "inspection": "VT+RT"}

## Clause 6 — material_grade

Evidence ID: DEMO-KR-COMMERCIAL-MATERIAL-A

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 재료 식별자 DEMO-CS-A만 사용한다. 실제 KS/ASTM/군용 grade의 동등성을 뜻하지 않는다. 연료·압력·온도별 재료 적합성은 별도 검토한다.

Before: MTO와 재료 식별자, 성적서를 대조하고 서비스 적합성 승인 상태를 확인한다.

During: 추적 식별자가 사라지거나 임의 대체되지 않도록 관리한다.

After: 재료 식별 추적 기록과 승인 결과를 보관한다.

Structured value: "DEMO-CS-A"

## Clause 7 — nominal_size

Evidence ID: DEMO-KR-COMMERCIAL-SIZE-A

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 표기 규칙은 DN100이다. 이 가상 프로젝트의 개별 치수는 Schedule 40, OD 114.3 mm, wall thickness 6.02 mm이다. DEMO mapping에서 DN100/NPS 4는 호칭 대응만 의미하며 Schedule·OD·두께·재료 동등성을 포함하지 않는다.

Before: 호칭 대응과 별도로 Schedule·OD·두께·재료를 각각 확인한다.

During: 호칭 크기만으로 다른 배관을 대체하지 않는다.

After: 치수 확인 기록을 Isometric과 연결한다.

Structured value: "DN100"
