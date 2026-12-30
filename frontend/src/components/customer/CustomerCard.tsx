import { UserRound, UserRoundCheck } from 'lucide-react'
import { useConversation } from '@/stores/conversationStore'

export function CustomerCard() {
  const customer = useConversation((s) => s.customer)
  const known = !!customer.customer_id
  return (
    <div className="customer">
      <div>{known ? <UserRoundCheck /> : <UserRound />}</div>
      <div>
        <strong>{known ? customer.full_name : 'Client non identifié'}</strong>
        <p>
          {known
            ? [customer.phone_number, customer.city].filter(Boolean).join(' · ')
            : 'En attente du numéro de téléphone'}
        </p>
      </div>
    </div>
  )
}
