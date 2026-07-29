import type { AuditAccepted, AuditDetail, AuditProgress, AuditSummary, ReviewEvent, ReviewQueueItem, ReviewRequest, SystemInfo } from './types'

export const API_ORIGIN = (import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000').replace(/\/$/, '')
const API = `${API_ORIGIN}/api/v1`

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, options)
  if (!response.ok) {
    let detail = `请求失败 (${response.status})`
    try {
      const body = await response.json()
      detail = body.detail || detail
    } catch {
      // Keep the HTTP fallback message.
    }
    throw new Error(detail)
  }
  return response.json() as Promise<T>
}

export function getSystemInfo(): Promise<SystemInfo> {
  return request<SystemInfo>('/system/info')
}

export function listAudits(): Promise<AuditSummary[]> {
  return request<AuditSummary[]>('/audits?limit=20')
}

export function getAudit(auditId: string): Promise<AuditDetail> {
  return request<AuditDetail>(`/audits/${auditId}`)
}

export function getAuditProgress(auditId: string): Promise<AuditProgress> {
  return request<AuditProgress>(`/audits/${auditId}/progress`)
}

export function auditText(text: string): Promise<AuditAccepted> {
  return request<AuditAccepted>('/audits/text', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  })
}

export function auditFile(file: File): Promise<AuditAccepted> {
  const data = new FormData()
  data.append('file', file)
  return request<AuditAccepted>('/audits/files', { method: 'POST', body: data })
}

export function listReviews(status = 'pending'): Promise<ReviewQueueItem[]> {
  return request<ReviewQueueItem[]>(`/reviews?status=${encodeURIComponent(status)}`)
}

export function reviewRow(recordId: string, payload: ReviewRequest): Promise<ReviewEvent> {
  return request<ReviewEvent>(`/rows/${recordId}/reviews`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export function artifactUrl(path: string): string {
  return `${API_ORIGIN}${path}`
}
