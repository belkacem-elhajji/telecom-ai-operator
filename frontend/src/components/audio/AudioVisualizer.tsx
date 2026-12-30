import { useEffect, useRef } from 'react'

import { cn } from '@/lib/utils'

interface AudioVisualizerProps {
  /** Audio level 0..1 (current RMS) */
  level: number
  /** Visual variant */
  variant?: 'mic' | 'call-listening' | 'call-speaking' | 'call-ai'
  size?: number
}

const VARIANT_COLORS = {
  mic:               { ring: 'bg-red-500',     pulse: 'bg-red-400' },
  'call-listening':  { ring: 'bg-emerald-500', pulse: 'bg-emerald-400' },
  'call-speaking':   { ring: 'bg-cyan-600',    pulse: 'bg-cyan-400' },
  'call-ai':         { ring: 'bg-cyan-500',    pulse: 'bg-cyan-400' },
}

/**
 * Concentric pulsing circles with size driven by the audio level.
 * Used in the recording state and during the call.
 */
export function AudioVisualizer({
  level,
  variant = 'mic',
  size = 160,
}: AudioVisualizerProps) {
  const ref = useRef<HTMLDivElement | null>(null)
  const colors = VARIANT_COLORS[variant]

  // Use direct DOM mutation for smoothness (avoids 60fps React re-renders)
  useEffect(() => {
    if (ref.current) {
      const scale = 1 + Math.min(level, 1) * 0.4
      ref.current.style.transform = `scale(${scale})`
    }
  }, [level])

  return (
    <div
      className="relative flex items-center justify-center"
      style={{ width: size, height: size }}
    >
      {/* Outer pulse rings */}
      <div
        className={cn(
          'absolute inset-0 rounded-full opacity-20 animate-ping',
          colors.pulse
        )}
      />
      <div
        className={cn(
          'absolute inset-4 rounded-full opacity-30',
          colors.pulse
        )}
      />

      {/* Level-reactive inner circle */}
      <div
        ref={ref}
        className={cn(
          'absolute inset-8 rounded-full shadow-lg transition-transform duration-75',
          colors.ring
        )}
        style={{ transformOrigin: 'center' }}
      />
    </div>
  )
}
