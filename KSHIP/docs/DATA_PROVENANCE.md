# KSHIP 데이터 출처와 적용성

확인 기준일: **2026-09-07**. `data/source_registry.json`은 확인한 공식 출처, 조항, 페이지, 판본, 문서 발행일과 프로젝트 적용일을 구분한다. 공식 문서 전체를 복제하지 않고 짧은 요약과 링크만 보관한다. `PUBLIC_PRIMARY`는 출처의 성격이며 이 프로젝트에서의 적용 승인 표시가 아니다.

## 공개 공식 출처

| 저장 문서 | 확인한 판본과 위치 | 적용성 |
|---|---|---|
| NAVSEA-009-004-FY28 | FY-28, 01 OCT 2025; 3.1–3.2; item p.1 / PDF p.24 | CONDITIONAL |
| NAVSEA-009-009-FY28 | FY-28, 01 OCT 2025; 3.2–3.3, 3.5–3.5.1; item pp.1–2 / PDF pp.135–136 | CONDITIONAL |
| NAVSEA-009-012-FY28 | FY-28, 01 OCT 2025; 3.1, 3.1.4; item p.2 / PDF p.149 | CONDITIONAL |
| DFARS 252.204-7012 | MAY 2024 clause; (a), (b)(2); HTML | CONDITIONAL |
| DFARS 252.204-7021 | NOV 2025 clause; (d)(1)(i); HTML | CONDITIONAL |
| IMO-AMMONIA-ENCLOSURE | MSC.1/Circ.1687, 26 Feb 2025; 9.5.1–9.5.3; Annex p.26 / PDF p.28 | CONDITIONAL |
| IMO-AMMONIA-DETECTION | same circular; 15.8.2–15.8.5; Annex pp.34–35 / PDF pp.36–37 | CONDITIONAL |

NAVSEA 원문: [FY-28 Standard Item package](https://www.navsea.navy.mil/Portals/103/Documents/SSRAC/NSI/FY28/FY28_NAVSEA_Standard_Item_Package%20x.pdf?ver=vIEgd2kP1ImrfxCwqi-A7A%3D%3D). FY-28는 공개된 확인 판본이며 데모 참조용이다. 날짜만 보고 현재 계약에 적용되는 판본으로 선정하지 않는다. 실제 Work Item의 회계연도·변경본·호출 Table/Column/Line 및 계약 우선순위가 필요하다. 이 MVP는 미국 해군 신조 제한을 MRO 판단에 사용하지 않는다.

DFARS 원문: [7012](https://www.acquisition.gov/dfars/252.204-7012-safeguarding-covered-defense-information-and-cyber-incident-reporting.), [7021](https://www.acquisition.gov/dfars/252.204-7021-contractor-compliance-cybersecurity-maturity-model-certification-level-requirements.). 확인 화면의 사이트 변경일은 2026-05-07이며 각 clause 판본일과 다르다. CMMC 도입 단계·waiver·deviation·지정수준은 실제 계약 검토 대상이다. 인증·법률 적합성을 자동 결정하지 않는다.

IMO 원문: [MSC.1/Circ.1687](https://futurefuels.imo.org/wp-content/uploads/2025/10/MSC.1-Circ.1687-Interim-Guidelines-For-The-Safety-Of-Ships-Using-Ammonia-As-Fuel-Secretariat.pdf), [IMO 공식 safety-guidelines 목록](https://futurefuels.imo.org/safety-guidelines/). 잠정 지침은 권고적 성격이며 기국·선급·프로젝트 적용 확인이 필요하다. 발행일을 의무 시행일로 저장하지 않았다. LNG에서 암모니아로 바뀌었다는 이유만으로 모든 항목을 의무화하지 않는다.

## 접근하지 못한 자료

ITAR/USML의 [22 CFR 120.33](https://www.ecfr.gov/current/title-22/chapter-I/subchapter-M/part-120/section-120.33) 및 [22 CFR 121.1](https://www.ecfr.gov/current/title-22/part-121/section-121.1) 실시간 공식 페이지 열기에 실패했다. registry에서 `UNVERIFIED`이며 현재 법규 내용을 추정한 RequirementCard를 만들지 않았다. 실제 기술자료의 수출통제 분류는 담당자가 별도로 검토해야 한다. IACS/KR 유료 규정이나 NAVSEA가 참조하는 모든 상세 기술문서는 확보·검증하지 않았다.

## 데모와 실제 문서의 경계

`data/documents/demo_mock/`과 DEMO RequirementCard의 WPS, SOP, 검사비율, 예열수치, 계약 Work Item은 해커톤용 가상 문서다. `VERIFIED`는 가상 문서와 seed 값의 내부 일치를 의미하며 산업 승인 의미가 없다. 실제 기업 문서는 포함되지 않고 `COMPANY_CONFIDENTIAL`은 스키마의 확장 자리만 존재한다. P&ID·Isometric·WPS 원본 자동추출 정확도는 이 MVP가 검증하지 않는다. Work Package의 page/sheet 및 field provenance는 데모 이전 통합 단계의 입력으로 유지한다.

## 실제 검색 경로와 제한

`DocumentIngestor`가 로컬 MD/TXT/JSON/PDF를 LlamaIndex `Document`로 읽고 `SentenceSplitter`가 chunk를 생성하며 `VectorStoreIndex`가 검색한다. Profile/Object/Fuel/Process/Material은 LlamaIndex metadata prefilter를 거친다. 알려진 미래 effective date는 검색 전에 제외하고 미상 날짜는 `UNVERIFIED`로 남겨 Engineer Review가 처리한다. 원문 source metadata와 SHA-256 checksum이 검색 node에 포함된다. 문서가 없거나 RequirementCard의 요약문이 로컬 근거 문서에 존재하지 않으면 해당 카드를 검색 근거에서 제외한다. 공백만 정규화하여 비교하며 카드의 문장을 원문에 주입하지 않는다.

기본 offline embedding은 bilingual engineering concept 확장과 deterministic feature hashing이다. 학습된 semantic embedding이 아니며 알려지지 않은 표현에 대한 의미 일반화가 제한된다. 검색 점수는 규격 판정 confidence가 아니다. `KSHIP_EMBEDDING_PROVIDER=huggingface`와 semantic extra를 선택하면 실제 multilingual neural embedding으로 동일 검색경로를 사용할 수 있다. 모델 첫 로딩에는 모델 다운로드와 추가 자원이 필요하다. 기본 데모는 외부 모델이나 API 키 없이 실행된다.

PDF 기본은 pypdf이며 `KSHIP_PDF_PARSER=docling`으로 Docling을 시도할 수 있다. Docling 실패 시 pypdf로 전환하며 경고를 남긴다. OCR이 필요한 빈 페이지는 근거로 만들지 않는다. Docling의 합쳐진 Markdown은 정확한 page-to-chunk 정렬을 보장하지 않아 source_page를 UNVERIFIED로 둔다. 스캔·복잡한 표·원문 clause 추출의 산업 정확도 평가는 별도 과제다.

구현 API 확인: [LlamaIndex retrievers](https://developers.llamaindex.ai/python/framework/module_guides/querying/retriever/), [embeddings](https://developers.llamaindex.ai/python/framework/module_guides/models/embeddings/), [Docling quickstart](https://docling-project.github.io/docling/getting_started/quickstart/), 확인일 2026-09-07.
