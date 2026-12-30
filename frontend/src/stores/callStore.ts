/**
 * stores/callStore.ts
 * --------------------
 * Global call session store. ONE WebSocket per app, accessible by any component.
 *
 * This replaces the previous per-component useCallSession hook which was
 * accidentally creating multiple sessions when the call layout swapped from
 * "no messages → CallPanel" to "with messages → CompactCallControls", causing
 * the WebSocket to be torn down mid-turn.
 */
import { create } from 'zustand'

import { CallWebSocket } from '@/services/ws'
import { useConversation } from '@/stores/conversationStore'

export type CallPhase =
  | 'idle'
  | 'connecting'
  | 'listening'
  | 'user_speaking'
  | 'processing'
  | 'ai_speaking'
  | 'ended'
  | 'error'

interface CallStoreState {
  ws: CallWebSocket | null
  phase: CallPhase
  error: string | null

  startCall: () => Promise<void>
  endCall: () => void
  sendAudio: (blob: Blob) => Promise<void>
  notifyUserSpeaking: () => void
  notifyAiFinished: () => void
  reset: () => void
}

export const useCallStore = create<CallStoreState>((set, get) => ({
  ws: null,
  phase: 'idle',
  error: null,

  reset: () => {
    const { ws } = get()
    try { ws?.close() } catch {}
    set({ ws: null, phase: 'idle', error: null })
  },

  startCall: async () => {
    const { phase, ws: existing } = get()
    if (phase === 'connecting' || phase === 'listening' ||
        phase === 'user_speaking' || phase === 'processing' ||
        phase === 'ai_speaking') {
      return  // already in a call
    }

    // Clean up any previous WS
    try { existing?.close() } catch {}

    const conv = useConversation.getState()
    set({ phase: 'connecting', error: null })

    const ws = new CallWebSocket(conv.sessionId || 'new', {
      onEvent: (event) => {
        // Route to the conversation store first
        useConversation.getState().applyStreamEvent(event)

        switch (event.type) {
          case 'session': {
            const sid = event.data?.session_id
            if (sid) useConversation.getState().setSessionId(sid)
            break
          }
          case 'ready':
            set({ phase: 'listening' })
            break
          case 'transcript':
            set({ phase: 'processing' })
            useConversation.getState().setStreaming(true)
            break
          case 'audio_ready':
            set({ phase: 'ai_speaking' })
            break
          case 'response_chunk':
            // If we get the final response without TTS audio, prepare to resume
            if (event.data?.final && !useConversation.getState().lastAudioUrl) {
              set({ phase: 'listening' })
            }
            break
          case 'turn_end':
          case 'done':
            useConversation.getState().setStreaming(false)
            // If no audio was generated, immediately resume listening
            const { phase: p } = get()
            if (p !== 'ai_speaking') {
              set({ phase: 'listening' })
            }
            break
          case 'error':
            set({ phase: 'error', error: event.message || 'Erreur' })
            break
          case 'call_ended':
            set({ phase: 'ended', ws: null })
            try { ws.close() } catch {}
            break
        }
      },
      onClose: () => {
        const { phase: p } = get()
        if (p !== 'ended' && p !== 'error') {
          set({ phase: 'ended', ws: null })
        }
      },
      onError: () => {
        set({ phase: 'error', error: 'Connexion WebSocket perdue.', ws: null })
      },
    })

    set({ ws })
    try {
      await ws.connect()
    } catch (e: any) {
      set({ phase: 'error', error: e?.message || 'Connexion impossible', ws: null })
    }
  },

  endCall: () => {
    const { ws } = get()
    try { ws?.endCall() } catch {}
    try { ws?.close() } catch {}
    set({ ws: null, phase: 'ended' })
    useConversation.getState().setStreaming(false)
  },

  sendAudio: async (blob) => {
    const { ws } = get()
    if (!ws?.isOpen) return
    set({ phase: 'processing' })
    useConversation.getState().setStreaming(true)
    const fmt = blob.type.includes('webm')
      ? '.webm'
      : blob.type.includes('ogg')
      ? '.ogg'
      : blob.type.includes('mp4')
      ? '.mp4'
      : '.wav'
    await ws.sendAudio(blob, fmt)
  },

  notifyUserSpeaking: () => {
    const { phase } = get()
    if (phase === 'listening') set({ phase: 'user_speaking' })
  },

  notifyAiFinished: () => {
    const { phase } = get()
    if (phase === 'ai_speaking') set({ phase: 'listening' })
  },
}))


/**
 * Drop-in replacement for the old useCallSession() hook so we don't have to
 * touch every component. Selects from the global store + returns helpers.
 */
export function useCallSession() {
  const phase = useCallStore((s) => s.phase)
  const error = useCallStore((s) => s.error)
  const ws = useCallStore((s) => s.ws)
  const startCall = useCallStore((s) => s.startCall)
  const endCall = useCallStore((s) => s.endCall)
  const sendAudio = useCallStore((s) => s.sendAudio)
  const notifyUserSpeaking = useCallStore((s) => s.notifyUserSpeaking)
  const notifyAiFinished = useCallStore((s) => s.notifyAiFinished)

  return {
    phase,
    error,
    isOpen: !!ws?.isOpen,
    startCall,
    endCall,
    sendAudio,
    notifyUserSpeaking,
    notifyAiFinished,
  }
}
