/**
 * AlertFeed — Real-time bot detection alert log
 * Slides in from the right on new alerts.
 */

import { formatDistanceToNow } from 'date-fns'

const SEVERITY_CONFIG = {
  critical: { color: '#ff2d55', bg: 'rgba(255,45,85,0.08)', label: '⚠ CRITICAL', border: 'rgba(255,45,85,0.4)' },
  high:     { color: '#ff6b35', bg: 'rgba(255,107,53,0.08)', label: '▲ HIGH',    border: 'rgba(255,107,53,0.35)' },
  medium:   { color: '#ffb300', bg: 'rgba(255,179,0,0.08)',  label: '◆ MEDIUM',  border: 'rgba(255,179,0,0.3)' },
  low:      { color: '#00e5ff', bg: 'rgba(0,229,255,0.05)',  label: '◉ LOW',     border: 'rgba(0,229,255,0.2)' },
}

function AlertCard({ alert, index }) {
  const cfg = SEVERITY_CONFIG[alert.severity] || SEVERITY_CONFIG.low
  const age = formatDistanceToNow(new Date(alert.detected_at), { addSuffix: true })

  return (
    <div style={{
      background: cfg.bg,
      border: `1px solid ${cfg.border}`,
      borderLeft: `3px solid ${cfg.color}`,
      borderRadius: 4,
      padding: '10px 12px',
      marginBottom: 8,
      animation: 'slide-in-right 0.3s ease both',
      animationDelay: `${index * 0.05}s`,
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
        <span style={{ color: cfg.color, fontFamily: 'var(--font-mono)', fontSize: 11, fontWeight: 700, letterSpacing: 1 }}>
          {cfg.label}
        </span>
        <span style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', fontSize: 10 }}>{age}</span>
      </div>

      <div style={{ color: 'var(--text-secondary)', fontSize: 12, marginBottom: 6 }}>
        Bot cluster detected:{' '}
        <span style={{ color: cfg.color, fontWeight: 600 }}>{alert.clique_sessions.length} sessions</span>
      </div>

      <div style={{ display: 'flex', gap: 12, fontSize: 11, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
        <span>centrality: <span style={{ color: 'var(--text-secondary)' }}>{alert.graph_centrality.toFixed(3)}</span></span>
        <span>action: <span style={{ color: '#7c3aed' }}>TARPIT</span></span>
      </div>

      {/* Session ID mini-tags */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginTop: 8 }}>
        {alert.clique_sessions.slice(0, 6).map(sid => (
          <span key={sid} style={{
            background: 'rgba(0,0,0,0.4)',
            border: '1px solid rgba(255,255,255,0.06)',
            borderRadius: 2,
            padding: '1px 5px',
            fontFamily: 'var(--font-mono)',
            fontSize: 9,
            color: 'var(--text-muted)',
          }}>
            {sid.slice(-8)}
          </span>
        ))}
        {alert.clique_sessions.length > 6 && (
          <span style={{ fontSize: 9, color: 'var(--text-muted)', alignSelf: 'center' }}>
            +{alert.clique_sessions.length - 6} more
          </span>
        )}
      </div>
    </div>
  )
}

export default function AlertFeed({ alerts }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <div style={{
        display: 'flex', alignItems: 'center', gap: 8, padding: '12px 14px',
        borderBottom: 'var(--border)', flexShrink: 0,
      }}>
        <span className="animate-blink" style={{ width: 7, height: 7, borderRadius: '50%', background: '#ff2d55', display: 'block' }} />
        <span style={{ fontFamily: 'var(--font-display)', fontSize: 13, letterSpacing: 2, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
          Threat Feed
        </span>
        <span style={{
          marginLeft: 'auto', background: 'rgba(255,45,85,0.15)', color: '#ff2d55',
          padding: '1px 7px', borderRadius: 10, fontSize: 11, fontFamily: 'var(--font-mono)',
        }}>
          {alerts.length}
        </span>
      </div>

      <div style={{ flex: 1, overflowY: 'auto', padding: '10px 12px' }}>
        {alerts.length === 0 ? (
          <div style={{ textAlign: 'center', color: 'var(--text-muted)', marginTop: 40, fontFamily: 'var(--font-mono)', fontSize: 12 }}>
            <div style={{ fontSize: 24, marginBottom: 8 }}>◉</div>
            NO THREATS DETECTED
          </div>
        ) : (
          alerts.map((a, i) => <AlertCard key={a.alert_id} alert={a} index={i} />)
        )}
      </div>
    </div>
  )
}
