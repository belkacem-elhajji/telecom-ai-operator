/**
 * hooks/useChatStream.ts
 * -----------------------
 * Drives a streaming chat turn:
 *   1. Push user message immediately (optimistic).
 *   2. Push a streaming placeholder assistant message.
 *   3. Open SSE stream, route events to the conversation store.
 *   4. Update placeholder content as response_chunk events arrive.
 *   5. Finalize on 'done' event.
 */
import { useCallback, useRef } from 'react'

import { useConversation } from '@/stores/conversationStore'
import { streamChat } from '@/services/sse'

export function useChatStream() {
  const abortRef = useRef<AbortController | null>(null)

  const {
    sessionId,
    setStreaming,
    pushUserMessage,
    applyStreamEvent,
  } = useConversation()

  const sendMessage = useCallback(
    async (text: string) => {
      const trimmed = text.trim()
      if (!trimmed) return

      // Cancel any in-flight stream
      abortRef.current?.abort()
      const controller = new AbortController()
      abortRef.current = controller

      setStreaming(true)

      // 1. Optimistic user bubble
      pushUserMessage(trimmed)

      try {
        const stream = streamChat(
          { session_id: sessionId, message: trimmed },
          { signal: controller.signal }
        )
        for await (const event of stream) {
          applyStreamEvent(event)
        }
      } catch (err: any) {
        if (err.name !== 'AbortError') {
          applyStreamEvent({
            type: 'error',
            message: err.message || 'Erreur de connexion',
          })
        }
      } finally {
        setStreaming(false)
      }
    },
    [sessionId, setStreaming, pushUserMessage, applyStreamEvent]
  )

  const cancel = useCallback(() => {
    abortRef.current?.abort()
    setStreaming(false)
  }, [setStreaming])

  return { sendMessage, cancel }
}
