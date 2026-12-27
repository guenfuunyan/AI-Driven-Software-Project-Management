from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


# Auth
class UserRegister(BaseModel):
    username: str
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: Optional[str] = None
    role: str = "developer"


class UserLogin(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class UserRead(BaseModel):
    id: int
    username: str
    email: str
    full_name: Optional[str]
    role: str
    is_active: bool
    created_at: datetime

    class Config:
        orm_mode = True


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    role: Optional[str] = None


# Project
class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None
    status: str = "active"


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


class ProjectRead(BaseModel):
    id: int
    name: str
    description: Optional[str]
    status: str
    owner_id: Optional[int]
    created_at: datetime
    updated_at: datetime
    version: int

    class Config:
        orm_mode = True


class ProjectMemberCreate(BaseModel):
    user_id: int
    role: str = "developer"


class ProjectMemberRead(BaseModel):
    id: int
    project_id: int
    user_id: int
    role: str
    joined_at: datetime

    class Config:
        orm_mode = True


# Epic / Feature / Story
class EpicCreate(BaseModel):
    title: str
    description: Optional[str] = None
    status: str = "backlog"
    priority: int = 3


class EpicRead(BaseModel):
    id: int
    project_id: int
    title: str
    description: Optional[str]
    status: str
    priority: int
    created_at: datetime

    class Config:
        orm_mode = True


class FeatureCreate(BaseModel):
    title: str
    description: Optional[str] = None
    status: str = "backlog"


class FeatureRead(BaseModel):
    id: int
    epic_id: int
    title: str
    description: Optional[str]
    status: str
    created_at: datetime

    class Config:
        orm_mode = True


class UserStoryCreate(BaseModel):
    title: str
    description: Optional[str] = None
    acceptance_criteria: Optional[str] = None
    feature_id: Optional[int] = None
    sprint_id: Optional[int] = None
    status: str = "backlog"
    story_points: Optional[int] = None
    assignee_id: Optional[int] = None
    priority: int = 3


class UserStoryUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    acceptance_criteria: Optional[str] = None
    feature_id: Optional[int] = None
    sprint_id: Optional[int] = None
    status: Optional[str] = None
    story_points: Optional[int] = None
    assignee_id: Optional[int] = None
    priority: Optional[int] = None


class UserStoryRead(BaseModel):
    id: int
    project_id: int
    feature_id: Optional[int]
    sprint_id: Optional[int]
    title: str
    description: Optional[str]
    acceptance_criteria: Optional[str]
    status: str
    story_points: Optional[int]
    assignee_id: Optional[int]
    priority: int
    created_at: datetime

    class Config:
        orm_mode = True


# Sprint
class SprintCreate(BaseModel):
    name: str
    goal: Optional[str] = None
    status: str = "planned"
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class SprintUpdate(BaseModel):
    name: Optional[str] = None
    goal: Optional[str] = None
    status: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class SprintRead(BaseModel):
    id: int
    project_id: int
    name: str
    goal: Optional[str]
    status: str
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    created_at: datetime

    class Config:
        orm_mode = True


# Task
class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    sprint_id: Optional[int] = None
    story_id: Optional[int] = None
    status: str = "todo"
    story_points: Optional[int] = None
    assignee_id: Optional[int] = None
    due_date: Optional[datetime] = None
    automation_level: Optional[float] = 0.0
    risk_level: Optional[float] = 0.0
    ai_cost_estimate: Optional[float] = 0.0
    collaboration_mode: Optional[str] = "HITL"


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    sprint_id: Optional[int] = None
    story_id: Optional[int] = None
    status: Optional[str] = None
    story_points: Optional[int] = None
    assignee_id: Optional[int] = None
    due_date: Optional[datetime] = None
    automation_level: Optional[float] = None
    risk_level: Optional[float] = None
    ai_cost_estimate: Optional[float] = None
    collaboration_mode: Optional[str] = None


class TaskRead(BaseModel):
    id: int
    project_id: int
    sprint_id: Optional[int]
    story_id: Optional[int]
    title: str
    description: Optional[str]
    status: str
    story_points: Optional[int]
    assignee_id: Optional[int]
    due_date: Optional[datetime]
    automation_level: float
    risk_level: float
    ai_cost_estimate: float
    collaboration_mode: str
    created_at: datetime
    updated_at: datetime
    version: int

    class Config:
        orm_mode = True


# Risk
class RiskCreate(BaseModel):
    title: str
    description: Optional[str] = None
    category: str = "technical"
    probability: float = 0.5
    impact: float = 0.5
    mitigation: Optional[str] = None


class RiskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    probability: Optional[float] = None
    impact: Optional[float] = None
    status: Optional[str] = None
    mitigation: Optional[str] = None


class RiskRead(BaseModel):
    id: int
    project_id: int
    title: str
    description: Optional[str]
    category: str
    probability: float
    impact: float
    score: float
    status: str
    mitigation: Optional[str]
    detected_by_ai: bool
    created_at: datetime

    class Config:
        orm_mode = True


# Forecast
class ForecastRead(BaseModel):
    id: int
    project_id: int
    sprint_id: Optional[int]
    forecast_type: str
    predicted_value: float
    confidence: float
    details: Optional[str]
    generated_by_ai: bool
    created_at: datetime

    class Config:
        orm_mode = True


# Comment
class CommentCreate(BaseModel):
    entity_type: str
    entity_id: int
    content: str


class CommentRead(BaseModel):
    id: int
    entity_type: str
    entity_id: int
    user_id: int
    content: str
    created_at: datetime

    class Config:
        orm_mode = True


# Notification
class NotificationRead(BaseModel):
    id: int
    user_id: int
    title: str
    message: str
    is_read: bool
    link: Optional[str]
    created_at: datetime

    class Config:
        orm_mode = True


# Release
class ReleaseCreate(BaseModel):
    name: str
    version: str
    status: str = "planned"
    release_date: Optional[datetime] = None
    notes: Optional[str] = None


class ReleaseRead(BaseModel):
    id: int
    project_id: int
    name: str
    version: str
    status: str
    release_date: Optional[datetime]
    notes: Optional[str]
    created_at: datetime

    class Config:
        orm_mode = True


# Dashboard / Reports
class DashboardStats(BaseModel):
    total_projects: int
    active_sprints: int
    open_tasks: int
    completed_tasks: int
    open_risks: int
    ai_jobs_today: int
    velocity_avg: float


class BurndownPoint(BaseModel):
    date: str
    remaining_points: float
    ideal_points: float


class VelocityPoint(BaseModel):
    sprint_name: str
    completed_points: float


# AI
class AnalyzeRequest(BaseModel):
    text: str
    project_id: Optional[int] = None


class BreakdownRequest(BaseModel):
    user_story: str
    project_id: Optional[int] = None


class StoryPointRequest(BaseModel):
    user_story: str
    project_id: Optional[int] = None


class ForecastRequest(BaseModel):
    project_id: int
    sprint_id: Optional[int] = None


class RiskDetectRequest(BaseModel):
    project_id: int
    context: Optional[str] = None


class ReviewRequest(BaseModel):
    content: str
    project_id: Optional[int] = None


class DocumentationRequest(BaseModel):
    topic: str
    project_id: Optional[int] = None


class AssignRequest(BaseModel):
    project_id: int
    task_ids: list[int]


class AIAgentRead(BaseModel):
    id: int
    name: str
    agent_type: str
    description: Optional[str]
    is_active: bool

    class Config:
        orm_mode = True


class AIJobRead(BaseModel):
    id: int
    agent_id: int
    project_id: Optional[int]
    job_type: str
    status: str
    output_data: Optional[str]
    created_at: datetime
    completed_at: Optional[datetime]

    class Config:
        orm_mode = True


# ==============================================================================
# Local AI Providers, Model Profiles, Role Packs & A2A Messages
# ==============================================================================
class LLMProviderRead(BaseModel):
    id: int
    name: str
    provider_type: str
    base_url: str
    api_key_env: Optional[str]
    is_default: bool
    is_enabled: bool
    timeout_seconds: int
    updated_at: datetime

    class Config:
        orm_mode = True


class LLMProviderUpsert(BaseModel):
    name: str
    provider_type: str = Field(default="ollama")  # "ollama", "openai_compatible", "mock"
    base_url: str
    api_key_env: Optional[str] = None
    is_default: bool = False
    is_enabled: bool = True
    timeout_seconds: int = Field(default=120, ge=5, le=600)


class AgentModelProfileRead(BaseModel):
    id: int
    agent_type: str
    provider_id: Optional[int]
    provider_name: Optional[str] = None
    provider_type: Optional[str] = None
    model_name: str
    fallback_model_name: Optional[str]
    recommended_ram_gb: float
    disk_size_gb: float
    is_installed: bool
    install_status: str
    download_progress: float
    last_checked_at: Optional[datetime]
    temperature: float
    keep_alive: str

    class Config:
        orm_mode = True


class AgentModelProfileUpdate(BaseModel):
    provider_id: Optional[int] = None
    model_name: Optional[str] = None
    fallback_model_name: Optional[str] = None
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    keep_alive: Optional[str] = None
    is_installed: Optional[bool] = None


class ModelPullRequest(BaseModel):
    model_name: str
    provider_id: Optional[int] = None


class AgentMessageRead(BaseModel):
    id: int
    correlation_id: str
    deliberation_id: Optional[int]
    project_id: Optional[int]
    round_number: int
    sender_agent: str
    receiver_agent: str
    message_type: str
    content_json: str
    execution_mode: str
    model_used: str
    latency_ms: int
    created_at: datetime

    class Config:
        orm_mode = True


class PipelineRunRequest(BaseModel):
    user_story: str
    project_id: int
    steps: Optional[list[str]] = None
    task_ids: Optional[list[int]] = None


class PipelineStepResult(BaseModel):
    step: int
    agent_type: str
    execution_mode: str
    model_used: str
    latency_ms: int
    summary: str
    output: dict


class PipelineRunResponse(BaseModel):
    correlation_id: str
    project_id: int
    steps_executed: list[PipelineStepResult]
    messages: list[AgentMessageRead]
    status: str


# Autonomous Multi-Agent Deliberation & Conflict Resolution
class DeliberateRequest(BaseModel):
    user_story: str
    project_id: Optional[int] = None
    sprint_id: Optional[int] = None
    acceptance_criteria: Optional[str] = None
    context: Optional[dict] = None
    rounds: int = Field(default=2, ge=1, le=3)


class AgentThoughtDetail(BaseModel):
    agent_role: str
    agent_name: str
    role_title: str
    verdict: str
    thinking_process: str
    score: float
    score_label: str
    estimated_points: int
    risk_level: str
    key_arguments: list[str] = []
    concerns_and_tradeoffs: str


class ConflictItem(BaseModel):
    id: str
    category: str
    severity: str
    opposing_agents: list[str] = []
    description: str
    impact_analysis: str


class TradeoffOption(BaseModel):
    option_id: str
    title: str
    description: str
    pros: list[str] = []
    cons: list[str] = []
    points: int
    target_sprint: str
    favored_agent: str


class DeliberationResponse(BaseModel):
    deliberation_id: int
    correlation_id: Optional[str] = None
    rounds_executed: int = 1
    topic: str
    agents_thoughts: list[AgentThoughtDetail]
    conflict_severity: float
    conflict_level: str
    conflicts_detected: list[ConflictItem] = []
    governance_mode: str
    final_verdict: str
    reconciled_points: int
    consensus_summary: str
    actionable_plan: list[str] = []
    tradeoff_analysis: str
    hitl_options: list[TradeoffOption] = []
    messages: list[AgentMessageRead] = []
    status: str


class ResolveHITLRequest(BaseModel):
    selected_option: str
    custom_notes: Optional[str] = None


class DeliberationRead(BaseModel):
    id: int
    project_id: Optional[int]
    sprint_id: Optional[int]
    topic: str
    status: str
    conflict_severity: float
    conflict_level: str
    governance_mode: str
    final_decision: Optional[str]
    reconciled_points: Optional[int]
    created_at: datetime

    class Config:
        orm_mode = True


# Autonomous Agent Action & Execution Schemas
class AgentActionExecuteRequest(BaseModel):
    action_record_id: int
    custom_notes: Optional[str] = None


class AgentRollbackRequest(BaseModel):
    action_record_id: int


class AgentActionRecordRead(BaseModel):
    id: int
    job_id: Optional[int]
    project_id: Optional[int]
    agent_type: str
    action_type: str
    title: str
    description: Optional[str]
    governance_mode: str
    status: str
    action_payload: str
    execution_result: Optional[str]
    created_at: datetime
    executed_at: Optional[datetime]
    rolled_back_at: Optional[datetime]

    class Config:
        orm_mode = True


# ==============================================================================
# Autonomous PM Agent (Delay Monitor, Change Requests, RAG, External PM Tools)
# ==============================================================================
class DelayMonitorRequest(BaseModel):
    project_id: int
    auto_notify: bool = True
    delay_threshold: float = Field(default=0.50, ge=0.1, le=0.95)


class AutonomousWorkflowRunRead(BaseModel):
    id: int
    project_id: int
    chain_type: str
    status: str
    current_step: str
    input_json: Optional[str]
    checkpoint_json: Optional[str]
    result_json: Optional[str]
    error_json: Optional[str]
    user_id: Optional[int]
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True


class ChangeRequestCreate(BaseModel):
    project_id: int
    sprint_id: Optional[int] = None
    title: str
    description: str
    estimated_hours: float = Field(default=16.0, ge=1.0, le=1000.0)
    requested_budget_delta: float = Field(default=0.0, ge=0.0)


class ChangeRequestRead(BaseModel):
    id: int
    project_id: int
    sprint_id: Optional[int]
    requested_by_user_id: Optional[int]
    title: str
    description: str
    estimated_hours: float
    requested_budget_delta: float
    schedule_impact_days: float
    budget_impact_usd: float
    ml_delay_probability: float
    risk_score: float
    governance_mode: str
    status: str
    recommendation: Optional[str]
    options_json: str
    rag_context_json: str
    correlation_id: Optional[str]
    decision_notes: Optional[str]
    created_at: datetime
    decided_at: Optional[datetime]

    class Config:
        orm_mode = True


class ChangeRequestDecision(BaseModel):
    decision: str  # "approved" | "rejected"
    selected_option: Optional[str] = None
    notes: Optional[str] = None


class ExternalIntegrationUpsert(BaseModel):
    project_id: int
    provider: str  # "jira" | "asana" | "trello"
    base_url: str = ""
    project_key: str = ""
    api_token_env: Optional[str] = None
    is_enabled: bool = True
    dry_run_mode: bool = True


class ExternalIntegrationRead(BaseModel):
    id: int
    project_id: int
    provider: str
    base_url: str
    project_key: str
    api_token_env: Optional[str]
    is_enabled: bool
    dry_run_mode: bool
    last_sync_status: Optional[str]
    last_synced_at: Optional[datetime]
    updated_at: datetime

    class Config:
        orm_mode = True
