import { useAutoScroll } from '@/hooks/useAutoScroll'
import { useConversation } from '@/stores/conversationStore'

import { MessageBubble } from './MessageBubble'
import { TypingIndicator } from './TypingIndicator'

export function MessageList() {
  const messages = useConversation((s) => s.messages)
  const liveTranscript = useConversation((s) => s.liveTranscript)
  const liveResponse = useConversation((s) => s.liveResponse)
  const isStreaming = useConversation((s) => s.isStreaming)
  const scrollKey = `${messages.length}-${liveTranscript}-${liveResponse}-${isStreaming}`

  const scrollRef = useAutoScroll<HTMLDivElement>(scrollKey)

  const isWaitingForResponse =
    isStreaming && messages.length > 0 && messages[messages.length - 1].role === 'user'

  return (
    <div ref={scrollRef} role="log" className="flex-1 overflow-y-auto conv-bg">
      <div className="max-w-3xl mx-auto px-6 py-6 space-y-4">
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}
        {liveTranscript && (
          <div className="flex justify-end">
            <div className="max-w-[80%] rounded-2xl rounded-br-md bg-emerald-50 border border-emerald-200 px-4 py-2.5">
              <p className="text-[10px] uppercase tracking-wide font-semibold text-emerald-700">
                Transcription en cours
              </p>
              <p className="mt-1 text-sm text-slate-800">{liveTranscript}</p>
            </div>
          </div>
        )}
        {isWaitingForResponse && <TypingIndicator />}
      </div>
    </div>
  )
}
