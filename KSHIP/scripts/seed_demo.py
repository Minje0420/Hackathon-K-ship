"""Create reproducible, wholly fictional engineering data, never real standards."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from kship.models import EngineeringProfile, IntegratedWorkPackage, RequirementCard

STAMP = "2026-09-07T00:00:00Z"
EFFECTIVE = "2026-09-01"
NOTICE = "DEMO_MOCK — 해커톤 시연을 위한 가상 문서. 실제 법규·NAVSEA·선급 규칙·승인 WPS가 아니며 생산 작업에 적용할 수 없습니다."


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def seed_demo(project_root: Path | str = PROJECT_ROOT) -> dict[str, int]:
    """Overwrite deterministic demo-owned files only; preserve public source corpus."""
    root = Path(project_root)
    cards: list[dict] = []
    doc_clauses: dict[str, list[str]] = {}
    doc_info: dict[str, tuple[str, str]] = {}

    def card(profile: str, suffix: str, document: str, revision: str, objects: list[str], topic: str,
             value: object, text: str, before: str, during: str, after: str,
             severity: str = "YELLOW", hold: str | None = None, condition: str = "선택된 가상 프로젝트와 해당 작업 대상에 한함") -> str:
        doc_clauses.setdefault(document, [])
        clause = str(len(doc_clauses[document]) + 1)
        rid = f"DEMO-{profile}-{suffix}-{revision}"
        doc_info[document] = (revision, profile)
        doc_clauses[document].append(
            f"## Clause {clause} — {topic}\n\nEvidence ID: {rid}\n\n"
            f"적용 조건: {condition}\n\n{text}\n\n"
            f"Before: {before}\n\nDuring: {during}\n\nAfter: {after}\n\n"
            f"Structured value: {json.dumps(value, ensure_ascii=False)}\n"
        )
        fuel = "AMMONIA" if profile == "AMMONIA-TARGET" else "LNG" if profile == "LNG-BASELINE" else "DIESEL"
        cards.append(RequirementCard(
            requirement_id=rid, title=f"{profile} {topic} (가상)",
            applicable_context={"profile_ids": [profile], "fuel": fuel}, object_types=objects,
            condition=condition, requirement_text=text, worker_action=before,
            inspection_or_evidence=after, safety_or_ppe=during if topic in {"ppe", "gas_free", "ventilation"} else "선택한 DEMO SOP와 현장 승인 절차 확인",
            hold_point=hold, source_document=document,
            source_url=f"data/documents/demo_mock/{document}.md", source_clause=clause,
            source_page="1", version=revision, effective_date=EFFECTIVE,
            source_type="DEMO_MOCK", extraction_method="HUMAN_AUTHORED_DEMO", review_status="VERIFIED",
            profile_ids=[profile], topic=topic, target_value=value, severity=severity,
            before_during_after_actions={"before": [before], "during": [during], "after": [after]},
        ).model_dump(mode="json"))
        return rid

    profiles: list[dict] = []
    configs = [
        ("KR-COMMERCIAL", "BASELINE", "Korea Commercial / Yard A / approved Baseline A", "A", "DEMO-YARD-A", "DIESEL", 40, 10),
        ("US-NAVY-MRO", "TARGET", "US Navy MRO / DEMO Contract WI-17 / Target B", "B", "DEMO-NAVY-WI-17", "DIESEL", 65, 100),
        ("LNG-BASELINE", "BASELINE", "LNG Project / Yard A / approved Baseline A", "A", "DEMO-LNG-SOP", "LNG", 40, 10),
        ("AMMONIA-TARGET", "TARGET", "Ammonia Project / DEMO fuel-system Target B", "B", "DEMO-AMMONIA-SOP", "AMMONIA", 65, 100),
    ]
    for pid, role, label, revision, doc, fuel, preheat, extent in configs:
        target = role == "TARGET"
        ammonia = pid == "AMMONIA-TARGET"
        navy = pid == "US-NAVY-MRO"
        evidence: dict[str, str] = {}
        def add(suffix: str, objects: list[str], topic: str, value: object, text: str,
                before: str, during: str, after: str, severity: str = "YELLOW", hold: str | None = None,
                condition: str = "선택된 가상 프로젝트와 해당 작업 대상에 한함") -> str:
            evidence[topic] = card(pid, suffix, doc, revision, objects, topic, value,
                                   text, before, during, after, severity, hold, condition)
            return evidence[topic]

        add("PREHEAT", ["WELD"], "preheat_temperature", {"value": preheat, "unit": "degC"},
            f"가상 {doc}의 BUTT/GTAW 용접은 최소 예열온도 {preheat} °C를 요구한다. 이 값은 실제 WPS의 기술값이 아니다.",
            f"작업 전 선택된 DEMO WPS와 모재 온도 {preheat} °C 이상 여부를 확인한다.",
            "DEMO WPS에 기록된 조건을 유지하고 승인된 온도 확인 결과를 남긴다.",
            "예열 측정 기록과 검사자 확인을 작업 기록에 연결한다.", "RED" if target else "YELLOW",
            "Target WPS applicability 승인 후 용접 착수" if target else None,
            "WELD / DEMO-CS-A / 3–12 mm / BUTT / 2G / GTAW 가상 조합")
        add("NDT", ["WELD", "PIPE"], "inspection_extent", {"value": extent, "unit": "percent"},
            f"가상 검사계획은 해당 작업 묶음의 지정 용접부 RT 범위를 {extent}%로 정한다. 실제 검사 종류·범위는 승인 문서로 재확인한다.",
            f"작업 전 DEMO 검사계획의 RT 범위 {extent}%와 검사 대상 목록을 대조한다.",
            "승인된 검사 절차와 대상 식별자를 유지한다.",
            "RT 결과, 추적번호, QA 판정 기록을 작업 묶음에 첨부한다.")
        hold_points = ["QA fit-up 확인", "고객 입회 hold point 해제 후 작업"] if navy else ["독성가스 대응 준비 및 QA hold 해제"] if ammonia else ["Yard 내부 fit-up 확인"]
        add("HOLD", ["WELD", "PIPE", "DETECTOR"], "hold_points", hold_points,
            "가상 승인 단계: " + "; ".join(hold_points) + ".",
            "착수 전에 해당 hold point의 승인 주체와 해제 기록을 확인한다.",
            "미해제 hold point에 도달하면 다음 단계로 진행하지 않는다.",
            "hold point 해제 기록을 작업 결과와 함께 인계한다.", "RED" if target else "YELLOW",
            hold_points[-1])
        qa = "작업 대상별 검사 추적번호 + QA 승인 + 고객 인계 패키지" if navy else "누설·가스검지·차단 연동 기록 + QA 인계" if ammonia else "Yard 내부 작업일지 및 NDT 성적서"
        add("QA", ["WELD", "PIPE", "DETECTOR"], "qa_records", qa,
            f"가상 프로젝트의 완료 증빙은 '{qa}'이다.",
            "필요 기록 양식, 문서 revision, 작업 대상 식별자를 준비한다.",
            "각 작업과 검사 결과를 동일한 Object ID로 기록한다.",
            qa + "의 누락 여부를 확인하고 승인 담당자에게 인계한다.")
        qualifier = "DEMO Contract WI-17 수리작업 범위 승인" if navy else "DEMO ammonia service 적용성 승인" if ammonia else "DEMO Yard A 승인 조합"
        wps = {"id": f"DEMO-WPS-{pid}", "base_material": "DEMO-CS-A", "thickness_min": 3,
               "thickness_max": 12, "joint_type": "BUTT", "position": "2G", "process": "GTAW",
               "filler": "DEMO-FILLER-A", "gas": "Ar", "qualification": qualifier,
               "inspection": "VT+RT"}
        add("WPS", ["WELD"], "wps_applicability", wps,
            f"가상 WPS 적용성은 모재, 3–12 mm 두께, BUTT, 2G, GTAW, DEMO-FILLER-A, Ar, '{qualifier}', VT+RT를 함께 확인한다. WPS ID 또는 공정명이 같아도 대체 승인은 아니다.",
            "모재·두께·이음·자세·공정·용가재·가스·자격·검사 조건 전체를 QA와 대조한다.",
            "확인된 WPS 조합을 유지하며 조건이 달라지면 작업을 중지하고 검토를 요청한다.",
            "WPS applicability 확인표와 자격 확인 증빙을 저장한다.", "RED" if target else "YELLOW",
            "Engineer가 WPS 적용성 승인" if target else None)
        material = "DEMO-CS-A"
        add("MATERIAL", ["WELD", "PIPE"], "material_grade", material,
            "가상 재료 식별자 DEMO-CS-A만 사용한다. 실제 KS/ASTM/군용 grade의 동등성을 뜻하지 않는다. 연료·압력·온도별 재료 적합성은 별도 검토한다.",
            "MTO와 재료 식별자, 성적서를 대조하고 서비스 적합성 승인 상태를 확인한다.",
            "추적 식별자가 사라지거나 임의 대체되지 않도록 관리한다.",
            "재료 식별 추적 기록과 승인 결과를 보관한다.", "RED" if ammonia else "YELLOW")
        size = "NPS 4" if navy else "DN100"
        add("SIZE", ["PIPE"], "nominal_size", size,
            f"가상 표기 규칙은 {size}이다. 이 가상 프로젝트의 개별 치수는 Schedule 40, OD 114.3 mm, wall thickness 6.02 mm이다. DEMO mapping에서 DN100/NPS 4는 호칭 대응만 의미하며 Schedule·OD·두께·재료 동등성을 포함하지 않는다.",
            "호칭 대응과 별도로 Schedule·OD·두께·재료를 각각 확인한다.",
            "호칭 크기만으로 다른 배관을 대체하지 않는다.",
            "치수 확인 기록을 Isometric과 연결한다.", "BLUE")
        safety: dict[str, object] = {}
        if fuel in {"LNG", "AMMONIA"}:
            containment = "폐위 연료준비실에서 이중관/2차 밀폐와 환기 연결 확인" if ammonia else "DEMO LNG 배관 경로 및 기존 밀폐 상태 확인"
            add("CONTAIN", ["PIPE"], "secondary_containment", containment,
                "가상 연료계통 SOP의 배관 경로 확인: " + containment + ". 실제 적용성은 설치 공간과 설계 승인을 통해 확인한다.",
                "배관 위치가 폐위 연료준비실인지 확인하고 승인된 밀폐·환기 도면을 대조한다.",
                "승인된 밀폐 경계를 유지하고 미승인 관통부를 만들지 않는다.",
                "밀폐·환기 연결 검사 기록과 QA 확인을 인계한다.", "RED" if ammonia else "YELLOW",
                "밀폐·환기 상태 QA 승인" if ammonia else None,
                "PIPE / 폐위 연료준비실 / DEMO 설계압력 10 bar / 서비스 적합성 검토 필요")
            gas_free = "암모니아 독성 및 산소·가연성 가스 확인, 퍼지·가스프리 승인" if ammonia else "LNG 가연성 가스 및 산소 확인, 퍼지 승인"
            add("GASFREE", ["PIPE", "WELD"], "gas_free", gas_free,
                "가상 작업 전 확인 항목: " + gas_free + ". 농도 한계값은 이 DEMO에서 지정하지 않는다.",
                "승인된 가스프리 절차와 측정기 종류, 격리·퍼지 상태를 확인한다.",
                "승인된 모니터링을 유지하고 경보 또는 절차 이탈 시 중지한다.",
                "가스 측정 기록과 격리 해제 인계를 확인한다.", "RED" if ammonia else "YELLOW", "가스프리 승인")
            ppe = "암모니아 대응 PPE 적합성 및 세안·비상샤워 접근성 확인" if ammonia else "LNG 작업 PPE 및 저온 노출 대응 확인"
            add("PPE", ["PIPE", "WELD", "DETECTOR"], "ppe", ppe,
                "가상 안전 점검: " + ppe + ". PPE 모델·성능은 실제 위험성 평가와 현장 SOP로 결정한다.",
                ppe + " 후 담당자의 착수 확인을 받는다.",
                "승인된 PPE를 유지하며 비상 접근 경로를 확보한다.",
                "안전 점검 기록과 사용 장비 상태를 인계한다.", "RED" if ammonia else "YELLOW")
            detector = "NH3 전용 검지기 기능 시험 및 경보·차단 연동 확인" if ammonia else "CH4 검지기 기능 시험 및 LNG 경보 기록"
            add("DETECTION", ["DETECTOR"], "gas_detection", detector,
                "가상 검지기 요구사항: " + detector + ". 실제 경보 설정값은 이 DEMO에 없으며 승인된 cause-and-effect로 확인한다.",
                "검지 대상 가스와 센서 적합성, 승인된 시험절차를 확인한다.",
                "승인 시험절차에 따라 경보·차단 연동을 확인한다. 임계값을 임의 설정하지 않는다.",
                "센서 기능 시험과 연동 확인 기록을 QA에 제출한다.", "RED" if ammonia else "YELLOW",
                "기능 시험 및 차단 연동 QA 승인" if ammonia else None,
                "DETECTOR / 폐위 연료준비실 / 선택된 연료 Profile")
            for topic, value in [("secondary_containment", containment), ("gas_free", gas_free), ("ppe", ppe), ("gas_detection", detector)]:
                safety[topic] = {"value": value, "evidence_ids": [evidence[topic]]}
        if navy:
            contract = "실제 계약 Work Item 및 기술자료 취급 조건은 담당 Engineer/계약팀 확인 필요"
            add("CONTRACT", ["PIPE", "WELD"], "contract_applicability", contract,
                "DEMO Contract WI-17은 가상 계약이다. 실제 NAVSEA/JFMM/DFARS/CMMC/ITAR/CUI 요구사항의 적용을 확정하지 않는다. 실제 계약과 자료 분류를 담당자가 검토해야 한다.",
                "실제 계약 Work Item과 적용 문서 목록, 자료 취급 지침을 담당자에게 확인한다.",
                "확인된 공개 DEMO 자료만 사용하며 미확인 계약 요건을 추정하지 않는다.",
                "계약 적용성 검토 담당자와 확인 결과를 기록한다.", "RED", "실제 계약 적용성 확인")
            safety["contract_applicability"] = {"value": contract, "evidence_ids": [evidence["contract_applicability"]]}
        wps_rule = dict(wps, evidence_ids=[evidence["wps_applicability"]])
        context = {"fuel": fuel, "project_type": "MRO" if navy else "NEW_BUILD", "ship_type": "SUPPORT_VESSEL" if navy else "COMMERCIAL", "customer": "US Navy (DEMO)" if navy else "DEMO Owner", "contract_or_work_item": "DEMO-WI-17" if navy else "DEMO-AMMONIA-01" if ammonia else "DEMO-COMMERCIAL-01", "explicit_selection_required": True}
        p = EngineeringProfile(
            profile_id=pid, name=label, profile_role=role, display_label=label,
            applicable_context=context, standard_set=[doc, "DEMO-MAPPING-01"],
            standard_precedence=["명시적 계약 적용성 확인", doc, "DEMO Yard 절차"],
            unit_convention={"temperature": "degC", "pressure": "psi" if navy else "bar", "length": "inch" if navy else "mm"},
            material_rules={"grade": {"value": material, "evidence_ids": [evidence["material_grade"]]}},
            pipe_size_rules={"nominal_size": {"value": size, "evidence_ids": [evidence["nominal_size"]]}, "schedule": {"value": "40", "evidence_ids": [evidence["nominal_size"]]}, "outer_diameter": {"value": 114.3, "unit": "mm", "evidence_ids": [evidence["nominal_size"]]}, "wall_thickness": {"value": 6.02, "unit": "mm", "evidence_ids": [evidence["nominal_size"]]}},
            welding_rules={"preheat_temperature": {"value": preheat, "unit": "degC", "evidence_ids": [evidence["preheat_temperature"]]}, "wps": wps_rule},
            inspection_rules={"extent": {"value": extent, "unit": "percent", "evidence_ids": [evidence["inspection_extent"]]}, "hold_points": {"value": hold_points, "evidence_ids": [evidence["hold_points"]]}, "qa_records": {"value": qa, "evidence_ids": [evidence["qa_records"]]}},
            safety_rules=safety, approval_policy={"production_authority": False, "red_requires_engineer_qa": True, "approved_demo_revision": revision, "source_type": "DEMO_MOCK"},
            versions={doc: revision}, effective_dates={doc: EFFECTIVE},
        ).model_dump(mode="json")
        profiles.append(p)
        write_json(root / "data/profiles" / f"{pid}.json", p)

    # Every numeric value in these domain examples is reproduced in source text.
    for doc, clauses in doc_clauses.items():
        revision, profile = doc_info[doc]
        content = f"# {doc}\n\n{NOTICE}\n\nRevision: {revision}\nEffective date: {EFFECTIVE}\nProfile: {profile}\nPage: 1 (logical Markdown page)\n\n" + "\n".join(clauses)
        path = root / "data/documents/demo_mock" / f"{doc}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def source(doc_id: str, dtype: str, title: str, content: str | None = None, revision: str = "A") -> dict:
        path = root / "data/documents/demo_mock" / f"{doc_id}.md"
        if content is not None:
            path.write_text(f"# {title}\n\n{NOTICE}\n\nRevision: {revision}\nPage/sheet: 1\n\n{content}\n", encoding="utf-8")
        return {"document_id": doc_id, "document_type": dtype, "title": title, "revision": revision,
                "source_uri": f"data/documents/demo_mock/{doc_id}.md", "page_or_sheet": "1", "extracted_at": STAMP,
                "extraction_method": "HUMAN_AUTHORED_PREINTEGRATED_DEMO", "source_type": "DEMO_MOCK",
                "checksum": "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(), "verification_status": "VERIFIED"}

    def prov(doc: str, field: str) -> list[dict]:
        return [{"document_id": doc, "page_or_sheet": "1", "table": "DEMO extracted table", "field": field, "extraction_method": "HUMAN_AUTHORED_PREINTEGRATED_DEMO", "confidence": 1.0}]

    for scenario, baseline, target, base_doc, target_doc, fuel in [
        ("A", "KR-COMMERCIAL", "US-NAVY-MRO", "DEMO-YARD-A", "DEMO-NAVY-WI-17", "DIESEL"),
        ("B", "LNG-BASELINE", "AMMONIA-TARGET", "DEMO-LNG-SOP", "DEMO-AMMONIA-SOP", "AMMONIA"),
    ]:
        prefix = f"DEMO-{scenario}"
        pid_doc, iso_doc, wps_doc, bom_doc = [f"{prefix}-{x}" for x in ["PID", "ISO", "WPS", "BOM"]]
        source_docs = [
            source(pid_doc, "PID", f"Scenario {scenario} P&ID extracted sample", "Objects: PIPE-101 connected to WELD-301. System: auxiliary seawater (A) / fuel supply (B). DETECTOR-401 in Scenario B monitors the enclosed fuel preparation room. Design pressure 10 bar; design temperature 40 degC. All dimensions and process settings are fictional."),
            source(iso_doc, "PIPING_ISOMETRIC", f"Scenario {scenario} Isometric extracted sample", "PIPE-101: DN100, Schedule 40, OD 114.3 mm, wall 6.02 mm; material DEMO-CS-A. WELD-301: BUTT, thickness 6.02 mm, 2G. Location: machinery room (A) / enclosed fuel preparation room (B). These are fictional demo values."),
            source(wps_doc, "WPS", f"Scenario {scenario} Baseline WPS extracted sample", f"Baseline profile {baseline}. WPS DEMO-WPS-{baseline}: DEMO-CS-A, 3–12 mm, BUTT, 2G, GTAW, DEMO-FILLER-A, Ar. Preheat minimum 40 degC. Interpass maximum 150 degC. Current range 90–110 A, voltage range 10–12 V, travel speed range 80–100 mm/min. DEMO samples only; no real welding authority."),
            source(bom_doc, "BOM", f"Scenario {scenario} BOM extracted sample", "PIPE-101: one DEMO-CS-A pipe, DN100/Sch40. WELD-301: one BUTT joint. DETECTOR-401: one DEMO CH4 sensor in baseline Scenario B. These are fictional materials and equipment."),
            source(base_doc, "SOP", "Baseline DEMO profile procedure"),
            source(target_doc, "SOP", "Target DEMO profile procedure", revision="B"),
        ]
        location = "기관실 / SW-01" if scenario == "A" else "폐위 연료준비실 / FUEL-01"
        system = "AUXILIARY_SEAWATER" if scenario == "A" else "FUEL_SUPPLY"
        def obj(oid: str, otype: str, scope_id: str) -> dict:
            return {"object_id": oid, "object_type": otype, "system": system, "tag": oid,
                    "line_id": "LINE-100" if otype != "DETECTOR" else None,
                    "weld_id": "WELD-301" if otype == "WELD" else None, "location": location,
                    "connected_object_ids": ["WELD-301"] if otype == "PIPE" else ["PIPE-101"],
                    "material": "DEMO-CS-A" if otype != "DETECTOR" else "DEMO-SENSOR-HOUSING",
                    "dimensions": {"nominal_size": "DN100", "schedule": "40", "outer_diameter": {"value": 114.3, "unit": "mm"}, "wall_thickness": {"value": 6.02, "unit": "mm"}, "thickness": {"value": 6.02, "unit": "mm"}} if otype != "DETECTOR" else {"detected_gas": "CH4"},
                    "design_pressure": {"value": 10, "unit": "bar"} if otype != "DETECTOR" else None,
                    "design_temperature": {"value": 40, "unit": "degC"} if otype != "DETECTOR" else None,
                    "joint_type": "BUTT" if otype == "WELD" else None,
                    "work_scope_ids": [scope_id], "source_links": [pid_doc, iso_doc, bom_doc],
                    "field_provenance": {"object_id": prov(pid_doc, "Object ID"), "material": prov(bom_doc, "Material"), "dimensions": prov(iso_doc, "Dimensions"), "location": prov(iso_doc, "Location"), "design_pressure": prov(pid_doc, "Design pressure")},
                    "entity_link_confidence": 0.99}
        objects = [obj("WELD-301", "WELD", f"SCOPE-{scenario}-WELD"), obj("PIPE-101", "PIPE", f"SCOPE-{scenario}-PIPE")]
        if scenario == "B":
            objects.append(obj("DETECTOR-401", "DETECTOR", "SCOPE-B-DETECTOR"))
        scopes = []
        for ob in objects:
            weld = ob["object_type"] == "WELD"
            detector = ob["object_type"] == "DETECTOR"
            scope = {"work_scope_id": ob["work_scope_ids"][0], "object_ids": [ob["object_id"]],
                     "task_type": "WELDING" if weld else "COMMISSIONING" if detector else "INSTALLATION",
                     "task_name": "가상 맞대기 용접" if weld else "가상 검지기 기능 시험" if detector else "가상 배관 설치 및 검사",
                     "current_method": "기존 Yard 승인 DEMO Baseline 절차",
                     "work_sequence": ["문서 및 격리 상태 확인", "fit-up 및 내부 확인", "작업 수행", "검사 및 기록 인계"],
                     "welding_process": "GTAW" if weld else None, "wps_id": f"DEMO-WPS-{baseline}" if weld else None,
                     "filler_metal": "DEMO-FILLER-A" if weld else None, "shielding_gas": "Ar" if weld else None,
                     "current_range": {"min": 90, "max": 110, "unit": "A"} if weld else None,
                     "voltage_range": {"min": 10, "max": 12, "unit": "V"} if weld else None,
                     "travel_speed_range": {"min": 80, "max": 100, "unit": "mm/min"} if weld else None,
                     "preheat_temperature": {"value": 40, "unit": "degC"} if weld else None,
                     "interpass_temperature": {"value": 150, "unit": "degC"} if weld else None,
                     "welding_position": "2G" if weld else None, "qualification_requirements": ["DEMO Yard A 승인 조합"],
                     "inspection_methods": ["FUNCTION_TEST"] if detector else ["VT", "RT"],
                     "inspection_extent": {"value": 10, "unit": "percent"} if not detector else None,
                     "acceptance_criteria": ["DEMO Baseline 절차의 승인 확인"],
                     "safety_requirements": ["격리·작업허가 및 현장 위험성 평가 확인"],
                     "ppe_requirements": ["선택된 Baseline DEMO SOP PPE 확인"],
                     "hold_points": ["Yard 내부 fit-up 확인"], "evidence_requirements": ["작업일지", "검사 성적서"],
                     "procedure_refs": [wps_doc, base_doc] if weld else [base_doc],
                     "field_provenance": {"current_method": prov(base_doc, "Procedure"), "inspection_extent": prov(base_doc, "Inspection extent")}}
            if weld:
                for field in ["welding_process", "wps_id", "filler_metal", "shielding_gas", "preheat_temperature", "interpass_temperature", "welding_position", "current_range", "voltage_range", "travel_speed_range"]:
                    scope["field_provenance"][field] = prov(wps_doc, field)
            scopes.append(scope)
        wp = IntegratedWorkPackage(
            work_package_id=f"WP-{scenario}", title="Scenario A — Korea Commercial → US Navy MRO" if scenario == "A" else "Scenario B — LNG → Ammonia extension",
            revision="R1", status="DEMO_DRAFT", project_context={"project_id": f"DEMO-PROJECT-{scenario}", "build_country": "KR", "customer_country": "US" if scenario == "A" else "KR", "company": "DEMO Yard A", "customer": "US Navy (DEMO)" if scenario == "A" else "DEMO Owner", "ship_type": "SUPPORT_VESSEL" if scenario == "A" else "COMMERCIAL", "fuel": fuel, "cargo": "N/A", "flag": "US" if scenario == "A" else "KR", "class_society": "Contract-specific / DEMO" if scenario == "A" else "KR (DEMO profile)", "project_type": "MRO" if scenario == "A" else "NEW_BUILD", "contract_or_work_item": "DEMO-WI-17" if scenario == "A" else "DEMO-AMMONIA-01", "owner_spec": target_doc, "yard_standard": base_doc, "reference_date": "2026-09-07"},
            baseline_profile_id=baseline, target_profile_id=target, source_documents=source_docs,
            ship_objects=objects, object_work_scopes=scopes,
            planned_tasks=["Object별 Baseline/Target 변경사항 사전 검토", "현장 Engineer/QA 승인 확인"],
            existing_work_sequence=["문서 확인", "fit-up", "작업 수행", "검사", "내부 QA 기록"],
            inspection_plan=["Baseline RT 10% (DEMO)", "Target 절차 비교 후 Engineer 승인"],
            safety_requirements=[NOTICE, "승인된 생산 작업지시서가 아님"],
            created_at=STAMP, updated_at=STAMP, extraction_status="DEMO_PREINTEGRATED", unresolved_source_conflicts=[],
        ).model_dump(mode="json")
        write_json(root / "data/work_packages" / f"WP-{scenario}.json", wp)
        write_json(root / "data/objects" / f"WP-{scenario}.json", objects)
    write_json(root / "data/requirements/demo_mock.json", cards)
    mappings = {"mapping_id": "DEMO-MAPPING-01", "revision": "A", "source_type": "DEMO_MOCK", "approved": True,
                "effective_date": EFFECTIVE,
                "nominal_sizes": [{"dn": "DN100", "nps": "NPS 4", "equivalence_scope": "NOMINAL_SIZE_ONLY", "excluded_fields": ["schedule", "outer_diameter", "wall_thickness", "material"], "approved": True, "evidence_ids": ["DEMO-MAPPING-NOMINAL-A"]}],
                "material_mappings": [],
                "process_mappings": [{"baseline": "GTAW", "target": "TIG", "equivalence_scope": "PROCESS_NAME_ONLY", "approved": True, "evidence_ids": ["DEMO-MAPPING-PROCESS-A"]}]}
    write_json(root / "data/mappings/approved_demo.json", mappings)
    # Mapping card IDs resolve to a source too, rather than untraceable table claims.
    for suffix, topic, value, description in [
        ("NOMINAL", "nominal_size_mapping", {"DN100": "NPS 4"}, "DEMO table approves only the DN100 to NPS 4 nominal label pairing. Schedule, OD, wall thickness and material are explicitly excluded."),
        ("PROCESS", "process_name_mapping", {"GTAW": "TIG"}, "DEMO table links GTAW and TIG process names only; it does not approve WPS interchangeability."),
    ]:
        card("MAPPING", suffix, "DEMO-MAPPING-01", "A", ["PIPE", "WELD"], topic, value, description,
             "대응표의 적용 범위와 제외 항목을 확인한다.", "호칭 대응을 공정·재료 승인으로 확대하지 않는다.", "별도 조건 검토 결과를 기록한다.", "BLUE")
    map_content = f"# DEMO-MAPPING-01\n\n{NOTICE}\n\nRevision: A\nEffective date: {EFFECTIVE}\nPage: 1\n\n" + "\n".join(doc_clauses["DEMO-MAPPING-01"])
    (root / "data/documents/demo_mock/DEMO-MAPPING-01.md").write_text(map_content, encoding="utf-8")
    write_json(root / "data/requirements/demo_mock.json", cards)
    return {"work_packages": 2, "profiles": len(profiles), "requirement_cards": len(cards)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT)
    args = parser.parse_args()
    print(json.dumps(seed_demo(args.root), ensure_ascii=False))
