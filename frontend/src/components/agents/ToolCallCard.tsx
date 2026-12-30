import { Check, ChevronDown, Clock3, X } from 'lucide-react'
import type { ToolEvent } from '@/types/events'
import { formatTime } from '@/lib/utils'

const names: Record<string, string> = {
  lookup_customer: 'Identification',
  get_service_status: 'Abonnement',
  get_subscription_status: 'Abonnement',
  check_appointment: 'Consultation du rendez-vous',
  create_ticket: 'Ouverture de ticket',
  create_appointment: 'Prise de rendez-vous',
  retrieve_faq: 'Recherche dans la FAQ',
  handoff_to_human: 'Transfert',
}

export function ToolCallCard({ event: e }: { event: ToolEvent }) {
  const o = e.output
  const Icon = e.success === undefined ? Clock3 : e.success ? Check : X
  const detail =
    e.success === undefined
      ? 'En cours'
      : !e.success
        ? 'Échec'
        : o?.found === false
          ? 'Client introuvable'
          : o?.ticket_id
            ? 'Ticket nº ' + o.ticket_id
            : (o?.slot_datetime &&
                new Date(o.slot_datetime).toLocaleString('fr-FR', {
                  dateStyle: 'medium',
                  timeStyle: 'short',
                })) ||
              o?.subscriptions?.[0]?.plan_name ||
              o?.full_name ||
              'Terminé'
  return (
    <details className="operation">
      <summary>
        <Icon size={17} color={e.success === false ? '#ff918a' : '#48dfef'} />
        <div>
          <strong>{names[e.tool] || e.tool}</strong>
          <p>{detail}</p>
        </div>
        <time>{formatTime(e.timestamp)}</time>
        <ChevronDown size={14} />
      </summary>
      <pre>
        {JSON.stringify(
          { outil: e.tool, arguments: e.arguments, résultat: e.output, erreur: e.error },
          null,
          2,
        )}
      </pre>
    </details>
  )
}
