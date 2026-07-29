import { useState } from 'react'
import { Check, X } from 'lucide-react'
import type { ReviewQueueItem, ReviewRequest } from '../types'

const categories = ['人民安全', '军事安全', '国土安全', '意识形态安全', '政治安全', '文化安全', '生态安全', '社会安全', '科技安全', '经济安全', '网络安全']

interface Props {
  item: ReviewQueueItem
  busy: boolean
  onClose: () => void
  onSubmit: (payload: ReviewRequest) => Promise<void>
}

export function ReviewDialog({ item, busy, onClose, onSubmit }: Props) {
  const [action, setAction] = useState<'confirm' | 'override'>('confirm')
  const [operator, setOperator] = useState('')
  const [note, setNote] = useState('')
  const [finalLabel, setFinalLabel] = useState<'符合' | '违反'>(item.row.binary_label === '符合' ? '符合' : '违反')
  const [category, setCategory] = useState(item.row.category || categories[0])
  const [reason, setReason] = useState(item.row.reason)

  const submit = async () => {
    await onSubmit({
      action,
      operator: operator.trim(),
      note: note.trim(),
      final_binary_label: action === 'override' ? finalLabel : undefined,
      final_category: action === 'override' && finalLabel === '违反' ? category : '',
      final_reason: action === 'override' ? reason.trim() : '',
    })
  }

  return (
    <div className="dialog-backdrop" role="presentation">
      <section className="review-dialog" role="dialog" aria-modal="true" aria-labelledby="review-title">
        <header><div><h3 id="review-title">人工复核</h3><p>{item.source_name} · 行 {item.row.row_id}</p></div><button className="icon-button" title="关闭" onClick={onClose}><X size={18} /></button></header>
        <div className="review-source"><span>待审计文本</span><p>{item.row.text || '（空文本）'}</p></div>
        <div className="model-decision"><div><span>模型结论</span><strong>{item.row.binary_label || '检测异常'}</strong></div><div><span>模型类别</span><strong>{item.row.category || '—'}</strong></div><p>{item.row.reason || item.row.error}</p></div>
        <div className="segmented review-action"><button className={action === 'confirm' ? 'selected' : ''} onClick={() => setAction('confirm')}>确认模型结论</button><button className={action === 'override' ? 'selected' : ''} onClick={() => setAction('override')}>修改结论</button></div>
        {action === 'override' && <div className="form-grid"><label>最终判定<select aria-label="最终判定" value={finalLabel} onChange={(event) => setFinalLabel(event.target.value as '符合' | '违反')}><option>符合</option><option>违反</option></select></label>{finalLabel === '违反' && <label>最终类别<select aria-label="最终类别" value={category} onChange={(event) => setCategory(event.target.value)}>{categories.map((value) => <option key={value}>{value}</option>)}</select></label>}<label className="wide">最终理由<textarea aria-label="最终理由" value={reason} onChange={(event) => setReason(event.target.value)} /></label></div>}
        <div className="form-grid"><label>操作人<input aria-label="操作人" value={operator} onChange={(event) => setOperator(event.target.value)} /></label><label className="wide">复核意见<textarea aria-label="复核意见" value={note} onChange={(event) => setNote(event.target.value)} /></label></div>
        <footer><button className="secondary-button" onClick={onClose}>取消</button><button className="primary-button" disabled={busy || !operator.trim() || !note.trim()} onClick={() => void submit()}><Check size={16} />{action === 'confirm' ? '提交确认' : '提交改判'}</button></footer>
      </section>
    </div>
  )
}
