# Actual validation — 2026-09-07

## Result

**120 passed, 1 skipped, 1 third-party deprecation warning in 17.41 seconds.** Both seeded scenarios and all five available Object selections completed without an API key. Windows build 26200 / Python 3.12.14 was the execution environment. Linux commands are documented but were not executed because this host has no Linux/WSL installation.

The requested `/home/kimminje/KSHIP` path could not be used on this Windows host. The portable project is delivered as `outputs/KSHIP`, with source-only ZIP alongside it. This location limitation is not concealed as a completed Linux deployment.

## Commands actually executed

From the project folder, the current workspace's isolated interpreter is `../../work/runtime/.venv/Scripts/python.exe` (PowerShell: prefix `&`).

```powershell
& '..\..\work\runtime\.venv\Scripts\python.exe' -X utf8 scripts/seed_demo.py
& '..\..\work\runtime\.venv\Scripts\python.exe' -X utf8 scripts/build_index.py
& '..\..\work\runtime\.venv\Scripts\python.exe' -X utf8 -m pytest -q --basetemp '../../work/pytest-final-2' --junitxml 'reports/junit.xml'
& '..\..\work\runtime\.venv\Scripts\python.exe' -X utf8 scripts/run_demo.py --scenario all
```

`--basetemp` keeps test temporary files within the permitted workspace. The initial test attempt using the host's default Temp directory failed with a filesystem permission error; the complete suite was then run in the explicit workspace temporary directory. Raw output is in `pytest-output.txt`, machine-readable results in `junit.xml`.

Reproducibility: a second, empty virtual environment at `work/runtime/fresh-venv` was created by `uv sync --frozen --extra dev --offline` using the downloaded cache. All **119 packages** installed successfully from the lock, then both CLI demos completed in that new environment. Initial package download/installation was also successful. The virtual environments and package cache are excluded from the delivery ZIP.

## Corpus and demo runs

Seed: **2 IntegratedWorkPackages, 4 EngineeringProfiles, 39 DEMO_MOCK RequirementCards**. Official-source corpus: **7 PUBLIC_PRIMARY conditional cards**. LlamaIndex build: **46 cards, 54 ingested Documents / 54 Nodes, 20 source files, no build warnings**. A source document may be ingested for several clause anchors, so Documents count is not unique source-file count.

| Scenario | Object | SAME | CHANGED | NEW | REVIEW | Retrieved nodes | Analyzer status |
|---|---|---:|---:|---:|---:|---:|---|
| A — Main: Commercial → US Navy MRO | WELD-301 | 1 | 5 | 7 | 10 | 18 | All five COMPLETED |
| B — Extension: LNG → Ammonia | PIPE-101 | 2 | 6 | 3 | 7 | 18 | All five COMPLETED |

REVIEW overlaps the other counts. Some NEW items are conditional official applicability checks or untrusted plugin ideas, not established operating requirements. `REVIEW_REQUIRED` is a completed draft run with intentional engineer/QA routing. Saved full results: `demo_runs/scenario_A.json` and `demo_runs/scenario_B.json`.

## Verified behavior

- Schema/revision/source metadata, timezone-aware timestamps, reciprocal Object/WorkScope links and field provenance.
- Baseline/Target role separation and exclusion of personal worker-profile fields.
- Pint conversion, offset temperature units, tolerance, unsupported units and absent evidence.
- DN/NPS nominal mapping without automatically equating Schedule/OD/thickness/material; approved material mapping boundaries; nine-axis WPS applicability.
- Real LlamaIndex ingestion, native metadata prefilters, date eligibility, Nodes/source metadata, changed-card source-text exclusion, optional Docling fallback behavior.
- Actual LangGraph parallel overlap using a three-worker barrier, fan-in ordering, sufficient-evidence route and engineer-review route.
- Plugin timeout/error isolation, synchronous-thread handling, input mutation isolation, contributor impersonation prevention and review-only external claims even with genuine evidence IDs.
- Evidence/claim/profile binding, citations, conflicts, unknown/future versions, low-confidence entities, target context mismatch, checksum tampering, outside/missing/remote source paths and unsupported numeric claims.
- Grounded offline guidance, immutable operational actions, rejected invented/reassigned numeric LLM values, OpenAI Responses and compatible Chat Completions schemas through mocked SDK calls, retry then offline fallback.
- All 14 FastAPI paths, structured errors, OpenAPI, upload, retrieval, full run, SQLite persistence and review queue.
- Streamlit AppTest and real browser execution of Scenario A followed by B; changed selection clears stale results. Visual checks found and corrected a dark-theme/light-background contrast problem.

Browser captures: `ui-preview.png`, `ui-preheat-card.png`, `ui-scenario-b.png`. The browser images document the tested build; run IDs may differ from the final CLI snapshots.

## Running local services

FastAPI was started at `http://127.0.0.1:8000`, and Streamlit in API mode at `http://127.0.0.1:8501`. HTTP health checks returned `status: ok` and `ok`. The processes use application-managed execution sessions. They are local demonstration services; this is not a hosted production deployment.

## Versions tested

| Package | Installed version |
|---|---|
| Pydantic | 2.13.5 |
| LlamaIndex core | 0.14.24 |
| LangGraph | 1.2.11 |
| Pint | 0.25.3 |
| FastAPI / Starlette | 0.141.1 / 1.6.0 |
| Streamlit | 1.63.0 |
| OpenAI SDK | 2.54.0 |
| pypdf | 6.17.0 |
| pytest / pytest-asyncio | 9.1.1 / 1.4.0 |

## Not executed / limitations

The one skipped test is the opt-in real provider request; no real OpenAI or Qwen endpoint was billed or claimed as tested. Docling and trained HuggingFace embeddings were not downloaded/run; lightweight pypdf and deterministic concept hashing were tested. The only warning was a third-party Starlette use of the deprecated AnyIO BlockingPortal alias.

Public summaries remain contract/flag/class/project-conditional. ITAR official live-text access failed and is explicitly UNVERIFIED in the registry. No confidential documents, CUI, military secrets, real production approvals or worker personal profiles are included. Real industrial use requires authorized source documents, engineering review, retrieval-quality evaluation, secure deployment and approval governance.
