import { Mic, Square, Trash2, Upload } from 'lucide-react'
import { useCallback, useRef, useState } from 'react'

import { Button } from '@/components/ui'
import { useMediaRecorder } from '@/hooks/useMediaRecorder'
import { cn } from '@/lib/utils'

import { AudioVisualizer } from './AudioVisualizer'

interface AudioRecorderProps {
  onAudioReady: (blob: Blob) => void
  children?: React.ReactNode
  disabled?: boolean
}

function formatDuration(ms: number): string {
  const totalSec = Math.floor(ms / 1000)
  const min = Math.floor(totalSec / 60)
  const sec = totalSec % 60
  return `${min.toString().padStart(2, '0')}:${sec.toString().padStart(2, '0')}`
}

export function AudioRecorder({ onAudioReady, disabled, children }: AudioRecorderProps) {
  const [level, setLevel] = useState(0)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const { isRecording, isRequesting, durationMs, error, start, stop, cancel } = useMediaRecorder({
    onLevel: setLevel,
    onStop: (blob) => {
      onAudioReady(blob)
    },
  })

  const onFileSelected = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0]
      if (file) {
        onAudioReady(file)
        e.target.value = '' // allow re-uploading the same file
      }
    },
    [onAudioReady],
  )

  return (
    <div className="recorder">
      {/* Visualizer (when recording) */}
      {isRecording ? (
        <div className="flex flex-col items-center gap-4 animate-fade-in">
          <AudioVisualizer level={level} variant="mic" size={96} />
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-red-500 animate-pulse" />
            <span className="font-mono text-lg font-semibold text-red-600">
              {formatDuration(durationMs)}
            </span>
          </div>
          <p className="text-sm text-slate-500">Parlez maintenant…</p>
        </div>
      ) : isRequesting ? (
        <div className="flex flex-col items-center gap-4 animate-fade-in">
          <div className="w-40 h-40 rounded-full bg-slate-100 flex items-center justify-center animate-pulse">
            <Mic className="w-12 h-12 text-slate-400" />
          </div>
          <p className="text-sm text-slate-500">Demande d'accès au micro…</p>
        </div>
      ) : (
        <button
          onClick={start}
          disabled={disabled}
          className={cn(
            'mic',
            'bg-brand-700 text-white hover:bg-brand-800',
            'transition-all hover:scale-105 active:scale-95',
            'disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:scale-100',
          )}
        >
          <Mic className="w-5 h-5" />
          <span className="font-medium">Enregistrer</span>
        </button>
      )}

      {/* Error display */}
      {error && (
        <div className="px-4 py-2 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700 max-w-md text-center">
          {error}
        </div>
      )}

      {/* Action buttons */}
      <div className="flex items-center gap-3 flex-wrap justify-center">
        {isRecording ? (
          <>
            <Button variant="danger" size="lg" onClick={stop}>
              <Square className="w-4 h-4" />
              Arrêter et envoyer
            </Button>
            <Button variant="ghost" size="lg" onClick={cancel}>
              <Trash2 className="w-4 h-4" />
              Annuler
            </Button>
          </>
        ) : (
          <>
            <input
              ref={fileInputRef}
              type="file"
              accept="audio/*"
              onChange={onFileSelected}
              className="hidden"
            />
            <Button
              variant="secondary"
              size="md"
              onClick={() => fileInputRef.current?.click()}
              disabled={disabled || isRequesting}
            >
              <Upload className="w-4 h-4" />
              Importer un fichier
            </Button>
          </>
        )}
      </div>
      {!isRecording && !isRequesting && children}
    </div>
  )
}
