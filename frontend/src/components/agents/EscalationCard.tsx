import { PhoneForwarded } from 'lucide-react'
import { useConversation } from '@/stores/conversationStore'

export function EscalationCard() {
  const { active, reason, summary } = useConversation((s) => s.escalation)
  if (!active) return null
  const description = summary?.replace(
    'Customer explicitly requested a human operator.\nIntent: human_request\nMessage: ',
    'Demande du client · ',
  )
  return (
    <details className="queued" open>
      <summary>
        <PhoneForwarded size={16} />
        En attente d’un conseiller
      </summary>
      <p>{description || reason}</p>
    </details>
  )
}
