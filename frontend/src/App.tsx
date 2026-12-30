import { Navigate, Route, Routes } from 'react-router-dom'

import { AudioView } from '@/components/audio/AudioView'
import { CallView } from '@/components/call/CallView'
import { ChatView } from '@/components/chat/ChatView'
import { AppShell } from '@/components/layout/AppShell'

export default function App() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<Navigate to="/chat" replace />} />
        <Route path="/chat" element={<ChatView />} />
        <Route path="/audio" element={<AudioView />} />
        <Route path="/call" element={<CallView />} />
        <Route path="*" element={<Navigate to="/chat" replace />} />
      </Routes>
    </AppShell>
  )
}
