/**
 * hooks/useVoiceActivity.ts
 * --------------------------
 * Browser-side Voice Activity Detection with **adaptive thresholds**.
 *
 * Strategy
 * --------
 * 1. On start, sample ambient noise for ~800ms → compute baseline RMS.
 * 2. Derive runtime thresholds from baseline:
 *      speechThreshold  = max(0.05, baseline * 3.5)
 *      silenceThreshold = max(0.025, baseline * 1.5)
 *    This makes the VAD work on noisy laptops + quiet studios alike.
 *
 * 3. Once calibrated, classify each audio frame:
 *      - level > speechThreshold for >= speechMinMs   → speaking
 *      - level < silenceThreshold for >= silenceMinMs → silence after speech
 *
 * 4. Safety: maxSpeechMs caps a single utterance (prevents getting stuck).
 *
 * Debug
 * -----
 * Enable verbose logs in the browser console with:
 *   localStorage.setItem('VAD_DEBUG', '1')
 * Then reload the page. Every ~250ms you'll see the audio level + state.
 */
import { useCallback, useEffect, useRef, useState } from 'react'

export type VadState = 'inactive' | 'calibrating' | 'listening' | 'speaking' | 'cooldown'

interface UseVoiceActivityOptions {
  onSpeechStart?: () => void
  onSilenceDetected?: () => void
  onLevel?: (level: number) => void

  // Manual overrides (rare — auto-calibration is usually enough)
  speechThreshold?: number
  silenceThreshold?: number
  speechMinMs?: number
  silenceMinMs?: number
  maxSpeechMs?: number               // hard cap on a single turn (default 8s)
  calibrationMs?: number             // ambient sampling window (default 800ms)
}

const DEFAULTS = {
  speechMinMs: 120,
  silenceMinMs: 1100,
  maxSpeechMs: 10000,
  calibrationMs: 500,
  minSpeechThreshold: 0.018,
  minSilenceThreshold: 0.012,
}

function isDebug(): boolean {
  try { return localStorage.getItem('VAD_DEBUG') === '1' } catch { return false }
}

