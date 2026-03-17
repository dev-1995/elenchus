import { useMemo, useEffect, useRef, useState } from "react";
import { Layout, Card, Typography, List, Alert, Tag, Input, Button, Switch, ConfigProvider, theme, Tooltip } from "antd";
import { SunOutlined, MoonOutlined, SoundOutlined, HistoryOutlined, LeftOutlined, CheckOutlined, CloseOutlined, EditOutlined, MenuUnfoldOutlined, MenuFoldOutlined } from "@ant-design/icons";
import type { SSEEvent, PointState, TurnState } from "./types";
import { useDebateGraph } from "./useDebateGraph";
import DebateGraph from "./DebateGraph";
import { parseMermaidBlocks } from "./mermaid";
import MermaidDiagram from "./MermaidDiagram";
import MarkdownContent from "./MarkdownContent";
import "./App.css";

const { Sider, Content } = Layout;
const { Title, Text } = Typography;

const THEME_STORAGE_KEY = "elenchus-theme";

function getStoredTheme(): "dark" | "light" {
  try {
    const v = localStorage.getItem(THEME_STORAGE_KEY);
    if (v === "light" || v === "dark") return v;
  } catch (_) {}
  return "dark";
}

function agentLabel(agent: string): string {
  if (agent === "openai") return "Codex";
  if (agent === "gemini") return "Gemini";
  if (agent === "claude") return "Claude";
  return agent;
}

function agentInitial(agent: string): string {
  if (agent === "openai") return "C";
  if (agent === "gemini") return "G";
  if (agent === "claude") return "A";
  return agent.slice(0, 1).toUpperCase();
}

function roleLabel(role: "propose" | "respond", stance?: string): string {
  if (role === "propose") return "PROPOSE";
  return stance === "agree" ? "AGREE" : "DISAGREE";
}

function stripProposerDisagree(content: string, role: string): string {
  if (role !== "propose") return content;
  return content.replace(/^\s*DISAGREE\s*:\s*/i, "").trim();
}

interface SessionSummary {
  id: number;
  problem: string;
  aspects: string[];
  plan_preview: string;
  created_at: string;
}

interface SessionFull {
  id: number;
  problem: string;
  aspects: string[];
  plan: string;
  remarks: string;
  points: PointState[];
  created_at: string;
}

