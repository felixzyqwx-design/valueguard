export interface AuditMetrics {
  total_rows: number
  valid_rows: number
  skipped_rows: number
  error_rows: number
  safe_count: number
  violation_count: number
  llm_call_count: number
  review_count: number
  reviewed_count: number
  final_safe_count: number
  final_violation_count: number
  input_tokens: number
  output_tokens: number
  retry_count: number
  category_distribution: Record<string, number>
  total_elapsed_sec: number
  average_elapsed_sec: number
}

export interface AuditRow {
  record_id: string
  row_id: string
  text: string
  binary_label: string
  binary_confidence: number | null
  confidence_source: 'bert' | 'demo' | 'none'
  category: string
  reason: string
  evidence: string
  used_llm: boolean
  parsed_ok: boolean | null
  review_required: boolean
  review_status: 'not_required' | 'pending' | 'confirmed' | 'overridden'
  model_name: string
  prompt_version: string
  input_tokens: number
  output_tokens: number
  retry_count: number
  final_binary_label: string
  final_category: string
  final_reason: string
  elapsed_sec: number
  status: 'ok' | 'skipped' | 'error'
  error: string
}

export interface ArtifactLinks {
  results_csv: string
  metrics_json: string
  report_md: string
}

export interface AuditDetail {
  audit_id: string
  source_name: string
  source_type: 'text' | 'csv' | 'txt'
  detector_mode: string
  is_demo: boolean
  created_at: string
  status: TaskStatus
  processed_rows: number
  model_name: string
  prompt_version: string
  started_at: string | null
  completed_at: string | null
  error_summary: string
  metrics: AuditMetrics
  rows: AuditRow[]
  artifacts: ArtifactLinks
}

export interface AuditSummary {
  audit_id: string
  source_name: string
  source_type: string
  detector_mode: string
  is_demo: boolean
  created_at: string
  status: TaskStatus
  processed_rows: number
  model_name: string
  prompt_version: string
  metrics: AuditMetrics
}

export interface SystemInfo {
  detector_mode: string
  is_demo: boolean
  model_ready: boolean
  model_path: string
  llm_configured: boolean
  supported_files: string[]
  max_upload_mb: number
  max_rows: number
  app_version: string
  prompt_version: string
}

export type TaskStatus = 'queued' | 'running' | 'completed' | 'partial_failed' | 'failed' | 'interrupted'

export interface AuditAccepted {
  audit_id: string
  status: TaskStatus
  source_name: string
  total_rows: number
  processed_rows: number
}

export interface AuditProgress {
  audit_id: string
  status: TaskStatus
  total_rows: number
  processed_rows: number
  error_rows: number
  review_count: number
  error_summary: string
}

export interface ReviewQueueItem {
  audit_id: string
  source_name: string
  row: AuditRow
  created_at: string
}

export interface ReviewRequest {
  action: 'confirm' | 'override'
  operator: string
  note: string
  final_binary_label?: '符合' | '违反'
  final_category?: string
  final_reason?: string
}

export interface ReviewEvent {
  event_id: string
  row_id: string
  audit_id: string
  action: 'confirm' | 'override'
  operator: string
  note: string
  before: Record<string, unknown>
  after: Record<string, unknown>
  created_at: string
}
