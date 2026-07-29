import { useMemo, useState } from 'react'
import { Download, Search } from 'lucide-react'
import { artifactUrl } from '../api'
import type { AuditDetail, AuditRow } from '../types'

type Filter = 'all' | 'safe' | 'violation' | 'skipped'

function rowMatches(row: AuditRow, filter: Filter) {
  if (filter === 'safe') return row.status === 'ok' && row.binary_label === '符合'
  if (filter === 'violation') return row.status === 'ok' && row.binary_label === '违反'
  if (filter === 'skipped') return row.status !== 'ok'
  return true
}

export function ResultsTable({ audit }: { audit: AuditDetail | null }) {
  const [filter, setFilter] = useState<Filter>('all')
  const [query, setQuery] = useState('')
  const rows = useMemo(() => (audit?.rows ?? []).filter((row) => rowMatches(row, filter) && row.text.includes(query)), [audit, filter, query])
  const filters: Array<[Filter, string]> = [['all', '全部'], ['safe', '合规'], ['violation', '违规'], ['skipped', '跳过/错误']]

  return (
    <section className="panel results-panel" id="results">
      <div className="section-heading">
        <div><span className="step">03</span><div><h2>审计明细</h2><p>{audit ? `${audit.source_name} · ${audit.rows.length} 条记录` : '等待审计任务'}</p></div></div>
        {audit && <div className="download-actions"><a href={artifactUrl(audit.artifacts.results_csv)}><Download size={16} />CSV</a><a href={artifactUrl(audit.artifacts.report_md)}><Download size={16} />报告</a></div>}
      </div>
      <div className="table-toolbar">
        <div className="filter-tabs">{filters.map(([key, label]) => <button key={key} className={filter === key ? 'selected' : ''} onClick={() => setFilter(key)}>{label}</button>)}</div>
        <label className="search-box"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="搜索文本" /></label>
      </div>
      <div className="table-wrap">
        <table>
          <thead><tr><th>行号</th><th>模型判定</th><th>置信度</th><th>模型类别</th><th>最终结论</th><th>检测原因</th><th>原始文本</th></tr></thead>
          <tbody>
            {!rows.length ? <tr><td colSpan={7} className="empty-cell">暂无符合条件的审计记录</td></tr> : rows.map((row) => (
              <tr key={row.record_id || `${row.row_id}-${row.text}`}>
                <td>{row.row_id}</td>
                <td><span className={`result-tag ${row.status !== 'ok' ? 'skipped' : row.binary_label === '违反' ? 'risk' : 'safe'}`}>{row.status !== 'ok' ? '跳过' : row.review_required ? '复核' : row.binary_label}</span></td>
                <td className="mono">{row.status === 'ok' && row.binary_confidence !== null ? `${(row.binary_confidence * 100).toFixed(1)}%` : '不适用'}</td>
                <td>{row.category || '—'}</td>
                <td>{row.final_binary_label ? `${row.final_binary_label}${row.final_category ? ` · ${row.final_category}` : ''}` : '待处理'}</td>
                <td title={row.reason || row.error}>{row.reason || row.error || '—'}</td>
                <td title={row.text}>{row.text || '（空文本）'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
