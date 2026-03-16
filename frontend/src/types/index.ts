export interface User {
  id: number
  username: string
  role: 'admin' | 'maintainer' | 'viewer'
  created_at: string
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user: User
}

export interface Service {
  id: number
  name: string
  owner: string
  environment: string
  model_name: string
  sensitivity: string
  endpoint_url: string
  status: string
  created_at: string
  updated_at: string
}

export interface ServiceCreate {
  name: string
  owner: string
  environment: string
  model_name: string
  sensitivity: string
  endpoint_url: string
}

export interface TestConnectionResult {
  success: boolean
  latency_ms: number | null
  error: string | null
}

export interface Metric {
  id: number
  service_id: number
  latency_ms: number
  error_rate: number
  quality_score: number
  containment_rate: number
  request_count: number
  timestamp: string
}

export interface EvalResult {
  id: number
  service_id: number
  eval_type: string
  score: number
  details_json: string | null
  drift_flag: boolean
  triggered_by: string
  timestamp: string
}

export interface DriftStatus {
  drift_detected: boolean
  last_eval: {
    id: number
    eval_type: string
    score: number
    timestamp: string
  } | null
  threshold: number
  message?: string
}

export interface Incident {
  id: number
  service_id: number
  created_by: number
  severity: string
  title: string
  symptoms: string
  checklist_json: string | null
  llm_summary: string | null
  llm_root_cause: string | null
  human_approved: boolean
  approved_by: number | null
  maintenance_plan_json: string | null
  status: string
  created_at: string
  updated_at: string
}

export interface IncidentCreate {
  service_id: number
  severity: string
  title: string
  symptoms: string
}

export interface EvalRunStatus {
  id: number
  service_id: number
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled'
  total_questions: number
  completed_questions: number
  current_phase: string
  current_question: string | null
  factuality_score: number | null
  policy_score: number | null
  error_message: string | null
  triggered_by: string
  started_at: string | null
  completed_at: string | null
}

export interface AuditLogEntry {
  id: number
  user_id: number | null
  username: string
  action: string
  target_table: string
  target_id: number | null
  details: string | null
  ip_address: string | null
  timestamp: string
}
