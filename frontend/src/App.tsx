import { useCallback, useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, RefreshCw } from 'lucide-react'
import { auditFile, auditText, getAudit, getAuditProgress, getSystemInfo, listAudits, listReviews, reviewRow } from './api'
import { AuditInput } from './components/AuditInput'
import { CategoryChart } from './components/CategoryChart'
import { Header } from './components/Header'
import { HistoryPanel } from './components/HistoryPanel'
import { MetricsStrip } from './components/MetricsStrip'
import { ResultsTable } from './components/ResultsTable'
import { ReviewDialog } from './components/ReviewDialog'
import { ReviewQueue } from './components/ReviewQueue'
import { Sidebar } from './components/Sidebar'
import { TaskProgress } from './components/TaskProgress'
import type { AuditAccepted, AuditDetail, AuditProgress, AuditSummary, ReviewQueueItem, ReviewRequest, SystemInfo } from './types'

const terminalStatuses = new Set(['completed', 'partial_failed', 'failed', 'interrupted'])
const delay = (milliseconds: number) => new Promise((resolve) => window.setTimeout(resolve, milliseconds))

async function loadReviewQueues() {
  const [pending, confirmed, overridden] = await Promise.all([
    listReviews('pending'),
    listReviews('confirmed'),
    listReviews('overridden'),
  ])
  const completed = [...confirmed, ...overridden].sort(
    (left, right) => new Date(right.created_at).getTime() - new Date(left.created_at).getTime(),
  )
  return { pending, completed }
}

