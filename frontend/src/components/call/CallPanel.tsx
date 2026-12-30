import { Signal } from '@/Signal'
import { Mic, Phone, PhoneOff, RadioTower } from 'lucide-react'

import { AudioVisualizer } from '@/components/audio/AudioVisualizer'
import { Button } from '@/components/ui'
import { useCallSession, type CallPhase } from '@/hooks/useCallSession'
import { cn } from '@/lib/utils'
import { useConversation } from '@/stores/conversationStore'

const PHASE_INFO: Record<CallPhase, { label: string; sublabel: string; color: string; pulse: boolean }> =
  {
    idle: {
      label: 'Prêt à appeler',
      sublabel: "Démarrez l’appel et posez votre question.",
      color: 'slate',
      pulse: false,
    },
    connecting: {
      label: 'Connexion...',
      sublabel: 'Ouverture du canal voix',
      color: 'amber',
      pulse: true,
    },
    listening: {
      label: 'À l’écoute',
      sublabel: 'Parlez naturellement, je détecte la fin',
      color: 'emerald',
      pulse: true,
    },
    user_speaking: {
      label: 'Je vous écoute',
      sublabel: 'Continuez, votre voix est enregistrée',
      color: 'brand',
      pulse: true,
    },
    processing: {
      label: 'Traitement...',
      sublabel: 'Traitement de votre demande',
      color: 'amber',
      pulse: true,
    },
    ai_speaking: {
      label: "L'IA répond",
      sublabel: 'Écoutez la réponse de l’opérateur',
      color: 'cyan',
      pulse: true,
    },
    ended: {
      label: 'Appel terminé',
      sublabel: 'Cliquez pour relancer un appel',
      color: 'slate',
      pulse: false,
    },
    error: {
      label: 'Erreur',
      sublabel: 'Impossible de continuer la simulation',
      color: 'red',
      pulse: false,
    },
  }

export function CallPanel({ level }: { level: number }) {
  const call = useCallSession()
  const liveTranscript = useConversation((s) => s.liveTranscript)

  const inCall = ['listening', 'user_speaking', 'processing', 'ai_speaking'].includes(call.phase)
  const info = PHASE_INFO[call.phase]
  const visVariant =
    call.phase === 'user_speaking'
      ? 'call-speaking'
      : call.phase === 'ai_speaking'
        ? 'call-ai'
        : 'call-listening'

  return (
    <div className="flex-1 flex flex-col items-center justify-center voice-stage px-8 py-6">
      <div className="relative flex items-center justify-center mb-8">
        {!inCall && <Signal mode="call" />}
        {inCall ? (
          <AudioVisualizer level={level} variant={visVariant} size={146} />
        ) : (
          <div
            className={cn(
              'w-32 h-32 rounded-full flex items-center justify-center transition-all',
              call.phase === 'error'
                ? 'bg-red-50'
                : call.phase === 'connecting'
                  ? 'bg-amber-50'
                  : 'bg-brand-50',
            )}
          >
            <Phone
              className={cn(
                'w-12 h-12 transition-colors',
                call.phase === 'error'
                  ? 'text-red-500'
                  : call.phase === 'connecting'
                    ? 'text-amber-500 animate-pulse'
                    : 'text-slate-400',
              )}
            />
          </div>
        )}

        {inCall && (
          <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
            {call.phase === 'user_speaking' && <Mic className="w-16 h-16 text-white drop-shadow-lg" />}
            {call.phase === 'listening' && (
              <RadioTower className="w-16 h-16 text-white drop-shadow-lg" />
            )}
            {call.phase === 'processing' && (
              <div className="w-12 h-12 border-4 border-white border-t-transparent rounded-full animate-spin" />
            )}
            {call.phase === 'ai_speaking' && (
              <div className="flex items-end gap-1.5">
                {[0, 1, 2, 3, 4].map((i) => (
                  <span
                    key={i}
                    className="w-1.5 bg-white rounded-full animate-pulse drop-shadow"
                    style={{
                      height: `${20 + (i % 3) * 12}px`,
                      animationDelay: `${i * 0.1}s`,
                    }}
                  />
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      <div className="text-center mb-8">
        <h2 className="text-2xl font-bold text-slate-900">{info.label}</h2>
        <p className="text-sm text-slate-500 mt-1">{info.sublabel}</p>
        {call.error && <p className="text-xs text-red-600 mt-2 max-w-md mx-auto">{call.error}</p>}
        {liveTranscript && (
          <div className="mt-4 max-w-xl mx-auto rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-left">
            <p className="text-[10px] uppercase tracking-wide font-semibold text-emerald-700">
              Transcription
            </p>
            <p className="mt-1 text-sm text-slate-800">{liveTranscript}</p>
          </div>
        )}
      </div>

      <div className="flex items-center gap-4">
        {!inCall ? (
          <button
            onClick={call.startCall}
            disabled={call.phase === 'connecting'}
            className={cn(
              'flex items-center gap-3 px-5 py-3 rounded-lg',
              'bg-brand-700 text-white font-semibold',
              'hover:bg-brand-800 active:scale-95 transition-all',
              'disabled:opacity-50 disabled:cursor-not-allowed',
            )}
          >
            <Phone className="w-5 h-5" />
            {call.phase === 'connecting' ? 'Connexion...' : "Démarrer l'appel"}
          </button>
        ) : (
          <Button variant="danger" size="lg" onClick={call.endCall}>
            <PhoneOff className="w-4 h-4" />
            Raccrocher
          </Button>
        )}
      </div>
    </div>
  )
}
