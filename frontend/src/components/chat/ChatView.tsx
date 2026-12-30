import { Signal } from '@/Signal'
import { useContext } from 'react'
import {
  ArrowRight,
  CalendarDays,
  FileText,
  Headset,
  RadioTower,
  Globe,
  UserRound,
  CalendarCheck,
} from 'lucide-react'
import { AudioPlayer } from '@/components/audio/AudioPlayer'
import { AgentTimeline } from '@/components/agents/AgentTimeline'
import { DemoMode } from '@/components/layout/AppShell'
import { useChatStream } from '@/hooks/useChatStream'
import { useConversation } from '@/stores/conversationStore'
import { ChatInput } from './ChatInput'
import { MessageList } from './MessageList'

const steps = [
  [UserRound, 'Identifier le client', 'Mon numéro est 0600000000.', 'lookup_customer'],
  [FileText, 'Abonnement', 'Quel est mon abonnement ?', 'get_subscription_status'],
  [RadioTower, 'Signaler une panne', 'Je souhaite signaler une panne de connexion.', 'create_ticket'],
  [
    CalendarDays,
    'Prendre rendez-vous',
    'Je souhaite prendre un rendez-vous vendredi matin.',
    'create_appointment',
  ],
  [CalendarCheck, 'Vérifier le rendez-vous', 'Vérifier mon rendez-vous', 'check_appointment'],
  [Globe, 'Itinérance', 'Comment activer le roaming international ?', 'retrieve_faq'],
  [Headset, 'Demander un conseiller', 'Je veux parler à un conseiller humain.', 'handoff_to_human'],
] as const

export function ChatView() {
  const { sendMessage, cancel } = useChatStream()
  const demo = useContext(DemoMode)
  const { messages, toolEvents, isStreaming, customer, escalation, reset } = useConversation()
  const empty = !messages.length
  const suggestions = steps.filter(([, , , tool]) => {
    if (tool === 'lookup_customer') return !customer.customer_id && !empty
    if (tool === 'check_appointment') return !!customer.customer_id && !empty
    return !toolEvents.some((t) => t.tool === tool && t.success)
  })
  const error = useConversation((s) => s.agentEvents.at(-1))
  return (
    <div className="workspace">
      <section className="channel">
        <div className="section-title">
          <h1>{empty ? 'Nouvelle conversation' : 'Conversation'}</h1>
          <span>{demo ? 'Données fictives' : 'Messagerie'}</span>
        </div>
        {empty ? (
          <div className="welcome">
            <div className="intro">
              <Signal />
              <h2>Comment puis-je vous aider ?</h2>
              <p>
                {demo
                  ? 'Identifiez le client ou choisissez une demande.'
                  : 'Saisissez votre demande dans la messagerie.'}
              </p>
              {demo && (
                <button
                  className="identify"
                  disabled={isStreaming}
                  onClick={() => sendMessage(steps[0][2])}
                >
                  <UserRound size={16} />
                  Identifier le 06 00 00 00 00
                </button>
              )}
            </div>
            <div className="examples">

              {suggestions.map(([Icon, name, text]) => (
                <button key={name} title={text} onClick={() => sendMessage(text)}>
                  <Icon size={18} />
                  <span>{name}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <MessageList />
        )}
        {error?.agent === 'system' && (
          <p className="notice" role="alert">
            {error.message}
          </p>
        )}
        <AudioPlayer />
        {escalation.active ? (
          <div className="handover" role="status">
            Demande en file d’attente
            <button onClick={reset} disabled={isStreaming}>
              Nouvelle session <ArrowRight size={16} />
            </button>
          </div>
        ) : (
          <>
            {demo && !empty && (
              <div className="shortcuts">
                {suggestions.map(([Icon, name, text]) => (
                  <button
                    disabled={isStreaming}
                    key={name}
                    title={text}
                    onClick={() => sendMessage(text)}
                  >
                    <Icon size={14} />
                    {name}
                  </button>
                ))}
              </div>
            )}
            <ChatInput onSend={sendMessage} onStop={cancel} />
          </>
        )}
      </section>
      <AgentTimeline />
    </div>
  )
}
