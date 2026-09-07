# Architecture

## Domain boundary

`IntegratedWorkPackage` owns one ProjectContext and collections of source refs, ShipObjects and reciprocal ObjectWorkScopes. Physical properties remain on ShipObject; methods, WPS conditions, inspection, PPE and hold points remain on ObjectWorkScope. Baseline/Target roles share EngineeringProfile; there is no worker profile or IntegratedObject duplication.

Input adapters represent a future pre-integration boundary. `IntegratedJSONAdapter` works today. SourceDocuments carry revision, sheet/page, extraction method/date, source type and checksum. Core provenance cross-links are Pydantic-validated; low confidence or missing critical provenance becomes review. Locally referenced sources are confined to data/ and hash checked on each run.

## Execution

```mermaid
flowchart TD
  A[load_integrated_work_package] --> B[validate_work_package_and_project_context]
  B --> C[select_and_normalize_object]
  C --> D[resolve_baseline_and_target_profiles]
  D --> N[numeric_unit_analyzer]
  D --> M[engineering_mapping_analyzer]
  D --> R[llamaindex_requirement_retriever]
  D --> W[work_impact_analyzer]
  D --> P[external_idea_analyzers]
  N & M & R & W & P --> E[reconcile_evidence]
  E --> F[classify_differences]
  F --> G[validate_citations]
  G -->|review required| H[enqueue_engineer_review]
  G -->|sufficient| I[generate_worker_brief]
  H --> I
  I --> J[persist_run_result]
```

This is a compiled LangGraph StateGraph. List reducers accumulate contributions and observed analyzer execution times. The multi-start fan-in edge waits for every branch. Core failures are caught within branches, because uncaught exceptions would fail a LangGraph superstep. A barrier test requires three actual analyzer workers to overlap; it does not merely inspect graph node names.

The parallel rule and work-impact branches produce candidates using the registered profile corpus. They cannot finalize them. Reconciliation requires the same evidence to be actually returned by LlamaIndex for the selected Profile/Object/date. The candidate value must match the cited card and pinned profile source version/date. Unknown material mapping, conflicting claims, unverified sources, target-context mismatch or low entity confidence routes review.

## Knowledge path

The ingestor reads actual source bytes. RequirementCards are manually reviewed structured anchors, not LLM-created facts. Their requirement text must occur in their local source; mismatches are excluded. SentenceSplitter creates Nodes with source metadata. VectorStoreIndex builds vectors, and native MetadataFilters run before VectorIndexRetriever top-k. Date eligibility is intersected through node IDs. Default concept hashing is deterministic lexical/concept retrieval; optional HuggingFace embeddings provide trained semantic vectors.

PUBLIC_PRIMARY cards are short official-source summaries whose applicability remains conditional. DEMO_MOCK cards support fictional procedural values only. COMPANY_CONFIDENTIAL is a defined enum/extension slot, with no included confidential content.

## Trust and output

Deterministic Code → Approved Mapping → Retrieved Evidence → Reconciliation → Guidance → Human Review is the authority order; graph execution can overlap preliminary work without changing this order of authority. The LLM adapter runs only after validation and creates an ancillary, non-numeric summary. Every operational action is copied from a validated target RequirementCard. Review actions are generic requests for engineering confirmation.

Plugin inputs/outputs are Pydantic contracts. Deep copies isolate mutations; the execution boundary forces an external contributor namespace. Async gather and per-module timeouts preserve partial results. HTTP is explicit-config only and disables redirects. Async plugins are cancellable; blocking synchronous Python threads are not forcibly terminated. Production untrusted code requires a process/container boundary.

SQLite persists the complete RunResult including package/profile/object/scope snapshots, source cards, raw retrieved Nodes, analyzer states, decisions and review reasons. HTTP and local UI call the same KshipService; /compare and /guidance intentionally execute the full safe graph rather than accepting caller-supplied final decisions. A review queue is informational and has no approve/issue endpoint.

## Libraries checked

- [LangGraph graph API](https://docs.langchain.com/oss/python/langgraph/use-graph-api): parallel supersteps, reducers and join edges.
- [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs): Responses parse and common schema validation.
- [FastAPI response models](https://fastapi.tiangolo.com/tutorial/response-model/), [testing](https://fastapi.tiangolo.com/tutorial/testing/).
- [Streamlit AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest): complete scenario switching and rerun behavior.

The exact installed versions and executed checks are recorded in reports/VALIDATION.md. API references were verified on 2026-09-07 and actual installed behavior was tested.
