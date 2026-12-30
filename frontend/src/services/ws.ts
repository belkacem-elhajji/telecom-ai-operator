/**
 * services/ws.ts
 * ---------------
 * WebSocket client wrapper for /ws/call/{session_id}.
 * Auto-reconnect, JSON message helpers, typed event handlers.
 *
 * Phase 3 will fully use this. Phase 2 only needs the type signatures.
 */
import type { StreamEvent } from '@/types/events'

export type WSMessage =
  | { type: 'text'; data: string }
  | { type: 'audio'; data: string; format?: string }
  | { type: 'ping' }
  | { type: 'end_call' }

export interface CallWSOptions {
  onEvent?: (event: StreamEvent) => void
  onOpen?: () => void
  onClose?: (code: number) => void
  onError?: (err: Event) => void
}

export class CallWebSocket {
  private ws: WebSocket | null = null
  private opts: CallWSOptions
  private url: string

  constructor(sessionId: string, opts: CallWSOptions = {}) {
    this.opts = opts
    // Use the current host so it works through Vite proxy + behind any reverse proxy
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    this.url = `${protocol}//${window.location.host}/ws/call/${sessionId || 'new'}`
  }

  connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      try {
        this.ws = new WebSocket(this.url)
      } catch (err) {
        reject(err)
        return
      }
      this.ws.onopen = () => {
        this.opts.onOpen?.()
        resolve()
      }
      this.ws.onmessage = (e) => {
        try {
          const event = JSON.parse(e.data) as StreamEvent
          this.opts.onEvent?.(event)
        } catch {}
      }
      this.ws.onclose = (e) => {
        this.opts.onClose?.(e.code)
      }
      this.ws.onerror = (e) => {
        this.opts.onError?.(e)
        reject(e)
      }
    })
  }

  send(msg: WSMessage): void {
    if (this.ws?.readyState !== WebSocket.OPEN) return
    this.ws.send(JSON.stringify(msg))
  }

  sendText(text: string): void {
    this.send({ type: 'text', data: text })
  }

  async sendAudio(blob: Blob, format = '.webm'): Promise<void> {
    const buf = await blob.arrayBuffer()
    const b64 = arrayBufferToBase64(buf)
    this.send({ type: 'audio', data: b64, format })
  }

  ping(): void { this.send({ type: 'ping' }) }
  endCall(): void { this.send({ type: 'end_call' }) }

  close(): void {
    this.ws?.close()
    this.ws = null
  }

  get isOpen(): boolean {
    return this.ws?.readyState === WebSocket.OPEN
  }
}


// =============================================================================
// Helpers
// =============================================================================
/**
 * Convert an ArrayBuffer to a base64 string in chunks.
 *
 * The naive `btoa(String.fromCharCode(...bytes))` call passes thousands of
 * arguments to `fromCharCode` at once, which overflows the JS call stack as
 * soon as the audio is longer than ~50 KB. We process in 32 KB chunks so it
 * works for any blob size.
 */
function arrayBufferToBase64(buf: ArrayBuffer): string {
  const bytes = new Uint8Array(buf)
  const CHUNK_SIZE = 0x8000 // 32 KB
  let binary = ''
  for (let i = 0; i < bytes.length; i += CHUNK_SIZE) {
    const slice = bytes.subarray(i, i + CHUNK_SIZE)
    binary += String.fromCharCode.apply(null, Array.from(slice))
  }
  return btoa(binary)
}
