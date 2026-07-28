"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import ForceGraph3D, {
  type ForceGraphMethods,
  type GraphData,
  type LinkObject,
  type NodeObject,
} from "react-force-graph-3d";
import { Group } from "three";
import SpriteText from "three-spritetext";

import type {
  GraphVisualizationEdge,
  GraphVisualizationNode,
} from "@/lib/api/workspace-contract";

type GraphCanvasProps = {
  nodes: GraphVisualizationNode[];
  edges: GraphVisualizationEdge[];
  resetSignal: number;
  onNodeSelect: (node: GraphVisualizationNode) => void;
  onEdgeSelect: (edge: GraphVisualizationEdge) => void;
};

type CanvasSize = {
  width: number;
  height: number;
};

const NODE_COLORS = {
  supply_chain_node: "#a6ee59",
  company: "#5aa7d8",
} as const;

const EDGE_COLORS = {
  node_relation: "#e3ad58",
  company_exposure: "#578ead",
} as const;

function wrapLabel(label: string, lineLength = 18) {
  const words = label.split(" ");
  if (words.length === 1) return label;

  const lines: string[] = [];
  let currentLine = "";
  for (const word of words) {
    const candidate = currentLine ? `${currentLine} ${word}` : word;
    if (candidate.length > lineLength && currentLine) {
      lines.push(currentLine);
      currentLine = word;
    } else {
      currentLine = candidate;
    }
  }
  if (currentLine) lines.push(currentLine);
  return lines.join("\n");
}

function buildNodeLabel(node: NodeObject<GraphVisualizationNode>) {
  const isSupplyChainNode =
    node.entity_type === "supply_chain_node";
  const sprite = new SpriteText(
    wrapLabel(node.label),
    isSupplyChainNode ? 4.2 : 2.7,
    isSupplyChainNode ? "#d9ffad" : "#a9ddff",
  );
  sprite.backgroundColor = isSupplyChainNode
    ? "rgba(16, 25, 20, 0.88)"
    : "rgba(18, 33, 42, 0.84)";
  sprite.fontFace = "Arial, sans-serif";
  sprite.fontWeight = isSupplyChainNode ? "700" : "600";
  sprite.padding = [4, 2.4];
  sprite.borderRadius = 4;
  sprite.borderWidth = 0.35;
  sprite.borderColor = isSupplyChainNode
    ? "rgba(166, 238, 89, 0.45)"
    : "rgba(90, 167, 216, 0.38)";
  sprite.position.y = isSupplyChainNode ? 8 : 5.5;

  const group = new Group();
  group.add(sprite);
  return group;
}

export default function GraphCanvas({
  nodes,
  edges,
  resetSignal,
  onNodeSelect,
  onEdgeSelect,
}: GraphCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const graphRef =
    useRef<
      | ForceGraphMethods<GraphVisualizationNode, GraphVisualizationEdge>
      | undefined
    >(undefined);
  const [size, setSize] = useState<CanvasSize>({
    width: 0,
    height: 640,
  });

  const graphData = useMemo<
    GraphData<GraphVisualizationNode, GraphVisualizationEdge>
  >(
    () => ({
      nodes: nodes.map((node) => ({ ...node })),
      links: edges.map((edge) => ({ ...edge })),
    }),
    [edges, nodes],
  );

  const edgeById = useMemo(
    () => new Map(edges.map((edge) => [edge.id, edge])),
    [edges],
  );

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const resizeObserver = new ResizeObserver(([entry]) => {
      setSize({
        width: Math.round(entry.contentRect.width),
        height: Math.max(520, Math.round(entry.contentRect.height)),
      });
    });
    resizeObserver.observe(container);
    return () => resizeObserver.disconnect();
  }, []);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      graphRef.current?.zoomToFit(700, 55);
    }, 160);
    return () => window.clearTimeout(timeoutId);
  }, [graphData, resetSignal]);

  const focusNode = (
    node: NodeObject<GraphVisualizationNode>,
  ) => {
    const x = node.x ?? 0;
    const y = node.y ?? 0;
    const z = node.z ?? 0;
    const distance = Math.hypot(x, y, z) || 1;
    const ratio = 1 + 90 / distance;
    graphRef.current?.cameraPosition(
      { x: x * ratio, y: y * ratio, z: z * ratio },
      { x, y, z },
      650,
    );
    onNodeSelect(node);
  };

  const selectEdge = (
    link: LinkObject<
      GraphVisualizationNode,
      GraphVisualizationEdge
    >,
  ) => {
    const edge = edgeById.get(link.id);
    if (edge) onEdgeSelect(edge);
  };

  return (
    <div
      ref={containerRef}
      className="h-[70vh] min-h-[520px] w-full overflow-hidden rounded-[24px]"
    >
      {size.width ? (
        <ForceGraph3D<GraphVisualizationNode, GraphVisualizationEdge>
          ref={graphRef}
          graphData={graphData}
          width={size.width}
          height={size.height}
          backgroundColor="#101914"
          showNavInfo={false}
          nodeLabel={(node) => node.label}
          nodeColor={(node) => NODE_COLORS[node.entity_type]}
          nodeVal={(node) =>
            2.7 +
            Math.min(node.connection_count, 10) * 0.6 +
            Math.min(node.signal_count, 5) * 0.35
          }
          nodeOpacity={0.96}
          nodeResolution={14}
          nodeThreeObject={buildNodeLabel}
          nodeThreeObjectExtend
          linkLabel={(link) =>
            link.relation_type.replaceAll("_", " ")
          }
          linkColor={(link) => EDGE_COLORS[link.edge_type]}
          linkWidth={(link) =>
            link.edge_type === "node_relation" ? 1.35 : 0.8
          }
          linkOpacity={0.72}
          linkDirectionalArrowLength={3.5}
          linkDirectionalArrowRelPos={0.94}
          linkDirectionalArrowColor={(link) =>
            EDGE_COLORS[link.edge_type]
          }
          linkDirectionalParticles={(link) =>
            link.edge_type === "node_relation" ? 2 : 0
          }
          linkDirectionalParticleSpeed={0.004}
          linkDirectionalParticleWidth={1.4}
          linkDirectionalParticleColor={(link) =>
            EDGE_COLORS[link.edge_type]
          }
          warmupTicks={80}
          cooldownTicks={160}
          d3AlphaDecay={0.028}
          d3VelocityDecay={0.3}
          enableNavigationControls
          enableNodeDrag
          onNodeClick={focusNode}
          onLinkClick={selectEdge}
        />
      ) : null}
    </div>
  );
}
