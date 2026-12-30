/**
 * hooks/useMediaRecorder.ts
 * --------------------------
 * Browser-native audio recording via MediaRecorder API.
 *
 * State machine:
 *   idle → requesting → recording → stopping → idle (with blob)
 *
 * Produces a WebM/Opus blob (high quality, ~50 KB/s) that Whisper can decode.
 */
import { useCallback, useEffect, useRef, useState } from 'react'

type RecorderState = 'idle' | 'requesting' | 'recording' | 'stopping' | 'error'

interface UseMediaRecorderOptions {
  /** Called once the recording is stopped, with the resulting blob */
  onStop?: (blob: Blob, durationMs: number) => void
  /** Called with the live audio level (0..1) for visualizers */
  onLevel?: (level: number) => void
}

export function useMediaRecorder(opts: UseMediaRecorderOptions = {}) {
  const [state, setState] = useState<RecorderState>('idle')
  const [error, setError] = useState<string | null>(null)
  const [durationMs, setDurationMs] = useState(0)

  const recorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const streamRef = useRef<MediaStream | null>(null)
  const stateRef = useRef<RecorderState>('idle')
  const startedAtRef = useRef<number>(0)
  const cancelledRef = useRef(false)
  const tickerRef = useRef<number | null>(null)
  const mimeTypeRef = useRef<string>('audio/webm') // Track the actual mime type used

  // Level metering
  const audioCtxRef = useRef<AudioContext | null>(null)
  const analyserRef = useRef<AnalyserNode | null>(null)
  const levelRafRef = useRef<number | null>(null)

  const setRecorderState = useCallback((next: RecorderState) => {
    stateRef.current = next
    setState(next)
  }, [])

  const cleanupStream = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
    if (levelRafRef.current !== null) {
      cancelAnimationFrame(levelRafRef.current)
      levelRafRef.current = null
    }
    audioCtxRef.current?.close().catch(() => {})
    audioCtxRef.current = null
    analyserRef.current = null
    mimeTypeRef.current = 'audio/webm' // Reset to default
    if (tickerRef.current !== null) {
      clearInterval(tickerRef.current)
      tickerRef.current = null
    }
  }, [])

  const startLevelMeter = useCallback(
    (stream: MediaStream) => {
      try {
        const AudioCtx =
          window.AudioContext ||
          (window as any).webkitAudioContext
        const ctx = new AudioCtx()
        const source = ctx.createMediaStreamSource(stream)
        const analyser = ctx.createAnalyser()
        analyser.fftSize = 512
        source.connect(analyser)
        audioCtxRef.current = ctx
        analyserRef.current = analyser

        const data = new Uint8Array(analyser.frequencyBinCount)
        const tick = () => {
          if (!analyserRef.current) return
          analyserRef.current.getByteTimeDomainData(data)
          // RMS-based level
          let sum = 0
          for (let i = 0; i < data.length; i++) {
            const v = (data[i] - 128) / 128
            sum += v * v
          }
          const rms = Math.sqrt(sum / data.length)
          opts.onLevel?.(Math.min(1, rms * 2.5))
          levelRafRef.current = requestAnimationFrame(tick)
        }
        levelRafRef.current = requestAnimationFrame(tick)
      } catch (e) {
        // Level metering is best-effort
        console.warn('Audio level metering unavailable', e)
      }
    },
    [opts]
  )

  const start = useCallback(async () => {
    if (stateRef.current !== 'idle' && stateRef.current !== 'error') return
    setError(null)
    setRecorderState('requesting')
    cancelledRef.current = false
    chunksRef.current = []

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      })
      streamRef.current = stream

      // Pick the best supported mime type
      const mimeCandidates = [
        'audio/webm;codecs=opus',
        'audio/webm',
        'audio/ogg;codecs=opus',
        'audio/mp4',
      ]
      const mimeType = mimeCandidates.find((m) =>
        MediaRecorder.isTypeSupported(m)
      ) || ''
      mimeTypeRef.current = mimeType || 'audio/webm'

      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
      recorderRef.current = recorder

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunksRef.current.push(e.data)
      }

      recorder.onstop = () => {
        const wasCancelled = cancelledRef.current
        cancelledRef.current = false
        const blob = new Blob(chunksRef.current, {
          type: mimeTypeRef.current,
        })
        const duration = Date.now() - startedAtRef.current
        cleanupStream()
        setRecorderState('idle')
        if (wasCancelled) {
          chunksRef.current = []
          setDurationMs(0)
          return
        }
        opts.onStop?.(blob, duration)
      }

      recorder.onerror = (e: any) => {
        cleanupStream()
        setRecorderState('error')
        setError(e?.error?.message || 'Recorder error')
      }

      startedAtRef.current = Date.now()
      tickerRef.current = window.setInterval(() => {
        setDurationMs(Date.now() - startedAtRef.current)
      }, 100)

      startLevelMeter(stream)
      recorder.start(250) // collect chunks every 250ms
      setRecorderState('recording')
      setDurationMs(0)
    } catch (e: any) {
      cleanupStream()
      setRecorderState('error')
      setError(
        e.name === 'NotAllowedError'
          ? "Permission micro refusée. Autorisez l'accès au microphone dans votre navigateur."
          : e.message || 'Impossible d\'accéder au microphone'
      )
    }
  }, [cleanupStream, startLevelMeter, opts, setRecorderState])

  const stop = useCallback(() => {
    if (stateRef.current !== 'recording') return
    setRecorderState('stopping')
    try {
      recorderRef.current?.requestData()
      recorderRef.current?.stop()
    } catch {
      cleanupStream()
      setRecorderState('idle')
    }
  }, [cleanupStream, setRecorderState])

  const cancel = useCallback(() => {
    cancelledRef.current = true
    chunksRef.current = []
    try {
      recorderRef.current?.stop()
    } catch {}
    cleanupStream()
    setRecorderState('idle')
    setDurationMs(0)
  }, [cleanupStream, setRecorderState])

  // Cleanup on unmount
  useEffect(() => () => cleanupStream(), [cleanupStream])

  return {
    state,
    error,
    durationMs,
    isRecording: state === 'recording',
    isRequesting: state === 'requesting',
    start,
    stop,
    cancel,
  }
}
