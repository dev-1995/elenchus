import { useEffect, useState } from "react";
import mermaid from "mermaid";

let mermaidInitialized = false;
function ensureMermaid() {
  if (mermaidInitialized) return;
  mermaid.initialize({
    startOnLoad: false,
    theme: "dark",
    securityLevel: "loose",
  });
  mermaidInitialized = true;
}

interface MermaidDiagramProps {
  code: string;
  className?: string;
}

export default function MermaidDiagram({ code, className }: MermaidDiagramProps) {
  const [error, setError] = useState<string | null>(null);
  const [svg, setSvg] = useState<string | null>(null);

  useEffect(() => {
    if (!code.trim()) {
      setSvg(null);
      setError(null);
      return;
    }
    setError(null);
    ensureMermaid();
    const id = `mermaid-${Math.random().toString(36).slice(2, 9)}`;
    mermaid
      .render(id, code)
      .then(({ svg: result }) => setSvg(result))
      .catch((err: unknown) => {
        setSvg(null);
        setError(err instanceof Error ? err.message : String(err));
      });
  }, [code]);

  if (error) {
    return (
      <div className={className} style={{ color: "var(--muted)", fontSize: "0.85rem" }}>
        Mermaid error: {error}
      </div>
    );
  }
  if (!svg) {
    return <div className={className} style={{ margin: "0.5rem 0", minHeight: 40 }} />;
  }
  return (
    <div
      className={className}
      style={{ margin: "0.5rem 0" }}
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  );
}
