import { createContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { useLocation } from 'react-router-dom'
import { useHealth } from '@/hooks/useHealth'
import { TopBar } from './TopBar'

export const DemoMode = createContext(false)

export function AppShell({ children }: { children: ReactNode }) {
  const { health, error } = useHealth()
  const [panel, setPanel] = useState(false)
  const { pathname } = useLocation()
  const main = useRef<HTMLElement>(null)
  useEffect(() => {
    if (!panel) return
    const media = matchMedia('(max-width:980px)')
    const close = () => { if (!media.matches) setPanel(false) }
    const opener = document.activeElement
    const content = main.current?.querySelector<HTMLElement>('.workspace > :is(.channel, div.flex-col)')
    if (content) content.inert = true
    main.current?.querySelector<HTMLButtonElement>('.views button')?.focus()
    media.addEventListener('change', close)
    return () => {
      media.removeEventListener('change', close)
      if (content) content.inert = false
      if (opener instanceof HTMLElement) opener.focus()
    }
  }, [panel, pathname])
  return (
    <DemoMode.Provider value={!!health?.offline_demo && !error}>
      <div
        className="console"
        onKeyDown={(e) => {
          if (e.key === 'Escape') setPanel(false)
        }}
      >
        <TopBar health={health} error={error} panel={panel} toggle={() => setPanel(!panel)} />
        <main ref={main} className={panel ? 'desk expanded' : 'desk'} data-route={pathname}>
          {panel && (
            <button className="scrim" onClick={() => setPanel(false)} aria-label="Fermer le dossier" />
          )}
          {children}
        </main>
      </div>
    </DemoMode.Provider>
  )
}