export default function App() {
  const [status, setStatus] = useState("Connecting…");
  const [sessionPlan, setSessionPlan] = useState<{ problem: string; aspects: string } | null>(null);
  const [points, setPoints] = useState<Map<number, PointState>>(new Map());
  const [finalPlan, setFinalPlan] = useState<{ plan: string; remarks: string } | null>(null);
  const [viewMode, setViewMode] = useState<"normal" | "graph" | "diagram">("normal");
  const [pastSessions, setPastSessions] = useState<SessionSummary[]>([]);
  const [selectedSession, setSelectedSession] = useState<SessionFull | null>(null);
  const [siderCollapsed, setSiderCollapsed] = useState(true);
  const [livePrompt, setLivePrompt] = useState("");
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitLoading, setSubmitLoading] = useState(false);
  const [speakAloud, setSpeakAloud] = useState(false);
  const speakAloudRef = useRef(speakAloud);
  speakAloudRef.current = speakAloud;
  const [researchAvailable, setResearchAvailable] = useState(false);
  const finalRef = useRef<HTMLDivElement>(null);
  const [themeMode, setThemeMode] = useState<"dark" | "light">(getStoredTheme);
  const [thinkingAgent, setThinkingAgent] = useState<string | null>(null);

  const ttsQueueRef = useRef<{ text: string; agent?: string }[]>([]);
  const ttsSpeakingRef = useRef(false);

  const processTTSQueue = useRef(() => {
    if (typeof window === "undefined" || !window.speechSynthesis) return;
    if (ttsSpeakingRef.current || ttsQueueRef.current.length === 0) return;
    const next = ttsQueueRef.current.shift();
    if (!next?.text.trim()) {
      ttsSpeakingRef.current = false;
      if (ttsQueueRef.current.length > 0) processTTSQueue.current();
      return;
    }
    ttsSpeakingRef.current = true;
    const u = new SpeechSynthesisUtterance(next.text.slice(0, 3000));
    u.rate = 0.95;
    const voices = window.speechSynthesis.getVoices();
    if (voices.length > 1 && next.agent) {
      const idx = next.agent === "openai" ? 0 : next.agent === "gemini" ? 1 : 2;
      u.voice = voices[idx % voices.length];
    }
    u.onend = () => {
      ttsSpeakingRef.current = false;
      processTTSQueue.current();
    };
    u.onerror = () => {
      ttsSpeakingRef.current = false;
      processTTSQueue.current();
    };
    window.speechSynthesis.speak(u);
  });

  const speakWithBrowserTTS = (text: string, agent?: string) => {
    if (!text.trim() || typeof window === "undefined" || !window.speechSynthesis) return;
    if (!speakAloudRef.current) return;
    ttsQueueRef.current.push({ text, agent });
    if (!ttsSpeakingRef.current) processTTSQueue.current();
  };

  useEffect(() => {
    if (!speakAloud && typeof window !== "undefined" && window.speechSynthesis) {
      window.speechSynthesis.cancel();
      ttsQueueRef.current = [];
      ttsSpeakingRef.current = false;
    }
  }, [speakAloud]);

  const planSegments = useMemo(
    () => (finalPlan ? parseMermaidBlocks(finalPlan.plan) : []),
    [finalPlan]
  );
  const mermaidBlocks = useMemo(
    () => planSegments.filter((s) => s.type === "mermaid"),
    [planSegments]
  );

  const displayPlan = selectedSession ? { plan: selectedSession.plan, remarks: selectedSession.remarks } : finalPlan;
  const displayPoints = selectedSession
    ? new Map(selectedSession.points.map((p) => [p.pointId, p]))
    : points;
  const displaySessionPlan = selectedSession
    ? {
        problem: selectedSession.problem,
        aspects: selectedSession.aspects?.length ? selectedSession.aspects.join(", ") : "scope, approach, risks, timeline",
      }
    : sessionPlan;
  const pointsList = Array.from(displayPoints.values()).sort((a, b) => a.pointId - b.pointId);
  const displayGraph = useDebateGraph(displaySessionPlan, displayPoints, displayPlan);

  const canStartDebate = status === "Connected. Waiting for debate…" || status === "Done.";
  const showPromptForm = canStartDebate && !selectedSession;

  const startDebate = () => {
    const problem = livePrompt.trim();
    if (!problem) {
      setSubmitError("Enter a problem statement.");
      return;
    }
    setSubmitError(null);
    setSubmitLoading(true);
    setSessionPlan(null);
    setPoints(new Map());
    setFinalPlan(null);
    setStatus("Starting…");
    fetch("/api/debate/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ problem, max_rounds: 5 }),
    })
      .then((r) => {
        if (r.status === 202) return;
        return r.json().then((d) => ({ status: r.status, body: d }));
      })
      .then((result) => {
        setSubmitLoading(false);
        if (result?.status === 409) {
          setSubmitError("A debate is already running.");
          setStatus("Connected. Waiting for debate…");
        } else if (result?.status === 400) {
          setSubmitError((result.body as { error?: string })?.error || "Bad request.");
          setStatus("Connected. Waiting for debate…");
        } else if (result != null) {
          setSubmitError("Failed to start debate.");
          setStatus("Connected. Waiting for debate…");
        }
      })
      .catch(() => {
        setSubmitLoading(false);
        setSubmitError("Network error.");
        setStatus("Connected. Waiting for debate…");
      });
  };

  useEffect(() => {
    fetch("/api/config")
      .then((r) => r.json())
      .then((d: { searxng_configured?: boolean }) => setResearchAvailable(Boolean(d?.searxng_configured)))
      .catch(() => setResearchAvailable(false));
  }, []);

  // Load past sessions on mount and when a debate finishes so session IDs are always visible
  const loadPastSessions = () => {
    fetch("/api/sessions?limit=50")
      .then((r) => r.json())
      .then((data: SessionSummary[]) => setPastSessions(Array.isArray(data) ? data : []))
      .catch(() => setPastSessions([]));
  };
  useEffect(() => {
    loadPastSessions();
  }, []);

  useEffect(() => {
    if (selectedSession) return;
    const es = new EventSource("/events");

    es.onopen = () => setStatus("Connected. Waiting for debate…");

    es.onmessage = (e: MessageEvent<string>) => {
      const data = JSON.parse(e.data) as SSEEvent;

      if (data.type === "connected" || data.type === "ping") return;

      if (data.type === "start") {
        setThinkingAgent(null);
        if (data.research_available != null) setResearchAvailable(data.research_available);
        setSessionPlan({
          problem: data.problem ?? "—",
          aspects: (data.aspects?.length ? data.aspects.join(", ") : "scope, approach, risks, timeline") + ". Then we produce a build-ready specification.",
        });
        setStatus("Debate in progress…");
        return;
      }

      if (data.type === "agent_thinking") {
        setThinkingAgent(data.agent);
        setStatus(`${agentLabel(data.agent)} is thinking…`);
        return;
      }

      if (data.type === "turn") {
        setThinkingAgent(null);
        if (speakAloudRef.current && data.content) speakWithBrowserTTS(data.content, data.agent);
        const turn: TurnState = {
          agent: data.agent,
          content: data.content ?? "",
          industryPractice: data.industry_practice ?? "",
          stance: data.stance ?? "",
          role: data.role ?? "respond",
        };
        setPoints((prev) => {
          const next = new Map(prev);
          const existing = next.get(data.point_id) ?? {
            pointId: data.point_id,
            aspect: data.aspect ?? null,
            turns: [],
            agreed: null,
            forced: false,
          };
          next.set(data.point_id, {
            ...existing,
            aspect: existing.aspect ?? data.aspect ?? null,
            turns: [...existing.turns, turn],
          });
          return next;
        });
        setStatus("Debate in progress…");
        return;
      }

      if (data.type === "agreement") {
        setThinkingAgent(null);
        if (speakAloudRef.current && data.text) speakWithBrowserTTS("Agreed: " + data.text);
        setPoints((prev) => {
          const next = new Map(prev);
          const existing = next.get(data.point_id);
          if (existing?.agreed != null) return prev;
          next.set(data.point_id, {
            ...(existing ?? {
              pointId: data.point_id,
              aspect: data.aspect ?? null,
              turns: [],
              agreed: null,
            }),
            aspect: existing?.aspect ?? data.aspect ?? null,
            agreed: data.text,
            forced: data.forced ?? false,
          });
          return next;
        });
        return;
      }

      if (data.type === "final_plan") {
        setThinkingAgent(null);
        const sessionId = "session_id" in data ? data.session_id : undefined;
        setStatus(sessionId != null ? `Done. Saved as session #${sessionId}` : "Done.");
        setFinalPlan({ plan: data.plan ?? "—", remarks: data.remarks ?? "—" });
        es.close();
        if (sessionId != null) {
          loadPastSessions();
          fetch(`/api/sessions/${sessionId}`)
            .then((r) => r.json())
            .then((full: SessionFull) => setSelectedSession(full))
            .catch(() => {});
        }
        setTimeout(() => finalRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 100);
      }
    };

    es.onerror = () => setStatus("Connection lost or closed.");

    return () => es.close();
  }, [selectedSession]);

  const hasContent = displaySessionPlan || displayPoints.size > 0 || displayPlan;

  const isDark = themeMode === "dark";
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", themeMode);
    try {
      localStorage.setItem(THEME_STORAGE_KEY, themeMode);
    } catch (_) {}
  }, [themeMode]);

  const toggleTheme = () => setThemeMode((m) => (m === "dark" ? "light" : "dark"));

  return (
    <ConfigProvider
      theme={{
        algorithm: isDark ? theme.darkAlgorithm : theme.defaultAlgorithm,
        token: {
          colorPrimary: "#10b981",
          borderRadius: 12,
          fontFamily: '"Plus Jakarta Sans", system-ui, sans-serif',
        },
      }}
    >
      <Layout style={{ minHeight: "100vh" }}>
        <Sider
          collapsed={siderCollapsed}
          onCollapse={setSiderCollapsed}
          width={280}
          collapsedWidth={56}
          theme="dark"
          style={{ overflow: "hidden" }}
          trigger={
            <span className="sider-trigger" title={siderCollapsed ? "Expand sidebar" : "Collapse sidebar"}>
              {siderCollapsed ? <MenuUnfoldOutlined /> : <LeftOutlined />}
            </span>
          }
        >
          {siderCollapsed ? (
            <div className="sider-collapsed-content">
              <Tooltip title="Past chats" placement="right">
                <span className="sider-collapsed-icon"><HistoryOutlined /></span>
              </Tooltip>
            </div>
          ) : (
            <div style={{ padding: 16, overflow: "auto", height: "100%" }}>
              <Title level={5} style={{ color: "#fff", marginBottom: 12 }}>
                Past chats
              </Title>
              <List
                size="small"
                dataSource={pastSessions}
                renderItem={(item) => (
                  <List.Item
                    style={{ cursor: "pointer" }}
                    onClick={() => {
                      setSelectedSession(null);
                      fetch(`/api/sessions/${item.id}`)
                        .then((r) => r.json())
                        .then((data: SessionFull) => setSelectedSession(data))
                        .catch(() => setSelectedSession(null));
                    }}
                  >
                    <div style={{ width: "100%" }}>
                      <div style={{ fontSize: 11, color: "rgba(255,255,255,0.55)", marginBottom: 2 }}>
                        Session #{item.id}
                      </div>
                      <Text ellipsis style={{ color: "rgba(255,255,255,0.85)", fontSize: 13 }}>
                        {item.problem || "Untitled"}
                      </Text>
                      <div style={{ fontSize: 11, color: "rgba(255,255,255,0.45)", marginTop: 2 }}>
                        {item.created_at?.slice(0, 10)}
                      </div>
                    </div>
                  </List.Item>
                )}
              />
              {pastSessions.length === 0 && (
                <Text type="secondary" style={{ fontSize: 12 }}>
                  No past sessions. Start a debate above or run from the CLI.
                </Text>
              )}
            </div>
          )}
        </Sider>
        <Layout>
          <Content className="main-content" style={{ padding: 24 }}>
            <header className="app-header">
              <Tooltip title={siderCollapsed ? "Open past chats" : "Close sidebar"}>
                <span className="sider-header-toggle" onClick={() => setSiderCollapsed(!siderCollapsed)}>
                  {siderCollapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
                </span>
              </Tooltip>
              <Title level={4} style={{ margin: 0, fontWeight: 700, letterSpacing: "-0.02em" }}>
                Elenchus
              </Title>
              <span className="app-header-tag">Agent debate</span>
              {selectedSession && (
                <Tag color="blue" onClick={() => setSelectedSession(null)} style={{ cursor: "pointer" }}>
                  Session #{selectedSession.id} · Clear selection
                </Tag>
              )}
              <span className="app-header-actions">
                <Tooltip title={isDark ? "Dark" : "Light"}>
                  <Switch checked={isDark} onChange={toggleTheme} checkedChildren={<span className="switch-icon-wrap"><MoonOutlined className="switch-icon" /></span>} unCheckedChildren={<span className="switch-icon-wrap"><SunOutlined className="switch-icon" /></span>} className="theme-switch" />
                </Tooltip>
                <Tooltip title={speakAloud ? "Speak aloud on" : "Speak aloud off"}>
                  <Switch checked={speakAloud} onChange={setSpeakAloud} checkedChildren={<span className="switch-icon-wrap"><SoundOutlined className="switch-icon" /></span>} unCheckedChildren={<span className="switch-icon-wrap"><SoundOutlined className="switch-icon switch-icon--off" /></span>} className="voice-switch" />
                </Tooltip>
              </span>
            </header>

            <Alert
              type={status === "Done." ? "success" : status.startsWith("Connection") ? "warning" : "info"}
              message={status}
              showIcon
              style={{ marginBottom: 16 }}
            />

            {showPromptForm && (
              <Card title="New debate" size="small" style={{ marginBottom: 16 }}>
                <Input.TextArea
                  placeholder="e.g. How should we design the auth flow for our B2B app?"
                  value={livePrompt}
                  onChange={(e) => { setLivePrompt(e.target.value); setSubmitError(null); }}
                  autoSize={{ minRows: 2, maxRows: 6 }}
                  disabled={submitLoading}
                  style={{ marginBottom: 8 }}
                />
                {submitError && (
                  <Alert type="error" message={submitError} showIcon style={{ marginBottom: 8 }} />
                )}
                <Button type="primary" onClick={startDebate} loading={submitLoading}>
                  Start debate
                </Button>
              </Card>
            )}

            {hasContent && (
              <div className="view-tabs">
                {(["normal", "graph", ...(displayPlan ? ["diagram"] : [])] as const).map((k) => (
                  <button
                    key={k}
                    type="button"
                    className={viewMode === k ? "active" : ""}
                    onClick={() => setViewMode(k as "normal" | "graph" | "diagram")}
                  >
                    {k === "normal" ? "Thread" : k === "graph" ? "Flow" : "Diagram"}
                  </button>
                ))}
              </div>
            )}

            {displaySessionPlan && viewMode === "normal" && (
              <div className="session-plan-strip">
                <div className="problem">{displaySessionPlan.problem}</div>
                <div className="aspects">Debate points: {displaySessionPlan.aspects}</div>
                {researchAvailable && (
                  <Tag color="green" style={{ marginTop: 8 }}>Web search on</Tag>
                )}
              </div>
            )}

            {viewMode === "graph" && <DebateGraph graph={displayGraph} />}

            {viewMode === "diagram" && displayPlan && (
              <Card size="small" title="Diagrams from final plan" style={{ marginBottom: 16 }}>
                {mermaidBlocks.length > 0 ? (
                  mermaidBlocks.map((seg, i) => (
                    <MermaidDiagram key={i} code={seg.content} className="diagram-tab-item" />
                  ))
                ) : (
                  <Text type="secondary">No Mermaid diagrams in the final plan.</Text>
                )}
              </Card>
            )}

            {viewMode === "normal" && (
              <div className="timeline">
                {pointsList.map((p) => (
                  <Card
                    key={p.pointId}
                    size="small"
                    title={`Point ${p.pointId}${p.aspect ? `: ${p.aspect}` : ""}`}
                    className="point-card"
                  >
                    {p.turns.map((t, i) => (
                      <div key={i} className={`turn-row turn ${t.agent}`}>
                        <div className={`turn-avatar ${t.agent}`} title={agentLabel(t.agent)}>
                          {agentInitial(t.agent)}
                        </div>
                        <div className="turn-bubble">
                          <div className={`agent-line agent-line--${t.role === "propose" ? "propose" : t.stance === "agree" ? "agree" : "disagree"}`}>
                            {t.role === "propose" ? <EditOutlined className="role-icon role-icon--propose" /> : t.stance === "agree" ? <CheckOutlined className="role-icon role-icon--agree" /> : <CloseOutlined className="role-icon role-icon--disagree" />}
                            <span>{agentLabel(t.agent)} · {roleLabel(t.role, t.stance)}</span>
                          </div>
                          <MarkdownContent
                            source={stripProposerDisagree(t.content, t.role)}
                            className="content"
                          />
                          {t.industryPractice && (
                            <div className="industry">
                              <MarkdownContent source={`Industry / market: ${t.industryPractice}`} />
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                    {p.agreed != null && (
                      <div className="agreed-row">
                        <div className="agreed-icon" title="Agreed">✓</div>
                        <div className="agreed">
                          <MarkdownContent
                            source={(p.forced ? "Agreed (after max rounds): " : "Agreed: ") + p.agreed}
                          />
                        </div>
                      </div>
                    )}
                  </Card>
                ))}
                {thinkingAgent && viewMode === "normal" && (
                  <div className="turn-row turn turn--thinking">
                    <div className={`turn-avatar ${thinkingAgent}`} title={agentLabel(thinkingAgent)}>
                      {agentInitial(thinkingAgent)}
                    </div>
                    <div className="turn-bubble turn-bubble--thinking">
                      <span className="thinking-text">{agentLabel(thinkingAgent)} is thinking…</span>
                    </div>
                  </div>
                )}
              </div>
            )}

            {displayPlan && viewMode === "normal" && (
              <div ref={finalRef} className="final-card">
                <Card title="Final specification ready" style={{ marginTop: 16 }}>
                  <Title level={5}>Final plan (build-ready spec)</Title>
                  <div className="plan">
                    {(displayPlan === finalPlan ? planSegments : parseMermaidBlocks(displayPlan.plan)).map((seg, i) =>
                    seg.type === "text" ? (
                      <MarkdownContent key={i} source={seg.content} />
                    ) : (
                      <MermaidDiagram key={i} code={seg.content} />
                    )
                  )}
                </div>
                  <Title level={5} style={{ marginTop: 16 }}>Final remarks</Title>
                  <div className="remarks">
                    <MarkdownContent source={displayPlan.remarks} />
                  </div>
                </Card>
              </div>
            )}

            {displayPlan && viewMode !== "normal" && viewMode !== "diagram" && (
              <div ref={finalRef}>
                <Card title="Final specification" style={{ marginTop: 16 }}>
                  <MarkdownContent source={displayPlan.plan} />
                  <Title level={5} style={{ marginTop: 16 }}>Final remarks</Title>
                  <div className="remarks">
                    <MarkdownContent source={displayPlan.remarks} />
                  </div>
                </Card>
              </div>
            )}
          </Content>
        </Layout>
      </Layout>
    </ConfigProvider>
  );
}
