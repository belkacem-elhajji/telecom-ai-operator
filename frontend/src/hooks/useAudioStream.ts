/**
 * hooks/useAudioStream.ts
 * ------------------------
 * Streams an audio blob to /api/audio/stream and routes events to the store.
 * Equivalent to useChatStream but for audio input.
 */
import { useCallback, useRef } from 'react'

import { streamAudio } from '@/services/sse'
import { useConversation } from '@/stores/conversationStore'

export function useAudioStream() {
  const abortRef = useRef<AbortController | null>(null)
  const { sessionId, setStreaming, applyStreamEvent } = useConversation()

  const sendAudio = useCallback(
    async (blob: Blob) => {
      if (!blob || blob.size < 100) {
        // Ignore very small blobs that are likely just headers with no audio
        console.warn('Audio blob too small:', blob.size)
        return
      }

      abortRef.current?.abort()
      const controller = new AbortController()
      abortRef.current = controller

      setStreaming(true)

      try {
        const stream = streamAudio(blob, sessionId, { signal: controller.signal })
        for await (const event of stream) {
          applyStreamEvent(event)
        }
      } catch (err: any) {
        if (err.name !== 'AbortError') {
          console.error('Audio streaming error:', err)
          applyStreamEvent({
            type: 'error',
            message: err.message || 'Erreur de connexion',
          })
        }
      } finally {
        setStreaming(false)
      }
    },
    [sessionId, setStreaming, applyStreamEvent]
  )

  const cancel = useCallback(() => {
    abortRef.current?.abort()
    setStreaming(false)
  }, [setStreaming])

  return { sendAudio, cancel }
}
