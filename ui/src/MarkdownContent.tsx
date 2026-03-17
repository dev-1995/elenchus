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
  a: ({ href, children, ...props }) => (
    <a href={href} target="_blank" rel="noopener noreferrer" {...props}>
      {children}
    </a>
  ),
};

/** Convert citation patterns to markdown links so they render as clickable links. */
function citationsToLinks(text: string): string {
  let out = text;
  // [Source: title (url)] -> [title](url) so it renders as a clickable link
  out = out.replace(
    /\[Source:\s*([^\]]*?)\s*\((https?:\/\/[^)]+)\)\]/gi,
    (_, title, url) => `[${title.trim()}](${url})`
  );
  // Footnote-style refs: "[1]: https://..." on its own line; then [1] elsewhere -> clickable
  const footnoteRefs = new Map<string, string>();
  const footnoteLineRe = /^\[(\d+)\]:\s*(https?:\/\/\S+)\s*$/gm;
  let fm;
  while ((fm = footnoteLineRe.exec(out)) !== null) footnoteRefs.set(fm[1], fm[2]);
  if (footnoteRefs.size > 0) {
    const lines = out.split("\n");
    out = lines
      .map((line) => {
        if (/^\[\d+\]:\s*https?:\/\//.test(line)) return line;
        let l = line;
        footnoteRefs.forEach((url, num) => {
          l = l.replace(new RegExp(`\\[${num}\\]`, "g"), `[${num}](${url})`);
        });
        return l;
      })
      .join("\n");
  }
  return out;
}

interface MarkdownContentProps {
  source: string;
  className?: string;
}

export default function MarkdownContent({ source, className = "" }: MarkdownContentProps) {
  if (!source?.trim()) return null;
  const processed = citationsToLinks(source);
  return (
    <div className={`markdown-content ${className}`.trim()}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[[rehypeMermaid, { mermaidConfig: MERMAID_CONFIG }]]}
        components={components}
      >
        {processed}
      </ReactMarkdown>
    </div>
  );
}
