import { useState } from 'react'
import { ClipboardCheck, UserCheck } from 'lucide-react'
import type { ReviewQueueItem } from '../types'

interface Props {
  items: ReviewQueueItem[]
  completedItems: ReviewQueueItem[]
  onReview: (item: ReviewQueueItem) => void
}

function conclusion(label: string, category: string) {
  if (!label) return '—'
  return category ? `${label} · ${category}` : label
}

export function ReviewQueue({ items, completedItems, onReview }: Props) {
  const [view, setView] = useState<'pending' | 'completed'>('pending')
  const showingPending = view === 'pending'
  const visibleItems = showingPending ? items : completedItems

  return (
    <section className="panel review-panel" id="reviews">
      <div className="section-heading"><div><span className="step">04</span><div><h2>人工复核</h2><p>保留模型原始结论，以追加事件记录人工处置</p></div></div><span className="queue-count"><UserCheck size={16} />{showingPending ? `待处理 ${items.length}` : `已完成 ${completedItems.length}`}</span></div>
      <div className="segmented review-tabs" aria-label="人工复核视图">
        <button className={showingPending ? 'selected' : ''} onClick={() => setView('pending')}>待复核</button>
        <button className={!showingPending ? 'selected' : ''} onClick={() => setView('completed')}>已复核</button>
      </div>
      {!visibleItems.length ? (
        <div className="review-empty">
          <ClipboardCheck size={30} />
          <strong>{showingPending ? '暂无待复核记录' : '暂无已复核记录'}</strong>
          <span>{showingPending ? '低置信度、结构化解析异常或模型主动标记的不确定结果会出现在这里' : '提交确认或改判后，记录会保留在这里供追溯'}</span>
        </div>
      ) : (
        <div className="review-list">
          {visibleItems.map((item) => showingPending ? (
            <article key={item.row.record_id} className="review-item">
              <div><span className="result-tag risk">{item.row.binary_label || '异常'}</span><strong>{item.row.category || '类别待确认'}</strong><small>{item.source_name} · 行 {item.row.row_id}</small></div>
              <p>{item.row.text || '（空文本）'}</p>
              <span>{item.row.reason || item.row.error}</span>
              <button className="secondary-button" onClick={() => onReview(item)}>复核</button>
            </article>
          ) : (
            <article key={item.row.record_id} className="review-item completed">
              <div><span className={`result-tag ${item.row.review_status === 'overridden' ? 'risk' : 'safe'}`}>{item.row.review_status === 'overridden' ? '已改判' : '已确认'}</span><strong>{item.source_name}</strong><small>行 {item.row.row_id}</small></div>
              <p>{item.row.text || '（空文本）'}</p>
              <div className="review-comparison">
                <span>模型：{conclusion(item.row.binary_label, item.row.category)}</span>
                <strong>最终：{conclusion(item.row.final_binary_label, item.row.final_category)}</strong>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
