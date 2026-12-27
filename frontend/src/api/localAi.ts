import { apiClient, API_BASE_URL } from './client';

export interface ProviderStatus {
  id: number;
  provider: string;
  provider_type: 'ollama' | 'openai_compatible' | 'mock';
  base_url?: string;
  online: boolean;
  is_default: boolean;
  is_enabled: boolean;
  models: string[];
  error?: string;
}

export interface SystemSpecs {
  os: string;
  os_release: string;
  cpu_count: number;
  total_ram_gb: number | null;
  disk_total_gb: number;
  disk_free_gb: number;
}

export interface LocalAIStatusResponse {
  ai_use_mock: boolean;
  ai_fallback_to_mock: boolean;
  default_provider: string;
  system_specs: SystemSpecs;
  providers: ProviderStatus[];
  user_role: string;
}

export interface LLMProviderConfig {
  id: number;
  name: string;
  provider_type: 'ollama' | 'openai_compatible' | 'mock';
  base_url: string;
  api_key_env?: string | null;
  is_default: boolean;
  is_enabled: boolean;
  timeout_seconds: number;
  updated_at: string;
}

export interface LocalAgentProfile {
  id: number;
  agent_type: string;
  agent_name: string;
  description: string;
  provider_id?: number | null;
  provider_name?: string | null;
  provider_type?: string | null;
  model_name: string;
  fallback_model_name?: string | null;
  recommended_ram_gb: number;
  disk_size_gb: number;
  is_installed: boolean;
  install_status: 'not_installed' | 'downloading' | 'ready' | 'error';
  download_progress: number;
  last_checked_at?: string | null;
  temperature: number;
  keep_alive: string;
}

export interface RolePackAgentItem {
  agent_type: string;
  agent_name: string;
  is_required: boolean;
  priority_order: number;
  rationale: string;
  model_name: string;
  fallback_model_name?: string | null;
  provider_name?: string | null;
  recommended_ram_gb: number;
  disk_size_gb: number;
  is_installed: boolean;
  install_status: string;
  download_progress: number;
}

export interface RolePackUniqueModel {
  model_name: string;
  disk_size_gb: number;
  recommended_ram_gb: number;
  is_installed: boolean;
  is_required: boolean;
  shared_by_agents: string[];
}

export interface RolePackSummary {
  role: string;
  requires_local_models: boolean;
  agents: RolePackAgentItem[];
  unique_models: RolePackUniqueModel[];
  total_required_models: number;
  installed_required_models: number;
  total_required_disk_gb: number;
  remaining_download_gb: number;
  recommended_ram_gb: number;
  all_required_ready: boolean;
}

export interface AgentMessage {
  id: number;
  correlation_id: string;
  deliberation_id?: number | null;
  project_id?: number | null;
  round_number: number;
  sender_agent: string;
  receiver_agent: string;
  message_type: 'proposal' | 'critique' | 'question' | 'answer' | 'handoff' | 'consensus' | 'error';
  content_json: string;
  execution_mode: string;
  model_used: string;
  latency_ms: number;
  created_at: string;
}

export interface PipelineStepResult {
  step: number;
  agent_type: string;
  execution_mode: string;
  model_used: string;
  latency_ms: number;
  summary: string;
  output: Record<string, unknown>;
}

export interface PipelineRunResponse {
  correlation_id: string;
  project_id: number;
  steps_executed: PipelineStepResult[];
  messages: AgentMessage[];
  status: string;
}

const getAuth = (token: string) => ({
  headers: { Authorization: `Bearer ${token}` },
});

export async function getLocalAIStatus(token: string): Promise<LocalAIStatusResponse> {
  const res = await apiClient.get<LocalAIStatusResponse>('/local-ai/status', getAuth(token));
  return res.data;
}

export async function getLocalProviders(token: string): Promise<LLMProviderConfig[]> {
  const res = await apiClient.get<LLMProviderConfig[]>('/local-ai/providers', getAuth(token));
  return res.data;
}

export async function upsertLocalProvider(
  token: string,
  payload: {
    name: string;
    provider_type: 'ollama' | 'openai_compatible' | 'mock';
    base_url: string;
    api_key_env?: string | null;
    is_default: boolean;
    is_enabled: boolean;
    timeout_seconds: number;
  }
): Promise<LLMProviderConfig> {
  const res = await apiClient.post<LLMProviderConfig>('/local-ai/providers', payload, getAuth(token));
  return res.data;
}

export async function testLocalProvider(token: string, providerId: number): Promise<ProviderStatus> {
  const res = await apiClient.post<ProviderStatus>(`/local-ai/providers/${providerId}/test`, {}, getAuth(token));
  return res.data;
}

export async function syncLocalModels(token: string): Promise<{ status: string; agents: LocalAgentProfile[] }> {
  const res = await apiClient.post('/local-ai/sync', {}, getAuth(token));
  return res.data;
}

export async function getMyRolePack(token: string): Promise<RolePackSummary> {
  const res = await apiClient.get<RolePackSummary>('/local-ai/packs/me', getAuth(token));
  return res.data;
}

export async function getRolePack(token: string, roleName: string): Promise<RolePackSummary> {
  const res = await apiClient.get<RolePackSummary>(`/local-ai/packs/${roleName}`, getAuth(token));
  return res.data;
}

export async function getLocalAgents(token: string): Promise<LocalAgentProfile[]> {
  const res = await apiClient.get<LocalAgentProfile[]>('/local-ai/agents', getAuth(token));
  return res.data;
}

export async function updateLocalAgent(
  token: string,
  agentType: string,
  payload: {
    provider_id?: number;
    model_name?: string;
    fallback_model_name?: string;
    temperature?: number;
    keep_alive?: string;
    is_installed?: boolean;
  }
): Promise<LocalAgentProfile> {
  const res = await apiClient.patch<LocalAgentProfile>(`/local-ai/agents/${agentType}`, payload, getAuth(token));
  return res.data;
}

export async function deleteLocalModel(token: string, modelName: string): Promise<void> {
  await apiClient.delete(`/local-ai/models/${encodeURIComponent(modelName)}`, getAuth(token));
}

export async function streamSSEPost(
  path: string,
  token: string,
  body: Record<string, unknown>,
  onEvent: (eventName: string, data: any) => void
): Promise<void> {
  const baseUrl = apiClient.defaults.baseURL || API_BASE_URL;
  const resp = await fetch(`${baseUrl}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(body),
  });
  if (!resp.ok || !resp.body) {
    throw new Error(`HTTP ${resp.status}: Không thể mở luồng SSE.`);
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split('\n\n');
    buffer = blocks.pop() || '';

    for (const block of blocks) {
      let eventName = 'message';
      let dataStr = '';
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith('data:')) {
          dataStr += line.slice(5).trim();
        }
      }
      if (!dataStr) continue;
      try {
        onEvent(eventName, JSON.parse(dataStr));
      } catch {
        // Ignore malformed SSE fragment
      }
    }
  }
}

export async function runA2APipeline(
  token: string,
  payload: { user_story: string; project_id: number; steps?: string[]; task_ids?: number[] }
): Promise<PipelineRunResponse> {
  const res = await apiClient.post<PipelineRunResponse>('/ai/pipeline/run', payload, {
    ...getAuth(token),
    timeout: 180000,
  });
  return res.data;
}

export async function getConversationMessages(token: string, correlationId: string): Promise<AgentMessage[]> {
  const res = await apiClient.get<AgentMessage[]>(`/ai/conversations/${correlationId}`, getAuth(token));
  return res.data;
}
