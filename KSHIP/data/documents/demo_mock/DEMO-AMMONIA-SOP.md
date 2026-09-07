# DEMO-AMMONIA-SOP

DEMO_MOCK — 해커톤 시연을 위한 가상 문서. 실제 법규·NAVSEA·선급 규칙·승인 WPS가 아니며 생산 작업에 적용할 수 없습니다.

Revision: B
Effective date: 2026-09-01
Profile: AMMONIA-TARGET
Page: 1 (logical Markdown page)

## Clause 1 — preheat_temperature

Evidence ID: DEMO-AMMONIA-TARGET-PREHEAT-B

적용 조건: WELD / DEMO-CS-A / 3–12 mm / BUTT / 2G / GTAW 가상 조합

가상 DEMO-AMMONIA-SOP의 BUTT/GTAW 용접은 최소 예열온도 65 °C를 요구한다. 이 값은 실제 WPS의 기술값이 아니다.

Before: 작업 전 선택된 DEMO WPS와 모재 온도 65 °C 이상 여부를 확인한다.

During: DEMO WPS에 기록된 조건을 유지하고 승인된 온도 확인 결과를 남긴다.

After: 예열 측정 기록과 검사자 확인을 작업 기록에 연결한다.

Structured value: {"value": 65, "unit": "degC"}

## Clause 2 — inspection_extent

Evidence ID: DEMO-AMMONIA-TARGET-NDT-B

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 검사계획은 해당 작업 묶음의 지정 용접부 RT 범위를 100%로 정한다. 실제 검사 종류·범위는 승인 문서로 재확인한다.

Before: 작업 전 DEMO 검사계획의 RT 범위 100%와 검사 대상 목록을 대조한다.

During: 승인된 검사 절차와 대상 식별자를 유지한다.

After: RT 결과, 추적번호, QA 판정 기록을 작업 묶음에 첨부한다.

Structured value: {"value": 100, "unit": "percent"}

## Clause 3 — hold_points

Evidence ID: DEMO-AMMONIA-TARGET-HOLD-B

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 승인 단계: 독성가스 대응 준비 및 QA hold 해제.

Before: 착수 전에 해당 hold point의 승인 주체와 해제 기록을 확인한다.

During: 미해제 hold point에 도달하면 다음 단계로 진행하지 않는다.

After: hold point 해제 기록을 작업 결과와 함께 인계한다.

Structured value: ["독성가스 대응 준비 및 QA hold 해제"]

## Clause 4 — qa_records

Evidence ID: DEMO-AMMONIA-TARGET-QA-B

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 프로젝트의 완료 증빙은 '누설·가스검지·차단 연동 기록 + QA 인계'이다.

Before: 필요 기록 양식, 문서 revision, 작업 대상 식별자를 준비한다.

During: 각 작업과 검사 결과를 동일한 Object ID로 기록한다.

After: 누설·가스검지·차단 연동 기록 + QA 인계의 누락 여부를 확인하고 승인 담당자에게 인계한다.

Structured value: "누설·가스검지·차단 연동 기록 + QA 인계"

## Clause 5 — wps_applicability

Evidence ID: DEMO-AMMONIA-TARGET-WPS-B

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 WPS 적용성은 모재, 3–12 mm 두께, BUTT, 2G, GTAW, DEMO-FILLER-A, Ar, 'DEMO ammonia service 적용성 승인', VT+RT를 함께 확인한다. WPS ID 또는 공정명이 같아도 대체 승인은 아니다.

Before: 모재·두께·이음·자세·공정·용가재·가스·자격·검사 조건 전체를 QA와 대조한다.

During: 확인된 WPS 조합을 유지하며 조건이 달라지면 작업을 중지하고 검토를 요청한다.

After: WPS applicability 확인표와 자격 확인 증빙을 저장한다.

Structured value: {"id": "DEMO-WPS-AMMONIA-TARGET", "base_material": "DEMO-CS-A", "thickness_min": 3, "thickness_max": 12, "joint_type": "BUTT", "position": "2G", "process": "GTAW", "filler": "DEMO-FILLER-A", "gas": "Ar", "qualification": "DEMO ammonia service 적용성 승인", "inspection": "VT+RT"}

## Clause 6 — material_grade

Evidence ID: DEMO-AMMONIA-TARGET-MATERIAL-B

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 재료 식별자 DEMO-CS-A만 사용한다. 실제 KS/ASTM/군용 grade의 동등성을 뜻하지 않는다. 연료·압력·온도별 재료 적합성은 별도 검토한다.

