import { useState } from 'react'
import { Activity, ListChecks, Layers3 } from 'lucide-react'
import { CustomerCard } from '@/components/customer/CustomerCard'
import { useConversation } from '@/stores/conversationStore'
import { AgentEvent } from './AgentEvent'
import { EscalationCard } from './EscalationCard'
import { ToolCallCard } from './ToolCallCard'

export function AgentTimeline() {
  const { agentEvents, toolEvents, sessionId, isStreaming } = useConversation()
  const [trace, setTrace] = useState(false)
  const events = trace ? agentEvents : toolEvents
  return (
    <aside className="dossier" aria-label="Suivi de session">
      <div className="section-title">
        <h2>Dossier client</h2>
        <code title="Session">{sessionId?.slice(0, 8)}</code>
      </div>
      <CustomerCard />
      <EscalationCard />
      <div className="views">
        <button aria-pressed={!trace} onClick={() => setTrace(false)}>
          <ListChecks />
          Opérations <b>{toolEvents.length}</b>
        </button>
        <button aria-pressed={trace} onClick={() => setTrace(true)}>
          <Activity />
          Journal <b>{agentEvents.length}</b>
        </button>
      </div>
      <div className="journal" key={String(trace)}>
        {!events.length && (
          <div className="waiting">
            <Layers3 size={26} strokeWidth={1.4} />
            <strong>
              {isStreaming ? 'Traitement en cours' : trace ? 'Aucune activité' : 'Aucune opération'}
            </strong>
            <p>
              {trace
                ? 'Les étapes de traitement apparaîtront ici.'
                : 'Les tickets et rendez-vous de cette session apparaîtront ici.'}
            </p>
          </div>
        )}
        {trace
          ? agentEvents
              .slice()
              .reverse()
              .map((e) => <AgentEvent key={e.id} event={e} />)
          : toolEvents
              .slice()
              .reverse()
              .map((e) => <ToolCallCard key={e.id} event={e} />)}
      </div>
    </aside>
  )
}