export function useVoiceActivity(opts: UseVoiceActivityOptions = {}) {
  const [state, setState] = useState<VadState>('inactive')
  const [error, setError] = useState<string | null>(null)

  const streamRef = useRef<MediaStream | null>(null)
  const audioCtxRef = useRef<AudioContext | null>(null)
  const analyserRef = useRef<AnalyserNode | null>(null)
  const rafRef = useRef<number | null>(null)

  // Per-run state (refs to avoid re-creating the rAF callback)
  const speechThresholdRef = useRef<number>(0)
  const silenceThresholdRef = useRef<number>(0)
  const speechStartedAtRef = useRef<number | null>(null)
  const silenceStartedAtRef = useRef<number | null>(null)
  const speakingSinceRef = useRef<number | null>(null)
  const isSpeakingRef = useRef(false)
  const cooldownRef = useRef(false)

  // Calibration buffer
  const calibrationLevelsRef = useRef<number[]>([])
  const calibrationStartRef = useRef<number>(0)

  // Debug throttling
  const lastLogAtRef = useRef<number>(0)

  const cleanup = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current)
      rafRef.current = null
    }
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
    audioCtxRef.current?.close().catch(() => {})
    audioCtxRef.current = null
    analyserRef.current = null
    speechStartedAtRef.current = null
    silenceStartedAtRef.current = null
    speakingSinceRef.current = null
    isSpeakingRef.current = false
    cooldownRef.current = false
    calibrationLevelsRef.current = []
  }, [])

  const start = useCallback(async () => {
    if (state !== 'inactive') return
    setError(null)

    const cfg = { ...DEFAULTS, ...opts }
    const debug = isDebug()

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      })
      streamRef.current = stream

      const AudioCtx = window.AudioContext || (window as any).webkitAudioContext
      const ctx = new AudioCtx()
      const source = ctx.createMediaStreamSource(stream)
      const analyser = ctx.createAnalyser()
      analyser.fftSize = 512
      source.connect(analyser)
      audioCtxRef.current = ctx
      analyserRef.current = analyser

      const data = new Uint8Array(analyser.frequencyBinCount)
      calibrationStartRef.current = Date.now()
      calibrationLevelsRef.current = []
      let calibrating = true

      setState('calibrating')
      if (debug) console.log('[VAD] 🎚️  Calibrating ambient noise for', cfg.calibrationMs, 'ms — stay silent!')

      const tick = () => {
        const a = analyserRef.current
        if (!a) return
        a.getByteTimeDomainData(data)

        let sum = 0
        for (let i = 0; i < data.length; i++) {
          const v = (data[i] - 128) / 128
          sum += v * v
        }
        const level = Math.sqrt(sum / data.length)
        opts.onLevel?.(Math.min(1, level * 2.5))

        const now = Date.now()

        // ---------- CALIBRATION PHASE ----------
        if (calibrating) {
          calibrationLevelsRef.current.push(level)
          if (now - calibrationStartRef.current >= cfg.calibrationMs) {
            // Compute baseline (mean of the bottom 70% of samples → robust to brief noises)
            const sorted = [...calibrationLevelsRef.current].sort((a, b) => a - b)
            const keep = sorted.slice(0, Math.max(1, Math.floor(sorted.length * 0.7)))
            const baseline = keep.reduce((a, b) => a + b, 0) / keep.length

            speechThresholdRef.current = Math.max(cfg.minSpeechThreshold, baseline * 2.2)
            silenceThresholdRef.current = Math.max(cfg.minSilenceThreshold, baseline * 1.3)

            if (debug) {
              console.log('[VAD] ✅ Calibration done.',
                'baseline=', baseline.toFixed(4),
                'speechThreshold=', speechThresholdRef.current.toFixed(4),
                'silenceThreshold=', silenceThresholdRef.current.toFixed(4))
            }
            calibrating = false
            setState('listening')
          }
          rafRef.current = requestAnimationFrame(tick)
          return
        }

        // ---------- DETECTION PHASE ----------
        const speechThreshold = speechThresholdRef.current
        const silenceThreshold = silenceThresholdRef.current

        // Periodic debug log
        if (debug && now - lastLogAtRef.current > 250) {
          lastLogAtRef.current = now
          console.log(
            '[VAD]',
            'level=', level.toFixed(3),
            '|', isSpeakingRef.current ? '🗣️  SPEAKING' : '🤫 quiet',
            '| sp_thr=', speechThreshold.toFixed(3),
            '| si_thr=', silenceThreshold.toFixed(3)
          )
        }

        if (cooldownRef.current) {
          rafRef.current = requestAnimationFrame(tick)
          return
        }

        if (level >= speechThreshold) {
          // ----- Above SPEECH threshold -----
          silenceStartedAtRef.current = null
          if (speechStartedAtRef.current === null) {
            speechStartedAtRef.current = now
          } else if (
            !isSpeakingRef.current &&
            now - speechStartedAtRef.current >= cfg.speechMinMs
          ) {
            isSpeakingRef.current = true
            speakingSinceRef.current = now
            setState('speaking')
            if (debug) console.log('[VAD] 🟣 onSpeechStart()')
            opts.onSpeechStart?.()
          }
        } else if (level <= silenceThreshold) {
          // ----- Below SILENCE threshold -----
          speechStartedAtRef.current = null
          if (isSpeakingRef.current) {
            if (silenceStartedAtRef.current === null) {
              silenceStartedAtRef.current = now
              if (debug) console.log('[VAD] 🟡 silence started, waiting', cfg.silenceMinMs, 'ms…')
            } else if (now - silenceStartedAtRef.current >= cfg.silenceMinMs) {
              isSpeakingRef.current = false
              silenceStartedAtRef.current = null
              speakingSinceRef.current = null
              cooldownRef.current = true
              setState('cooldown')
              if (debug) console.log('[VAD] 🟢 onSilenceDetected() — end of turn')
              opts.onSilenceDetected?.()
            }
          }
        }

        // ----- Safety: hard cap on a single utterance -----
        if (
          isSpeakingRef.current &&
          speakingSinceRef.current !== null &&
          now - speakingSinceRef.current >= cfg.maxSpeechMs
        ) {
          isSpeakingRef.current = false
          silenceStartedAtRef.current = null
          speakingSinceRef.current = null
          cooldownRef.current = true
          setState('cooldown')
          if (debug) console.log('[VAD] ⏱️  maxSpeechMs reached, forcing end of turn')
          opts.onSilenceDetected?.()
        }

        rafRef.current = requestAnimationFrame(tick)
      }

      rafRef.current = requestAnimationFrame(tick)
    } catch (e: any) {
      cleanup()
      setState('inactive')
      setError(
        e.name === 'NotAllowedError' ? 'Permission micro refusée.' : e.message || 'VAD start error'
      )
    }
  }, [state, opts, cleanup])

  const stop = useCallback(() => {
    cleanup()
    setState('inactive')
  }, [cleanup])

  const resume = useCallback(() => {
    cooldownRef.current = false
    if (streamRef.current && audioCtxRef.current) {
      setState('listening')
    }
  }, [])

  useEffect(() => () => cleanup(), [cleanup])

  return { state, error, start, stop, resume }
}
