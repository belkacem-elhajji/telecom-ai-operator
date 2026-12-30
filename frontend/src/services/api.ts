/**
 * services/api.ts
 * ----------------
 * Thin fetch wrapper for the FastAPI backend. Throws on non-2xx responses.
 *
 * All endpoints are proxied through Vite (see vite.config.ts), so calls
 * use relative paths and work in dev + prod without modification.
 */
import type {
  ChatResponse,
  HealthResponse,
  SessionListItem,
} from '@/types/events'

const JSON_HEADERS = { 'Content-Type': 'application/json' }

export interface RealtimeConfig {
  voice_provider: string
  trial_seconds?: number
  trial_used?: boolean
  realtime_enabled: boolean
  has_api_key: boolean
  model: string
  voice: string
  language: string
  reasoning_effort: string
  local_whisper_enabled: boolean
}

export interface RealtimeOfferResponse {
  sdp: string
  model: string
  voice: string
}

export interface TurnResponse {
  exact_reply?: boolean
  reply_audio?: string | null
  success: boolean
  session_id: string
  call_id: string
  status: string
  response: string
  transcript: string
  intent?: string | null
  entities: Record<string, any>
  tool_calls: Record<string, any>[]
  tool_results: Record<string, any>[]
  agent_events: Record<string, any>[]
  escalated: boolean
  escalation_reason?: string | null
  handoff_summary?: string | null
  outcome: string
  error?: string | null
}

class ApiError extends Error {
  constructor(public status: number, public body: any) {
    super(`API error ${status}: ${JSON.stringify(body).slice(0, 200)}`)
    this.name = 'ApiError'
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(path, init)
  const contentType = res.headers.get('content-type') || ''
  const body = contentType.includes('application/json')
    ? await res.json().catch(() => ({}))
    : await res.text()
  if (!res.ok) throw new ApiError(res.status, body)
  return body as T
}

// =============================================================================
// Public API
// =============================================================================
export const api = {
  // ---- Health ----
  health: () => request<HealthResponse>('/api/health'),

  // ---- Chat (one-shot) ----
  chat: (sessionId: string | null, message: string) =>
    request<ChatResponse>('/api/chat', {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify({ session_id: sessionId, message }),
    }),

  // ---- Audio (one-shot upload) ----
  audio: async (sessionId: string | null, file: Blob, filename = 'recording.wav') => {
    const fd = new FormData()
    fd.append('audio_file', file, filename)
    if (sessionId) fd.append('session_id', sessionId)
    return request<{
      session_id: string
      transcript: string
      response: string
      audio_url?: string | null
      escalated: boolean
      handoff_summary?: string | null
      call_id: string
    }>('/api/audio', { method: 'POST', body: fd })
  },

  // ---- Sessions ----
  listSessions: () => request<SessionListItem[]>('/api/sessions'),
  getSession: (id: string) => request<any>(`/api/sessions/${id}`),
  deleteSession: (id: string) =>
    request<{ deleted: boolean }>(`/api/sessions/${id}`, { method: 'DELETE' }),

  // ---- Handoffs ----
  listHandoffs: () => request<{ queue: any[]; total: number }>('/api/handoffs'),

  // ---- OpenAI Realtime WebRTC ----
  realtimeConfig: () => request<RealtimeConfig>('/api/realtime/config'),
  realtimeOffer: (sdp: string) =>
    request<RealtimeOfferResponse>('/api/realtime/webrtc/offer', {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify({ sdp }),
    }),
  realtimeTool: (name: string, args: Record<string, any>) =>
    request<{ name: string; output: Record<string, any> }>('/api/realtime/tool', {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify({ name, arguments: args }),
    }),

  callTurn: (callId: string | null, sessionId: string | null, text: string, channel = 'chat') =>
    request<TurnResponse>(callId ? `/api/calls/${callId}/turn` : '/api/calls/turn', {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify({ session_id: sessionId, text, channel }),
    }),

  endCall: (callId: string, sessionId: string | null) =>
    request<TurnResponse>(`/api/calls/${callId}/end`, {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify({ session_id: sessionId }),
    }),
}

export { ApiError }
