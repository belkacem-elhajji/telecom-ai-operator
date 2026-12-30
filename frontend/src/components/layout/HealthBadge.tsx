import type { useHealth } from '@/hooks/useHealth'

export function HealthBadge({ health: h, error }: ReturnType<typeof useHealth>) {
  if (error || !h) return <span className="health">{error ? 'Serveur indisponible' : 'Connexion…'}</span>
  return (
    <details className="health">
      <summary>
        <i className={h.status} />
        {h.live_trial ? 'Essai en direct · API payante' : h.offline_demo
          ? h.database_ok
            ? 'Démo hors ligne'
            : 'Démo indisponible'
          : h.status === 'ok'
            ? 'Mode connecté'
            : 'Service dégradé'}
      </summary>
      <div>
        <strong>{h.offline_demo || h.live_trial ? 'Données fictives' : 'Configuration du service'}</strong>
        <p>
          {h.offline_demo || h.live_trial ? 'SQLite' : 'MySQL'} · {h.database_ok ? 'Disponible' : 'Indisponible'}
        </p>
        <p>Groq · {h.offline_demo ? 'Désactivé' : h.groq ? 'Configuré' : 'Non configuré'}</p>
        <p>Synthèse · {h.tts ? 'Configurée' : 'Indisponible'}</p>
        <p>Whisper · {h.whisper_model}</p>
      </div>
    </details>
  )
}