export default function App() {
  const [system, setSystem] = useState<SystemInfo | null>(null)
  const [audit, setAudit] = useState<AuditDetail | null>(null)
  const [history, setHistory] = useState<AuditSummary[]>([])
  const [reviews, setReviews] = useState<ReviewQueueItem[]>([])
  const [completedReviews, setCompletedReviews] = useState<ReviewQueueItem[]>([])
  const [progress, setProgress] = useState<AuditProgress | null>(null)
  const [selectedReview, setSelectedReview] = useState<ReviewQueueItem | null>(null)
  const [reviewBusy, setReviewBusy] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const refresh = useCallback(async () => {
    try {
      const [systemInfo, audits, reviewQueues] = await Promise.all([getSystemInfo(), listAudits(), loadReviewQueues()])
      setSystem(systemInfo)
      setHistory(audits)
      setReviews(reviewQueues.pending)
      setCompletedReviews(reviewQueues.completed)
      setError('')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '无法连接后端服务')
    }
  }, [])

  useEffect(() => { void refresh() }, [refresh])

  const waitForAudit = async (accepted: AuditAccepted) => {
    setProgress({ ...accepted, error_rows: 0, review_count: 0, error_summary: '' })
    for (let attempt = 0; attempt < 600; attempt += 1) {
      const current = await getAuditProgress(accepted.audit_id)
      setProgress(current)
      if (terminalStatuses.has(current.status)) return getAudit(accepted.audit_id)
      await delay(500)
    }
    throw new Error('任务等待超时，请从历史任务中查看后续状态')
  }

  const run = async (operation: () => Promise<AuditAccepted>) => {
    setLoading(true)
    setError('')
    setNotice('')
    try {
      const accepted = await operation()
      const result = await waitForAudit(accepted)
      setAudit(result)
      const [audits, reviewQueues] = await Promise.all([listAudits(), loadReviewQueues()])
      setHistory(audits)
      setReviews(reviewQueues.pending)
      setCompletedReviews(reviewQueues.completed)
      document.getElementById('overview')?.scrollIntoView({ behavior: 'smooth' })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '审计执行失败')
    } finally {
      setLoading(false)
    }
  }

  const selectAudit = async (id: string) => {
    try {
      setAudit(await getAudit(id))
      setError('')
      window.requestAnimationFrame(() => {
        document.getElementById('overview')?.scrollIntoView({ behavior: 'smooth' })
      })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '读取任务失败')
    }
  }

  const submitReview = async (payload: ReviewRequest) => {
    if (!selectedReview) return
    setReviewBusy(true)
    setError('')
    try {
      await reviewRow(selectedReview.row.record_id, payload)
      const [updated, reviewQueues, audits] = await Promise.all([
        getAudit(selectedReview.audit_id),
        loadReviewQueues(),
        listAudits(),
      ])
      setAudit(updated)
      setReviews(reviewQueues.pending)
      setCompletedReviews(reviewQueues.completed)
      setHistory(audits)
      setSelectedReview(null)
      setNotice('复核记录已保存，模型原始结论保持不变。')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '复核提交失败')
    } finally {
      setReviewBusy(false)
    }
  }

  const modeLabel = audit?.detector_mode === 'llm' ? 'DeepSeek LLM' : audit?.detector_mode === 'task1' ? 'BERT + LLM' : '演示规则'

  return (
    <div className="app-shell">
      <Sidebar />
      <div className="app-main">
        <Header system={system} />
        <main>
          {error && <div className="error-banner"><AlertTriangle size={18} /><span>{error}</span><button title="重试连接" onClick={() => void refresh()}><RefreshCw size={17} /></button></div>}
          {notice && <div className="success-banner"><CheckCircle2 size={18} /><span>{notice}</span></div>}
          {system?.is_demo && <div className="demo-banner"><strong>当前为演示检测器</strong><span>用于验证前后端流程；本地真实检测请配置 DeepSeek 并切换到 llm 模式。</span></div>}
          {system?.detector_mode === 'llm' && <div className="live-banner"><strong>当前为 DeepSeek 真实检测</strong><span>模型通过联网 API 生成结论；该模式不生成或展示 BERT 置信度。</span></div>}
          <AuditInput loading={loading} maxUploadMb={system?.max_upload_mb} onText={(text) => run(() => auditText(text))} onFile={(file) => run(() => auditFile(file))} />
          <TaskProgress progress={progress} />
          <section className="overview" id="overview">
            <div className="section-heading"><div><span className="step">02</span><div><h2>结果总览</h2><p>{audit ? `审计编号 ${audit.audit_id.slice(0, 8)}` : '指标将在任务完成后更新'}</p></div></div></div>
            <MetricsStrip metrics={audit?.metrics} />
            <div className="overview-grid">
              <section className="panel chart-panel"><div className="panel-title"><h3>违规类别分布</h3><span>按一级安全类别统计</span></div><CategoryChart distribution={audit?.metrics.category_distribution} /></section>
              <section className="panel summary-panel"><div className="panel-title"><h3>审计结论</h3><span>模型与人工闭环摘要</span></div>{audit ? <><div className={`summary-number ${audit.metrics.violation_count ? 'risk' : 'safe'}`}><strong>{audit.metrics.violation_count}</strong><span>条潜在违规</span></div><dl><div><dt>有效输入</dt><dd>{audit.metrics.valid_rows} / {audit.metrics.total_rows}</dd></div><div><dt>检测模式</dt><dd>{modeLabel}</dd></div><div><dt>{audit.detector_mode === 'task1' ? 'LLM 节省调用' : 'Token 用量'}</dt><dd>{audit.detector_mode === 'task1' ? `${Math.max(audit.metrics.valid_rows - audit.metrics.llm_call_count, 0)} 次` : `${audit.metrics.input_tokens + audit.metrics.output_tokens}`}</dd></div><div><dt>待复核</dt><dd>{audit.metrics.review_count} 条</dd></div><div><dt>异常记录</dt><dd>{audit.metrics.error_rows} 条</dd></div></dl></> : <div className="summary-empty">发起审计后生成可追溯结论</div>}</section>
            </div>
          </section>
          <ResultsTable audit={audit} />
          <ReviewQueue items={reviews} completedItems={completedReviews} onReview={setSelectedReview} />
          <HistoryPanel items={history} activeId={audit?.audit_id} onSelect={(id) => void selectAudit(id)} />
        </main>
      </div>
      {selectedReview && <ReviewDialog item={selectedReview} busy={reviewBusy} onClose={() => setSelectedReview(null)} onSubmit={submitReview} />}
    </div>
  )
}
