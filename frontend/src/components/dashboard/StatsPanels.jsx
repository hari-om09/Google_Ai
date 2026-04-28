/**
 * StatsBar — Top metric strip
 * TarpitPanel — Tarpitted sessions monitor
 */

// ── StatsBar ───────────────────────────────────────────────────────────────

function StatCard({ label, value, color = 'var(--cyan)', sublabel }) {
  return (
    <div style={{
      flex: 1, padding: '14px 18px',
      borderRight: 'var(--border)',
      display: 'flex', flexDirection: 'column', gap: 2,
    }}>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: 'var(--text-muted)', letterSpacing: 1.5, textTransform: 'uppercase' }}>
        {label}
      </div>
      <div style={{ fontFamily: 'var(--font-display)', fontSize: 28, fontWeight: 700, color, lineHeight: 1.1, letterSpacing: -0.5 }}>
        {typeof value === 'number' ? value.toLocaleString() : value}
      </div>
      {sublabel && (
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: 'var(--text-muted)' }}>{sublabel}</div>
      )}
    </div>
  )
}

export function StatsBar({ stats, connected }) {
  return (
    <div style={{
      display: 'flex', alignItems: 'stretch',
      background: 'var(--bg-panel)',
      border: 'var(--border)',
      borderRadius: 'var(--radius-lg)',
      overflow: 'hidden',
      position: 'relative',
    }}>
      {/* Left corner accent */}
      <div style={{ position: 'absolute', top: 0, left: 0, width: 40, height: 2, background: 'var(--cyan)' }} />
      <div style={{ position: 'absolute', top: 0, left: 0, width: 2, height: 40, background: 'var(--cyan)' }} />

      <StatCard label="Live Viewers"       value={stats.totalViewers}          color="var(--cyan)"  sublabel="active sessions" />
      <StatCard label="Bots Detected"      value={stats.botsDetected}          color="var(--red)"   sublabel="this session" />
      <StatCard label="In Tarpit"          value={stats.tarpitted}             color="#7c3aed"      sublabel="bandwidth wasted" />
      <StatCard label="Frames Fingerprinted" value={stats.framesFingerprinted} color="var(--green)" sublabel="Merkle-audited" />

      {/* Connection status */}
      <div style={{
        padding: '14px 18px', display: 'flex', alignItems: 'center', gap: 8,
        flexShrink: 0, minWidth: 130,
      }}>
        <span style={{
          width: 8, height: 8, borderRadius: '50%', flexShrink: 0,
          background: connected ? 'var(--green)' : 'var(--red)',
          boxShadow: connected ? '0 0 8px var(--green)' : '0 0 8px var(--red)',
          animation: connected ? 'blink 2s infinite' : 'none',
          display: 'block',
        }} />
        <div>
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: 'var(--text-muted)', letterSpacing: 1 }}>ENGINE</div>
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: 12, color: connected ? 'var(--green)' : 'var(--red)' }}>
            {connected ? 'ONLINE' : 'OFFLINE'}
          </div>
        </div>
      </div>
    </div>
  )
}


// ── TarpitPanel ────────────────────────────────────────────────────────────

function formatBytes(bytes) {
  if (bytes < 1024)        return `${bytes} B`
  if (bytes < 1_048_576)   return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1_048_576).toFixed(2)} MB`
}

export function TarpitPanel({ sessions }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <div style={{
        display: 'flex', alignItems: 'center', gap: 8, padding: '12px 14px',
        borderBottom: 'var(--border)', flexShrink: 0,
      }}>
        <span style={{ fontSize: 14 }}>☠</span>
        <span style={{ fontFamily: 'var(--font-display)', fontSize: 13, letterSpacing: 2, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
          Tarpit Active
        </span>
        <span style={{
          marginLeft: 'auto', background: 'rgba(124,58,237,0.2)', color: '#a78bfa',
          padding: '1px 7px', borderRadius: 10, fontSize: 11, fontFamily: 'var(--font-mono)',
        }}>
          {sessions.length} trapped
        </span>
      </div>

      <div style={{ flex: 1, overflowY: 'auto', padding: '8px 12px' }}>
        {sessions.length === 0 ? (
          <div style={{ textAlign: 'center', color: 'var(--text-muted)', marginTop: 30, fontFamily: 'var(--font-mono)', fontSize: 11 }}>
            TARPIT EMPTY
          </div>
        ) : (
          sessions.map((s, i) => (
            <div key={s.session_id + i} style={{
              display: 'flex', justifyContent: 'space-between', alignItems: 'center',
              padding: '7px 8px', marginBottom: 4,
              background: 'rgba(124,58,237,0.06)',
              border: '1px solid rgba(124,58,237,0.2)',
              borderRadius: 3,
            }}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: '#a78bfa' }}>
                …{s.session_id.slice(-10)}
              </span>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: 'var(--text-muted)' }}>
                {formatBytes(s.garbage_bytes_served)} served
              </span>
            </div>
          ))
        )}
      </div>

      {sessions.length > 0 && (
        <div style={{
          padding: '8px 12px', borderTop: 'var(--border)', flexShrink: 0,
          fontFamily: 'var(--font-mono)', fontSize: 10, color: 'var(--text-muted)',
        }}>
          total wasted:{' '}
          <span style={{ color: '#a78bfa' }}>
            {formatBytes(sessions.reduce((sum, s) => sum + (s.garbage_bytes_served || 0), 0))}
          </span>
        </div>
      )}
    </div>
  )
}
