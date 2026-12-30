/**
 * services/sse.ts
 * ----------------
 * Server-Sent Events client that supports POST bodies.
 *
 * The browser's `EventSource` only does GET, so we use `fetch` + the
 * Response body as a ReadableStream and parse the SSE wire format manually.
 *
 * Usage:
 *   const stream = streamChat({ session_id, message }, { signal })
 *   for await (const event of stream) {
 *     console.log(event.type, event)
 *   }
 */
import type { StreamEvent } from '@/types/events'

interface StreamOptions {
  signal?: AbortSignal
}

/** Stream the /api/chat/stream endpoint. Yields parsed StreamEvents. */
export async function* streamChat(
  body: { session_id?: string | null; message: string },
  opts: StreamOptions = {}
): AsyncGenerator<StreamEvent> {
  const res = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal: opts.signal,
  })
  if (!res.ok || !res.body) {
    throw new Error(`SSE error ${res.status}`)
  }
  yield* parseSSE(res.body, opts.signal)
}

/** Stream the /api/audio/stream endpoint (multipart upload + SSE). */
export async function* streamAudio(
  file: Blob,
  sessionId: string | null,
  opts: StreamOptions = {}
): AsyncGenerator<StreamEvent> {
  const fd = new FormData()
  
  // Determine the correct file extension based on the blob's MIME type
  let fileExt = 'recording.wav'
  if (file.type.includes('webm')) {
    fileExt = 'recording.webm'
  } else if (file.type.includes('ogg')) {
    fileExt = 'recording.ogg'
  } else if (file.type.includes('mp4')) {
    fileExt = 'recording.mp4'
  } else if (file.type.includes('mpeg')) {
    fileExt = 'recording.mp3'
  }
  
  fd.append('audio_file', file, fileExt)
  if (sessionId) fd.append('session_id', sessionId)

  if (file.size > 8 * 1024 * 1024) throw new Error('Fichier trop volumineux (8 Mo maximum).')
  const res = await fetch('/api/audio/stream', {
    method: 'POST',
    body: fd,
    signal: opts.signal,
  })
  if (!res.ok || !res.body) {
    throw new Error(`SSE error ${res.status}`)
  }
  yield* parseSSE(res.body, opts.signal)
}

// =============================================================================
// SSE parser
// =============================================================================
async function* parseSSE(
  body: ReadableStream<Uint8Array>,
  signal?: AbortSignal
): AsyncGenerator<StreamEvent> {
  const reader = body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  try {
    while (true) {
      if (signal?.aborted) {
        await reader.cancel()
        return
      }
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })

      // SSE messages are separated by a blank line
      let sepIndex: number
      while ((sepIndex = buffer.indexOf('\n\n')) !== -1) {
        const rawMessage = buffer.slice(0, sepIndex)
        buffer = buffer.slice(sepIndex + 2)

        // Each message can have multiple data: lines (concatenate them)
        const dataLines = rawMessage
          .split('\n')
          .filter((l) => l.startsWith('data:'))
          .map((l) => l.slice(5).trim())

        if (dataLines.length === 0) continue
        const payload = dataLines.join('\n')

        try {
          const event = JSON.parse(payload) as StreamEvent
          yield event
        } catch {
          // Ignore malformed payload — backend should never send this but be defensive
        }
      }
    }

    // Flush remaining buffer
    if (buffer.trim().startsWith('data:')) {
      const payload = buffer
        .split('\n')
        .filter((l) => l.startsWith('data:'))
        .map((l) => l.slice(5).trim())
        .join('\n')
      if (payload) {
        try { yield JSON.parse(payload) as StreamEvent } catch {}
      }
    }
  } finally {
    try { reader.releaseLock() } catch {}
  }
}
