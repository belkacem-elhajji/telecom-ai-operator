import { Signal } from '@/Signal'
import {
  Activity,
  AlertCircle,
  Clock3,
  Headphones,
  Loader2,
  Mic,
  Phone,
  PhoneOff,
  RadioTower,
  TicketCheck,
  Users,
  Zap,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { AgentTimeline } from '@/components/agents/AgentTimeline'
import { MessageList } from '@/components/chat/MessageList'
import { Button } from '@/components/ui'
import { useCallSession } from '@/hooks/useCallSession'
import { useOpenAIRealtimeCall, type RealtimePhase } from '@/hooks/useOpenAIRealtimeCall'
import { useRealtimeTurnRecorder } from '@/hooks/useRealtimeTurnRecorder'
import { cn } from '@/lib/utils'
import { useConversation } from '@/stores/conversationStore'

import { CallPanel } from './CallPanel'

function formatDuration(startedAt: number | null, now: number): string {
  if (!startedAt) return '00:00'
  const totalSeconds = Math.max(0, Math.floor((now - startedAt) / 1000))
  const minutes = Math.floor(totalSeconds / 60)
    .toString()
    .padStart(2, '0')
  const seconds = (totalSeconds % 60).toString().padStart(2, '0')
  return `${minutes}:${seconds}`
}

export function CallView() {
  const call = useCallSession()
  const realtime = useOpenAIRealtimeCall()
  const messages = useConversation((s) => s.messages)
  const toolEvents = useConversation((s) => s.toolEvents)
  const escalation = useConversation((s) => s.escalation)
  const lastAudioUrl = useConversation((s) => s.lastAudioUrl)
  const hasMessages = messages.length > 0
  const inCall = ['connecting', 'listening', 'user_speaking', 'processing', 'ai_speaking'].includes(
    call.phase,
  )
  const [startedAt, setStartedAt] = useState<number | null>(null)
  const [now, setNow] = useState(Date.now())
  const playerRef = useRef<HTMLAudioElement | null>(null)
  const { level } = useRealtimeTurnRecorder({
    phase: call.phase,
    onSpeechStart: call.notifyUserSpeaking,
    onTurn: call.sendAudio,
  })
  const ticketsCreated = toolEvents.filter((t) => t.tool === 'create_ticket' && t.success).length
  const resolvedTurns = messages.filter((m) => m.role === 'assistant').length
  const modeLoading = !realtime.config && !realtime.configError
  const useOpenAIRealtime =
    realtime.config?.voice_provider === 'openai_realtime' || realtime.config?.realtime_enabled

  useEffect(() => {
    if (inCall && !startedAt) setStartedAt(Date.now())
    if (call.phase === 'idle') setStartedAt(null)
  }, [call.phase, inCall, startedAt])

  useEffect(() => {
    if (!inCall) return
    const id = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(id)
  }, [inCall])

  useEffect(() => {
    if (!lastAudioUrl || !playerRef.current) return
    const audio = playerRef.current
    audio.src = lastAudioUrl
    const handleEnded = () => call.notifyAiFinished()
    audio.addEventListener('ended', handleEnded)
    audio.play().catch(() => {
      call.notifyAiFinished()
    })
    return () => audio.removeEventListener('ended', handleEnded)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastAudioUrl])

  if (modeLoading) {
    return <CallModeLoading />
  }

  if (realtime.configError && !realtime.config) {
    return (
      <div className="workspace">
        <section className="channel">
          <div className="section-title">
            <h1>Appel</h1>
          </div>
          <p className="notice" role="alert">
            Configuration vocale indisponible. Vérifiez le serveur puis rechargez la page.
          </p>
        </section>
        <AgentTimeline />
      </div>
    )
  }
  if (useOpenAIRealtime) {
    return <OpenAIRealtimeCallView realtime={realtime} />
  }

  return (
    <div className="workspace">
      <audio ref={playerRef} className="hidden" />
      {/* Left column: call panel (and optional conversation history) */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-6 py-3 bg-white border-b border-slate-200">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-9 h-9 rounded-lg bg-brand-700 flex items-center justify-center shrink-0">
                <Headphones className="w-4 h-4 text-white" />
              </div>
              <div className="min-w-0">
                <h2 className="font-semibold text-slate-900 text-sm truncate">Appel local</h2>
                <p className="text-[11px] text-slate-500 truncate">Transcription locale · Whisper</p>
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <span
                className={cn(
                  'inline-flex items-center gap-1.5 h-7 px-2.5 rounded-full text-[11px] font-semibold border',
                  inCall
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-slate-50 text-slate-600 border-slate-200',
                )}
              >
                <Activity className="w-3 h-3" />
                {inCall ? 'Session active' : 'Session prête'}
              </span>
              <span className="inline-flex items-center gap-1.5 h-7 px-2.5 rounded-full text-[11px] font-semibold bg-slate-50 text-slate-700 border border-slate-200">
                <Clock3 className="w-3 h-3" />
                {formatDuration(startedAt, now)}
              </span>
            </div>
          </div>

          <div className="call-metrics">
            <Kpi icon={Users} label="Appel actif" value={inCall ? '1' : '0'} />
            <Kpi icon={Activity} label="Réponses" value={String(resolvedTurns)} />
            <Kpi icon={TicketCheck} label="Tickets" value={String(ticketsCreated)} />
            <Kpi
              icon={Phone}
              label="Transferts"
              value={escalation.active ? '1' : '0'}
              tone={escalation.active ? 'red' : 'slate'}
            />
          </div>
        </div>

        {/* Content: either just the call panel, or split with conversation */}
        {hasMessages ? (
          <div className="flex-1 flex flex-col overflow-hidden">
            {/* Top half: conversation */}
            <div className="flex-1 min-h-0 overflow-hidden">
              <MessageList />
            </div>
            {/* Bottom half: compact call controls */}
            <div className="shrink-0 border-t border-slate-200 bg-white">
              <CompactCallControls />
            </div>
          </div>
        ) : (
          <CallPanel level={level} />
        )}
      </div>

      {/* Right column: agent timeline */}
      <AgentTimeline />
    </div>
  )
}

const REALTIME_PHASE_INFO: Record<RealtimePhase, { label: string; sublabel: string; tone: string }> = {
  idle: {
    label: 'Prêt à appeler',
    sublabel: 'Autorisez le micro pour commencer.',
    tone: 'slate',
  },
  connecting: {
    label: 'Connexion Realtime...',
    sublabel: 'Autorisation micro et ouverture WebRTC',
    tone: 'amber',
  },
  connected: {
    label: 'Appel actif',
    sublabel: "Parlez naturellement, l'IA répond en direct",
    tone: 'emerald',
  },
  customer_speaking: {
    label: 'Client en parole',
    sublabel: 'OpenAI détecte la fin de tour automatiquement',
    tone: 'brand',
  },
  ai_speaking: {
    label: "L'IA répond",
    sublabel: 'Audio vocal Realtime en cours de lecture',
    tone: 'cyan',
  },
  ended: {
    label: 'Appel terminé',
    sublabel: 'Relancez un appel quand vous voulez',
    tone: 'slate',
  },
  error: {
    label: 'Erreur Realtime',
    sublabel: "Impossible de démarrer l'appel vocal",
    tone: 'red',
  },
}

function CallModeLoading() {
  return (
    <div className="h-full flex items-center justify-center bg-slate-50">
      <div className="flex items-center gap-2 text-sm font-medium text-slate-600">
        <Loader2 className="w-4 h-4 animate-spin" />
        Chargement du mode voix...
      </div>
    </div>
  )
}

function OpenAIRealtimeCallView({ realtime }: { realtime: ReturnType<typeof useOpenAIRealtimeCall> }) {
  const [startedAt, setStartedAt] = useState<number | null>(null)
  const [now, setNow] = useState(Date.now())
  const info = REALTIME_PHASE_INFO[realtime.phase]
  const active = realtime.isActive

  useEffect(() => {
    if (active && !startedAt) setStartedAt(Date.now())
    if (!active && realtime.phase === 'idle') setStartedAt(null)
  }, [active, realtime.phase, startedAt])

  useEffect(() => {
    if (!active) return
    const id = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(id)
  }, [active])

  return (
    <div className="workspace">
      <div className="flex-1 flex flex-col overflow-hidden">
        <div className="px-6 py-3 bg-white border-b border-slate-200">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-9 h-9 rounded-lg bg-brand-700 flex items-center justify-center shrink-0">
                <Headphones className="w-4 h-4 text-white" />
              </div>
              <div className="min-w-0">
                <h2 className="font-semibold text-slate-900 text-sm truncate">Appel en direct</h2>
                <p className="text-[11px] text-slate-500 truncate">OpenAI Realtime · WebRTC</p>
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <span
                className={cn(
                  'inline-flex items-center gap-1.5 h-7 px-2.5 rounded-full text-[11px] font-semibold border',
                  active
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-slate-50 text-slate-600 border-slate-200',
                )}
              >
                <Zap className="w-3 h-3" />
                {active ? 'En ligne' : realtime.config?.has_api_key ? 'Configuré' : 'Clé absente'}
              </span>
              <span className="inline-flex items-center gap-1.5 h-7 px-2.5 rounded-full text-[11px] font-semibold bg-slate-50 text-slate-700 border border-slate-200">
                <Clock3 className="w-3 h-3" />
                {formatDuration(startedAt, now)}
              </span>
            </div>
          </div>

          <div className="call-metrics">
            <Kpi icon={Activity} label="Service" value="OpenAI" />
            <Kpi icon={Zap} label="Modèle" value={realtime.config?.model || 'Realtime'} />
            <Kpi icon={Headphones} label="Voix" value={realtime.config?.voice || 'marin'} />
            <Kpi icon={Mic} label="Whisper local" value="Inactif" />
          </div>
        </div>

        <div className="flex-1 flex flex-col items-center justify-center voice-stage px-8 py-6">
          <div className="relative flex items-center justify-center mb-8">
            <Signal mode="call" />
            <div
              className={cn(
                'w-32 h-32 rounded-full flex items-center justify-center transition-all border',
                info.tone === 'red' && 'bg-red-50 border-red-200 text-red-500',
                info.tone === 'amber' && 'bg-amber-50 border-amber-200 text-amber-500',
                info.tone === 'emerald' && 'bg-emerald-50 border-emerald-200 text-emerald-600',
                info.tone === 'brand' && 'bg-blue-50 border-blue-200 text-blue-600',
                info.tone === 'cyan' && 'bg-cyan-50 border-cyan-200 text-cyan-600',
                info.tone === 'slate' && 'bg-slate-100 border-slate-200 text-slate-400',
              )}
            >
              {realtime.phase === 'connecting' && <Loader2 className="w-20 h-20 animate-spin" />}
              {realtime.phase === 'customer_speaking' && <Mic className="w-12 h-12" />}
              {realtime.phase === 'ai_speaking' && (
                <div className="flex items-end gap-2">
                  {[0, 1, 2, 3, 4].map((i) => (
                    <span
                      key={i}
                      className="w-2 bg-current rounded-full animate-pulse"
                      style={{ height: `${32 + (i % 3) * 18}px`, animationDelay: `${i * 0.1}s` }}
                    />
                  ))}
                </div>
              )}
              {['idle', 'connected', 'ended', 'error'].includes(realtime.phase) &&
                (realtime.phase === 'error' ? (
                  <AlertCircle className="w-12 h-12" />
                ) : (
                  <Phone className="w-12 h-12" />
                ))}
            </div>
          </div>

          <div className="text-center mb-7">
            <h2 className="text-2xl font-bold text-slate-900">{info.label}</h2>
            <p className="text-sm text-slate-500 mt-1">{info.sublabel}</p>
            {!!realtime.config?.trial_seconds && (
              <p className="mt-3 text-sm text-amber-800 max-w-md">
                {realtime.config.trial_used && !active ? 'Essai vocal utilisé.' :
                  'Essai payant · 1 appel de 45 s · 5 réponses maximum. Gardez cet onglet visible.'}
                <br/>Voix envoyée à OpenAI, texte à Groq. Utilisez des données fictives.
              </p>
            )}
            {(realtime.error || realtime.configError) && (
              <p className="text-xs text-red-600 mt-3 max-w-xl mx-auto">
                {realtime.error || realtime.configError}
              </p>
            )}
          </div>

          <div className="flex items-center gap-3">
            {!active ? (
              <Button
                variant="success"
                size="lg"
                onClick={realtime.start}
                loading={realtime.phase === 'connecting'}
                disabled={realtime.phase === 'connecting' || !realtime.config?.has_api_key || realtime.config.trial_used}
              >
                <Phone className="w-5 h-5" />
                Démarrer l’appel
              </Button>
            ) : (
              <Button variant="danger" size="lg" onClick={realtime.stop}>
                <PhoneOff className="w-4 h-4" />
                Raccrocher
              </Button>
            )}
          </div>

          {realtime.logs.length > 0 && (
            <div className="mt-8 w-full max-w-xl space-y-2">
              {realtime.logs.map((item) => (
                <div
                  key={item.id}
                  className={cn(
                    'rounded-lg border px-3 py-2 text-xs font-medium',
                    item.tone === 'emerald' && 'bg-emerald-50 border-emerald-200 text-emerald-700',
                    item.tone === 'amber' && 'bg-amber-50 border-amber-200 text-amber-700',
                    item.tone === 'red' && 'bg-red-50 border-red-200 text-red-700',
                    item.tone === 'slate' && 'bg-slate-50 border-slate-200 text-slate-600',
                  )}
                >
                  {item.label}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <AgentTimeline />
    </div>
  )
}

function Kpi({
  icon: Icon,
  label,
  value,
  tone = 'slate',
}: {
  icon: typeof Activity
  label: string
  value: string
  tone?: 'slate' | 'red'
}) {
  return (
    <div className="min-w-0 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[10px] uppercase tracking-wide font-semibold text-slate-500 truncate">
          {label}
        </span>
        <Icon
          className={cn('w-3.5 h-3.5 shrink-0', tone === 'red' ? 'text-red-500' : 'text-slate-400')}
        />
      </div>
      <p
        className={cn(
          'mt-1 text-lg font-bold leading-none',
          tone === 'red' ? 'text-red-600' : 'text-slate-900',
        )}
      >
        {value}
      </p>
    </div>
  )
}

// =============================================================================
// Compact call controls (shown when there are already messages)
// =============================================================================
function CompactCallControls() {
  const call = useCallSession()
  const inCall = ['listening', 'user_speaking', 'processing', 'ai_speaking'].includes(call.phase)
  return (
    <div className="px-6 py-3 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 min-w-0">
        <div
          className={cn(
            'w-10 h-10 rounded-full flex items-center justify-center shrink-0 transition-colors',
            call.phase === 'user_speaking' && 'bg-brand-100 text-brand-600',
            call.phase === 'ai_speaking' && 'bg-cyan-100 text-cyan-600',
            call.phase === 'listening' && 'bg-emerald-100 text-emerald-600 animate-pulse',
            call.phase === 'processing' && 'bg-amber-100 text-amber-600',
            (call.phase === 'idle' || call.phase === 'ended') && 'bg-slate-100 text-slate-400',
          )}
        >
          {call.phase === 'user_speaking' && <Mic className="w-4 h-4" />}
          {call.phase === 'ai_speaking' && (
            <div className="w-4 h-4 flex items-end gap-0.5">
              <span className="w-0.5 h-2 bg-current animate-pulse" />
              <span className="w-0.5 h-3 bg-current animate-pulse" style={{ animationDelay: '0.1s' }} />
              <span
                className="w-0.5 h-2.5 bg-current animate-pulse"
                style={{ animationDelay: '0.2s' }}
              />
              <span className="w-0.5 h-3 bg-current animate-pulse" style={{ animationDelay: '0.3s' }} />
            </div>
          )}
          {(call.phase === 'listening' ||
            call.phase === 'processing' ||
            call.phase === 'idle' ||
            call.phase === 'ended') && <RadioTower className="w-4 h-4" />}
        </div>
        <div className="min-w-0">
          <p className="text-sm font-semibold text-slate-900 truncate">
            {call.phase === 'listening' && "À l'écoute…"}
            {call.phase === 'user_speaking' && 'Vous parlez'}
            {call.phase === 'processing' && 'Traitement…'}
            {call.phase === 'ai_speaking' && "L'IA répond"}
            {(call.phase === 'idle' || call.phase === 'ended') && 'Appel terminé'}
            {call.phase === 'error' && 'Erreur'}
            {call.phase === 'connecting' && 'Connexion…'}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2 shrink-0">
        {!inCall ? (
          <Button variant="success" size="md" onClick={call.startCall}>
            <Phone className="w-4 h-4" />
            Reprendre
          </Button>
        ) : (
          <>
            <Button variant="danger" size="md" onClick={call.endCall}>
              <PhoneOff className="w-4 h-4" />
              Raccrocher
            </Button>
          </>
        )}
      </div>
    </div>
  )
}
