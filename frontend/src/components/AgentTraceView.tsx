import React from 'react';
import {
  Brain,
  Cpu,
  ShieldAlert,
  Scale,
  TrendingUp,
  UserCheck,
  ListTree,
  CheckCircle2,
  RotateCcw,
  Sparkles,
  Layers,
  Activity,
} from 'lucide-react';
import type { AgentEnvelope, AgentExecutionStep } from '../api/client';

interface AgentTraceViewProps {
  envelope: AgentEnvelope | any;
  onExecuteAction?: (actionId: number) => Promise<void>;
  onRollbackAction?: (actionId: number) => Promise<void>;
  isExecutingAction?: boolean;
}

export const AgentTraceView: React.FC<AgentTraceViewProps> = ({
  envelope,
  onExecuteAction,
  onRollbackAction,
  isExecutingAction = false,
}) => {
  if (!envelope) return null;

  const agentName = envelope.agent_name || 'AI Agile Agent';
  const agentRole = envelope.agent_role || 'Autonomous Specialist';
  const planSteps: string[] = envelope.plan_steps || [];
  const executionTrace: AgentExecutionStep[] = envelope.execution_trace || [];
  const governance = envelope.governance || {
    mode: 'HOTL',
    risk_score: 0.3,
    automation_level: 0.7,
    cost_usd: 0.1,
    can_rollback: false,
  };
  const proposedActions = envelope.proposed_actions || [];
  const actionRecordId = envelope.action_record_id;
  const actionStatus = envelope.action_status || 'pending';

  // Chọn icon phù hợp theo role/avatar
  const renderAgentIcon = () => {
    const avatar = (envelope.agent_avatar || '').toLowerCase();
    if (avatar.includes('brain') || agentName.toLowerCase().includes('requirement')) return <Brain size={22} color="#a855f7" />;
    if (avatar.includes('tree') || agentName.toLowerCase().includes('task')) return <ListTree size={22} color="#38bdf8" />;
    if (avatar.includes('scale') || agentName.toLowerCase().includes('plan')) return <Scale size={22} color="#f59e0b" />;
    if (avatar.includes('shield') || agentName.toLowerCase().includes('risk')) return <ShieldAlert size={22} color="#ef4444" />;
    if (avatar.includes('trend') || agentName.toLowerCase().includes('forecast')) return <TrendingUp size={22} color="#10b981" />;
    if (avatar.includes('user') || agentName.toLowerCase().includes('assign')) return <UserCheck size={22} color="#6366f1" />;
    return <Cpu size={22} color="#38bdf8" />;
  };

  // Badge màu sắc quản trị
  const getGovernanceBadge = () => {
    const mode = governance.mode || 'HOTL';
    if (mode === 'HITL') {
      return (
        <span
          style={{
            background: 'rgba(168, 85, 247, 0.2)',
            color: '#c084fc',
            border: '1px solid #a855f7',
            padding: '0.2rem 0.6rem',
            borderRadius: '999px',
            fontSize: '0.78rem',
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.35rem',
          }}
        >
          🟣 HITL (Duyệt thủ công bắt buộc)
        </span>
      );
    }
    if (mode === 'HOOL') {
      return (
        <span
          style={{
            background: 'rgba(34, 197, 94, 0.2)',
            color: '#4ade80',
            border: '1px solid #22c55e',
            padding: '0.2rem 0.6rem',
            borderRadius: '999px',
            fontSize: '0.78rem',
            fontWeight: 700,
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.35rem',
          }}
        >
          🟢 HOOL (Tự động hoàn toàn kèm Rollback)
        </span>
      );
    }
    return (
      <span
        style={{
          background: 'rgba(56, 189, 248, 0.2)',
          color: '#38bdf8',
          border: '1px solid #0284c7',
          padding: '0.2rem 0.6rem',
          borderRadius: '999px',
          fontSize: '0.78rem',
          fontWeight: 700,
          display: 'inline-flex',
          alignItems: 'center',
          gap: '0.35rem',
        }}
      >
        🔵 HOTL (Giám sát động)
      </span>
    );
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', marginTop: '0.5rem' }}>
      {/* 1. Agent Persona Banner */}
      <div
        style={{
          background: 'linear-gradient(135deg, rgba(30, 41, 59, 0.95), rgba(15, 23, 42, 0.95))',
          border: '1px solid #334155',
          borderRadius: '8px',
          padding: '1rem',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '0.75rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
          <div
            style={{
              width: '44px',
              height: '44px',
              borderRadius: '8px',
              background: 'rgba(51, 65, 85, 0.6)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              border: '1px solid #475569',
            }}
          >
            {renderAgentIcon()}
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <h4 style={{ margin: 0, fontSize: '1.05rem', color: '#f8fafc', fontWeight: 600 }}>{agentName}</h4>
              <span style={{ fontSize: '0.72rem', background: '#334155', color: '#94a3b8', padding: '0.1rem 0.4rem', borderRadius: '4px' }}>
                Job #{envelope.job_id || 'AI'}
              </span>
            </div>
            <p style={{ margin: '0.15rem 0 0', fontSize: '0.82rem', color: '#94a3b8' }}>{agentRole}</p>
          </div>
        </div>
        <div>{getGovernanceBadge()}</div>
      </div>

      {/* 2. Metrics Bar */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
          gap: '0.5rem',
          background: 'rgba(15, 23, 42, 0.6)',
          border: '1px solid #1e293b',
          borderRadius: '6px',
          padding: '0.65rem 0.85rem',
          fontSize: '0.8rem',
        }}
      >
        <div>
          <span style={{ color: '#64748b' }}>Hệ số Rủi ro:</span>{' '}
          <strong style={{ color: governance.risk_score >= 0.6 ? '#f87171' : '#34d399' }}>
            {(governance.risk_score * 100).toFixed(0)}%
          </strong>
        </div>
        <div>
          <span style={{ color: '#64748b' }}>Tự động hóa:</span>{' '}
          <strong style={{ color: '#38bdf8' }}>{(governance.automation_level * 100).toFixed(0)}%</strong>
        </div>
        <div>
          <span style={{ color: '#64748b' }}>Chi phí ước lượng:</span>{' '}
          <strong style={{ color: '#fbbf24' }}>${Number(governance.cost_usd || 0.1).toFixed(2)}</strong>
        </div>
        <div>
          <span style={{ color: '#64748b' }}>Trạng thái:</span>{' '}
          <strong style={{ color: actionStatus === 'executed' ? '#4ade80' : '#c084fc' }}>
            {actionStatus === 'executed' ? 'Đã commit CSDL' : actionStatus === 'pending' ? 'Chờ phê duyệt' : actionStatus}
          </strong>
        </div>
      </div>

      {/* 3. Plan Steps Timeline */}
      {planSteps.length > 0 && (
        <div style={{ background: 'rgba(30, 41, 59, 0.5)', border: '1px solid #334155', borderRadius: '6px', padding: '0.85rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem', fontSize: '0.88rem', fontWeight: 600, color: '#e2e8f0' }}>
            <Layers size={15} color="#38bdf8" />
            <span>Kế hoạch các bước của Agent (Formulated Plan)</span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem', marginLeft: '0.5rem' }}>
            {planSteps.map((step, idx) => (
              <div key={idx} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', fontSize: '0.82rem', color: '#cbd5e1' }}>
                <CheckCircle2 size={14} color="#34d399" style={{ marginTop: '0.2rem', flexShrink: 0 }} />
                <span>{step}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 4. Execution Trace Log */}
      {executionTrace.length > 0 && (
        <div style={{ background: 'rgba(15, 23, 42, 0.75)', border: '1px solid #1e293b', borderRadius: '6px', padding: '0.85rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.65rem', fontSize: '0.88rem', fontWeight: 600, color: '#e2e8f0' }}>
            <Activity size={15} color="#a855f7" />
            <span>Nhật ký Tư duy & Tương tác CSDL (ReAct Execution Trace)</span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            {executionTrace.map((item, idx) => {
              const phase = (item as any).phase || 'REASON';
              const phaseColor =
                phase === 'PLAN' ? '#38bdf8' : phase === 'PERCEIVE' ? '#f59e0b' : phase === 'REFLECT' ? '#a855f7' : '#34d399';

              return (
                <div
                  key={idx}
                  style={{
                    background: 'rgba(30, 41, 59, 0.4)',
                    borderLeft: `3px solid ${phaseColor}`,
                    padding: '0.5rem 0.75rem',
                    borderRadius: '0 4px 4px 0',
                    fontSize: '0.8rem',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.15rem' }}>
                    <span style={{ color: phaseColor, fontWeight: 700, fontSize: '0.72rem' }}>
                      [{phase}] Bước {(item as any).step || idx + 1}
                    </span>
                    {(item as any).tool && (
                      <span style={{ color: '#94a3b8', fontSize: '0.72rem', background: '#1e293b', padding: '0.1rem 0.4rem', borderRadius: '3px' }}>
                        🛠️ Tool: {(item as any).tool}
                      </span>
                    )}
                  </div>
                  {(item as any).thought && <div style={{ color: '#f1f5f9' }}>{(item as any).thought}</div>}
                  {(item as any).observation && (
                    <div style={{ color: '#94a3b8', marginTop: '0.25rem', fontStyle: 'italic', background: 'rgba(0,0,0,0.2)', padding: '0.35rem', borderRadius: '3px' }}>
                      👁️ Quan sát CSDL: {(item as any).observation}
                    </div>
                  )}
                  {(item as any).detail && <div style={{ color: '#cbd5e1', marginTop: '0.2rem' }}>{(item as any).detail}</div>}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* 5. Autonomous Action Panel (HITL / HOTL / HOOL) */}
      {actionRecordId && (
        <div
          style={{
            background: 'rgba(168, 85, 247, 0.08)',
            border: '1px solid rgba(168, 85, 247, 0.3)',
            borderRadius: '6px',
            padding: '0.85rem',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '0.75rem',
          }}
        >
          <div>
            <div style={{ fontSize: '0.88rem', fontWeight: 600, color: '#f3e8ff', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <Sparkles size={15} color="#c084fc" />
              <span>Hành động Tự chủ Đề xuất (Action Record #{actionRecordId})</span>
            </div>
            <p style={{ margin: '0.2rem 0 0', fontSize: '0.8rem', color: '#d8b4fe' }}>
              {proposedActions.length > 0 ? proposedActions[0].title : 'Đề xuất cập nhật CSDL đã sẵn sàng.'}
            </p>
          </div>

          <div style={{ display: 'flex', gap: '0.5rem' }}>
            {actionStatus === 'pending' && onExecuteAction && (
              <button
                className="btn primary"
                style={{ background: '#a855f7', borderColor: '#a855f7', fontSize: '0.8rem', padding: '0.35rem 0.75rem' }}
                onClick={() => onExecuteAction(actionRecordId)}
                disabled={isExecutingAction}
              >
                {isExecutingAction ? '⏳ Đang commit...' : '✅ Phê duyệt & Commit (HITL)'}
              </button>
            )}

            {actionStatus === 'executed' && onRollbackAction && (
              <button
                className="btn secondary"
                style={{ fontSize: '0.8rem', padding: '0.35rem 0.75rem', color: '#f87171', borderColor: 'rgba(248, 113, 113, 0.4)' }}
                onClick={() => onRollbackAction(actionRecordId)}
                disabled={isExecutingAction}
              >
                <RotateCcw size={13} style={{ marginRight: '0.25rem' }} />
                {isExecutingAction ? 'Đang hoàn tác...' : '↩️ Hoàn tác Snapshot (Rollback)'}
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
