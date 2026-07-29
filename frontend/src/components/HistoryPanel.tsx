import { ChevronRight, FileClock } from 'lucide-react'
import type { AuditSummary } from '../types'

interface HistoryPanelProps {
  items: AuditSummary[]
  activeId?: string
  onSelect: (id: string) => void
}

export function HistoryPanel({ items, activeId, onSelect }: HistoryPanelProps) {
  return (
    <section className="panel history-panel" id="history">
      <div className="section-heading"><div><span className="step">05</span><div><h2>历史任务</h2><p>SQLite 持久化任务状态与结果</p></div></div></div>
      <div className="history-list">
        {!items.length ? <div className="history-empty"><FileClock size={28} /><span>暂无历史任务</span></div> : items.map((item) => (
          <button key={item.audit_id} className={item.audit_id === activeId ? 'history-item active' : 'history-item'} onClick={() => onSelect(item.audit_id)}>
            <span><strong>{item.source_name}</strong><small>{new Date(item.created_at).toLocaleString('zh-CN')} · {item.status}</small></span>
            <span className="history-numbers"><b>{item.metrics.violation_count}</b> / {item.metrics.valid_rows}<ChevronRight size={17} /></span>
          </button>
        ))}
      </div>
    </section>
  )
}
