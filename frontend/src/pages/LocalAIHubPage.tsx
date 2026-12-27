import { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Cpu,
  Download,
  HardDrive,
  RefreshCw,
  Server,
  ShieldCheck,
  Trash2,
  AlertTriangle,
} from 'lucide-react';
import { useAuthStore } from '../store/auth';
import { getPageAccess, getRoleLabel } from '../utils/roleAccess';
import {
  deleteLocalModel,
  getLocalAgents,
  getLocalAIStatus,
  getLocalProviders,
  getRolePack,
  LLMProviderConfig,
  LocalAgentProfile,
  LocalAIStatusResponse,
  RolePackSummary,
  streamSSEPost,
  syncLocalModels,
  testLocalProvider,
  updateLocalAgent,
  upsertLocalProvider,
} from '../api/localAi';

export default function LocalAIHubPage() {
  const token = useAuthStore((s) => s.token)!;
  const user = useAuthStore((s) => s.user);
  const role = user?.role || 'viewer';
  const access = getPageAccess('local_ai', role);

  const [selectedRole, setSelectedRole] = useState<string>(role === 'admin' ? 'admin' : role);
  const [status, setStatus] = useState<LocalAIStatusResponse | null>(null);
  const [providers, setProviders] = useState<LLMProviderConfig[]>([]);
  const [pack, setPack] = useState<RolePackSummary | null>(null);
  const [agents, setAgents] = useState<LocalAgentProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);

  const [pullingModel, setPullingModel] = useState<string | null>(null);
  const [pullProgress, setPullProgress] = useState<number>(0);
  const [pullMessage, setPullMessage] = useState<string>('');
  const [notice, setNotice] = useState<{ type: 'success' | 'error' | 'info' | 'warning'; text: string } | null>(null);

  const [customProviderName, setCustomProviderName] = useState('lmstudio-local');
  const [customProviderType, setCustomProviderType] = useState<'ollama' | 'openai_compatible'>('openai_compatible');
  const [customProviderUrl, setCustomProviderUrl] = useState('http://127.0.0.1:1234/v1');
  const [customApiKeyEnv, setCustomApiKeyEnv] = useState('');

  const loadAll = async (roleToLoad = selectedRole) => {
    setLoading(true);
    try {
      const [st, provs, pk, ags] = await Promise.all([
        getLocalAIStatus(token),
        getLocalProviders(token),
        getRolePack(token, roleToLoad),
        getLocalAgents(token),
      ]);
      setStatus(st);
      setProviders(provs);
      setPack(pk);
      setAgents(ags);
    } catch (err) {
      console.error(err);
      setNotice({ type: 'error', text: 'Không thể tải trạng thái Local AI. Hãy kiểm tra ai-service đang chạy.' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll(selectedRole);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, selectedRole]);

  const handleSync = async () => {
    setSyncing(true);
    try {
      await syncLocalModels(token);
      await loadAll(selectedRole);
      setNotice({ type: 'success', text: 'Đã đồng bộ danh sách model thực tế từ Ollama / OpenAI-compatible provider.' });
    } catch {
      setNotice({ type: 'error', text: 'Không thể đồng bộ model từ provider.' });
    } finally {
      setSyncing(false);
    }
  };

  const handleInstallRolePack = async () => {
    if (!pack || pullingModel) return;
    setPullingModel(`pack:${pack.role}`);
    setPullProgress(0);
    setPullMessage(`Bắt đầu tải gói Local AI cho vai trò ${pack.role}...`);
    try {
      await streamSSEPost(`/local-ai/packs/${pack.role}/install`, token, {}, (_ev, data) => {
        if (data.status === 'error') {
          setNotice({ type: 'error', text: `Lỗi tải model ${data.model || ''}: ${data.message}` });
        } else if (data.status === 'complete') {
          setPullProgress(100);
          setPullMessage(data.message || 'Hoàn tất cài đặt gói model cho vai trò.');
          setNotice({ type: 'success', text: 'Cài đặt gói Local AI hoàn tất!' });
        } else if (data.status === 'model_start') {
          setPullMessage(`Đang tải (${data.index}/${data.total}): ${data.model}`);
        } else {
          setPullProgress(Number(data.progress || 0));
          setPullMessage(`${data.model || ''} — ${data.status || 'downloading'} (${data.progress || 0}%)`);
        }
      });
      await loadAll(selectedRole);
    } catch (err: any) {
      setNotice({ type: 'error', text: err?.message || 'Không thể kết nối Ollama để tải model.' });
    } finally {
      setPullingModel(null);
    }
  };

  const handlePullSingleModel = async (modelName: string) => {
    if (pullingModel) return;
    setPullingModel(modelName);
    setPullProgress(0);
    setPullMessage(`Đang kéo ${modelName}...`);
    try {
      await streamSSEPost('/local-ai/models/pull', token, { model_name: modelName }, (_ev, data) => {
        if (data.status === 'error') {
          setNotice({ type: 'error', text: `Lỗi tải ${modelName}: ${data.message}` });
        } else if (data.status === 'done') {
          setPullProgress(100);
          setPullMessage(`Đã cài xong ${modelName}`);
          setNotice({ type: 'success', text: `Model ${modelName} đã sẵn sàng trên máy!` });
        } else {
          setPullProgress(Number(data.progress || 0));
          setPullMessage(`${modelName}: ${data.status} (${data.progress || 0}%)`);
        }
      });
      await loadAll(selectedRole);
    } catch (err: any) {
      setNotice({ type: 'error', text: err?.message || `Không thể tải ${modelName}` });
    } finally {
      setPullingModel(null);
    }
  };

  const handleDeleteModel = async (modelName: string) => {
    try {
      await deleteLocalModel(token, modelName);
      setNotice({ type: 'info', text: `Đã gỡ model ${modelName} khỏi cấu hình local.` });
      await loadAll(selectedRole);
    } catch {
      setNotice({ type: 'error', text: `Không thể gỡ model ${modelName}.` });
    }
  };

  const handleUpdateAgentModel = async (agentType: string, modelName: string, providerId?: number) => {
    try {
      await updateLocalAgent(token, agentType, {
        model_name: modelName,
        ...(providerId ? { provider_id: providerId } : {}),
      });
      setNotice({ type: 'success', text: `Đã cập nhật cấu hình cho agent ${agentType}.` });
      await loadAll(selectedRole);
    } catch {
      setNotice({ type: 'error', text: `Không thể cập nhật agent ${agentType}.` });
    }
  };

  const handleSaveProvider = async () => {
    try {
      await upsertLocalProvider(token, {
        name: customProviderName.trim(),
        provider_type: customProviderType,
        base_url: customProviderUrl.trim(),
        api_key_env: customApiKeyEnv.trim() || null,
        is_default: false,
        is_enabled: true,
        timeout_seconds: 120,
      });
      setNotice({ type: 'success', text: `Đã lưu provider '${customProviderName}'.` });
      await loadAll(selectedRole);
    } catch {
      setNotice({ type: 'error', text: 'Bạn cần quyền admin/pm hoặc kiểm tra lại thông tin provider.' });
    }
  };

  const handleTestProvider = async (id: number) => {
    try {
      const res = await testLocalProvider(token, id);
      setNotice({
        type: res.online ? 'success' : 'warning',
        text: res.online
          ? `${res.provider} đang online (${res.models.length} model khả dụng).`
          : `${res.provider} chưa kết nối được: ${res.error || 'offline'}`,
      });
    } catch {
      setNotice({ type: 'error', text: 'Lỗi khi kiểm tra provider.' });
    }
  };

  const ramGb = status?.system_specs.total_ram_gb;
  const diskFreeGb = status?.system_specs.disk_free_gb ?? 0;

  return (
    <div style={{ maxWidth: 1400, margin: '0 auto' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.25rem' }}>
        <div>
          <h2 className="page-title" style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Cpu size={24} color="#60a5fa" />
            Local AI Hub — Gói Model Chọn Lọc Theo Role
          </h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem', margin: '0.3rem 0 0' }}>
            Quản lý Ollama / LM Studio / OpenAI-compatible cục bộ. Mỗi vai trò chỉ cần cài đúng nhóm model phục vụ công việc của mình; agent thiếu model sẽ tự fallback rule-based 100% offline.
          </p>
        </div>

        <button className="btn secondary" onClick={handleSync} disabled={syncing}>
          <RefreshCw size={15} style={{ marginRight: '0.4rem' }} />
          {syncing ? 'Đang đồng bộ...' : 'Đồng bộ Model từ Runtime'}
        </button>
      </div>

      {notice && (
        <div
          className="card"
          style={{
            marginBottom: '1rem',
            padding: '0.75rem 1rem',
            borderLeft: `4px solid ${
              notice.type === 'success' ? '#22c55e' : notice.type === 'error' ? '#ef4444' : notice.type === 'warning' ? '#eab308' : '#3b82f6'
            }`,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <span style={{ fontSize: '0.88rem' }}>{notice.text}</span>
          <button className="btn secondary" style={{ fontSize: '0.72rem', padding: '0.15rem 0.45rem' }} onClick={() => setNotice(null)}>
            ✕
          </button>
        </div>
      )}

      {/* System Specs & Runtime Status */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem', marginBottom: '1.25rem' }}>
        <div className="card" style={{ margin: 0, padding: '1rem' }}>
          <div style={{ color: 'var(--muted)', fontSize: '0.78rem' }}>Tài nguyên máy hiện tại</div>
          <div style={{ fontSize: '1.05rem', fontWeight: 700, marginTop: '0.3rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <HardDrive size={16} color="#38bdf8" />
            {ramGb ? `${ramGb} GB RAM` : 'N/A RAM'} • {diskFreeGb} GB trống
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.2rem' }}>
            {status?.system_specs.os} • {status?.system_specs.cpu_count} CPU cores
          </div>
        </div>

        <div className="card" style={{ margin: 0, padding: '1rem' }}>
          <div style={{ color: 'var(--muted)', fontSize: '0.78rem' }}>Chế độ vận hành AI</div>
          <div style={{ fontSize: '1.05rem', fontWeight: 700, marginTop: '0.3rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
            <ShieldCheck size={16} color={status?.ai_use_mock ? '#fbbf24' : '#34d399'} />
            {status?.ai_use_mock ? 'Offline Mock Mode (AI_USE_MOCK=true)' : 'Local/Hybrid LLM Active'}
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.2rem' }}>
            Fallback an toàn: {status?.ai_fallback_to_mock ? 'Bật' : 'Tắt'}
          </div>
        </div>

        <div className="card" style={{ margin: 0, padding: '1rem' }}>
          <div style={{ color: 'var(--muted)', fontSize: '0.78rem' }}>Vai trò của bạn</div>
          <div style={{ fontSize: '1.05rem', fontWeight: 700, marginTop: '0.3rem' }}>
            {getRoleLabel(role)} ({role})
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.2rem' }}>
            {role === 'viewer' ? 'Chỉ đọc — không cần cài model (0 GB)' : `Cần tối đa ${pack?.total_required_disk_gb ?? 0} GB cho gói ${selectedRole}`}
          </div>
        </div>
      </div>

      {/* Role Pack Selector & Install Card */}
      <div className="card" style={{ padding: '1.25rem', marginBottom: '1.25rem', borderTop: '3px solid #3b82f6' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1rem' }}>
          <div>
            <h3 style={{ margin: 0, fontSize: '1.05rem' }}>📦 Gói AI Agent Theo Vai Trò</h3>
            <p style={{ margin: '0.2rem 0 0', fontSize: '0.8rem', color: 'var(--muted)' }}>
              Nhiều agent dùng chung 1 base model để tiết kiệm RAM & ổ cứng.
            </p>
          </div>

          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            {['pm', 'developer', 'admin', 'viewer'].map((r) => (
              <button
                key={r}
                className={`btn ${selectedRole === r ? 'primary' : 'secondary'}`}
                style={{ fontSize: '0.8rem', padding: '0.3rem 0.7rem', textTransform: 'uppercase' }}
                onClick={() => setSelectedRole(r)}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        {loading || !pack ? (
          <div style={{ color: 'var(--muted)', fontSize: '0.88rem' }}>Đang tải thông tin gói role...</div>
        ) : !pack.requires_local_models ? (
          <div style={{ padding: '1rem', borderRadius: 8, background: '#1e293b', border: '1px solid #334155', fontSize: '0.88rem' }}>
            <CheckCircle2 size={16} color="#34d399" style={{ verticalAlign: 'middle', marginRight: '0.4rem' }} />
            Vai trò <strong>viewer</strong> chỉ cần xem báo cáo và lịch sử thảo luận — <strong>0 GB</strong> dung lượng Local AI cần cài đặt!
          </div>
        ) : (
          <>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1rem', padding: '0.8rem 1rem', borderRadius: 8, background: '#0f172a', border: '1px solid #334155' }}>
              <div style={{ fontSize: '0.86rem' }}>
                <strong>Gói {pack.role.toUpperCase()}</strong>: đã cài{' '}
                <strong>
                  {pack.installed_required_models}/{pack.total_required_models}
                </strong>{' '}
                model dùng chung • Tổng dung lượng: <strong>{pack.total_required_disk_gb} GB</strong> • Còn cần tải:{' '}
                <strong>{pack.remaining_download_gb} GB</strong> • RAM khuyến nghị: <strong>{pack.recommended_ram_gb} GB</strong>
                {ramGb && ramGb < pack.recommended_ram_gb && (
                  <span style={{ color: '#fbbf24', marginLeft: '0.6rem', display: 'inline-flex', alignItems: 'center', gap: '0.25rem' }}>
                    <AlertTriangle size={13} /> Máy ít RAM, nên chọn model fallback 1B/3B
                  </span>
                )}
              </div>

              {access.canEdit && (
                <button
                  className="btn primary"
                  disabled={!!pullingModel || pack.all_required_ready}
                  onClick={handleInstallRolePack}
                >
                  <Download size={15} style={{ marginRight: '0.4rem' }} />
                  {pack.all_required_ready ? 'Đã sẵn sàng 100%' : `Cài đặt gói ${pack.role.toUpperCase()}`}
                </button>
              )}
            </div>

            {pullingModel && (
              <div style={{ marginBottom: '1rem', padding: '0.75rem 1rem', borderRadius: 8, background: '#1e293b', border: '1px solid #3b82f6' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', marginBottom: '0.35rem' }}>
                  <span>{pullMessage}</span>
                  <strong>{pullProgress}%</strong>
                </div>
                <div style={{ height: 8, borderRadius: 99, background: '#0f172a', overflow: 'hidden' }}>
                  <div style={{ width: `${Math.min(100, pullProgress)}%`, height: '100%', background: 'linear-gradient(90deg, #3b82f6, #8b5cf6)' }} />
                </div>
              </div>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(290px, 1fr))', gap: '0.85rem' }}>
              {pack.unique_models.map((m) => (
                <div
                  key={m.model_name}
                  style={{
                    padding: '0.9rem',
                    borderRadius: 8,
                    background: '#1e293b',
                    border: `1px solid ${m.is_installed ? '#22c55e66' : '#334155'}`,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                    <strong style={{ fontSize: '0.92rem' }}>{m.model_name}</strong>
                    <span
                      style={{
                        fontSize: '0.7rem',
                        fontWeight: 700,
                        padding: '0.12rem 0.5rem',
                        borderRadius: 12,
                        background: m.is_installed ? '#22c55e22' : '#64748b22',
                        color: m.is_installed ? '#4ade80' : '#cbd5e1',
                      }}
                    >
                      {m.is_installed ? 'ĐÃ CÀI' : m.is_required ? 'CẦN CÀI' : 'TÙY CHỌN'}
                    </span>
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginBottom: '0.5rem' }}>
                    {m.disk_size_gb} GB • RAM ≥ {m.recommended_ram_gb} GB
                  </div>
                  <div style={{ fontSize: '0.75rem', color: '#cbd5e1', marginBottom: '0.65rem' }}>
                    Dùng chung cho: {m.shared_by_agents.join(', ')}
                  </div>
                  {access.canEdit && (
                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                      {!m.is_installed ? (
                        <button className="btn primary" style={{ fontSize: '0.76rem', padding: '0.28rem 0.65rem' }} disabled={!!pullingModel} onClick={() => handlePullSingleModel(m.model_name)}>
                          <Download size={13} style={{ marginRight: '0.3rem' }} /> Tải về
                        </button>
                      ) : (
                        <button className="btn secondary" style={{ fontSize: '0.76rem', padding: '0.28rem 0.65rem' }} onClick={() => handleDeleteModel(m.model_name)}>
                          <Trash2 size={13} style={{ marginRight: '0.3rem' }} /> Gỡ model
                        </button>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </>
        )}
      </div>

      {/* Providers Configuration */}
      <div className="card" style={{ padding: '1.25rem', marginBottom: '1.25rem' }}>
        <h3 style={{ margin: '0 0 0.85rem', fontSize: '1.05rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
          <Server size={18} color="#a78bfa" />
          Inference Providers (Ollama & OpenAI-Compatible)
        </h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: '0.75rem', marginBottom: '1rem' }}>
          {providers.map((p) => {
            const live = status?.providers.find((x) => x.id === p.id);
            return (
              <div key={p.id} style={{ padding: '0.8rem', borderRadius: 8, background: '#0f172a', border: '1px solid #334155' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong style={{ fontSize: '0.88rem' }}>{p.name}</strong>
                  <span style={{ fontSize: '0.68rem', fontWeight: 700, color: live?.online ? '#4ade80' : '#f87171' }}>
                    {live?.online ? 'ONLINE' : 'OFFLINE'}
                  </span>
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--muted)', margin: '0.2rem 0' }}>{p.provider_type} • {p.base_url}</div>
                {p.api_key_env && <div style={{ fontSize: '0.72rem', color: '#94a3b8' }}>Key env: <code>{p.api_key_env}</code></div>}
                <button className="btn secondary" style={{ fontSize: '0.72rem', padding: '0.2rem 0.55rem', marginTop: '0.45rem' }} onClick={() => handleTestProvider(p.id)}>
                  Kiểm tra kết nối
                </button>
              </div>
            );
          })}
        </div>

        {(role === 'admin' || role === 'pm') && (
          <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap', alignItems: 'flex-end', paddingTop: '0.75rem', borderTop: '1px solid #334155' }}>
            <div>
              <label className="label" style={{ fontSize: '0.74rem' }}>Tên</label>
              <input className="input" style={{ width: 150 }} value={customProviderName} onChange={(e) => setCustomProviderName(e.target.value)} />
            </div>
            <div>
              <label className="label" style={{ fontSize: '0.74rem' }}>Loại</label>
              <select className="input" style={{ width: 165 }} value={customProviderType} onChange={(e) => setCustomProviderType(e.target.value as 'ollama' | 'openai_compatible')}>
                <option value="ollama">ollama</option>
                <option value="openai_compatible">openai_compatible</option>
              </select>
            </div>
            <div style={{ flex: 1, minWidth: 220 }}>
              <label className="label" style={{ fontSize: '0.74rem' }}>Base URL (LM Studio / vLLM / Ollama)</label>
              <input className="input" value={customProviderUrl} onChange={(e) => setCustomProviderUrl(e.target.value)} />
            </div>
            <div>
              <label className="label" style={{ fontSize: '0.74rem' }}>API Key Env (tùy chọn)</label>
              <input className="input" style={{ width: 160 }} placeholder="OPENAI_API_KEY" value={customApiKeyEnv} onChange={(e) => setCustomApiKeyEnv(e.target.value)} />
            </div>
            <button className="btn primary" onClick={handleSaveProvider}>Lưu Provider</button>
          </div>
        )}
      </div>

      {/* Per-Agent Model Mapping Table */}
      <div className="card" style={{ padding: '1.25rem', overflowX: 'auto' }}>
        <h3 style={{ margin: '0 0 0.85rem', fontSize: '1.05rem' }}>🤖 Cấu hình Model cho từng AI Agent (12 Agents)</h3>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.84rem' }}>
          <thead>
            <tr style={{ textAlign: 'left', borderBottom: '1px solid #334155', color: 'var(--muted)' }}>
              <th style={{ padding: '0.55rem' }}>Agent</th>
              <th style={{ padding: '0.55rem' }}>Provider</th>
              <th style={{ padding: '0.55rem' }}>Model chính</th>
              <th style={{ padding: '0.55rem' }}>Fallback nhẹ</th>
              <th style={{ padding: '0.55rem' }}>Trạng thái</th>
              <th style={{ padding: '0.55rem' }}>Thao tác</th>
            </tr>
          </thead>
          <tbody>
            {agents.map((ag) => (
              <tr key={ag.agent_type} style={{ borderBottom: '1px solid #1e293b' }}>
                <td style={{ padding: '0.55rem' }}>
                  <strong>{ag.agent_name}</strong>
                  <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>{ag.agent_type}</div>
                </td>
                <td style={{ padding: '0.55rem' }}>
                  {access.canEdit ? (
                    <select
                      className="input"
                      style={{ fontSize: '0.78rem', padding: '0.2rem 0.4rem' }}
                      value={ag.provider_id || ''}
                      onChange={(e) => handleUpdateAgentModel(ag.agent_type, ag.model_name, Number(e.target.value))}
                    >
                      {providers.map((p) => (
                        <option key={p.id} value={p.id}>{p.name}</option>
                      ))}
                    </select>
                  ) : (
                    ag.provider_name || 'mock'
                  )}
                </td>
                <td style={{ padding: '0.55rem' }}>
                  <code>{ag.model_name}</code>
                </td>
                <td style={{ padding: '0.55rem' }}>
                  {ag.fallback_model_name ? (
                    <button
                      className="btn secondary"
                      style={{ fontSize: '0.72rem', padding: '0.15rem 0.45rem' }}
                      disabled={!access.canEdit}
                      onClick={() => handleUpdateAgentModel(ag.agent_type, ag.fallback_model_name!, ag.provider_id || undefined)}
                    >
                      Dùng {ag.fallback_model_name}
                    </button>
                  ) : (
                    '—'
                  )}
                </td>
                <td style={{ padding: '0.55rem' }}>
                  <span style={{ color: ag.is_installed ? '#4ade80' : '#fbbf24', fontWeight: 600, fontSize: '0.76rem' }}>
                    {ag.is_installed ? 'Sẵn sàng (Local)' : 'Fallback Mock'}
                  </span>
                </td>
                <td style={{ padding: '0.55rem' }}>
                  {access.canEdit && !ag.is_installed && (
                    <button className="btn secondary" style={{ fontSize: '0.72rem', padding: '0.2rem 0.5rem' }} disabled={!!pullingModel} onClick={() => handlePullSingleModel(ag.model_name)}>
                      Tải lẻ
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
