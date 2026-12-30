/**
 * hooks/useAutoScroll.ts
 * -----------------------
 * Auto-scrolls a ref'd container to the bottom whenever the watched value
 * changes. Respects user scroll: if the user scrolled up, we don't snap.
 */
import { useEffect, useRef } from 'react'

export function useAutoScroll<T extends HTMLElement>(dep: unknown) {
  const ref = useRef<T | null>(null)
  const userScrolledUp = useRef(false)

  // Detect manual scroll-up
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const onScroll = () => {
      const threshold = 80
      const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < threshold
      userScrolledUp.current = !atBottom
    }
    el.addEventListener('scroll', onScroll, { passive: true })
    return () => el.removeEventListener('scroll', onScroll)
  }, [])

  // Snap to bottom when dep changes (unless user scrolled up)
  useEffect(() => {
    const el = ref.current
    if (!el || userScrolledUp.current) return
    requestAnimationFrame(() => {
      el.scrollTop = el.scrollHeight
    })
  }, [dep])

  return ref
}
