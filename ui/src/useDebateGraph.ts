import { useMemo } from "react";
import type { Node, Edge } from "@xyflow/react";
import { Position } from "@xyflow/react";
import dagre from "@dagrejs/dagre";
import type { PointState } from "./types";

const NODE_WIDTH = 260;
const NODE_HEIGHT = 56;

export type GraphData = {
  nodes: Node[];
  edges: Edge[];
  pathNodeIds: Set<string>;
};

/** Argument-map convention: support (agree) = green, attack (disagree) = red, flow = neutral */
export type EdgeSemantic = "support" | "attack" | "flow";

function agentLabel(agent: string): string {
  if (agent === "openai") return "Codex";
  if (agent === "gemini") return "Gemini";
  if (agent === "claude") return "Claude";
  return agent;
}

function roleLabel(role: string, stance?: string): string {
  if (role === "propose") return "PROPOSE";
  return stance === "agree" ? "AGREE" : "DISAGREE";
}

/** Apply dagre hierarchical layout (TB = top-to-bottom) so edges and flow are clear. */
function applyDagreLayout(
  nodes: Node[],
  edges: Edge[],
  direction: "TB" | "LR" = "TB"
): Node[] {
  if (nodes.length === 0) return nodes;
  const g = new dagre.graphlib.Graph().setDefaultEdgeLabel(() => ({}));
  g.setGraph({ rankdir: direction, nodesep: 24, ranksep: 36 });

  nodes.forEach((n) => {
    g.setNode(n.id, { width: NODE_WIDTH, height: NODE_HEIGHT });
  });
  edges.forEach((e) => {
    g.setEdge(e.source, e.target);
  });

  dagre.layout(g);

  const isHorizontal = direction === "LR";
  return nodes.map((node) => {
    const pos = g.node(node.id);
    if (!pos) return node;
    return {
      ...node,
      position: { x: pos.x - NODE_WIDTH / 2, y: pos.y - NODE_HEIGHT / 2 },
      sourcePosition: isHorizontal ? Position.Right : Position.Bottom,
      targetPosition: isHorizontal ? Position.Left : Position.Top,
    };
  });
}

/** Visible on both light and dark backgrounds */
function edgeStyle(semantic: EdgeSemantic): { stroke: string; strokeWidth: number; animated?: boolean } {
  switch (semantic) {
    case "support":
      return { stroke: "#15803d", strokeWidth: 3, animated: true };
    case "attack":
      return { stroke: "#b91c1c", strokeWidth: 3, animated: true };
    default:
      return { stroke: "#475569", strokeWidth: 3 };
  }
}

/** Ordered node ids that form the "chosen path": problem → point → agreement per aspect → final. Turn nodes are off-path (dimmed). */
function mainPathNodeIds(pointsList: { pointId: number }[]): Set<string> {
  const ids = new Set<string>();
  ids.add("problem");
  pointsList.forEach((p) => {
    ids.add(`point-${p.pointId}`);
    ids.add(`agreement-${p.pointId}`);
  });
  ids.add("final");
  return ids;
}

export function useDebateGraph(
  sessionPlan: { problem: string; aspects: string } | null,
  points: Map<number, PointState>,
  finalPlan: { plan: string; remarks: string } | null
): GraphData {
  return useMemo(() => {
    const nodes: Node[] = [];
    const edges: Edge[] = [];

    if (sessionPlan) {
      nodes.push({
        id: "problem",
        type: "problem",
        position: { x: 0, y: 0 },
        data: {
          label: sessionPlan.problem.slice(0, 100) + (sessionPlan.problem.length > 100 ? "…" : ""),
        },
      });
    }

    const pointsList = Array.from(points.values()).sort((a, b) => a.pointId - b.pointId);
    const pointIds: string[] = [];

    pointsList.forEach((p) => {
      const pointId = `point-${p.pointId}`;
      pointIds.push(pointId);
      nodes.push({
        id: pointId,
        type: "point",
        position: { x: 0, y: 0 },
        data: {
          label: `Point ${p.pointId}${p.aspect ? `: ${p.aspect}` : ""}`,
        },
      });
      edges.push({
        id: `e-problem-${pointId}`,
        source: "problem",
        target: pointId,
        type: "default",
        style: edgeStyle("flow"),
      });

      const turnIds: string[] = [];
      p.turns.forEach((t, tIdx) => {
        const turnId = `turn-${p.pointId}-${tIdx}`;
        turnIds.push(turnId);
        const contentPreview = (t.content || "").trim().slice(0, 48);
        const label = contentPreview
          ? `${agentLabel(t.agent)} ${roleLabel(t.role, t.stance)}: ${contentPreview}${contentPreview.length >= 48 ? "…" : ""}`
          : `${agentLabel(t.agent)} ${roleLabel(t.role, t.stance)}`;
        nodes.push({
          id: turnId,
          type: "turn",
          position: { x: 0, y: 0 },
          data: {
            label,
            agent: t.agent,
            stance: t.stance,
          },
        });
        edges.push({
          id: `e-${pointId}-${turnId}`,
          source: pointId,
          target: turnId,
          type: "default",
          style: edgeStyle("flow"),
        });
      });

      if (p.agreed != null) {
        const agreementId = `agreement-${p.pointId}`;
        nodes.push({
          id: agreementId,
          type: "agreement",
          position: { x: 0, y: 0 },
          data: {
            label: p.agreed.slice(0, 70) + (p.agreed.length > 70 ? "…" : ""),
          },
        });
        if (turnIds.length) {
          edges.push({
            id: `e-${turnIds[turnIds.length - 1]}-${agreementId}`,
            source: turnIds[turnIds.length - 1],
            target: agreementId,
            type: "default",
            style: edgeStyle("support"),
          });
        } else {
          edges.push({
            id: `e-${pointId}-${agreementId}`,
            source: pointId,
            target: agreementId,
            type: "default",
            style: edgeStyle("flow"),
          });
        }
      }
    });

    if (finalPlan && pointIds.length > 0) {
      nodes.push({
        id: "final",
        type: "final",
        position: { x: 0, y: 0 },
        data: { label: "Final plan" },
      });
      const lastPoint = pointsList[pointsList.length - 1];
      const lastSource =
        lastPoint.agreed != null ? `agreement-${lastPoint.pointId}` : `point-${lastPoint.pointId}`;
      edges.push({
        id: "e-to-final",
        source: lastSource,
        target: "final",
        type: "default",
        style: edgeStyle("support"),
      });
    }

    const layoutedNodes = applyDagreLayout(nodes, edges, "LR");
    const pathNodeIds = mainPathNodeIds(pointsList);
    const nodesWithPath = layoutedNodes.map((n) => ({
      ...n,
      data: { ...n.data, isOnPath: pathNodeIds.has(n.id) },
    }));
    return { nodes: nodesWithPath, edges, pathNodeIds };
  }, [sessionPlan, points, finalPlan]);
}