Before: MTO와 재료 식별자, 성적서를 대조하고 서비스 적합성 승인 상태를 확인한다.

During: 추적 식별자가 사라지거나 임의 대체되지 않도록 관리한다.

After: 재료 식별 추적 기록과 승인 결과를 보관한다.

Structured value: "DEMO-CS-A"

## Clause 7 — nominal_size

Evidence ID: DEMO-AMMONIA-TARGET-SIZE-B

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 표기 규칙은 DN100이다. 이 가상 프로젝트의 개별 치수는 Schedule 40, OD 114.3 mm, wall thickness 6.02 mm이다. DEMO mapping에서 DN100/NPS 4는 호칭 대응만 의미하며 Schedule·OD·두께·재료 동등성을 포함하지 않는다.

Before: 호칭 대응과 별도로 Schedule·OD·두께·재료를 각각 확인한다.

During: 호칭 크기만으로 다른 배관을 대체하지 않는다.

After: 치수 확인 기록을 Isometric과 연결한다.

Structured value: "DN100"

## Clause 8 — secondary_containment

Evidence ID: DEMO-AMMONIA-TARGET-CONTAIN-B

적용 조건: PIPE / 폐위 연료준비실 / DEMO 설계압력 10 bar / 서비스 적합성 검토 필요

가상 연료계통 SOP의 배관 경로 확인: 폐위 연료준비실에서 이중관/2차 밀폐와 환기 연결 확인. 실제 적용성은 설치 공간과 설계 승인을 통해 확인한다.

Before: 배관 위치가 폐위 연료준비실인지 확인하고 승인된 밀폐·환기 도면을 대조한다.

During: 승인된 밀폐 경계를 유지하고 미승인 관통부를 만들지 않는다.

After: 밀폐·환기 연결 검사 기록과 QA 확인을 인계한다.

Structured value: "폐위 연료준비실에서 이중관/2차 밀폐와 환기 연결 확인"

## Clause 9 — gas_free

Evidence ID: DEMO-AMMONIA-TARGET-GASFREE-B

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 작업 전 확인 항목: 암모니아 독성 및 산소·가연성 가스 확인, 퍼지·가스프리 승인. 농도 한계값은 이 DEMO에서 지정하지 않는다.

Before: 승인된 가스프리 절차와 측정기 종류, 격리·퍼지 상태를 확인한다.

During: 승인된 모니터링을 유지하고 경보 또는 절차 이탈 시 중지한다.

After: 가스 측정 기록과 격리 해제 인계를 확인한다.

Structured value: "암모니아 독성 및 산소·가연성 가스 확인, 퍼지·가스프리 승인"

## Clause 10 — ppe

Evidence ID: DEMO-AMMONIA-TARGET-PPE-B

적용 조건: 선택된 가상 프로젝트와 해당 작업 대상에 한함

가상 안전 점검: 암모니아 대응 PPE 적합성 및 세안·비상샤워 접근성 확인. PPE 모델·성능은 실제 위험성 평가와 현장 SOP로 결정한다.

Before: 암모니아 대응 PPE 적합성 및 세안·비상샤워 접근성 확인 후 담당자의 착수 확인을 받는다.

During: 승인된 PPE를 유지하며 비상 접근 경로를 확보한다.

After: 안전 점검 기록과 사용 장비 상태를 인계한다.

Structured value: "암모니아 대응 PPE 적합성 및 세안·비상샤워 접근성 확인"

## Clause 11 — gas_detection

Evidence ID: DEMO-AMMONIA-TARGET-DETECTION-B

적용 조건: DETECTOR / 폐위 연료준비실 / 선택된 연료 Profile

가상 검지기 요구사항: NH3 전용 검지기 기능 시험 및 경보·차단 연동 확인. 실제 경보 설정값은 이 DEMO에 없으며 승인된 cause-and-effect로 확인한다.

Before: 검지 대상 가스와 센서 적합성, 승인된 시험절차를 확인한다.

During: 승인 시험절차에 따라 경보·차단 연동을 확인한다. 임계값을 임의 설정하지 않는다.

After: 센서 기능 시험과 연동 확인 기록을 QA에 제출한다.

Structured value: "NH3 전용 검지기 기능 시험 및 경보·차단 연동 확인"
