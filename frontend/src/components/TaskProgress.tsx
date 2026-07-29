import { AlertTriangle, CheckCircle2, LoaderCircle } from 'lucide-react'
import type { AuditProgress } from '../types'

const labels: Record<AuditProgress['status'], string> = {
  queued: '等待执行',
  running: '检测处理中',
  completed: '检测完成',
  partial_failed: '部分记录失败',
  failed: '任务失败',
  interrupted: '任务被中断',
}

export function TaskProgress({ progress }: { progress: AuditProgress | null }) {
  if (!progress) return null
  const percent = progress.total_rows ? Math.round(progress.processed_rows / progress.total_rows * 100) : 0
  const terminal = ['completed', 'partial_failed', 'failed', 'interrupted'].includes(progress.status)
  const Icon = progress.status === 'completed' ? CheckCircle2 : terminal ? AlertTriangle : LoaderCircle
  return (
    <section className={`task-progress ${progress.status}`} aria-live="polite">
      <div className="progress-copy">
        <Icon size={18} className={terminal ? '' : 'spin'} />
        <span><strong>{labels[progress.status]}</strong><small>{progress.processed_rows} / {progress.total_rows} 条</small></span>
        <b>{percent}%</b>
      </div>
      <div className="progress-track"><span style={{ width: `${percent}%` }} /></div>
      {progress.error_summary && <p>{progress.error_summary}</p>}
    </section>
  )
}
