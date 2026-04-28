/**
 * useStreamGuard — custom React hook
 * Maintains a WebSocket connection to the FastAPI backend and
 * exposes live graph data, alert log, and tarpit stats.
 */

import { useState, useEffect, useCallback, useRef } from 'react'

const WS_URL = (streamId) =>
  `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/stream/ws/${streamId}`

// Demo/mock data for when backend isn't connected
function generateMockGraph(tick) {
  const count = 40 + Math.floor(Math.sin(tick * 0.1) * 10)
  const nodes = []
  const edges = []

  const statuses = ['clean', 'clean', 'clean', 'clean', 'suspect', 'bot', 'tarpit']

  for (let i = 0; i < count; i++) {
    nodes.push({
      id: `session-${i}`,
      status: i < 5 && tick > 3 ? 'bot' : statuses[Math.floor(Math.random() * statuses.length)],
      ip: `192.168.${Math.floor(i / 10)}.${i % 255}`,
      rate: +(Math.random() * 10).toFixed(2),
    })
  }

  // Bot clique: nodes 0-4 all connected
  if (tick > 3) {
    for (let i = 0; i < 5; i++) {
      for (let j = i + 1; j < 5; j++) {
        edges.push({ source: `session-${i}`, target: `session-${j}`, weight: 0.97 })
      }
    }
  }

  // Random legitimate edges
  for (let k = 0; k < 20; k++) {
    const a = Math.floor(Math.random() * count)
    const b = Math.floor(Math.random() * count)
    if (a !== b) edges.push({ source: `session-${a}`, target: `session-${b}`, weight: +(Math.random() * 0.6).toFixed(2) })
  }

  return { nodes, edges, stream_id: 'demo-stream' }
}

function generateMockAlert(id) {
  const severities = ['low', 'medium', 'high', 'critical']
  const severity = severities[Math.min(id % 4, 3)]
  return {
    alert_id: `alert-${id}`,
    stream_id: 'demo-stream',
    severity,
    clique_sessions: Array.from({ length: 5 + id }, (_, i) => `session-${i}`),
    detected_at: new Date().toISOString(),
    graph_centrality: +(Math.random()).toFixed(3),
    action_taken: 'tarpit',
  }
}

export function useStreamGuard(streamId = 'demo-stream', useMock = true) {
  const [graph, setGraph]         = useState({ nodes: [], edges: [] })
  const [alerts, setAlerts]       = useState([])
  const [tarpitStats, setTarpit]  = useState([])
  const [connected, setConnected] = useState(false)
  const [stats, setStats]         = useState({ totalViewers: 0, botsDetected: 0, tarpitted: 0, framesFingerprinted: 0 })

  const tickRef   = useRef(0)
  const alertIdRef = useRef(0)

  // ── Mock mode: simulate live data without a backend ───────────────────
  useEffect(() => {
    if (!useMock) return

    setConnected(true)

    const interval = setInterval(() => {
      tickRef.current += 1
      const tick = tickRef.current
      const mockGraph = generateMockGraph(tick)
      setGraph(mockGraph)

      const botCount = mockGraph.nodes.filter(n => n.status === 'bot').length
      const tarpitCount = mockGraph.nodes.filter(n => n.status === 'tarpit').length

      setStats({
        totalViewers: mockGraph.nodes.length,
        botsDetected: botCount,
        tarpitted: tarpitCount,
        framesFingerprinted: tick * 24,
      })

      // Inject a mock alert every 8 ticks
      if (tick % 8 === 0) {
        alertIdRef.current += 1
        const alert = generateMockAlert(alertIdRef.current)
        setAlerts(prev => [alert, ...prev].slice(0, 30))
        setTarpit(prev => [
          ...alert.clique_sessions.map(s => ({
            session_id: s,
            entered_at: new Date().toISOString(),
            garbage_bytes_served: Math.floor(Math.random() * 5_000_000),
          })),
          ...prev,
        ].slice(0, 20))
      }
    }, 2000)

    return () => clearInterval(interval)
  }, [useMock])

  // ── Real WebSocket mode ───────────────────────────────────────────────
  useEffect(() => {
    if (useMock) return
    const ws = new WebSocket(WS_URL(streamId))

    ws.onopen  = () => setConnected(true)
    ws.onclose = () => setConnected(false)

    ws.onmessage = (e) => {
      const event = JSON.parse(e.data)
      if (event.event_type === 'graph_update') {
        setGraph(event.payload)
        const nodes = event.payload.nodes || []
        setStats(s => ({
          ...s,
          totalViewers: nodes.length,
          botsDetected: nodes.filter(n => n.status === 'bot').length,
          tarpitted: nodes.filter(n => n.status === 'tarpit').length,
        }))
      } else if (event.event_type === 'alert') {
        setAlerts(prev => [event.payload, ...prev].slice(0, 30))
      }
    }

    return () => ws.close()
  }, [streamId, useMock])

  return { graph, alerts, tarpitStats, connected, stats }
}
