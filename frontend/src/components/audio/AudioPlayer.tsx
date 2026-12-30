import { Volume2 } from 'lucide-react'
import { useEffect, useRef } from 'react'

import { useConversation } from '@/stores/conversationStore'

export function AudioPlayer() {
  const url = useConversation((s) => s.lastAudioUrl)
  const audioRef = useRef<HTMLAudioElement | null>(null)

  // Autoplay when a new URL arrives
  useEffect(() => {
    if (url && audioRef.current) {
      audioRef.current.play().catch(() => {
        // Browser may block autoplay; user can press play manually
      })
    }
  }, [url])

  if (!url) return null

  return (
    <div className="playback px-6 py-2 bg-white border-t border-slate-100">
      <div className="max-w-3xl mx-auto flex items-center gap-3 px-3 py-2 rounded-lg bg-slate-50">
        <Volume2 className="w-4 h-4 text-brand-500 shrink-0" />
        <span className="text-xs font-medium text-slate-600 shrink-0">Réponse vocale</span>
        <audio ref={audioRef} src={url} aria-label="Lecture de la réponse" controls className="flex-1 min-w-0 h-8" />
      </div>
    </div>
  )
}
