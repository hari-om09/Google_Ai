/**
 * StreamGuard Nexus — Command Center Dashboard
 *
 * Layout (3-column war room):
 * ┌────────────────── HEADER ──────────────────┐
 * │            STATS BAR (4 metrics)           │
 * ├────────────┬───────────────────┬───────────┤
 * │  LEGEND /  │   LIVE GRAPH      │  ALERTS   │
 * │  GRAPH KEY │   (D3 force viz)  │   FEED    │
 * │            │                   │           │
 * │            ├───────────────────┤           │
 * │            │   TARPIT MONITOR  │           │
 * └────────────┴───────────────────┴───────────┘
 */

import { useState, useRef, useEffect } from 'react'
import LiveGraph from './components/graph/LiveGraph.jsx'
import AlertFeed from './components/alerts/AlertFeed.jsx'
import { StatsBar, TarpitPanel } from './components/dashboard/StatsPanels.jsx'
import { useStreamGuard } from './hooks/useStreamGuard.js'

const LEGEND = [
  { status: 'clean',   color: '#00e5ff', label: 'Legitimate Viewer' },
  { status: 'suspect', color: '#ffb300', label: 'Suspect Behaviour' },
  { status: 'bot',     color: '#ff2d55', label: 'Confirmed Bot' },
  { status: 'tarpit',  color: '#7c3aed', label: 'In Tarpit' },
]

function useContainerSize(ref) {
  const [size, setSize] = useState({ width: 0, height: 0 })
  useEffect(() => {
    if (!ref.current) return
    const ro = new ResizeObserver(entries => {
      for (const e of entries) {
        const { width, height } = e.contentRect
        setSize({ width: Math.floor(width), height: Math.floor(height) })
      }
    })
    ro.observe(ref.current)
    return () => ro.disconnect()
  }, [])
  return size
}

// Blinking clock
function Clock() {
  const [time, setTime] = useState(new Date())
  useEffect(() => {
    const t = setInterval(() => setTime(new Date()), 1000)
    return () => clearInterval(t)
  }, [])
  return (
    <span style={{ fontFamily: 'var(--font-mono)', fontSize: 13, color: 'var(--cyan)', letterSpacing: 2 }}>
      {time.toUTCString().slice(17, 25)} UTC
    </span>
  )
}

