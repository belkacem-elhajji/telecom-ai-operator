import { MessageSquare, AudioLines, Phone } from 'lucide-react'
import { NavLink } from 'react-router-dom'

export function Sidebar() {
  return (
    <nav aria-label="Canaux">
      <span className="rail" aria-hidden="true" />
      <NavLink to="/chat">
        <MessageSquare />
        Messagerie
      </NavLink>
      <NavLink to="/audio">
        <AudioLines />
        Audio
      </NavLink>
      <NavLink to="/call">
        <Phone />
        Appel
      </NavLink>
    </nav>
  )
}
