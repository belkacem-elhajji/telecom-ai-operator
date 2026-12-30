/**
 * hooks/useCallSession.ts
 * ------------------------
 * Re-export shim for backwards compatibility.
 *
 * The actual implementation is now a global Zustand store in
 * `@/stores/callStore` so that all components share ONE WebSocket session
 * instead of creating a new one per component instance.
 */
export { useCallSession, type CallPhase } from '@/stores/callStore'
