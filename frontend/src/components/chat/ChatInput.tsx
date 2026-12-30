import { ArrowUp, Square } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { Button } from '@/components/ui'
import { useConversation } from '@/stores/conversationStore'

interface ChatInputProps {
  onSend: (text: string) => void
  onStop?: () => void
}

export function ChatInput({ onSend, onStop }: ChatInputProps) {
  const [value, setValue] = useState('')
  const isStreaming = useConversation((s) => s.isStreaming)
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  // Auto-resize textarea
  useEffect(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 200) + 'px'
  }, [value])

  const send = () => {
    const trimmed = value.trim()
    if (!trimmed || isStreaming) return
    onSend(trimmed)
    setValue('')
  }

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send()
    }
  }

  return (
    <div className="composer">
      <div className="max-w-3xl mx-auto">
        <div className="flex items-end gap-2 px-3 py-2 rounded-lg bg-white border border-slate-200 focus-within:border-brand-400 focus-within:ring-2 focus-within:ring-brand-100 transition-all">
          <textarea
            ref={textareaRef}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={onKeyDown}
            aria-label="Message du client"
            placeholder="Écrire un message…"
            disabled={isStreaming}
            rows={1}
            className="flex-1 min-w-0 bg-transparent resize-none outline-none text-sm placeholder:text-slate-400 disabled:opacity-60 max-h-48 py-1.5"
          />
          {isStreaming ? (
            <Button variant="danger" size="icon" onClick={onStop} title="Arrêter">
              <Square className="w-4 h-4" />
            </Button>
          ) : (
            <Button
              variant="primary"
              size="icon"
              onClick={send}
              disabled={!value.trim()}
              title="Envoyer (Entrée)"
            >
              <ArrowUp className="w-5 h-5" />
            </Button>
          )}
        </div>
        <p className="text-[11px] text-slate-500 mt-2 text-center">
          Entrée pour envoyer. Historique enregistré sur cet appareil.
        </p>
      </div>
    </div>
  )
}
