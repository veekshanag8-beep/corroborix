import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Background, MarkerType, Position, ReactFlow, type Edge, type Node } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import type { Finding, Package } from '../../services/api/review';
import { COLOR } from '../../theme/tokens';

const same = (a: string, b: string) => a.toLowerCase().replace(/[\s_.]/g, '-') === b.toLowerCase().replace(/[\s_.]/g, '-');

/** Longest distance from a source, so data always flows left to right. A source stands right before what it feeds. */
export function depths(edges: { from: string; to: string }[]): Map<string, number> {
  const depth = new Map<string, number>();
  for (const { from, to } of edges) for (const name of [from, to]) depth.set(name, 0);
  for (let pass = 0; pass < depth.size; pass++) {
    let moved = false;
    for (const { from, to } of edges) {
      const next = Math.min((depth.get(from) ?? 0) + 1, depth.size);
      if (next > (depth.get(to) ?? 0)) {
        depth.set(to, next);
        moved = true;
      }
    }
    if (!moved) break;
  }
  for (const name of depth.keys()) {
    if (edges.some((e) => e.to === name)) continue;
    const fed = edges.filter((e) => e.from === name).map((e) => depth.get(e.to) ?? 0);
    depth.set(name, Math.max(0, Math.min(...fed) - 1));
  }
  return depth;
}

const [COLUMN, ROW] = [196, 84];

export function ImpactGraph({ pkg, finding }: { pkg: Package; finding: Finding }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    if (!box.current) return;
    const watch = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    watch.observe(box.current);
    return () => watch.disconnect();
  }, []);
  const place = useMemo(() => depths(pkg.dependency_graph), [pkg]);
  const steps = Math.max(0, ...place.values()) + 1;
  // A long chain runs downwards where it would not fit sideways, so names stay readable.
  const down = steps * COLUMN > width;
  const { nodes, edges, most } = useMemo(() => {
    const rows = new Map<number, number>();
    const failing = finding.recommendation.impact.failing_downstream.map((x) => x.component);
    const risk = finding.recommendation.impact.at_risk_downstream.map((x) => x.component);
    const nodes: Node[] = [...place].map(([name, depth]) => {
      const row = rows.get(depth) ?? 0;
      rows.set(depth, row + 1);
      const [color, note] = same(name, finding.component) ? [COLOR.danger, 'where it started'] : failing.some((f) => same(f, name)) ? [COLOR.warn, 'failing because of it'] : risk.some((f) => same(f, name)) ? [COLOR.accent, 'at risk'] : [COLOR.lineStrong, 'not affected'];
      return {
        id: name,
        position: down ? { x: row * COLUMN, y: depth * ROW } : { x: depth * COLUMN, y: row * ROW },
        data: { label: <><div className="truncate text-[12.5px]">{name}</div><div className="text-[11px]" style={{ color: color === COLOR.lineStrong ? COLOR.faint : color }}>{note}</div></> },
        sourcePosition: down ? Position.Bottom : Position.Right,
        targetPosition: down ? Position.Top : Position.Left,
        style: { width: 164, background: COLOR.surface, color: COLOR.fg, border: `1px solid ${color}`, borderRadius: 10, padding: 8, boxShadow: color === COLOR.lineStrong ? 'none' : `0 0 0 3px ${color}1f` },
      };
    });
    const edges: Edge[] = pkg.dependency_graph.map((e) => ({ id: `${e.from}>${e.to}`, source: e.from, target: e.to, style: { stroke: COLOR.accentDeep, strokeWidth: 1.5 }, markerEnd: { type: MarkerType.ArrowClosed, color: COLOR.accentDeep } }));
    return { nodes, edges, most: Math.max(1, ...rows.values()) };
  }, [pkg, finding, place, down]);

  if (!nodes.length) return <p className="text-sm text-muted">The evidence has no dependency map, so the wider impact is unknown.</p>;
  return (
    <div ref={box} style={{ height: (down ? steps : most) * ROW + 24 }} role="img" aria-label={`Dependency map. ${finding.component} is where the failure started. ${finding.recommendation.impact.blast_radius} downstream components are affected or at risk.`}>
      <ReactFlow key={`${down}:${Math.round(width / 40)}`} nodes={nodes} edges={edges} fitView fitViewOptions={{ padding: 0.04, maxZoom: 1 }} nodesDraggable={false} nodesConnectable={false} elementsSelectable={false} zoomOnScroll={false} preventScrolling={false} colorMode="dark" proOptions={{ hideAttribution: true }}>
        <Background color={COLOR.line} gap={22} />
      </ReactFlow>
    </div>
  );
}
