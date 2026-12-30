/**
 * hooks/useHealth.ts
 * -------------------
 * Polls /api/health every N seconds and exposes the result.
 */
import { useEffect, useState } from 'react'

import { api } from '@/services/api'
import type { HealthResponse } from '@/types/events'

export function useHealth(intervalMs = 8000) {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false

    const fetchOnce = async () => {
      try {
        const data = await api.health()
        if (!cancelled) {
          setHealth(data)
          setError(null)
        }
      } catch (e: any) {
        if (!cancelled) setError(e.message || 'Backend unreachable')
      }
    }

    fetchOnce()
    const timer = setInterval(fetchOnce, intervalMs)

    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [intervalMs])

  return { health, error }
}
