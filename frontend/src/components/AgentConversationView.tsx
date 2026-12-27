import { ArrowRight, Bot, Cpu, GitBranch, MessageSquare, ShieldAlert } from 'lucide-react';
import { AgentMessage } from '../api/localAi';

interface Props {
  messages: AgentMessage[];
  title?: string;
  correlationId?: string | null;
}

const AGENT_COLORS: Record<string, string> = {
  po_agent: '#8b5cf6',
  tech_lead_agent: '#3b82f6',
  scrum_master_agent: '#10b981',
  arbitration_agent: '#f59e0b',
  requirement: '#a855f7',
  planning: '#06b6d4',
  task: '#3b82f6',
  assignment: '#14b8a6',
  risk: '#ef4444',
  forecast: '#22c55e',
  review: '#6366f1',
  documentation: '#64748b',
  user: '#94a3b8',
};

const TYPE_META: Record<string, { label: string; color: string }> = {
  proposal: { label: 'ĐỀ XUẤT', color: '#3b82f6' },
  critique: { label: 'PHẢN BIỆN', color: '#f59e0b' },
  handoff: { label: 'BÀN GIAO (HANDOFF)', color: '#8b5cf6' },
  consensus: { label: 'ĐỒNG THUẬN', color: '#10b981' },
  question: { label: 'CÂU HỎI', color: '#06b6d4' },
  answer: { label: 'TRẢ LỜI', color: '#22c55e' },
  error: { label: 'LỖI', color: '#ef4444' },
};

function getExecutionBadge(mode: string): { label: string; bg: string; fg: string } {
  if (mode === 'ollama') return { label: 'LOCAL OLLAMA', bg: '#10b98122', fg: '#34d399' };
  if (mode === 'openai_compatible') return { label: 'OPENAI-COMPAT', bg: '#3b82f622', fg: '#60a5fa' };
  if (mode === 'fallback_mock') return { label: 'FALLBACK MOCK', bg: '#f59e0b22', fg: '#fbbf24' };
  if (mode === 'bus') return { label: 'A2A BUS', bg: '#8b5cf622', fg: '#c084fc' };
  return { label: 'MOCK MODE', bg: '#64748b22', fg: '#cbd5e1' };
}

function summarizeContent(rawJson: string): { headline: string; details: string[]; warning?: string } {
  try {
    const parsed = JSON.parse(rawJson || '{}');
    const headline =
      parsed.critique_summary ||
      parsed.consensus_summary ||
      parsed.summary ||
      parsed.handoff_summary ||
      parsed.thinking_process ||
      '';
    const details: string[] = [];
    if (typeof parsed.estimated_points === 'number') details.push(`Ước lượng: ${parsed.estimated_points} SP`);
    if (typeof parsed.revised_points === 'number') details.push(`Điều chỉnh: ${parsed.revised_points} SP`);
    if (parsed.concession) details.push(`Nhượng bộ: ${parsed.concession}`);
    if (parsed.governance_mode) details.push(`Quản trị: ${parsed.governance_mode}`);
    if (parsed.final_verdict) details.push(`Phán quyết: ${parsed.final_verdict}`);
    if (Array.isArray(parsed.counter_arguments)) {
      details.push(...parsed.counter_arguments.slice(0, 2).map((x: string) => `• ${x}`));
    }
    return {
      headline: String(headline).slice(0, 320),
      details,
      warning: parsed._fallback_reason || parsed.fallback_reason || undefined,
    };
  } catch {
    return { headline: rawJson.slice(0, 200), details: [] };
  }
}

export default function AgentConversationView({ messages, title = 'Luồng Giao tiếp Đa Agent (A2A Message Bus)', correlationId }: Props) {
  if (!messages || messages.length === 0) return null;

  return (
    <div
      className="card"
      style={{
        padding: '1.25rem',
        marginTop: '1.25rem',
        marginBottom: '1.25rem',
        border: '1px solid #334155',
        background: '#0f172a',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.5rem' }}>
        <h4 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.98rem' }}>
          <MessageSquare size={17} color="#a78bfa" />
          {title} ({messages.length} bản tin)
        </h4>
        {correlationId && (
          <span style={{ fontSize: '0.72rem', color: '#94a3b8', fontFamily: 'monospace' }}>
            session: {correlationId.slice(0, 12)}...
          </span>
        )}
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        {messages.map((msg) => {
          const senderColor = AGENT_COLORS[msg.sender_agent] || '#64748b';
          const typeMeta = TYPE_META[msg.message_type] || { label: msg.message_type.toUpperCase(), color: '#64748b' };
          const execBadge = getExecutionBadge(msg.execution_mode);
          const { headline, details, warning } = summarizeContent(msg.content_json);

          return (
            <div
              key={`${msg.id}-${msg.round_number}-${msg.sender_agent}`}
              style={{
                background: '#1e293b',
                border: '1px solid #334155',
                borderLeft: `4px solid ${senderColor}`,
                borderRadius: 8,
                padding: '0.75rem 1rem',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.35rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', flexWrap: 'wrap' }}>
                  {msg.message_type === 'handoff' ? <GitBranch size={14} color={senderColor} /> : <Bot size={14} color={senderColor} />}
                  <strong style={{ fontSize: '0.84rem', color: senderColor }}>{msg.sender_agent}</strong>
                  <ArrowRight size={13} color="#64748b" />
                  <span style={{ fontSize: '0.8rem', color: '#cbd5e1' }}>{msg.receiver_agent}</span>
                  <span
                    style={{
                      fontSize: '0.68rem',
                      fontWeight: 700,
                      padding: '0.12rem 0.45rem',
                      borderRadius: 12,
                      background: `${typeMeta.color}22`,
                      color: typeMeta.color,
                    }}
                  >
                    {msg.round_number > 0 ? `Vòng ${msg.round_number} • ` : ''}
                    {typeMeta.label}
                  </span>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                  <span
                    style={{
                      fontSize: '0.66rem',
                      fontWeight: 700,
                      padding: '0.12rem 0.45rem',
                      borderRadius: 12,
                      background: execBadge.bg,
                      color: execBadge.fg,
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '0.25rem',
                    }}
                  >
                    <Cpu size={11} />
                    {execBadge.label}
                  </span>
                  <span style={{ fontSize: '0.72rem', color: '#94a3b8' }}>
                    {msg.model_used}
                    {msg.latency_ms > 0 ? ` • ${msg.latency_ms}ms` : ''}
                  </span>
                </div>
              </div>

              {headline && (
                <p style={{ margin: '0.25rem 0', fontSize: '0.84rem', color: '#e2e8f0', lineHeight: 1.45 }}>
                  {headline}
                </p>
              )}

              {details.length > 0 && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.15rem', marginTop: '0.35rem', fontSize: '0.78rem', color: '#94a3b8' }}>
                  {details.map((d, i) => (
                    <span key={i}>{d}</span>
                  ))}
                </div>
              )}

              {warning && (
                <div
                  style={{
                    marginTop: '0.4rem',
                    padding: '0.3rem 0.55rem',
                    borderRadius: 6,
                    background: '#f59e0b18',
                    color: '#fbbf24',
                    fontSize: '0.74rem',
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '0.35rem',
                  }}
                >
                  <ShieldAlert size={13} />
                  {warning}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
