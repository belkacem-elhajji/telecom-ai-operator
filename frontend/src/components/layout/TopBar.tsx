import { PanelRight, Plus } from 'lucide-react'
import { useConversation } from '@/stores/conversationStore'
import { useCallStore } from '@/stores/callStore'
import { useHealth } from '@/hooks/useHealth'
import { Sidebar } from './Sidebar'
import { HealthBadge } from './HealthBadge'

type Props = ReturnType<typeof useHealth> & { panel: boolean; toggle: () => void }

export function TopBar({ health, error, panel, toggle }: Props) {
  const reset = useConversation((s) => s.reset)
  const streaming = useConversation((s) => s.isStreaming)
  const phase = useCallStore((s) => s.phase)
  return (
    <header className="mast">
      <div className="brand">
        <svg viewBox="0 0 36 32" width="35" aria-hidden="true">
          <path
            d="M2 19v-6m6 11V8m6 21V3m6 19V10m6 16V6m6 13v-6"
            stroke="currentColor"
            strokeWidth="4"
            strokeLinecap="round"
          />
        </svg>
        Telecom <span>Operator</span>
      </div>
      <Sidebar />
      <HealthBadge health={health} error={error} />
      <button
        className="new"
        onClick={reset}
        disabled={streaming || !['idle', 'ended', 'error'].includes(phase)}
        title="Nouvelle session"
        aria-label="Nouvelle session"
      >
        <Plus size={17} /> <span>Nouvelle session</span>
      </button>
      <button className="switch" onClick={toggle} aria-label="Dossier client" aria-expanded={panel}>
        <PanelRight size={19} />
      </button>
    </header>
  )
}
