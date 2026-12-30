/**
 * stores/conversationStore.ts
 * ----------------------------
 * Global state for the active conversation.
 * - Messages (user + assistant)
 * - Agent timeline events
 * - Tool calls
 * - Customer profile
 * - Escalation status
 * - Session id (persistent across turns)
 *
 * Designed for live streaming: events arrive one by one and incrementally
 * update the store; components subscribe to slices for fine-grained re-renders.
 */
import { create } from 'zustand'

import type {
  AgentEvent,
  Customer,
  EscalationInfo,
  Message,
  StreamEvent,
  ToolEvent,
} from '@/types/events'
import { uid } from '@/lib/utils'

interface ConversationState {
  // ---- Session ----
  sessionId: string | null
  isStreaming: boolean

  // ---- Domain data ----
  messages: Message[]
  agentEvents: AgentEvent[]
  toolEvents: ToolEvent[]
  customer: Customer
  escalation: EscalationInfo
  liveTranscript: string                  // partial transcript during audio modes
  liveResponse: string                    // partial assistant text (streaming typewriter)
  lastAudioUrl: string | null

  // ---- Actions ----
  reset: () => void
  setSessionId: (id: string) => void
  setStreaming: (on: boolean) => void

  pushUserMessage: (content: string) => string                 // returns id
  pushAssistantMessage: (content?: string, streaming?: boolean) => string

  /** Apply a single backend StreamEvent to the store. */
  applyStreamEvent: (event: StreamEvent) => void
}

const initial: Omit<ConversationState, 'reset' | 'setSessionId' | 'setStreaming' | 'pushUserMessage' | 'pushAssistantMessage' | 'applyStreamEvent'> = {
  sessionId: null,
  isStreaming: false,
  messages: [],
  agentEvents: [],
  toolEvents: [],
  customer: {},
  escalation: { active: false },
  liveTranscript: '',
  liveResponse: '',
  lastAudioUrl: null,
}

export const useConversation = create<ConversationState>((set, get) => ({
  ...initial,

  reset: () => set({ ...initial }),

  setSessionId: (id) => set({ sessionId: id }),
  setStreaming: (on) => set({ isStreaming: on }),

  pushUserMessage: (content) => {
    const id = uid()
    set((s) => ({
      messages: [
        ...s.messages,
        {
          id,
          role: 'user',
          content,
          timestamp: new Date().toISOString(),
        },
      ],
    }))
    return id
  },

  pushAssistantMessage: (content = '', streaming = false) => {
    const id = uid()
    set((s) => ({
      messages: [
        ...s.messages,
        {
          id,
          role: 'assistant',
          content,
          timestamp: new Date().toISOString(),
          streaming,
        },
      ],
    }))
    return id
  },

  applyStreamEvent: (event) => {
    const t = event.type

    if (t === 'session') {
      const sid = event.data?.session_id
      if (sid) set({ sessionId: sid })
      return
    }

    if (t === 'agent_event') {
      const agent = (event.agent as string) || 'unknown'
      set((s) => ({
        agentEvents: [
          ...s.agentEvents,
          {
            id: uid(),
            agent,
            message: event.message || '',
            timestamp: event.timestamp || new Date().toISOString(),
            data: event.data,
          },
        ].slice(-100),

        // Detect customer identification in agent messages
        customer:
          event.message?.includes('Customer identified') && event.data
            ? { ...s.customer, ...(event.data as any) }
            : s.customer,
      }))
      return
    }

    if (t === 'transcript') {
      const text = (event.data?.text as string) || event.message || ''
      set({ liveTranscript: text })
      return
    }

    if (t === 'tool_call') {
      const d = event.data || {}
      set((s) => ({
        toolEvents: [
          ...s.toolEvents,
          {
            id: uid(),
            tool: d.tool || 'unknown',
            arguments: d.arguments,
            timestamp: event.timestamp || new Date().toISOString(),
          },
        ].slice(-50),
      }))
      return
    }

    if (t === 'tool_result') {
      const d = event.data || {}
      set((s) => {
        // Update the last matching tool event with the result
        const events = [...s.toolEvents]
        for (let i = events.length - 1; i >= 0; i--) {
          if (events[i].tool === d.tool && events[i].success === undefined) {
            events[i] = {
              ...events[i],
              success: d.success,
              output: d.output,
              error: d.error,
            }
            break
          }
        }

        // Hydrate customer profile from a successful lookup
        let nextCustomer = s.customer
        if (d.tool === 'lookup_customer' && d.success && d.output?.found) {
          nextCustomer = {
            customer_id: d.output.customer_id,
            full_name: d.output.full_name,
            phone_number: d.output.phone_number,
            city: d.output.city,
          }
        }
        return { toolEvents: events, customer: nextCustomer }
      })
      return
    }

    if (t === 'response_chunk') {
      const text = (event.data?.text as string) || event.message || ''
      const final = event.data?.final === true
      set((s) => ({
        liveResponse: text,
        messages: final
          ? // Final reply → push (or replace the streaming placeholder if any)
            (() => {
              const last = s.messages[s.messages.length - 1]
              if (last && last.role === 'assistant' && last.streaming) {
                const updated = [...s.messages]
                updated[updated.length - 1] = { ...last, content: text, streaming: false }
                return updated
              }
              return [
                ...s.messages,
                {
                  id: uid(),
                  role: 'assistant',
                  content: text,
                  timestamp: new Date().toISOString(),
                  streaming: false,
                },
              ]
            })()
          : s.messages,
      }))
      return
    }

    if (t === 'audio_ready') {
      const path = event.data?.path as string
      if (path) {
        const replayToken = event.timestamp || String(Date.now())
        set({ lastAudioUrl: `/api/audio/file?path=${encodeURIComponent(path)}&v=${encodeURIComponent(replayToken)}` })
      }
      return
    }

    if (t === 'escalation') {
      set({
        escalation: {
          active: true,
          reason: event.data?.reason,
          summary: event.data?.summary,
        },
      })
      return
    }

    if (t === 'done' || t === 'turn_end') {
      // Push user message from the live transcript if one was captured
      const transcript = get().liveTranscript
      if (transcript) {
        const last = get().messages[get().messages.length - 1]
        // Avoid duplicating: only push if we haven't already
        if (!last || last.role !== 'user' || last.content !== transcript) {
          // Insert before the assistant reply if present
          set((s) => {
            const lastMsg = s.messages[s.messages.length - 1]
            const userMsg: Message = {
              id: uid(),
              role: 'user',
              content: transcript,
              timestamp: new Date().toISOString(),
            }
            if (lastMsg?.role === 'assistant') {
              const arr = [...s.messages]
              arr.splice(arr.length - 1, 0, userMsg)
              return { messages: arr }
            }
            return { messages: [...s.messages, userMsg] }
          })
        }
      }
      set({ liveTranscript: '', liveResponse: '', isStreaming: false })
      return
    }

    if (t === 'error') {
      set((s) => ({
        agentEvents: [
          ...s.agentEvents,
          {
            id: uid(),
            agent: 'system',
            message: `❌ ${event.message || 'Erreur'}`,
            timestamp: new Date().toISOString(),
          },
        ],
        isStreaming: false,
      }))
      return
    }
  },
}))