export default function App() {
  const { graph, alerts, tarpitStats, connected, stats } = useStreamGuard('demo-stream', true)
  const graphContainerRef = useRef(null)
  const { width: gw, height: gh } = useContainerSize(graphContainerRef)

  return (
    <div style={{
      display: 'flex', flexDirection: 'column', height: '100vh', width: '100vw',
      background: 'var(--bg-void)', padding: 12, gap: 10, overflow: 'hidden',
    }}>

      {/* ── HEADER ── */}
      <header style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '0 4px', flexShrink: 0,
      }}>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 12 }}>
          <h1 style={{
            fontFamily: 'var(--font-display)', fontSize: 22, fontWeight: 700,
            color: 'var(--cyan)', letterSpacing: 3, textTransform: 'uppercase',
            textShadow: '0 0 20px rgba(0,229,255,0.5)',
          }}>
            StreamGuard
          </h1>
          <span style={{
            fontFamily: 'var(--font-display)', fontSize: 22, fontWeight: 400,
            color: 'var(--text-secondary)', letterSpacing: 3,
          }}>
            NEXUS
          </span>
          <span style={{
            fontFamily: 'var(--font-mono)', fontSize: 9, color: 'var(--text-muted)',
            letterSpacing: 1, alignSelf: 'center',
          }}>
            v1.0 // GOOGLE SOLUTION CHALLENGE
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 24 }}>
          <Clock />
          <div style={{
            fontFamily: 'var(--font-mono)', fontSize: 11,
            color: 'var(--text-muted)', letterSpacing: 1,
          }}>
            STREAM: <span style={{ color: 'var(--text-secondary)' }}>CHAMPIONS-LEAGUE-FINAL</span>
          </div>
        </div>
      </header>

      {/* ── STATS BAR ── */}
      <div style={{ flexShrink: 0 }}>
        <StatsBar stats={stats} connected={connected} />
      </div>

      {/* ── MAIN 3-COLUMN LAYOUT ── */}
      <div style={{ flex: 1, display: 'flex', gap: 10, minHeight: 0 }}>

        {/* LEFT COLUMN — Legend + graph key */}
        <div style={{ width: 180, flexShrink: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>

          {/* Legend panel */}
          <div className="panel" style={{ padding: '14px 14px' }}>
            <div style={{
              fontFamily: 'var(--font-display)', fontSize: 11, letterSpacing: 2,
              color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 14,
            }}>
              Node Legend
            </div>
            {LEGEND.map(l => (
              <div key={l.status} style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 12 }}>
                <div style={{
                  width: 10, height: 10, borderRadius: '50%', flexShrink: 0,
                  background: l.color,
                  boxShadow: `0 0 6px ${l.color}`,
                }} />
                <span style={{ fontSize: 11, color: 'var(--text-secondary)' }}>{l.label}</span>
              </div>
            ))}
            <div style={{ marginTop: 8, paddingTop: 10, borderTop: 'var(--border)' }}>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: 9, color: 'var(--text-muted)', lineHeight: 1.8 }}>
                <div>THICK RED EDGE</div>
                <div style={{ color: 'var(--text-muted)', marginBottom: 4 }}>→ Bot cluster link</div>
                <div>THIN CYAN EDGE</div>
                <div style={{ color: 'var(--text-muted)' }}>→ Behaviour similarity</div>
              </div>
            </div>
          </div>

          {/* Algo info panel */}
          <div className="panel" style={{ padding: '14px 14px', flex: 1 }}>
            <div style={{
              fontFamily: 'var(--font-display)', fontSize: 11, letterSpacing: 2,
              color: 'var(--text-muted)', textTransform: 'uppercase', marginBottom: 12,
            }}>
              Algorithms
            </div>
            {[
              { name: 'pHash Fingerprint', status: 'ACTIVE', color: 'var(--green)' },
              { name: 'LSB Watermark',     status: 'ACTIVE', color: 'var(--green)' },
              { name: 'Graph Clique BFS',  status: 'SCANNING', color: 'var(--amber)' },
              { name: 'Betweenness Centrality', status: 'READY', color: 'var(--cyan)' },
              { name: 'Tarpit Router',     status: connected && stats.tarpitted > 0 ? 'FEEDING' : 'STANDBY', color: stats.tarpitted > 0 ? '#a78bfa' : 'var(--text-muted)' },
              { name: 'Merkle Audit Log',  status: 'LOGGING', color: 'var(--green)' },
            ].map(a => (
              <div key={a.name} style={{ marginBottom: 10 }}>
                <div style={{ fontSize: 10, color: 'var(--text-secondary)', marginBottom: 2 }}>{a.name}</div>
                <div style={{
                  fontFamily: 'var(--font-mono)', fontSize: 9, color: a.color, letterSpacing: 1,
                  display: 'flex', alignItems: 'center', gap: 5,
                }}>
                  <span style={{ width: 5, height: 5, borderRadius: '50%', background: a.color, display: 'block', flexShrink: 0 }} />
                  {a.status}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* CENTRE COLUMN — Graph + Tarpit */}
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 10, minWidth: 0 }}>

          {/* Graph panel */}
          <div className="panel" ref={graphContainerRef} style={{ flex: 1, minHeight: 0, position: 'relative' }}>
            {/* Panel label */}
            <div style={{
              position: 'absolute', top: 12, left: 16, zIndex: 10,
              fontFamily: 'var(--font-display)', fontSize: 11, letterSpacing: 2,
              color: 'var(--text-muted)', textTransform: 'uppercase',
              display: 'flex', alignItems: 'center', gap: 8,
            }}>
              <span className="animate-blink" style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--cyan)', display: 'block' }} />
              Live Viewer Network
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: 'var(--cyan)' }}>
                {graph.nodes?.length || 0} nodes · {graph.edges?.length || 0} edges
              </span>
            </div>

            {gw > 0 && gh > 0 && (
              <LiveGraph graph={graph} width={gw} height={gh} />
            )}
          </div>

          {/* Tarpit monitor */}
          <div className="panel" style={{ height: 180, flexShrink: 0 }}>
            <TarpitPanel sessions={tarpitStats} />
          </div>
        </div>

        {/* RIGHT COLUMN — Alert feed */}
        <div className="panel" style={{ width: 280, flexShrink: 0 }}>
          <AlertFeed alerts={alerts} />
        </div>
      </div>

      {/* ── FOOTER ── */}
      <div style={{
        flexShrink: 0, display: 'flex', justifyContent: 'space-between', alignItems: 'center',
        padding: '0 4px',
        fontFamily: 'var(--font-mono)', fontSize: 9, color: 'var(--text-muted)', letterSpacing: 1,
      }}>
        <span>STREAMGUARD NEXUS © 2024 · GOOGLE SOLUTION CHALLENGE · DIGITAL ASSET PROTECTION</span>
        <span>
          PILLAR I: VERTEX AI FINGERPRINT · PILLAR II: GRAPH SYBIL DETECTION · PILLAR III: ALGORITHMIC TARPIT
        </span>
      </div>
    </div>
  )
}
