import { ReactFlow, Background, Controls, MiniMap, Panel, type NodeTypes } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useCallback } from "react";
import type { NodeProps } from "@xyflow/react";
import type { GraphData } from "./useDebateGraph";
import "./DebateGraph.css";

function pathClass(data: { isOnPath?: boolean }): string {
  return data.isOnPath !== false ? "graph-node--on-path" : "graph-node--dim";
}
function ProblemNode({ data }: NodeProps) {
  return (
    <div className={`graph-node graph-node--problem ${pathClass(data)}`}>
      {String(data.label ?? "")}
    </div>
  );
}
function PointNode({ data }: NodeProps) {
  return (
    <div className={`graph-node graph-node--point ${pathClass(data)}`}>
      {String(data.label ?? "")}
    </div>
  );
}
function TurnNode({ data }: NodeProps) {
  const agent = (data as { agent?: string }).agent ?? "";
  return (
    <div className={`graph-node graph-node--turn graph-node--${agent} ${pathClass(data)}`}>
      {String(data.label ?? "")}
    </div>
  );
}
function AgreementNode({ data }: NodeProps) {
  return (
    <div className={`graph-node graph-node--agreement ${pathClass(data)}`}>
      {String(data.label ?? "")}
    </div>
  );
}
function FinalNode({ data }: NodeProps) {
  return (
    <div className={`graph-node graph-node--final ${pathClass(data)}`}>
      {String(data.label ?? "")}
    </div>
  );
}

const nodeTypes: NodeTypes = {
  problem: ProblemNode,
  point: PointNode,
  turn: TurnNode,
  agreement: AgreementNode,
  final: FinalNode,
};

interface DebateGraphProps {
  graph: GraphData;
}

export default function DebateGraph({ graph }: DebateGraphProps) {
  const onInit = useCallback(() => {}, []);

  if (graph.nodes.length === 0) {
    return (
      <div className="graph-empty">
        Connect and start a debate to see the graph.
      </div>
    );
  }

  return (
    <div className="debate-graph-container">
      <ReactFlow
        nodes={graph.nodes}
        edges={graph.edges}
        nodeTypes={nodeTypes}
        onInit={onInit}
        fitView
        fitViewOptions={{ padding: 0.25 }}
        minZoom={0.15}
        maxZoom={1.5}
        defaultEdgeOptions={{
          type: "smoothstep",
          style: { strokeWidth: 3 },
          zIndex: 10,
        }}
      >
        <Background gap={16} size={1} color="var(--border)" />
        <Controls />
        <MiniMap nodeColor={(n) => (n.type === "agreement" ? "#22c55e" : n.type === "problem" ? "#71717a" : "#3b82f6")} />
        <Panel position="top-left" className="graph-legend">
          <span className="graph-legend-item flow" /> Flow
          <span className="graph-legend-item support" /> Agreement / support
          <span className="graph-legend-item path" /> Chosen path (dim = turns)
        </Panel>
      </ReactFlow>
    </div>
  );
}
