export function TypingIndicator() {
  return (
    <div role="status" className="flex items-center gap-1 text-sm text-slate-500">
      <span className="mr-2">Traitement en cours</span>
      <i className="typing-dot" />
      <i className="typing-dot" />
      <i className="typing-dot" />
    </div>
  )
}
