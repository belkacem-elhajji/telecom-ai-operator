// =============================================================================
// Stream event types — mirror backend src/orchestration/event_bus.py
// =============================================================================
export type AgentName =
  | 'orchestrator'
  | 'voice_agent'
  | 'intent_agent'
  | 'tool_agent'
  | 'action_agent'
  | 'escalation_agent'
  | 'reporter_agent'

export type StreamEventType =
  | 'session'
  | 'agent_event'
  | 'transcript'
  | 'tool_call'
  | 'tool_result'
  | 'response_chunk'
  | 'audio_ready'
  | 'escalation'
  | 'done'
  | 'error'
  | 'turn_end'
  | 'ready'
  | 'pong'
  | 'call_ended'

export interface StreamEvent {
  type: StreamEventType
  agent?: AgentName | string
  message?: string
  data?: Record<string, any>
  timestamp?: string
}

// =============================================================================
// Domain models
// =============================================================================
export interface Customer {
  customer_id?: number | null
  full_name?: string | null
  phone_number?: string | null
  city?: string | null
}

export interface Message {
  id: string                          // local UUID for React keys
  role: 'user' | 'assistant'
  content: string
  timestamp: string                   // ISO
  audio_url?: string | null
  escalated?: boolean
  streaming?: boolean                 // true while the response is being typed in
}

export interface AgentEvent {
  id: string
  agent: string
  message: string
  timestamp: string
  data?: Record<string, any>
}

export interface ToolEvent {
  id: string
  tool: string
  arguments?: Record<string, any>
  success?: boolean
  output?: Record<string, any> | null
  error?: string | null
  timestamp: string
}

export interface EscalationInfo {
  active: boolean
  reason?: string
  summary?: string
}

// =============================================================================
// API responses
// =============================================================================
export interface HealthResponse {
  status: 'ok' | 'degraded' | 'down'
  live_trial?: boolean
  offline_demo: boolean
  database_ok: boolean
  mysql: boolean
  groq: boolean
  tts: boolean
  whisper_model: string
  version: string
}

export interface ChatResponse {
  session_id: string
  response: string
  audio_url?: string | null
  escalated: boolean
  handoff_summary?: string | null
  transcript: string
  call_id: string
}

export interface SessionListItem {
  session_id: string
  customer_name?: string | null
  message_count: number
  escalated: boolean
  last_active: string
}
