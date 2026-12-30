/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          50:'#eff9f7', 100:'#d9efeb', 200:'#b4e0d9', 300:'#89c9be',
          400:'#4eaa9f', 500:'#23887d', 600:'#107469', 700:'#07645c',
          800:'#0b514d', 900:'#103c3c',
        },
        // Agent badge palette
        agent: {
          orchestrator:     '#7c3aed',  // violet
          voice:            '#06b6d4',  // cyan
          intent:           '#f59e0b',  // amber
          tool:             '#10b981',  // emerald
          action:           '#3b82f6',  // blue
          escalation:       '#ef4444',  // red
          reporter:         '#6b7280',  // gray
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
      animation: {
        'slide-in': 'slideIn 0.25s ease-out',
        'fade-in': 'fadeIn 0.3s ease-out',
        'pulse-ring': 'pulseRing 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'typing': 'typing 1.2s ease-in-out infinite',
        'shimmer': 'shimmer 2s linear infinite',
      },
      keyframes: {
        slideIn: {
          '0%':   { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        fadeIn: {
          '0%':   { opacity: '0' },
          '100%': { opacity: '1' },
        },
        pulseRing: {
          '0%, 100%': { boxShadow: '0 0 0 0 rgba(239, 68, 68, 0.4)' },
          '50%':      { boxShadow: '0 0 0 12px rgba(239, 68, 68, 0)' },
        },
        typing: {
          '0%, 80%, 100%': { opacity: '0.3', transform: 'scale(0.8)' },
          '40%':           { opacity: '1',   transform: 'scale(1)' },
        },
        shimmer: {
          '0%':   { backgroundPosition: '-1000px 0' },
          '100%': { backgroundPosition:  '1000px 0' },
        },
      },
    },
  },
  plugins: [],
}
