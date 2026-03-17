import type { ComponentType } from "react";
import ReactMarkdown from "react-markdown";
import type { Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import type { MermaidBlockProps } from "@tntd/react-markdown-mermaid";
import { rehypeMermaid, MermaidBlock } from "@tntd/react-markdown-mermaid";

const MERMAID_CONFIG = {
  theme: "dark" as const,
  flowchart: { useMaxWidth: true },
  sequence: { useMaxWidth: true },
  gantt: { useMaxWidth: true },
};

type MarkdownComponents = Components & {
  MermaidBlock?: ComponentType<MermaidBlockProps>;
};

const components: MarkdownComponents = {
  MermaidBlock,
};

interface MarkdownContentProps {
  source: string;
  className?: string;
}

export default function MarkdownContent({ source, className = "" }: MarkdownContentProps) {
  if (!source?.trim()) return null;
  return (
    <div className={`markdown-content ${className}`.trim()}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[[rehypeMermaid, { mermaidConfig: MERMAID_CONFIG }]]}
        components={components}
      >
        {source}
      </ReactMarkdown>
    </div>
  );
}
