import { useEffect, useState } from 'react';
import {
  Bell,
  Bot,
  CheckCircle2,
  FileDiff,
  Link2,
  Play,
  RotateCcw,
  Search,
  ShieldAlert,
  UserCheck,
  XCircle,
} from 'lucide-react';
import { executeAgentAction, getProjects, Project, rollbackAgentAction } from '../api/client';
import {
  ChangeRequestRecord,
  decideChangeRequest,
  DelayMonitorResponse,
  ExternalIntegration,
  listChangeRequests,
  listIntegrations,
  RagHit,
  runDelayMonitor,
  searchProjectRAG,
  submitChangeRequest,
  upsertIntegration,
} from '../api/autonomousPm';
import AgentConversationView from '../components/AgentConversationView';
import { useAuthStore } from '../store/auth';

export default function AutonomousPMPage() {
  const token = useAuthStore((s) => s.token)!;
  const user = useAuthStore((s) => s.user);
  const canDecide = user?.role === 'admin' || user?.role === 'pm';

  const [tab, setTab] = useState<'monitor' | 'change_request' | 'integrations'>('monitor');
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState<number>(1);
  const [notice, setNotice] = useState<{ type: 'success' | 'error' | 'info'; text: string } | null>(null);

  // Tab 1: Delay Monitor
  const [scanning, setScanning] = useState(false);
  const [monitorResult, setMonitorResult] = useState<DelayMonitorResponse | null>(null);
  const [actionStates, setActionStates] = useState<Record<number, string>>({});

  // Tab 2: Change Request
  const [crTitle, setCrTitle] = useState('Bổ sung thanh toán QR VietQR realtime');
  const [crDesc, setCrDesc] = useState(
    'Khách hàng yêu cầu tích hợp thêm VietQR và webhook xác nhận tự động ngay trong Sprint hiện tại.'
  );
  const [crHours, setCrHours] = useState(24);
  const [crBudget, setCrBudget] = useState(800);
  const [evaluatingCr, setEvaluatingCr] = useState(false);
  const [crEvalResult, setCrEvalResult] = useState<any | null>(null);
  const [changeRequests, setChangeRequests] = useState<ChangeRequestRecord[]>([]);

  // Tab 3: RAG & External Integrations
  const [ragQuery, setRagQuery] = useState('thanh toán bảo mật rủi ro');
  const [ragResults, setRagResults] = useState<RagHit[]>([]);
  const [integrations, setIntegrations] = useState<ExternalIntegration[]>([]);
  const [intProvider, setIntProvider] = useState<'jira' | 'asana' | 'trello'>('jira');
  const [intUrl, setIntUrl] = useState('https://company.atlassian.net');
  const [intKey, setIntKey] = useState('AIPM');
  const [intTokenEnv, setIntTokenEnv] = useState('JIRA_API_TOKEN');
  const [intDryRun, setIntDryRun] = useState(true);

  useEffect(() => {
    getProjects(token)
      .then((list) => {
        setProjects(list);
        if (list.length > 0) setProjectId(list[0].id);
      })
      .catch(() => {});
  }, [token]);

  useEffect(() => {
    if (!projectId) return;
    listChangeRequests(token, projectId).then(setChangeRequests).catch(() => {});
    listIntegrations(token, projectId).then(setIntegrations).catch(() => {});
  }, [token, projectId]);

  const handleRunMonitor = async () => {
    setScanning(true);
    try {
      const res = await runDelayMonitor(token, {
        project_id: projectId,
        auto_notify: true,
        delay_threshold: 0.4,
      });
      setMonitorResult(res);
      const states: Record<number, string> = {};
      res.reassignment_proposals.forEach((p) => {
        states[p.action_record_id] = p.status;
      });
      setActionStates(states);
      setNotice({
        type: 'success',
        text: `Đã quét ${res.total_open_tasks_scanned} task mở, gửi ${res.notifications_sent.length} cảnh báo và tạo ${res.reassignment_proposals.length} đề xuất chuyển giao.`,
      });
    } catch {
      setNotice({ type: 'error', text: 'Không thể chạy Autonomous Delay Monitor.' });
    } finally {
      setScanning(false);
    }
  };

  const handleApproveReassign = async (actionId: number) => {
    try {
      await executeAgentAction(token, actionId, `Duyệt bởi ${user?.full_name || user?.username}`);
      setActionStates((prev) => ({ ...prev, [actionId]: 'executed' }));
      setNotice({ type: 'success', text: `Đã thực thi chuyển giao công việc (Action #${actionId}). Có thể Rollback bất cứ lúc nào.` });
    } catch {
      setNotice({ type: 'error', text: `Lỗi thực thi Action #${actionId}.` });
    }
  };

  const handleRollbackReassign = async (actionId: number) => {
    try {
      await rollbackAgentAction(token, actionId);
      setActionStates((prev) => ({ ...prev, [actionId]: 'rolled_back' }));
      setNotice({ type: 'info', text: `Đã hoàn tác chuyển giao (Rollback Action #${actionId}).` });
    } catch {
      setNotice({ type: 'error', text: `Không thể rollback Action #${actionId}.` });
    }
  };

  const handleSubmitCR = async () => {
    if (!crTitle.trim()) return;
    setEvaluatingCr(true);
    try {
      const res = await submitChangeRequest(token, {
        project_id: projectId,
        title: crTitle,
        description: crDesc,
        estimated_hours: crHours,
        requested_budget_delta: crBudget,
      });
      setCrEvalResult(res);
      setNotice({
        type: 'success',
        text: `Đã đánh giá tác động Change Request (ML + RAG + LLM) — Chế độ ${res.change_request.governance_mode}.`,
      });
      listChangeRequests(token, projectId).then(setChangeRequests).catch(() => {});
    } catch {
      setNotice({ type: 'error', text: 'Không thể đánh giá Change Request.' });
    } finally {
      setEvaluatingCr(false);
    }
  };

  const handleDecideCR = async (crId: number, decision: 'approved' | 'rejected', optionId?: string) => {
    try {
      await decideChangeRequest(token, crId, {
        decision,
        selected_option: optionId,
        notes: `Quyết định bởi ${user?.full_name || user?.username}`,
      });
      setNotice({
        type: decision === 'approved' ? 'success' : 'info',
        text: `Change Request #${crId} đã chuyển sang trạng thái '${decision}'.`,
      });
      listChangeRequests(token, projectId).then(setChangeRequests).catch(() => {});
    } catch {
      setNotice({ type: 'error', text: 'Chỉ PM / Admin mới có quyền phê duyệt Change Request.' });
    }
  };

  const handleSearchRAG = async () => {
    try {
      const hits = await searchProjectRAG(token, projectId, ragQuery);
      setRagResults(hits);
    } catch {
      setNotice({ type: 'error', text: 'Lỗi truy vấn RAG nội bộ.' });
    }
  };

  const handleSaveIntegration = async () => {
    try {
      await upsertIntegration(token, {
        project_id: projectId,
        provider: intProvider,
        base_url: intUrl,
        project_key: intKey,
        api_token_env: intTokenEnv || null,
        is_enabled: true,
        dry_run_mode: intDryRun,
      });
      setNotice({ type: 'success', text: `Đã lưu kết nối ${intProvider.toUpperCase()} (${intDryRun ? 'Dry-run offline' : 'Live'}).` });
      listIntegrations(token, projectId).then(setIntegrations).catch(() => {});
    } catch {
      setNotice({ type: 'error', text: 'Cần quyền PM / Admin để cấu hình tích hợp.' });
    }
  };

  return (
    <div style={{ maxWidth: 1400, margin: '0 auto' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.25rem' }}>
        <div>
          <h2 className="page-title" style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Bot size={24} color="#a78bfa" />
            Autonomous PM Agent (Action Chains • RAG • ML • LLM)
          </h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem', margin: '0.3rem 0 0' }}>
            Không chỉ báo cáo — AI tự động quét trễ hạn, gửi thông báo (HOOL), đề xuất tái phân công nguồn lực (HOTL/HITL + Rollback) và đánh giá tác động Change Request.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <label className="label" style={{ margin: 0 }}>Dự án:</label>
          <select
            className="input"
            style={{ minWidth: 220 }}
            value={projectId}
            onChange={(e) => setProjectId(Number(e.target.value))}
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
        </div>
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1rem', flexWrap: 'wrap' }}>
        <button className={`btn ${tab === 'monitor' ? 'primary' : 'secondary'}`} onClick={() => setTab('monitor')}>
          <ShieldAlert size={15} style={{ marginRight: '0.35rem' }} />
          Giám sát Trễ hạn & Tái phân công
        </button>
        <button className={`btn ${tab === 'change_request' ? 'primary' : 'secondary'}`} onClick={() => setTab('change_request')}>
          <FileDiff size={15} style={{ marginRight: '0.35rem' }} />
          Đánh giá Change Request ({changeRequests.length})
        </button>
        <button className={`btn ${tab === 'integrations' ? 'primary' : 'secondary'}`} onClick={() => setTab('integrations')}>
          <Link2 size={15} style={{ marginRight: '0.35rem' }} />
          RAG & Tích hợp Jira/Asana/Trello
        </button>
      </div>

      {notice && (
        <div
          className="card"
          style={{
            marginBottom: '1rem',
            padding: '0.75rem 1rem',
            borderLeft: `4px solid ${notice.type === 'success' ? '#22c55e' : notice.type === 'error' ? '#ef4444' : '#3b82f6'}`,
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

      {/* TAB 1: DELAY MONITOR ACTION CHAIN */}
      {tab === 'monitor' && (
        <div>
          <div className="card" style={{ padding: '1.25rem', marginBottom: '1.25rem', borderTop: '3px solid #8b5cf6' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
              <div>
                <h3 style={{ margin: 0, fontSize: '1.05rem' }}>Chuỗi hành động tự trị: Risk Analyzer → Notification → Resource Allocator</h3>
                <p style={{ margin: '0.25rem 0 0', fontSize: '0.82rem', color: 'var(--muted)' }}>
                  ML tính xác suất trễ hạn → RAG trích xuất ngữ cảnh cản trở → HOOL gửi thông báo ngay → HOTL/HITL đề xuất chuyển task cho dev rảnh nhất.
                </p>
              </div>
              <button className="btn primary" disabled={scanning} onClick={handleRunMonitor}>
                <Play size={15} style={{ marginRight: '0.4rem' }} />
                {scanning ? 'Đang chạy Action Chain...' : 'Quét Rủi ro & Tự động Thực thi'}
              </button>
            </div>
          </div>

          {monitorResult && (
            <>
              <div className="card" style={{ padding: '1rem 1.25rem', marginBottom: '1rem', background: '#0f172a', border: '1px solid #334155' }}>
                <strong style={{ color: '#a78bfa' }}>Tóm tắt điều hành ({monitorResult.execution_mode}):</strong>
                <p style={{ margin: '0.35rem 0 0', fontSize: '0.9rem' }}>{monitorResult.executive_summary}</p>
              </div>

              {/* Notifications sent (HOOL) */}
              <div className="card" style={{ padding: '1.25rem', marginBottom: '1rem' }}>
                <h4 style={{ margin: '0 0 0.75rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                  <Bell size={16} color="#34d399" />
                  Thông báo đã tự động gửi — HOOL ({monitorResult.notifications_sent.length})
                </h4>
                {monitorResult.notifications_sent.length === 0 ? (
                  <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: 0 }}>Không có task nào cần gửi cảnh báo.</p>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                    {monitorResult.notifications_sent.map((n) => (
                      <div key={n.notification_id} style={{ padding: '0.55rem 0.85rem', borderRadius: 6, background: '#1e293b', fontSize: '0.84rem' }}>
                        ✓ Đã gửi thông báo #{n.notification_id} cho User #{n.user_id} — Task #{n.task_id}: <strong>{n.task_title}</strong>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Reassignment Proposals (HOTL / HITL) */}
              <div className="card" style={{ padding: '1.25rem', marginBottom: '1rem' }}>
                <h4 style={{ margin: '0 0 0.75rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                  <UserCheck size={16} color="#60a5fa" />
                  Đề xuất Chuyển giao Nguồn lực ({monitorResult.reassignment_proposals.length})
                </h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                  {monitorResult.reassignment_proposals.map((prop) => {
                    const st = actionStates[prop.action_record_id] || prop.status;
                    return (
                      <div
                        key={prop.action_record_id}
                        style={{
                          padding: '0.9rem 1rem',
                          borderRadius: 8,
                          background: '#1e293b',
                          border: '1px solid #334155',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          flexWrap: 'wrap',
                          gap: '0.75rem',
                        }}
                      >
                        <div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
                            <strong>Task #{prop.task_id}: {prop.task_title}</strong>
                            <span style={{ fontSize: '0.7rem', padding: '0.1rem 0.45rem', borderRadius: 12, background: '#f59e0b22', color: '#fbbf24' }}>
                              Trễ {Math.round(prop.delay_probability * 100)}% • {prop.governance_mode}
                            </span>
                          </div>
                          <div style={{ fontSize: '0.82rem', color: '#cbd5e1' }}>
                            Từ: <strong>{prop.from_user_name}</strong> → Sang: <strong style={{ color: '#34d399' }}>{prop.to_user.full_name}</strong> ({prop.to_user.active_tasks_count} task mở)
                          </div>
                        </div>

                        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                          {st === 'pending' && canDecide && (
                            <button className="btn primary" style={{ fontSize: '0.78rem', padding: '0.32rem 0.75rem' }} onClick={() => handleApproveReassign(prop.action_record_id)}>
                              <CheckCircle2 size={14} style={{ marginRight: '0.3rem' }} /> Phê duyệt chuyển
                            </button>
                          )}
                          {st === 'executed' && canDecide && (
                            <button className="btn secondary" style={{ fontSize: '0.78rem', padding: '0.32rem 0.75rem' }} onClick={() => handleRollbackReassign(prop.action_record_id)}>
                              <RotateCcw size={14} style={{ marginRight: '0.3rem' }} /> Hoàn tác (Rollback)
                            </button>
                          )}
                          <span style={{ fontSize: '0.74rem', color: st === 'executed' ? '#4ade80' : st === 'rolled_back' ? '#fbbf24' : '#94a3b8' }}>
                            {st}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              <AgentConversationView messages={monitorResult.messages} correlationId={monitorResult.correlation_id} title="Nhật ký Action Chain (ML → RAG → LLM)" />
            </>
          )}
        </div>
      )}

      {/* TAB 2: CHANGE REQUEST IMPACT ANALYZER */}
      {tab === 'change_request' && (
        <div>
          <div className="card" style={{ padding: '1.25rem', marginBottom: '1.25rem', borderTop: '3px solid #3b82f6' }}>
            <h3 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>Gửi Yêu cầu Thay đổi (Change Request)</h3>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 180px 180px', gap: '0.75rem', marginBottom: '0.75rem' }}>
              <div>
                <label className="label">Tiêu đề thay đổi</label>
                <input className="input" value={crTitle} onChange={(e) => setCrTitle(e.target.value)} />
              </div>
              <div>
                <label className="label">Giờ ước tính (h)</label>
                <input className="input" type="number" min={1} value={crHours} onChange={(e) => setCrHours(Number(e.target.value))} />
              </div>
              <div>
                <label className="label">Ngân sách phát sinh ($)</label>
                <input className="input" type="number" min={0} value={crBudget} onChange={(e) => setCrBudget(Number(e.target.value))} />
              </div>
            </div>
            <div style={{ marginBottom: '0.85rem' }}>
              <label className="label">Mô tả chi tiết</label>
              <textarea className="input" rows={3} value={crDesc} onChange={(e) => setCrDesc(e.target.value)} />
            </div>
            <button className="btn primary" disabled={evaluatingCr} onClick={handleSubmitCR}>
              {evaluatingCr ? 'Đang phân tích ML + RAG + LLM...' : 'Đánh giá Tác động Ngân sách & Thời gian'}
            </button>
          </div>

          {crEvalResult && (
            <div className="card" style={{ padding: '1.25rem', marginBottom: '1.25rem', background: '#0f172a', border: '1px solid #334155' }}>
              <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
                <div><span style={{ color: 'var(--muted)', fontSize: '0.78rem' }}>Tác động tiến độ:</span> <strong style={{ color: '#fbbf24' }}>+{crEvalResult.change_request.schedule_impact_days} ngày</strong></div>
                <div><span style={{ color: 'var(--muted)', fontSize: '0.78rem' }}>Tác động ngân sách:</span> <strong style={{ color: '#f87171' }}>${crEvalResult.change_request.budget_impact_usd}</strong></div>
                <div><span style={{ color: 'var(--muted)', fontSize: '0.78rem' }}>Xác suất tràn Sprint:</span> <strong>{Math.round(crEvalResult.change_request.ml_delay_probability * 100)}%</strong></div>
                <div><span style={{ color: 'var(--muted)', fontSize: '0.78rem' }}>Chế độ quản trị:</span> <strong style={{ color: '#c084fc' }}>{crEvalResult.change_request.governance_mode}</strong></div>
              </div>
              <p style={{ margin: '0.25rem 0 0.75rem', fontSize: '0.9rem' }}>{crEvalResult.change_request.recommendation}</p>
              {crEvalResult.rag_context?.length > 0 && (
                <div style={{ fontSize: '0.78rem', color: '#94a3b8' }}>
                  <strong>Ngữ cảnh RAG trích dẫn:</strong> {crEvalResult.rag_context.map((r: RagHit) => `${r.entity_type}#${r.entity_id} (${r.title})`).join(' • ')}
                </div>
              )}
              <AgentConversationView messages={crEvalResult.messages} correlationId={crEvalResult.change_request.correlation_id} title="Luồng đánh giá Change Request (RAG → ML → LLM)" />
            </div>
          )}

          <div className="card" style={{ padding: '1.25rem' }}>
            <h4 style={{ margin: '0 0 0.75rem' }}>Danh sách Change Request & Quyết định PM (HITL)</h4>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {changeRequests.map((cr) => (
                <div key={cr.id} style={{ padding: '0.9rem 1rem', borderRadius: 8, background: '#1e293b', border: '1px solid #334155', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
                  <div style={{ maxWidth: 720 }}>
                    <strong>#{cr.id} — {cr.title}</strong>
                    <span style={{ marginLeft: '0.5rem', fontSize: '0.7rem', padding: '0.1rem 0.45rem', borderRadius: 12, background: '#8b5cf622', color: '#c084fc' }}>
                      {cr.governance_mode} • {cr.status}
                    </span>
                    <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: '0.2rem' }}>
                      +{cr.schedule_impact_days} ngày • ${cr.budget_impact_usd} • Risk {cr.risk_score.toFixed(2)}
                    </div>
                  </div>
                  {cr.status === 'pending_hitl' && canDecide && (
                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                      <button className="btn primary" style={{ fontSize: '0.78rem', padding: '0.3rem 0.7rem' }} onClick={() => handleDecideCR(cr.id, 'approved', 'approve_phased')}>
                        <CheckCircle2 size={14} style={{ marginRight: '0.25rem' }} /> Duyệt phân kỳ
                      </button>
                      <button className="btn secondary" style={{ fontSize: '0.78rem', padding: '0.3rem 0.7rem' }} onClick={() => handleDecideCR(cr.id, 'rejected', 'defer_next_sprint')}>
                        <XCircle size={14} style={{ marginRight: '0.25rem' }} /> Từ chối / Hoãn
                      </button>
                    </div>
                  )}
                </div>
              ))}
              {changeRequests.length === 0 && <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: 0 }}>Chưa có Change Request nào cho dự án này.</p>}
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: RAG & EXTERNAL PM INTEGRATIONS */}
      {tab === 'integrations' && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(380px, 1fr))', gap: '1.25rem' }}>
          <div className="card" style={{ padding: '1.25rem' }}>
            <h3 style={{ margin: '0 0 0.75rem', fontSize: '1.02rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <Search size={16} color="#38bdf8" /> Kiểm thử RAG Nội bộ (TF-IDF Offline)
            </h3>
            <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.85rem' }}>
              <input className="input" style={{ flex: 1 }} value={ragQuery} onChange={(e) => setRagQuery(e.target.value)} placeholder="Nhập từ khóa dự án..." />
              <button className="btn primary" onClick={handleSearchRAG}>Tìm kiếm</button>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
              {ragResults.map((hit) => (
                <div key={`${hit.entity_type}-${hit.entity_id}`} style={{ padding: '0.65rem 0.85rem', borderRadius: 6, background: '#1e293b', border: '1px solid #334155', fontSize: '0.82rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <strong>[{hit.entity_type} #{hit.entity_id}] {hit.title}</strong>
                    <span style={{ color: '#38bdf8' }}>score: {hit.score}</span>
                  </div>
                  <div style={{ color: '#94a3b8', marginTop: '0.2rem' }}>{hit.snippet}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="card" style={{ padding: '1.25rem' }}>
            <h3 style={{ margin: '0 0 0.75rem', fontSize: '1.02rem', display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
              <Link2 size={16} color="#34d399" /> Tích hợp Jira / Asana / Trello
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', marginBottom: '1rem' }}>
              <select className="input" value={intProvider} onChange={(e) => setIntProvider(e.target.value as 'jira' | 'asana' | 'trello')}>
                <option value="jira">Jira Cloud / Server</option>
                <option value="asana">Asana</option>
                <option value="trello">Trello</option>
              </select>
              <input className="input" placeholder="Base URL" value={intUrl} onChange={(e) => setIntUrl(e.target.value)} />
              <input className="input" placeholder="Project Key / List ID" value={intKey} onChange={(e) => setIntKey(e.target.value)} />
              <input className="input" placeholder="Tên biến môi trường Token (vd: JIRA_API_TOKEN)" value={intTokenEnv} onChange={(e) => setIntTokenEnv(e.target.value)} />
              <label style={{ fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <input type="checkbox" checked={intDryRun} onChange={(e) => setIntDryRun(e.target.checked)} />
                Bật chế độ Dry-run (mô phỏng offline an toàn, không gọi API thật)
              </label>
              <button className="btn primary" disabled={!canDecide} onClick={handleSaveIntegration}>Lưu cấu hình tích hợp</button>
            </div>

            {integrations.map((integ) => (
              <div key={integ.id} style={{ padding: '0.55rem 0.75rem', borderRadius: 6, background: '#0f172a', border: '1px solid #334155', fontSize: '0.8rem', marginBottom: '0.45rem' }}>
                <strong>{integ.provider.toUpperCase()}</strong> ({integ.project_key}) — {integ.dry_run_mode ? 'DRY-RUN' : 'LIVE'} • sync: {integ.last_sync_status || 'chưa đồng bộ'}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
