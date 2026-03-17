/** SSE event types from the backend */

export type SSEEvent =
  | { type: "connected" }
  | { type: "ping" }
  | { type: "start"; problem: string; aspects?: string[]; research_available?: boolean }
  | { type: "agent_thinking"; agent: string }
  | {
      type: "turn";
      point_id: number;
      aspect: string;
      agent: string;
      content: string;
      industry_practice?: string;
      stance?: string;
      role?: "propose" | "respond";
    }
  | {
      type: "agreement";
      point_id: number;
      aspect: string;
      text: string;
      forced?: boolean;
    }
  | {
      type: "final_plan";
      plan: string;
      remarks: string;
      session_id?: number | null;
    };

export interface PointState {
  pointId: number;
  aspect: string | null;
  turns: TurnState[];
  agreed: string | null;
  forced: boolean;
}

export interface TurnState {
  agent: string;
  content: string;
  industryPractice: string;
  stance: string;
  role: "propose" | "respond";
}
