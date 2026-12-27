# Graph Report - AI-Driven-Software-Project-Management  (2026-12-27)

## Corpus Check
- 120 files · ~85,391 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 111 file(s) not represented in the graph (top: .jar 49, .license 22, .puml 14)
- WARNING: 111 of 257 files seen (43%) have no supported extractor and are missing from this graph entirely. It may look complete while representing only part of the codebase.

## Summary
- 1212 nodes · 3317 edges · 63 communities (43 shown, 20 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 194 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `9e245d68`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- client.ts
- main.py
- Project
- external_connectors.py
- services
- schemas.py
- auth.py
- frontend/package.json
- run_portable_workflow
- ai.py
- backend
- seed.py
- GatewayController.java
- spring
- compilerOptions
- SQLModel
- RiskCreate
- api/autonomous_pm.py
- Dashboard.tsx
- react
- test_local_ai_and_a2a.py
- orchestration_service.py
- AiProjectManagementApplication.java
- vitest
- scripts
- package.json
- vite-env.d.ts
- com.aipm:backend
- desktop/package.json
- localAi.ts
- projects.py
- electron-builder.yml
- agent_bus.py
- compilerOptions
- services/autonomous_pm.py
- evaluate_governance
- rag_engine.py
- stage_manifest
- run_workflow.sh
- local_ai.py
- update_task
- projectStore.ts
- Session
- predict_change_request_impact
- ai_service.py
- test_basic.py
- crud.py
- stories.py

## God Nodes (most connected - your core abstractions)
1. `getHeaders()` - 42 edges
2. `Task` - 34 edges
3. `useAuthStore` - 34 edges
4. `User` - 27 edges
5. `seed_database()` - 25 edges
6. `stream_multi_agent_deliberation()` - 23 edges
7. `Sprint` - 22 edges
8. `getProjects()` - 22 edges
9. `LLMProviderConfig` - 21 edges
10. `Risk` - 21 edges

## Surprising Connections (you probably didn't know these)
- `run_portable_workflow()` --uses--> `Project`  [INFERRED]
  scripts/portable_agent_workflow.py → ai-service/app/models.py
- `run_portable_workflow()` --calls--> `init_db()`  [EXTRACTED]
  scripts/portable_agent_workflow.py → ai-service/app/db.py
- `run_portable_workflow()` --calls--> `execute_autonomous_action()`  [EXTRACTED]
  scripts/portable_agent_workflow.py → ai-service/app/services/agent_runtime.py
- `get_users()` --uses--> `User`  [INFERRED]
  ai-service/app/api/auth.py → ai-service/app/models.py
- `refresh()` --uses--> `User`  [INFERRED]
  ai-service/app/api/auth.py → ai-service/app/models.py

## Import Cycles
- 2-file cycle: `frontend/src/api/project.ts -> frontend/src/store/projectStore.ts -> frontend/src/api/project.ts`
- 2-file cycle: `frontend/src/api/client.ts -> frontend/src/store/auth.ts -> frontend/src/api/client.ts`

## Communities (63 total, 20 thin omitted)

### Community 0 - "client.ts"
Cohesion: 0.06
Nodes (108): recharts@^3.9.0, AgentActionRecord, AgentEnvelope, AgentExecutionStep, AgentGovernance, AgentProposedAction, AgentThoughtDetail, aiAnalyze() (+100 more)

### Community 1 - "main.py"
Cohesion: 0.09
Nodes (15): list_forecasts(), create_sprint(), list_sprints(), update_sprint(), create_task(), require_permission(), get_session(), health() (+7 more)

### Community 2 - "Project"
Cohesion: 0.06
Nodes (15): Project, Sprint, Task, User, UserStory, ProjectRepository, SprintRepository, TaskRepository (+7 more)

### Community 3 - "external_connectors.py"
Cohesion: 0.12
Nodes (12): ExternalIntegration, save(), _event_fingerprint(), _is_transient_status(), push_event_to_integration(), _retry_sleep(), _FakeSession, test_dry_run_deduplicates_identical_event() (+4 more)

### Community 4 - "services"
Cohesion: 0.05
Nodes (42): build, depends_on, environment, ports, build, depends_on, environment, ports (+34 more)

### Community 5 - "schemas.py"
Cohesion: 0.06
Nodes (57): add_comment(), AgentActionRecordRead, Config, AgentMessageRead, Config, AgentModelProfileRead, Config, AgentThoughtDetail (+49 more)

### Community 6 - "auth.py"
Cohesion: 0.10
Nodes (25): get_users(), login(), me(), refresh(), register(), update_me(), get_settings(), Settings (+17 more)

### Community 7 - "frontend/package.json"
Cohesion: 0.09
Nodes (29): devDependencies, autoprefixer@^10.5.2, jsdom@^26.1.0, postcss@^8.5.19, tailwindcss@^4.3.2, @tailwindcss/postcss@^4.3.2, @testing-library/jest-dom@^6.6.3, @testing-library/react@^16.1.0 (+21 more)

### Community 8 - "run_portable_workflow"
Cohesion: 0.50
Nodes (3): export_html_report(), export_workflow_report(), run_portable_workflow()

### Community 9 - "ai.py"
Cohesion: 0.09
Nodes (33): analyze(), assign(), breakdown(), deliberate(), deliberate_stream(), event_gen(), detect_risk(), documentation() (+25 more)

### Community 10 - "backend"
Cohesion: 0.08
Nodes (25): build, condition, environment, healthcheck, ports, volumes, context, backend (+17 more)

### Community 11 - "seed.py"
Cohesion: 0.13
Nodes (16): mark_read(), hash_password(), init_db(), on_startup(), Epic, Feature, Notification, Role (+8 more)

### Community 13 - "spring"
Cohesion: 0.11
Nodes (18): ai-service, url, name, password, url, username, ddl-auto, format_sql (+10 more)

### Community 14 - "compilerOptions"
Cohesion: 0.11
Nodes (18): compilerOptions, allowImportingTsExtensions, isolatedModules, jsx, lib, module, moduleResolution, noEmit (+10 more)

### Community 15 - "SQLModel"
Cohesion: 0.20
Nodes (16): AIAgent, AIJob, AIUsage, Attachment, AuditLog, ChangeRequest, ProjectMember, Sprint (+8 more)

### Community 16 - "RiskCreate"
Cohesion: 0.22
Nodes (10): create_risk(), delete_risk(), list_risks(), update_risk(), Risk, RiskCreate, create_risk(), delete_risk() (+2 more)

### Community 17 - "api/autonomous_pm.py"
Cohesion: 0.16
Nodes (19): decide_change_request(), get_workflow(), list_change_requests(), list_integrations(), list_workflows(), rag_search(), resume_workflow(), run_delay_monitor() (+11 more)

### Community 18 - "Dashboard.tsx"
Cohesion: 0.23
Nodes (9): columns, containerVariants, Dashboard(), itemVariants, ProjectList(), useProjectStore, @ant-design/icons, antd (+1 more)

### Community 19 - "react"
Cohesion: 0.20
Nodes (10): dependencies, @ant-design/icons@^6.3.2, antd@^6.5.1, axios@^1.18.1, framer-motion@^12.42.2, react@^18.3.1, react-dom@^18.3.1, react-router-dom@^6.30.4 (+2 more)

### Community 20 - "test_local_ai_and_a2a.py"
Cohesion: 0.39
Nodes (7): _login(), test_deliberate_sse_stream(), test_handoff_pipeline_runs_end_to_end(), test_local_ai_status_and_providers(), test_multi_round_deliberation_creates_a2a_messages(), test_role_packs_are_selective_and_deduplicated(), test_update_agent_model_profile()

### Community 21 - "orchestration_service.py"
Cohesion: 0.15
Nodes (17): get_deliberation(), AgentDeliberation, AgentThought, DeliberationResolution, _build_critique_prompt(), _clean_json_response(), detect_conflicts(), execute_multi_agent_deliberation() (+9 more)

### Community 23 - "vitest"
Cohesion: 0.40
Nodes (4): @vitejs/plugin-react@^4.3.4, vitest@^2.1.8, @vitejs/plugin-react, vitest

### Community 24 - "scripts"
Cohesion: 0.40
Nodes (5): scripts, build, dev, preview, test

### Community 26 - "package.json"
Cohesion: 0.67
Nodes (3): dependencies, docker@^1.0.0, docker

### Community 27 - "vite-env.d.ts"
Cohesion: 0.40
Nodes (4): DesktopAPI, ImportMeta, ImportMetaEnv, Window

### Community 38 - "desktop/package.json"
Cohesion: 0.06
Nodes (35): createMainWindow(), gotLock, resolveProjectRoot(), description, devDependencies, concurrently@^9.1.0, cross-env@^7.0.3, electron@^33.2.0 (+27 more)

### Community 39 - "localAi.ts"
Cohesion: 0.08
Nodes (51): lucide-react@^1.24.0, ChangeRequestOption, ChangeRequestRecord, decideChangeRequest(), DelayMonitorResponse, ExternalIntegration, FlaggedTask, getAuth() (+43 more)

### Community 40 - "projects.py"
Cohesion: 0.17
Nodes (21): add_member(), create_epic(), create_feature(), create_project(), create_release(), delete_project(), get_project(), list_epics() (+13 more)

### Community 41 - "electron-builder.yml"
Cohesion: 0.14
Nodes (13): appId, directories, output, extraResources, from, to, files, nsis (+5 more)

### Community 42 - "agent_bus.py"
Cohesion: 0.21
Nodes (8): AgentMessage, AgentBus, get_conversation_messages(), run_handoff_pipeline(), serialize_message(), _summarize_step_output(), run_delay_monitor_chain(), LLMCallResult

### Community 43 - "compilerOptions"
Cohesion: 0.17
Nodes (11): compilerOptions, esModuleInterop, module, moduleResolution, outDir, resolveJsonModule, rootDir, skipLibCheck (+3 more)

### Community 44 - "services/autonomous_pm.py"
Cohesion: 0.36
Nodes (12): _change_request_default_options(), change_request_forecast_stage(), change_request_persist_stage(), change_request_retrieve_stage(), change_request_sync_stage(), change_request_synthesize_stage(), _count_active_tasks_by_user(), decide_change_request() (+4 more)

### Community 45 - "evaluate_governance"
Cohesion: 0.36
Nodes (6): evaluate_governance(), PolicyDecision, PolicyEngine, test_policy_engine_applies_change_request_budget_and_schedule_constraints(), test_policy_engine_returns_hitl_for_hitl_thresholds(), test_policy_engine_returns_hool_only_for_low_risk_high_automation_low_cost()

### Community 46 - "rag_engine.py"
Cohesion: 0.29
Nodes (3): _build_project_corpus(), retrieve_project_context(), _tokenize()

### Community 47 - "stage_manifest"
Cohesion: 0.53
Nodes (7): mark_stage(), resume_from(), stage_manifest(), test_completed_manifest_resumes_as_completed(), test_resume_from_next_incomplete_stage(), test_stage_manifest_and_resume_point(), test_unknown_chain_is_rejected()

### Community 49 - "local_ai.py"
Cohesion: 0.07
Nodes (34): delete_model(), get_local_ai_status(), get_my_role_pack(), get_role_pack(), install_role_pack_stream(), event_gen(), list_local_agents(), list_providers() (+26 more)

### Community 50 - "update_task"
Cohesion: 0.32
Nodes (5): list_tasks(), task_history(), update_task(), TaskHistory, update_task()

### Community 51 - "projectStore.ts"
Cohesion: 0.32
Nodes (6): zustand@^5.0.2, apiClient, ProjectService, Project, ProjectState, zustand

### Community 52 - "Session"
Cohesion: 0.48
Nodes (5): burndown(), dashboard_stats(), list_comments(), notifications(), velocity()

### Community 54 - "ai_service.py"
Cohesion: 0.13
Nodes (34): AgentActionRecord, PromptHistory, build_agent_envelope(), execute_autonomous_action(), rollback_autonomous_action(), tool_analyze_team_capacity(), tool_calculate_historical_velocity(), tool_inspect_active_risks() (+26 more)

### Community 58 - "test_basic.py"
Cohesion: 0.23
Nodes (12): _login(), reset_auth(), setup_db(), test_ai_analysis_returns_enriched_structured_output(), test_ai_analyze(), test_ai_breakdown(), test_create_and_get_project(), test_dashboard_stats() (+4 more)

### Community 59 - "crud.py"
Cohesion: 0.12
Nodes (33): verify_password(), Comment, Forecast, Project, Release, add_project_member(), authenticate_user(), create_comment() (+25 more)

### Community 63 - "stories.py"
Cohesion: 0.27
Nodes (8): create_story(), list_stories(), update_story(), UserStory, UserStoryCreate, UserStoryUpdate, create_story(), update_story()

## Knowledge Gaps
- **1 isolated node(s):** `com.aipm:backend`
  These have ≤1 connection - possible missing edges. (Counts symbols only; 337 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **20 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `stream_multi_agent_deliberation()` connect `orchestration_service.py` to `ai.py`, `agent_bus.py`, `SQLModel`, `ai_service.py`, `crud.py`?**
  _High betweenness centrality (0.011) - this node is a cross-community bridge._
- **Are the 17 inferred relationships involving `Task` (e.g. with `assign()` and `update_task()`) actually correct?**
  _`Task` has 17 INFERRED edges - model-reasoned connections that need verification._
- **What connects `com.aipm:backend` to the rest of the system?**
  _1 weakly-connected nodes found - possible missing edges._
- **Should `client.ts` be split into smaller, more focused modules?**
  _Cohesion score 0.05753391472868217 - nodes in this community are weakly interconnected._
- **Why does `Task` connect `SQLModel` to `main.py`, `ai.py`, `agent_bus.py`, `seed.py`, `services/autonomous_pm.py`, `rag_engine.py`, `update_task`, `predict_change_request_impact`, `ai_service.py`, `crud.py`?**
  _High betweenness centrality (0.011) - this node is a cross-community bridge._
- **Should `main.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09274193548387097 - nodes in this community are weakly interconnected._
- **Why does `react` connect `client.ts` to `Dashboard.tsx`, `react`, `localAi.ts`, `frontend/package.json`?**
  _High betweenness centrality (0.009) - this node is a cross-community bridge._