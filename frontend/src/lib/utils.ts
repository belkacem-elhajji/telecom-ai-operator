import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

/** Tailwind-aware className merger */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs))
}

/** "14:32:05" */
export function formatTime(input?: string | Date): string {
  if (!input) return ''
  // The event bus emits naive UTC ISO strings. Browser timestamps already carry a zone.
  const utc = typeof input === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?$/.test(input)
  const d = typeof input === 'string' ? new Date(utc ? input + 'Z' : input) : input
  return d.toLocaleTimeString('fr-FR', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

/** Short relative time : "à l'instant", "il y a 2min" */
export function formatRelative(input?: string | Date): string {
  if (!input) return ''
  const d = typeof input === 'string' ? new Date(input) : input
  const diff = (Date.now() - d.getTime()) / 1000
  if (diff < 5) return "à l'instant"
  if (diff < 60) return `il y a ${Math.floor(diff)}s`
  if (diff < 3600) return `il y a ${Math.floor(diff / 60)}min`
  if (diff < 86400) return `il y a ${Math.floor(diff / 3600)}h`
  return d.toLocaleDateString('fr-FR')
}

/** Lightweight UUID for React keys (no crypto dep needed for local IDs) */
export function uid(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 9)}`
}

/** Color matching an agent name (tailwind class names) */
export function agentColor(name: string): { bg: string; text: string; ring: string; hex: string } {
  const map: Record<string, { bg: string; text: string; ring: string; hex: string }> = {
    orchestrator:     { bg: 'bg-agent-orchestrator',     text: 'text-agent-orchestrator',     ring: 'ring-agent-orchestrator',     hex: '#7c3aed' },
    voice_agent:      { bg: 'bg-agent-voice',            text: 'text-agent-voice',            ring: 'ring-agent-voice',            hex: '#06b6d4' },
    intent_agent:     { bg: 'bg-agent-intent',           text: 'text-agent-intent',           ring: 'ring-agent-intent',           hex: '#f59e0b' },
    tool_agent:       { bg: 'bg-agent-tool',             text: 'text-agent-tool',             ring: 'ring-agent-tool',             hex: '#10b981' },
    action_agent:     { bg: 'bg-agent-action',           text: 'text-agent-action',           ring: 'ring-agent-action',           hex: '#3b82f6' },
    escalation_agent: { bg: 'bg-agent-escalation',       text: 'text-agent-escalation',       ring: 'ring-agent-escalation',       hex: '#ef4444' },
    reporter_agent:   { bg: 'bg-agent-reporter',         text: 'text-agent-reporter',         ring: 'ring-agent-reporter',         hex: '#6b7280' },
  }
  return map[name] || { bg: 'bg-slate-400', text: 'text-slate-600', ring: 'ring-slate-300', hex: '#94a3b8' }
}

/** Human-readable agent labels */
export function agentLabel(name: string): string {
  const map: Record<string, string> = {
    orchestrator:     'Orchestrator',
    voice_agent:      'Voice',
    intent_agent:     'Intent',
    tool_agent:       'Tool',
    action_agent:     'Action',
    escalation_agent: 'Escalation',
    reporter_agent:   'Reporter',
  }
  return map[name] || name
}
