import { useCallback, useEffect, useRef, useState } from 'react'

import type { CallPhase } from '@/hooks/useCallSession'
import { useMediaRecorder } from '@/hooks/useMediaRecorder'

const RECORD_TIMEOUT_MS = 6000
const SILENCE_MS = 1500
const MIN_SPEECH_MS = 350
const MIN_SEND_DURATION_MS = 900
const MIN_SEND_BLOB_SIZE = 4000
const SPEECH_THRESHOLD = 0.02
const RESTART_DELAY_MS = 120

interface UseRealtimeTurnRecorderOptions {
  phase: CallPhase
  onSpeechStart: () => void
  onTurn: (blob: Blob) => void | Promise<void>
}

interface TurnDetectionState {
  speechStartedAt: number
  lastVoiceAt: number
  recordingStartedAt: number
  lastLevelAt: number
  voicedMs: number
  peakLevel: number
  stopping: boolean
}

function newTurnState(): TurnDetectionState {
  return {
    speechStartedAt: 0,
    lastVoiceAt: 0,
    recordingStartedAt: Date.now(),
    lastLevelAt: 0,
    voicedMs: 0,
    peakLevel: 0,
    stopping: false,
  }
}

export function useRealtimeTurnRecorder(opts: UseRealtimeTurnRecorderOptions) {
  const [level, setLevel] = useState(0)
  const optsRef = useRef(opts)
  const phaseRef = useRef(opts.phase)
  const restartTimerRef = useRef<number | null>(null)
  const turnRef = useRef<TurnDetectionState>(newTurnState())

  useEffect(() => {
    optsRef.current = opts
    phaseRef.current = opts.phase
  }, [opts])

  const resetTurnDetection = useCallback(() => {
    turnRef.current = newTurnState()
  }, [])

  const recorder = useMediaRecorder({
    onStop: (blob, durationMs) => {
      const turn = turnRef.current
      const hasSpeech =
        turn.voicedMs >= MIN_SPEECH_MS ||
        (turn.speechStartedAt > 0 && turn.peakLevel >= SPEECH_THRESHOLD)

      turn.stopping = false

      if (
        hasSpeech &&
        durationMs >= MIN_SEND_DURATION_MS &&
        blob.size >= MIN_SEND_BLOB_SIZE
      ) {
        void optsRef.current.onTurn(blob)
        return
      }

      if (phaseRef.current === 'listening') {
        restartTimerRef.current = window.setTimeout(() => {
          resetTurnDetection()
          void recorder.start()
        }, RESTART_DELAY_MS)
      }
    },
    onLevel: (nextLevel) => {
      setLevel(nextLevel)

      const phase = phaseRef.current
      if (phase !== 'listening' && phase !== 'user_speaking') return

      const now = Date.now()
      const turn = turnRef.current
      if (!turn.recordingStartedAt) turn.recordingStartedAt = now

      const deltaMs = turn.lastLevelAt ? Math.max(0, now - turn.lastLevelAt) : 0
      turn.lastLevelAt = now
      turn.peakLevel = Math.max(turn.peakLevel, nextLevel)

      const isSpeech = nextLevel >= SPEECH_THRESHOLD

      if (
        now - turn.recordingStartedAt >= RECORD_TIMEOUT_MS &&
        !turn.stopping
      ) {
        turn.stopping = true
        recorder.stop()
        return
      }

      if (isSpeech) {
        if (!turn.speechStartedAt) turn.speechStartedAt = now
        turn.lastVoiceAt = now
        turn.voicedMs += deltaMs

        if (
          phase === 'listening' &&
          now - turn.speechStartedAt >= MIN_SPEECH_MS
        ) {
          optsRef.current.onSpeechStart()
        }
        return
      }

      if (!turn.speechStartedAt || turn.stopping) return

      const silentLongEnough = now - turn.lastVoiceAt >= SILENCE_MS
      if (silentLongEnough) {
        turn.stopping = true
        recorder.stop()
      }
    },
  })

  useEffect(() => {
    if (restartTimerRef.current !== null) {
      window.clearTimeout(restartTimerRef.current)
      restartTimerRef.current = null
    }

    if (opts.phase === 'listening') {
      resetTurnDetection()
      void recorder.start()
    } else if (opts.phase === 'idle' || opts.phase === 'ended' || opts.phase === 'error') {
      recorder.cancel()
    }

    return () => {
      if (restartTimerRef.current !== null) {
        window.clearTimeout(restartTimerRef.current)
        restartTimerRef.current = null
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [opts.phase])

  useEffect(
    () => () => {
      if (restartTimerRef.current !== null) {
        window.clearTimeout(restartTimerRef.current)
        restartTimerRef.current = null
      }
      recorder.cancel()
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    []
  )

  return {
    level,
    recorderState: recorder.state,
    recorderError: recorder.error,
  }
}
