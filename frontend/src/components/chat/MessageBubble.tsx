import { UserRound, Headset } from 'lucide-react'
import { formatTime } from '@/lib/utils'
import type { Message } from '@/types/events'

export function MessageBubble({ message }: { message: Message }) {
  const user = message.role === 'user'
  const Icon = user ? UserRound : Headset
  return (
    <article className={user ? 'note caller' : 'note'}>
      <Icon size={18} />
      <div>
        <header>
          {user ? 'Client' : 'Opérateur IA'} <time>{formatTime(message.timestamp)}</time>
        </header>
        {message.escalated && <strong>Transfert demandé</strong>}
        <p dir="auto">
          {message.content}
          {message.streaming && '…'}
        </p>
      </div>
    </article>
  )
}
