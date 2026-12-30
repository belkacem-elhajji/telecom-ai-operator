import { useCallback, useEffect, useRef, useState } from 'react'

import { ApiError, api, type RealtimeConfig } from '@/services/api'
import { useConversation } from '@/stores/conversationStore'

type RealtimePhase = 'idle' | 'connecting' | 'connected' | 'customer_speaking' | 'ai_speaking' | 'ended' | 'error'

interface RealtimeLogItem {
  id: string
  label: string
  tone: 'slate' | 'emerald' | 'amber' | 'red'
}

function describeApiError(error: unknown): string {
  if (error instanceof ApiError) {
    const body = error.body
    if (typeof body === 'string') return body
    if (body?.detail) return String(body.detail)
    if (body?.error) return String(body.error)
  }
  if (error instanceof DOMException) {
    if (error.name === 'NotAllowedError') {
      return 'Microphone permission denied. Allow microphone access in the browser and try again.'
    }
    if (error.name === 'NotFoundError') {
      return 'No microphone was found on this device.'
    }
  }
  if (error instanceof Error) return error.message
  return 'Realtime session could not start.'
}

export function useOpenAIRealtimeCall() {
  const [phase, setPhase] = useState<RealtimePhase>('idle')
  const [error, setError] = useState<string | null>(null)
  const [config, setConfig] = useState<RealtimeConfig | null>(null)
  const [configError, setConfigError] = useState<string | null>(null)
  const [logs, setLogs] = useState<RealtimeLogItem[]>([])
  const confirmation = useRef<HTMLAudioElement | null>(null)
  const timer = useRef<number | null>(null)
  const generation = useRef(0)
  const responsesLeft = useRef(Infinity)
  const pcRef = useRef<RTCPeerConnection | null>(null)
  const dcRef = useRef<RTCDataChannel | null>(null)
  const localStreamRef = useRef<MediaStream | null>(null)
  const remoteAudioRef = useRef<HTMLAudioElement | null>(null)
  const handledTranscriptIdsRef = useRef<Set<string>>(new Set())
  const callIdRef = useRef<string | null>(null)
  const phaseRef = useRef<RealtimePhase>('idle')
  const handoffAcceptedRef = useRef(false)
  const stopAfterResponseRef = useRef(false)
  const finalizedCallIdsRef = useRef<Set<string>>(new Set())

  const {
    applyStreamEvent,
    pushAssistantMessage,
    pushUserMessage,
    sessionId,
    setSessionId,
  } = useConversation()
  const sessionIdRef = useRef<string | null>(sessionId)

  const addLog = useCallback((label: string, tone: RealtimeLogItem['tone'] = 'slate') => {
    setLogs((current) => [
      { id: crypto.randomUUID(), label, tone },
      ...current.slice(0, 5),
    ])
    // Also add to conversation store so it shows in AgentTimeline
    applyStreamEvent({
      type: 'agent_event',
      agent: 'Realtime',
      message: label,
      data: { tone },
    })
  }, [applyStreamEvent])

  const refreshConfig = useCallback(async () => {
    try {
      const next = await api.realtimeConfig()
      setConfig(next)
      setConfigError(null)
      return next
    } catch (err) {
      const message = describeApiError(err)
      setConfigError(message)
      return null
    }
  }, [])

  useEffect(() => {
    refreshConfig()
  }, [refreshConfig])

  useEffect(() => {
    phaseRef.current = phase
  }, [phase])

  useEffect(() => {
    sessionIdRef.current = sessionId
  }, [sessionId])

  const stop = useCallback(() => {
    generation.current++
    confirmation.current?.pause()
    confirmation.current = null
    if (timer.current !== null) window.clearTimeout(timer.current)
    timer.current = null
    const hadRealtimeResources = Boolean(
      dcRef.current ||
      pcRef.current ||
      localStreamRef.current ||
      remoteAudioRef.current
    )
    const wasActive = ['connecting', 'connected', 'customer_speaking', 'ai_speaking'].includes(phaseRef.current)
    const shouldLogEnded = hadRealtimeResources || wasActive
    const endedCallId = callIdRef.current

    if (endedCallId && !finalizedCallIdsRef.current.has(endedCallId)) {
      finalizedCallIdsRef.current.add(endedCallId)
      api.endCall(endedCallId, sessionIdRef.current)
        .then((result) => {
          for (const event of result.agent_events || []) {
            applyStreamEvent({
              type: 'agent_event',
              agent: event.agent || 'reporter_agent',
              message: event.message || '',
              data: event.data || {},
              timestamp: event.timestamp,
            })
          }
        })
        .catch((err) => addLog(`Report generation failed: ${describeApiError(err)}`, 'red'))
    }

    dcRef.current?.close()
    dcRef.current = null

    pcRef.current?.close()
    pcRef.current = null

    localStreamRef.current?.getTracks().forEach((track) => track.stop())
    localStreamRef.current = null

    if (remoteAudioRef.current) {
      remoteAudioRef.current.pause()
      remoteAudioRef.current.srcObject = null
      remoteAudioRef.current.remove()
      remoteAudioRef.current = null
    }

    handledTranscriptIdsRef.current.clear()
    callIdRef.current = null
    handoffAcceptedRef.current = false
    stopAfterResponseRef.current = false

    if (!shouldLogEnded) {
      return
    }

    setPhase((current) => (current === 'error' ? current : 'ended'))
    addLog('Realtime call ended')
  }, [addLog, applyStreamEvent])

  const sendEvent = useCallback((event: Record<string, any>) => {
    const channel = dcRef.current
    if (!channel || channel.readyState !== 'open') return false
    if (event.type === 'response.create' && responsesLeft.current-- <= 0) {
      stop()
      return false
    }
    channel.send(JSON.stringify(event))
    return true
  }, [stop])

  const applyLocalTurnResult = useCallback((result: Awaited<ReturnType<typeof api.callTurn>>) => {
    if (result.session_id) setSessionId(result.session_id)
    if (result.call_id) callIdRef.current = result.call_id

    for (const event of result.agent_events || []) {
      applyStreamEvent({
        type: 'agent_event',
        agent: event.agent || 'local_orchestrator',
        message: event.message || '',
        data: event.data || {},
        timestamp: event.timestamp,
      })
    }

    for (const toolCall of result.tool_calls || []) {
      if (!toolCall?.tool_name || toolCall.tool_name === 'none') continue
      applyStreamEvent({
        type: 'tool_call',
        data: {
          tool: toolCall.tool_name,
          arguments: toolCall.arguments || {},
        },
      })
    }

    for (const toolResult of result.tool_results || []) {
      applyStreamEvent({
        type: 'tool_result',
        data: {
          tool: toolResult.tool_name || 'unknown',
          success: toolResult.success,
          output: toolResult.output,
          error: toolResult.error,
        },
      })
    }

    if (result.escalated || result.status === 'escalated') {
      applyStreamEvent({
        type: 'escalation',
        data: {
          reason: result.escalation_reason,
          summary: result.handoff_summary,
        },
      })
    }

    applyStreamEvent({
      type: 'done',
      data: {
        outcome: result.outcome,
        status: result.status,
        call_id: result.call_id,
        escalated: result.escalated,
        response_text: result.response,
      },
    })
  }, [applyStreamEvent, setSessionId])

  const speakLocalResponse = useCallback((text: string) => {
    const reply = text.trim()
    if (!reply) return
    sendEvent({
      type: 'response.create',
      response: {
        instructions: `Dis exactement cette reponse, sans rien ajouter ni modifier: ${reply}`,
      },
    })
  }, [sendEvent])

  const handleFinalTranscript = useCallback(async (event: any) => {
    const run = generation.current
    const transcript = String(event?.transcript || '').trim()
    if (!transcript) return
    // Older sessions can echo the transcription hint on a short sound.
    const normalized = transcript.toLowerCase().replace(/[.,،!?؟]/g, ' ').replace(/\s+/g, ' ').trim()
    const hint = 'conversation télécom au maroc en français et en darija marocaine'
    const arabicHint = 'الدارجة المغربية والفرنسية'
    if ([hint, arabicHint, hint + ' ' + arabicHint].includes(normalized)) {
      return
    }
    // Never start a new operation after the trial has spent its last answer.
    if (responsesLeft.current <= 0) return

    if (handoffAcceptedRef.current) {
      addLog('Transcript ignored: call already handed off to a human', 'amber')
      return
    }

    const transcriptId = event.item_id || event.event_id || `${event.type}:${transcript}`
    if (handledTranscriptIdsRef.current.has(transcriptId)) return
    handledTranscriptIdsRef.current.add(transcriptId)

    addLog(`User transcript received: "${transcript}"`, 'amber')
    addLog('Forwarding transcript to local orchestrator', 'amber')
    pushUserMessage(transcript)

    try {
      const result = await api.callTurn(callIdRef.current, sessionIdRef.current, transcript, 'realtime')
      if (run !== generation.current) return
      if (!result.success) {
        throw new Error(result.error || 'Local orchestrator failed.')
      }
      applyLocalTurnResult(result)
      const response = result.response.trim()
      const userEndedConversation = result.intent === 'goodbye'
      if (result.escalated || result.status === 'escalated') {
        handoffAcceptedRef.current = true
        stopAfterResponseRef.current = Boolean(response)
        addLog('Human handoff accepted; AI call will stop', 'emerald')
      } else if (userEndedConversation) {
        if (result.call_id) finalizedCallIdsRef.current.add(result.call_id)
        stopAfterResponseRef.current = Boolean(response)
        addLog('Goodbye detected; ending call after the farewell', 'emerald')
      }
      if (response) {
        pushAssistantMessage(response)
        addLog('Voice: Reply generated', 'emerald')
        if (result.exact_reply) {
          if (responsesLeft.current-- <= 0) return stop()
          if (!result.reply_audio) {
            addLog(response, 'amber')
            if (stopAfterResponseRef.current) stop()
            return
          }
          confirmation.current?.pause()
          const audio = new Audio('/api/audio/file?path=' + encodeURIComponent(result.reply_audio))
          confirmation.current = audio
          const finished = () => {
            if (confirmation.current !== audio) return
            confirmation.current = null
            if (stopAfterResponseRef.current) stop()
            else setPhase('connected')
          }
          audio.onended = finished
          audio.onerror = finished
          setPhase('ai_speaking')
          audio.play().catch(() => {
            addLog(response, 'amber')
            finished()
          })
        } else {
          speakLocalResponse(response)
        }
      } else if (result.escalated || result.status === 'escalated' || userEndedConversation) {
        addLog('Conversation ended; closing the AI call', 'emerald')
        stop()
      }
      addLog(`Status: ${result.status}`, result.status === 'resolved' ? 'emerald' : 'amber')
    } catch (err) {
      const message = describeApiError(err)
      setError(message)
      setPhase('error')
      addLog(`Local orchestrator failed: ${message}`, 'red')
    }
  }, [
    addLog,
    applyLocalTurnResult,
    pushAssistantMessage,
    pushUserMessage,
    sessionId,
    speakLocalResponse,
    stop,
  ])

  const handleRealtimeEvent = useCallback(
    (event: any) => {
      if (!event?.type) return


      if (event.type === 'session.created' || event.type === 'session.updated') {
        addLog('Realtime session ready', 'emerald')
      }

      if (event.type === 'input_audio_buffer.speech_started') {
        if (confirmation.current && !stopAfterResponseRef.current) {
          confirmation.current.pause()
          confirmation.current = null
        }
        setPhase('customer_speaking')
      }

      if (event.type === 'input_audio_buffer.speech_stopped') {
        setPhase('connected')
      }

      if (event.type === 'conversation.item.input_audio_transcription.completed') {
        handleFinalTranscript(event)
      }

      // Some sessions also emit an item-created user transcript. It is informational only;
      // the completed-transcription event above is the single backend trigger.
      if (event.type === 'conversation.item.created' && event.item?.type === 'user') {
        const transcript = event.item?.content?.[0]?.transcript
        if (transcript) {
          addLog(`📝 User transcript: ${transcript}`, 'amber')
          // Informational only. The completed-transcription event above drives the local backend turn.
        }
      }

      if (event.type === 'response.created') {
        setPhase('ai_speaking')
      }

      if (event.type === 'response.done') {
        // `response.done` only means generation is complete. With WebRTC, the
        // generated audio may still be queued and playing in the browser.
        // Keep the call alive until OpenAI reports that the output buffer has
        // actually finished playback.
        if (!stopAfterResponseRef.current) setPhase('connected')
      }

      if (event.type === 'output_audio_buffer.stopped') {
        if (confirmation.current) return
        if (stopAfterResponseRef.current) {
          stopAfterResponseRef.current = false
          addLog('Transfer message finished; ending AI call', 'emerald')
          stop()
          return
        }
        setPhase('connected')
      }

      if (event.type === 'error') {
        const message = event.error?.message || 'OpenAI Realtime returned an error.'
        setError(message)
        setPhase('error')
        addLog(message, 'red')
      }

      if (event.type === 'response.function_call_arguments.done') {
        addLog('Ignored Realtime function call; local orchestrator owns tools', 'amber')
      }

      if (event.type === 'response.output_item.done' && event.item?.type === 'function_call') {
        addLog('Ignored Realtime function call; local orchestrator owns tools', 'amber')
      }
    },
    [addLog, handleFinalTranscript, stop]
  )

  const start = useCallback(async () => {
    const run = ++generation.current
    setError(null)
    setLogs([])
    setPhase('connecting')
    handoffAcceptedRef.current = false
    stopAfterResponseRef.current = false

    try {
      const activeConfig = config ?? await refreshConfig()
      if (!activeConfig?.realtime_enabled) {
        throw new Error('OpenAI Realtime mode is disabled. Set VOICE_PROVIDER=openai_realtime.')
      }
      if (!activeConfig.has_api_key) {
        throw new Error('OPENAI_API_KEY is missing in the backend .env file.')
      }
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error('This browser does not support microphone capture.')
      }

      const localStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      })
      if (run !== generation.current) {
        localStream.getTracks().forEach(track => track.stop())
        return
      }
      localStreamRef.current = localStream

      const pc = new RTCPeerConnection()
      pcRef.current = pc

      const audio = document.createElement('audio')
      audio.autoplay = true
      audio.setAttribute('playsinline', 'true')
      remoteAudioRef.current = audio

      pc.ontrack = (event) => {
        audio.srcObject = event.streams[0]
        audio.play().catch(() => {
          addLog('Click the page once if browser audio is blocked', 'amber')
        })
      }

      pc.onconnectionstatechange = () => {
        if (pc.connectionState === 'connected') {
          setPhase('connected')
          addLog('WebRTC connected', 'emerald')
        }
        if (pc.connectionState === 'failed' || pc.connectionState === 'disconnected') {
          setError('WebRTC connection failed. Check the backend and network, then try again.')
          setPhase('error')
          addLog('WebRTC connection failed', 'red')
        }
        if (pc.connectionState === 'closed') {
          setPhase((current) => (current === 'error' ? current : 'ended'))
        }
      }

      localStream.getAudioTracks().forEach((track) => pc.addTrack(track, localStream))

      const dc = pc.createDataChannel('oai-events')
      dcRef.current = dc
      dc.onmessage = (event) => {
        try {
          handleRealtimeEvent(JSON.parse(event.data))
        } catch {
          addLog('Received unreadable Realtime event', 'amber')
        }
      }
      dc.onopen = () => {
        addLog('Realtime data channel open', 'emerald')
        sendEvent({
          type: 'response.create',
          response: {
            instructions: "Salue le client en français en une phrase courte, puis demande comment tu peux l'aider.",
          },
        })
      }
      dc.onerror = () => {
        setError('Realtime data channel error.')
        setPhase('error')
        addLog('Realtime data channel error', 'red')
      }

      const offer = await pc.createOffer()
      await pc.setLocalDescription(offer)
      if (!offer.sdp) throw new Error('Browser did not create a valid WebRTC offer.')

      if (run !== generation.current) return
      if (activeConfig.trial_seconds) {
        responsesLeft.current = 5
        setConfig({ ...activeConfig, trial_used: true })
        timer.current = window.setTimeout(stop, activeConfig.trial_seconds * 1000)
      }
      const answer = await api.realtimeOffer(offer.sdp)
      if (run !== generation.current) return
      await pc.setRemoteDescription({ type: 'answer', sdp: answer.sdp })
      addLog(`OpenAI Realtime: ${answer.model} / ${answer.voice}`, 'emerald')
    } catch (err) {
      const message = describeApiError(err)
      setError(message)
      setPhase('error')
      addLog(message, 'red')
      stop()
    }
  }, [addLog, config, handleRealtimeEvent, refreshConfig, sendEvent, stop])

  useEffect(() => {
    const leave = () => { if (timer.current !== null) stop() }
    const hide = () => { if (document.hidden) leave() }
    window.addEventListener('pagehide', leave)
    document.addEventListener('visibilitychange', hide)
    return () => {
      window.removeEventListener('pagehide', leave)
      document.removeEventListener('visibilitychange', hide)
      stop()
    }
  }, [stop])

  return {
    phase,
    error,
    config,
    configError,
    logs,
    isActive: ['connecting', 'connected', 'customer_speaking', 'ai_speaking'].includes(phase),
    start,
    stop,
    refreshConfig,
  }
}

export type { RealtimePhase }
