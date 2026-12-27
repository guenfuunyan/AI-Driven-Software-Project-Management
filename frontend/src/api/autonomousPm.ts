import { apiClient } from './client';
import { AgentMessage } from './localAi';

export interface RagHit {
  entity_type: string;
  entity_id: number;
  title: string;
  snippet: string;
  score: number;
  meta: Record<string, unknown>;
}

export interface FlaggedTask {
  task_id: number;
  title: string;
  status: string;
  assignee_id: number | null;
  story_points: number;
  overdue_days: number;
  delay_probability: number;
  is_delayed: boolean;
  is_at_risk: boolean;
  reasons: string[];
  rag_context?: RagHit[];
}

export interface ReassignmentProposal {
  action_record_id: number;
  task_id: number;
  task_title: string;
  from_user_id: number | null;
  from_user_name: string;
  to_user: {
    user_id: number;
    username: string;
    full_name: string;
    active_tasks_count: number;
    active_points_assigned: number;
    workload_status: string;
    rationale: string;
  };
  delay_probability: number;
  governance_mode: 'HITL' | 'HOTL' | 'HOOL';
  status: string;
}

export interface DelayMonitorResponse {
  correlation_id: string;
  project_id: number;
  project_name: string;
  total_open_tasks_scanned: number;
  flagged_tasks: FlaggedTask[];
  notifications_sent: Array<{
    notification_id: number;
    user_id: number;
    task_id: number;
    task_title: string;
    governance_mode: string;
  }>;
  reassignment_proposals: ReassignmentProposal[];
  executive_summary: string;
  next_steps: string[];
  execution_mode: string;
  model_used: string;
  external_sync: Array<Record<string, unknown>>;
  messages: AgentMessage[];
}

export interface ChangeRequestOption {
  option_id: string;
  title: string;
  description: string;
  schedule_days: number;
  budget_usd: number;
}

export interface ChangeRequestRecord {
  id: number;
  project_id: number;
  sprint_id?: number | null;
  requested_by_user_id?: number | null;
  title: string;
  description: string;
  estimated_hours: number;
  requested_budget_delta: number;
  schedule_impact_days: number;
  budget_impact_usd: number;
  ml_delay_probability: number;
  risk_score: number;
  governance_mode: 'HITL' | 'HOTL' | 'HOOL';
  status: 'pending_hitl' | 'approved' | 'rejected';
  recommendation?: string | null;
  options_json: string;
  rag_context_json: string;
  correlation_id?: string | null;
  decision_notes?: string | null;
  created_at: string;
  decided_at?: string | null;
}

export interface ExternalIntegration {
  id: number;
  project_id: number;
  provider: 'jira' | 'asana' | 'trello';
  base_url: string;
  project_key: string;
  api_token_env?: string | null;
  is_enabled: boolean;
  dry_run_mode: boolean;
  last_sync_status?: string | null;
  last_synced_at?: string | null;
}

const getAuth = (token: string) => ({
  headers: { Authorization: `Bearer ${token}` },
});

export async function runDelayMonitor(
  token: string,
  payload: { project_id: number; auto_notify?: boolean; delay_threshold?: number }
): Promise<DelayMonitorResponse> {
  const res = await apiClient.post<DelayMonitorResponse>('/autonomous-pm/monitor/run', payload, getAuth(token));
  return res.data;
}

export async function submitChangeRequest(
  token: string,
  payload: {
    project_id: number;
    title: string;
    description: string;
    estimated_hours: number;
    requested_budget_delta: number;
  }
): Promise<{
  change_request: ChangeRequestRecord;
  ml_impact: Record<string, number>;
  rag_context: RagHit[];
  options: ChangeRequestOption[];
  execution_mode: string;
  model_used: string;
  messages: AgentMessage[];
}> {
  const res = await apiClient.post('/autonomous-pm/change-requests', payload, getAuth(token));
  return res.data;
}

export async function listChangeRequests(token: string, projectId?: number): Promise<ChangeRequestRecord[]> {
  const res = await apiClient.get<ChangeRequestRecord[]>('/autonomous-pm/change-requests', {
    ...getAuth(token),
    params: projectId ? { project_id: projectId } : {},
  });
  return res.data;
}

export async function decideChangeRequest(
  token: string,
  crId: number,
  payload: { decision: 'approved' | 'rejected'; selected_option?: string; notes?: string }
) {
  const res = await apiClient.post(`/autonomous-pm/change-requests/${crId}/decide`, payload, getAuth(token));
  return res.data;
}

export async function searchProjectRAG(token: string, projectId: number, q: string): Promise<RagHit[]> {
  const res = await apiClient.get<{ results: RagHit[] }>('/autonomous-pm/rag/search', {
    ...getAuth(token),
    params: { project_id: projectId, q, top_k: 6 },
  });
  return res.data.results;
}

export async function listIntegrations(token: string, projectId?: number): Promise<ExternalIntegration[]> {
  const res = await apiClient.get<ExternalIntegration[]>('/autonomous-pm/integrations', {
    ...getAuth(token),
    params: projectId ? { project_id: projectId } : {},
  });
  return res.data;
}

export async function upsertIntegration(
  token: string,
  payload: {
    project_id: number;
    provider: 'jira' | 'asana' | 'trello';
    base_url: string;
    project_key: string;
    api_token_env?: string | null;
    is_enabled: boolean;
    dry_run_mode: boolean;
  }
): Promise<ExternalIntegration> {
  const res = await apiClient.post<ExternalIntegration>('/autonomous-pm/integrations', payload, getAuth(token));
  return res.data;
}
