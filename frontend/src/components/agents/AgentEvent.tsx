import { agentLabel, formatTime } from '@/lib/utils'
import type { AgentEvent as Event } from '@/types/events'

export function AgentEvent({ event }: { event: Event }) {
  return (
    <div className="trace">
      <strong>{agentLabel(event.agent)}</strong>
      <time>{formatTime(event.timestamp)}</time>
      <p dir="auto">{event.message.replace(/^[^\p{L}\p{N}]+/u, '')}</p>
    </div>
  )
}
