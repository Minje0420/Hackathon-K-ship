# KSHIP — Global Shipyard Worker Adaptation AI

팀원의 수정·실행 방법은 [CONTRIBUTING](CONTRIBUTING.md), 공유 시점에 확인된 버그와 제한은 [KNOWN_ISSUES](docs/KNOWN_ISSUES.md)에 정리했습니다. DN100 ↔ NPS4 매핑 근거 연결 문제는 아직 미해결입니다.

승인된 기존 조직·프로젝트의 **Baseline Engineering Profile**과 이번 프로젝트의 **Target Engineering Profile**을 동일 Object에서 비교하여, 작업자가 바꿔야 하는 행동만 근거와 함께 보여주는 실행 가능한 해커톤 MVP입니다. 개인 신원·경력·숙련도·습관 데이터는 수집하거나 모델링하지 않습니다.

**모든 결과는 근거 기반 사전 작업 Difference Brief 초안입니다. 현장 승인 작업지시서가 아니며, RED·불확실 항목은 Engineer/QA 승인 또는 Hold Point 확인이 필요합니다.**

## 빠른 시작 — API key 불필요

Python 3.11–3.13과 [uv](https://docs.astral.sh/uv/)를 사용합니다. 아래 명령은 프로젝트 `KSHIP` 폴더에서 실행합니다. 최초 의존성 설치에는 네트워크가 필요합니다. 설치 후 기본 offline 실행은 API·모델 다운로드 없이 동작합니다.

```bash
uv sync --frozen --extra dev
uv run --frozen python scripts/seed_demo.py
uv run --frozen python scripts/build_index.py
uv run --frozen --extra dev python -m pytest -q
uv run --frozen python scripts/run_demo.py --scenario all
uv run --frozen streamlit run kship/ui/app.py --server.address 127.0.0.1
```

화면: http://127.0.0.1:8501 . 기본은 Streamlit 안에서 같은 `KshipService`를 직접 호출하는 **Local service 모드**입니다. `seed_demo.py`는 이름이 고정된 데모 fixture 파일을 재생성하므로 개인 자료는 별도 파일로 관리하세요. 샘플 데이터는 이미 포함되어 있으며 바로 실행해도 됩니다.

uv 없는 설치:

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell에서는 .venv\Scripts\Activate.ps1
python -m pip install -r requirements.lock.txt
python -m pip install -e . --no-deps
python scripts/run_demo.py --scenario all
python -m streamlit run kship/ui/app.py --server.address 127.0.0.1
```

`uv.lock`은 플랫폼별 조건을 포함한 고정 dependency graph이고 `requirements.lock.txt`는 dev 테스트 도구까지 포함한 해시 고정 export입니다. 선택 설치인 `pdf`/`semantic`은 별도입니다. Linux 명령은 제공하지만 이 작업의 실제 검증 OS는 Windows 11 / Python 3.12.14입니다.

## 현재 작업 환경에서 즉시 실행

이 작업이 연결된 환경에는 Linux/WSL이 없으므로 요청문의 `/home/kimminje/KSHIP`에 직접 설치하지 못했습니다. 실제 산출물은 `outputs/KSHIP`이며, 격리 Python은 작업 폴더 `work/runtime/.venv`에 설치했습니다. 현재 `KSHIP` 폴더에서:

```powershell
& '..\..\work\runtime\.venv\Scripts\python.exe' -X utf8 scripts/run_demo.py --scenario all
& '..\..\work\runtime\.venv\Scripts\python.exe' -m streamlit run kship/ui/app.py --server.address 127.0.0.1
```

이 폴더 또는 제공된 ZIP을 Linux의 `/home/kimminje/KSHIP`에 복사하고 위 `uv sync --frozen --extra dev`부터 실행하면 됩니다. 런타임 절대경로를 소스에 하드코딩하지 않았습니다.

## API 연결 모드

첫 번째 터미널:

```bash
uv run --frozen uvicorn kship.api.main:app --host 127.0.0.1 --port 8000
```

두 번째 터미널에서 `KSHIP_API_URL=http://127.0.0.1:8000`을 환경변수로 지정한 뒤 Streamlit을 실행합니다. PowerShell은 `$env:KSHIP_API_URL='http://127.0.0.1:8000'`, Linux는 `export KSHIP_API_URL=http://127.0.0.1:8000`입니다.

Swagger/OpenAPI: http://127.0.0.1:8000/docs 및 `/openapi.json`.

| API | 역할 |
|---|---|
| `GET /health` | 서비스 상태 |
| `GET /work-packages`, `GET /work-packages/{id}` | 통합 작업 패키지 |
| `POST /work-packages/validate` | schema·관계·원문 checksum 검증; 검토 경고 반환 |
| `GET /objects`, `GET /objects/{id}` | Object 목록·상세; 중복 ID는 `work_package_id` 지정 |
| `GET /work-scopes/{id}`, `GET /profiles` | 작업 범위·승인 Profile |
| `POST /retrieve` | LlamaIndex 검색과 Node/source metadata |
| `POST /compare`, `/guidance`, `/runs` | 동일한 전체 검증 graph 실행 |
| `GET /runs/{id}`, `GET /reviews` | 저장된 결과·Engineer Review Queue |

`POST /runs` 예시:

```json
{"work_package_id":"WP-A","object_id":"WELD-301","baseline_profile_id":"KR-COMMERCIAL","target_profile_id":"US-NAVY-MRO"}
```

업로드는 `work_package_id` 대신 `work_package`에 완전한 IntegratedWorkPackage JSON을 전달합니다. 둘을 함께 보낼 수 없습니다. 알 수 없는 Object/연결되지 않은 WorkScope/Profile role 오류는 구조화된 422/404 오류입니다. 업로드는 기존 샘플 파일을 덮어쓰지 않습니다. 실행 결과에 입력 전체 snapshot을 저장합니다.

## 두 시나리오

1. **Scenario A 메인:** `WP-A / WELD-301`, Korea Commercial / Yard A → US Navy MRO / DEMO Contract WI-17. 예열·검사 범위·Hold Point·QA 기록 차이와 계약별 적용성 검토를 시연합니다. 40→65 °C 및 10→100%는 모두 **가상 DEMO_MOCK 문서**에 정의된 값이며 실제 NAVSEA 일반 요구값이 아닙니다.
2. **Scenario B 확장:** `WP-B / PIPE-101`, LNG → Ammonia. 가상 프로젝트 절차의 검사·가스프리·이중 격리·PPE 차이와 공식 IMO 문서 적용성 검토를 시연합니다. `WELD-301`, `DETECTOR-401`도 선택할 수 있습니다.

발표 흐름과 예상 질문은 [DEMO_SCRIPT](docs/DEMO_SCRIPT.md), 실제 검증 결과는 [VALIDATION](reports/VALIDATION.md)에 있습니다. `REVIEW_REQUIRED`는 실패가 아니라 의도한 안전한 완료 상태입니다.

## 실제 엔진과 데이터

`IntegratedWorkPackage`(작업 묶음), `ShipObject`(물리·설계 대상), `ObjectWorkScope`(대상별 작업 절차)를 분리했습니다. P&ID·Isometric·WPS·BOM의 추출 결과가 이미 통합된 입력이라고 가정하며 field provenance, revision, checksum을 보존합니다.

LangGraph가 입력 검증 후 수치/단위, Engineering Mapping, LlamaIndex 검색, 절차 영향, 외부 plugin의 **다섯 branch를 병렬 실행**하고 모두 합친 뒤 근거를 검증합니다. Pint는 공통 단위/허용오차를 처리하고, Mapping은 호칭 대응과 실제 치수·재료 동등성을 구분합니다. WPS는 공정명/ID만으로 대체하지 않고 복합 조건을 검사합니다.

LlamaIndex `Document → SentenceSplitter → VectorStoreIndex → VectorIndexRetriever`를 실제 사용합니다. 기본 임베딩은 다운로드 없는 **concept-aware deterministic hashing**입니다. 제한된 동의어와 토큰 유사도를 이용하며, 훈련된 의미 검색 모델과 동일한 품질을 주장하지 않습니다. 작은 corpus의 전체 비교는 Profile/Object/Fuel/date로 후보를 제한한 뒤 최대 50개 근거를 검색해 비교 누락을 줄입니다. 일반 `/retrieve` 기본 top-k는 8입니다. 점수는 엔지니어링 신뢰도가 아닙니다.

진짜 다국어 모델 기반 의미 검색은 선택 사항입니다:

```bash
uv sync --frozen --extra dev --extra semantic
# KSHIP_EMBEDDING_PROVIDER=huggingface
# KSHIP_EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
uv run --frozen python scripts/build_index.py
```

이 모드는 최초 모델 다운로드가 필요하고 이번 검증에서는 실행하지 않았습니다. MD/TXT/JSON과 pypdf PDF adapter는 기본 설치, Docling은 `uv sync --extra pdf` 후 `KSHIP_PDF_PARSER=docling`입니다. Docling 실패 시 pypdf로 대체하며, 처리 실패 문서는 경고와 함께 제외합니다. 문서 추가 위치는 `data/documents/`, 검토한 Requirement Card는 `data/requirements/*.json`입니다. 자동 규정 추출·승인을 구현한 것으로 보지 마세요. 검색 index는 시작 시 현재 corpus로 재구축되며 persisted index는 시연/검증용입니다.

## LLM 연결

`.env.example`을 `.env`로 복사하고 필요한 값만 설정합니다. `.env`와 API key는 저장소에 넣지 않습니다.

```dotenv
KSHIP_LLM_PROVIDER=openai
KSHIP_LLM_MODEL=gpt-6-astra
OPENAI_API_KEY=사용자의_API_key
```

OpenAI 공식 Python SDK의 `AsyncOpenAI.responses.parse(..., text_format=GuidanceOutput, store=False)`를 사용합니다. [공식 Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)에서 사용법을 확인했습니다.

OpenAI-compatible / Qwen 서버:

```dotenv
KSHIP_LLM_PROVIDER=openai_compatible
KSHIP_LLM_MODEL=서버에_실제로_배포된_모델명
KSHIP_LLM_BASE_URL=http://localhost:11434/v1
# 서버가 인증을 요구하면 KSHIP_LLM_API_KEY=...
```

호환 서버는 Chat Completions `json_schema` 응답 형식을 지원해야 합니다. 제공자 응답을 공통 Pydantic schema·근거 ID로 검증하고 실패 시 한 번 재시도한 뒤 offline 요약으로 전환합니다. LLM은 쉬운 한국어 요약만 생성합니다. **수치·판정·Before/During/After 행동 카드는 규칙과 인용된 Requirement에서 고정**합니다. 요약에는 숫자를 허용하지 않아 기존 숫자를 다른 공정값으로 재사용하는 경우도 차단합니다. 자유문장 의미를 완벽하게 증명하는 검증기는 아니므로 요약은 부가 설명으로 표시합니다.

유료 온라인 테스트는 명시적으로 `KSHIP_TEST_ONLINE=1`과 key를 설정한 경우만 실행됩니다:

```bash
uv run --frozen --extra dev python -m pytest -m online -q
```

## 팀 분석기 확장

`kship/plugins/__init__.py`의 `AnalysisPlugin` Protocol: `analyze(AnalysisTask) → AnalysisContribution`. 기본 sample은 근거 없는 인계 checklist 아이디어를 의도적으로 내어 **review-only 처리**를 보여줍니다. `KSHIP_ENABLED_PLUGINS=`이면 비활성화합니다. 직접 작성한 인스턴스는 `KshipService(plugins=[MyPlugin()])`으로 연결합니다.

HTTP는 `KSHIP_ENABLED_PLUGINS=sample_checklist,http`, `KSHIP_HTTP_PLUGIN_URL=http://localhost:9001/analyze`로 설정합니다. `POST` 입력은 AnalysisTask, 반환 JSON은 AnalysisContribution입니다. 외부 전송은 명시적으로 지정한 서버만 사용합니다. 병렬 단계에서 `retrieved_evidence_ids`는 아직 비어 있으며, module 후보는 fan-in 후 검색 결과와 대조됩니다.

모든 module ID를 `external:`로 강제하여 내부 분석기 사칭을 막고, 입력을 복제하고, timeout/error를 부분 결과로 격리합니다. 유효한 근거 ID가 있어도 외부 주장은 운영 지침으로 자동 승격되지 않습니다. 비동기 plugin을 권장합니다. 동기 plugin은 thread에서 실행되므로 timeout은 기다림만 중단하며 이미 실행 중인 Python thread를 강제 종료하지 못합니다. 무한 실행·비협조 plugin의 프로세스 격리는 산업화 과제입니다.

## 제한과 다음 검증

- 승인된 생산 작업지시서 발행, 법률·선급·안전 최종 승인, CAD/PLM 연계, 원본 P&ID 인식은 범위 밖입니다.
- PUBLIC_PRIMARY 요약은 출처를 확인한 짧은 요약입니다. NAVSEA FY-28 발행과 해당 계약 적용 연도는 별개입니다. IMO ammonia 지침의 기국·선급·프로젝트 채택도 별도 확인합니다. 공개 근거는 기본 CONDITIONAL/REVIEW이고 실제 선박 적용을 확정하지 않습니다.
- ITAR 공식 페이지의 실시간 본문 접근은 실패하여 source registry에 UNVERIFIED로 남겼습니다. 법률 내용을 추측한 requirement를 만들지 않았습니다. CUI·비공개 군사·회사 자료는 포함하지 않았습니다.
- 원문 checksum은 로컬 파일 무결성 확인이며 서명·조직 승인 진위 보장이 아닙니다. 실제 투입 전 승인 문서 저장소, 전자서명·권한, version/supersession 정책, 전문 엔지니어의 Mapping/WPS 검증이 필요합니다.
- API는 로컬 해커톤 용도이며 인증·권한·공유 운영·감사 승인 기능이 없습니다. SQLite 조회 queue는 최근 200개 실행을 표시합니다. 업로드/LLM/HTTP module에 실제 기밀 데이터를 넣기 전 배포 보안 검토가 필요합니다.
- Docling·HuggingFace 모델 다운로드 및 실제 OpenAI/Qwen 유료 호출은 미실행입니다. OpenAI/호환 SDK의 구조화 응답·재시도·fallback은 mock integration으로 검증했습니다.

자세한 구조는 [ARCHITECTURE](docs/ARCHITECTURE.md), 근거 기록은 [DATA_PROVENANCE](docs/DATA_PROVENANCE.md) 및 `data/source_registry.json`에 있습니다.
