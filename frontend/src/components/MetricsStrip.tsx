import { Bot, CheckCircle2, Clock3, FileStack, ShieldAlert, SkipForward, UserCheck } from 'lucide-react'
import type { AuditMetrics } from '../types'

interface MetricsStripProps { metrics?: AuditMetrics }

export function MetricsStrip({ metrics }: MetricsStripProps) {
  const values = [
    { label: '总文本', value: metrics?.total_rows ?? 0, icon: FileStack, tone: 'neutral' },
    { label: '合规', value: metrics?.safe_count ?? 0, icon: CheckCircle2, tone: 'safe' },
    { label: '违规', value: metrics?.violation_count ?? 0, icon: ShieldAlert, tone: 'risk' },
    { label: '跳过', value: metrics?.skipped_rows ?? 0, icon: SkipForward, tone: 'warn' },
    { label: 'LLM 调用', value: metrics?.llm_call_count ?? 0, icon: Bot, tone: 'teal' },
    { label: '人工复核', value: metrics?.review_count ?? 0, icon: UserCheck, tone: 'warn' },
    { label: '总耗时', value: `${(metrics?.total_elapsed_sec ?? 0).toFixed(2)}s`, icon: Clock3, tone: 'neutral' },
  ]
  return <div className="metric-strip">{values.map(({ label, value, icon: Icon, tone }) => <div className={`metric ${tone}`} key={label}><Icon size={20} /><span><small>{label}</small><strong>{value}</strong></span></div>)}</div>
}
