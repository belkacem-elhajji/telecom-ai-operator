import { Signal } from '@/Signal'
import { useContext, useState } from 'react'
import { AudioLines, ArrowRight } from 'lucide-react'
import { DemoMode } from '@/components/layout/AppShell'
import sample from '@/appointment-demo.wav?url'

import { AgentTimeline } from '@/components/agents/AgentTimeline'
import { MessageList } from '@/components/chat/MessageList'
import { useAudioStream } from '@/hooks/useAudioStream'
import { useConversation } from '@/stores/conversationStore'

import { AudioPlayer } from './AudioPlayer'
import { AudioRecorder } from './AudioRecorder'

export function AudioView() {
  const demo = useContext(DemoMode)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const { customer, toolEvents, escalation, reset, agentEvents } = useConversation()
  const booked = toolEvents.some((t) => t.tool === 'create_appointment' && t.success)
  const { sendAudio, cancel } = useAudioStream()
  const isStreaming = useConversation((s) => s.isStreaming)
  const messages = useConversation((s) => s.messages)

  async function example() {
    if (!demo || loading || isStreaming || booked) return
    setLoading(true)
    setError('')
    try {
      const file = await fetch(sample)
      if (!file.ok) throw new Error()
      await sendAudio(new File([await file.blob()], 'exemple.wav', { type: 'audio/wav' }))
    } catch {
      setError('Exemple audio indisponible.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="workspace">
      <section className="channel">
        <div className="section-title">
          <h1>Message vocal</h1>
          <span>Transcription locale</span>
        </div>
        {messages.length > 0 && <MessageList />}
        <AudioPlayer />
        {escalation.active ? (
          <div className="handover">
            Demande en file d’attente
            <button onClick={reset} disabled={isStreaming}>
              Nouvelle session
            </button>
          </div>
        ) : (
          <div className={messages.length ? 'record compact' : 'record'}>
            {!messages.length && (
              <div>
                <Signal mode="audio" />
                <h2>Enregistrer une demande</h2>
                <p>Utilisez le micro ou importez un fichier audio.</p>
              </div>
            )}
            {error && <p role="alert">{error}</p>}
            {agentEvents.at(-1)?.agent === 'system' && <p role="alert">{agentEvents.at(-1)?.message}</p>}
            {isStreaming ? (
              <button className="identify" onClick={cancel}>
                Arrêter le traitement
              </button>
            ) : (
              <AudioRecorder onAudioReady={sendAudio} disabled={loading}>
                {demo && !booked && !isStreaming && (
                  <div className="sample">
                    <AudioLines size={21} />
                    <div>
                      <strong>Rendez-vous vendredi matin</strong>
                      <p>
                        {customer.customer_id
                          ? 'Voix synthétique · Réservation fictive à 9 h'
                          : 'Voix synthétique · Identifiez le client dans la messagerie pour réserver.'}
                      </p>
                    </div>
                    <button disabled={loading} onClick={example}>
                      Envoyer l’exemple <ArrowRight size={15} />
                    </button>
                  </div>
                )}
              </AudioRecorder>
            )}
          </div>
        )}
      </section>
      <AgentTimeline />
    </div>
  )
}
