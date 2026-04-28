/**
 * LiveGraph — D3 Force-Directed Network Visualisation
 *
 * Renders the viewer graph in real-time:
 *   • Clean viewers  → small cyan nodes
 *   • Suspect nodes  → amber, slightly larger
 *   • Bot cliques    → red, pulsing glow, connected by thick red edges
 *   • Tarpitted      → dark purple, skull icon
 *
 * Uses D3 v7 force simulation with custom collision and charge forces.
 * Updates incrementally (does NOT re-render entire DOM on each tick).
 */

import { useEffect, useRef, useCallback } from 'react'
import * as d3 from 'd3'

const STATUS_COLOR = {
  clean:   '#00e5ff',
  suspect: '#ffb300',
  bot:     '#ff2d55',
  tarpit:  '#7c3aed',
}

const STATUS_RADIUS = {
  clean:   5,
  suspect: 7,
  bot:     9,
  tarpit:  8,
}

export default function LiveGraph({ graph, width, height }) {
  const svgRef  = useRef(null)
  const simRef  = useRef(null)
  const nodesRef = useRef([])
  const edgesRef = useRef([])

  // ── Initialise simulation once ─────────────────────────────────────────
  useEffect(() => {
    const svg = d3.select(svgRef.current)
    svg.selectAll('*').remove()

    // Background grid
    const defs = svg.append('defs')

    // Glow filters
    const makeGlow = (id, color, blur = 6) => {
      const f = defs.append('filter').attr('id', id).attr('x', '-50%').attr('y', '-50%').attr('width', '200%').attr('height', '200%')
      f.append('feGaussianBlur').attr('in', 'SourceGraphic').attr('stdDeviation', blur).attr('result', 'blur')
      f.append('feFlood').attr('flood-color', color).attr('flood-opacity', 0.8).attr('result', 'color')
      f.append('feComposite').attr('in', 'color').attr('in2', 'blur').attr('operator', 'in').attr('result', 'shadow')
      const merge = f.append('feMerge')
      merge.append('feMergeNode').attr('in', 'shadow')
      merge.append('feMergeNode').attr('in', 'SourceGraphic')
    }

    makeGlow('glow-cyan', '#00e5ff', 5)
    makeGlow('glow-red',  '#ff2d55', 8)
    makeGlow('glow-amber','#ffb300', 5)

    // Grid pattern
    const grid = defs.append('pattern').attr('id', 'grid').attr('width', 40).attr('height', 40).attr('patternUnits', 'userSpaceOnUse')
    grid.append('path').attr('d', 'M 40 0 L 0 0 0 40').attr('fill', 'none').attr('stroke', 'rgba(0,229,255,0.04)').attr('stroke-width', 1)
    svg.append('rect').attr('width', '100%').attr('height', '100%').attr('fill', 'url(#grid)')

    const g = svg.append('g').attr('class', 'graph-root')
    g.append('g').attr('class', 'edges')
    g.append('g').attr('class', 'nodes')

    // Zoom
    svg.call(
      d3.zoom()
        .scaleExtent([0.3, 4])
        .on('zoom', (e) => g.attr('transform', e.transform))
    )

    // Force simulation
    simRef.current = d3.forceSimulation()
      .force('link',    d3.forceLink().id(d => d.id).distance(60).strength(0.3))
      .force('charge',  d3.forceManyBody().strength(-120))
      .force('center',  d3.forceCenter(width / 2, height / 2))
      .force('collide', d3.forceCollide(14))
      .alphaDecay(0.02)
  }, [width, height])

  // ── Update graph on data change ────────────────────────────────────────
  useEffect(() => {
    if (!simRef.current || !graph.nodes) return

    const svg = d3.select(svgRef.current)
    const edgesG = svg.select('.edges')
    const nodesG = svg.select('.nodes')

    const nodeMap = new Map(nodesRef.current.map(n => [n.id, n]))

    // Merge new nodes, preserving positions of existing ones
    const newNodes = graph.nodes.map(n => ({
      ...nodeMap.get(n.id),
      ...n,
    }))

    const newEdges = (graph.edges || []).map(e => ({ ...e }))

    nodesRef.current = newNodes
    edgesRef.current = newEdges

    // ── Edges ──
    const edgeSel = edgesG.selectAll('line')
      .data(newEdges, d => `${d.source?.id || d.source}-${d.target?.id || d.target}`)

    edgeSel.exit().remove()

    const edgeEnter = edgeSel.enter().append('line')

    edgeSel.merge(edgeEnter)
      .attr('stroke', d => d.weight > 0.8 ? '#ff2d5588' : 'rgba(0,229,255,0.12)')
      .attr('stroke-width', d => d.weight > 0.8 ? 2 : 0.8)

    // ── Nodes ──
    const nodeSel = nodesG.selectAll('g.node')
      .data(newNodes, d => d.id)

    nodeSel.exit().remove()

    const nodeEnter = nodeSel.enter().append('g').attr('class', 'node')
      .call(
        d3.drag()
          .on('start', (e, d) => { if (!e.active) simRef.current.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y })
          .on('drag',  (e, d) => { d.fx = e.x; d.fy = e.y })
          .on('end',   (e, d) => { if (!e.active) simRef.current.alphaTarget(0); d.fx = null; d.fy = null })
      )

    // Pulse ring for bots
    nodeEnter.append('circle')
      .attr('class', 'pulse-ring')
      .style('fill', 'none')
      .style('pointer-events', 'none')

    // Core circle
    nodeEnter.append('circle').attr('class', 'core')

    // Tooltip
    nodeEnter.append('title')

    const nodeAll = nodeSel.merge(nodeEnter)

    nodeAll.select('.pulse-ring')
      .attr('r',     d => d.status === 'bot' ? 16 : 0)
      .attr('stroke', d => STATUS_COLOR[d.status] || '#fff')
      .attr('stroke-width', 1)
      .attr('opacity', d => d.status === 'bot' ? 0.4 : 0)
      .style('animation', d => d.status === 'bot' ? 'pulse-ring 1.5s ease-out infinite' : 'none')

    nodeAll.select('.core')
      .attr('r',    d => STATUS_RADIUS[d.status] || 5)
      .attr('fill', d => STATUS_COLOR[d.status] || '#ccc')
      .attr('filter', d => {
        if (d.status === 'bot')     return 'url(#glow-red)'
        if (d.status === 'suspect') return 'url(#glow-amber)'
        return 'url(#glow-cyan)'
      })
      .attr('stroke', d => d.status === 'bot' ? '#ff2d55' : 'none')
      .attr('stroke-width', 1.5)

    nodeAll.select('title')
      .text(d => `${d.id}\nIP: ${d.ip}\nRate: ${d.rate} req/s\nStatus: ${d.status}`)

    // ── Restart simulation ──
    simRef.current
      .nodes(newNodes)
      .on('tick', () => {
        edgesG.selectAll('line')
          .attr('x1', d => d.source.x).attr('y1', d => d.source.y)
          .attr('x2', d => d.target.x).attr('y2', d => d.target.y)

        nodesG.selectAll('g.node')
          .attr('transform', d => `translate(${d.x ?? 0},${d.y ?? 0})`)
      })

    simRef.current.force('link').links(newEdges)
    simRef.current.alpha(0.4).restart()
  }, [graph])

  return (
    <svg
      ref={svgRef}
      width={width}
      height={height}
      style={{ display: 'block', background: 'transparent', cursor: 'grab' }}
    />
  )
}
