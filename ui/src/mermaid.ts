/**
 * Parse markdown text for ```mermaid ... ``` blocks.
 * Returns segments of either plain text or mermaid code.
 */
export interface ContentSegment {
  type: "text" | "mermaid";
  content: string;
}

const MERMAID_FENCE = "```mermaid";

export function parseMermaidBlocks(text: string): ContentSegment[] {
  const segments: ContentSegment[] = [];
  let rest = text;
  while (rest.length > 0) {
    const idx = rest.indexOf(MERMAID_FENCE);
    if (idx === -1) {
      segments.push({ type: "text", content: rest });
      break;
    }
    if (idx > 0) {
      segments.push({ type: "text", content: rest.slice(0, idx) });
    }
    rest = rest.slice(idx + MERMAID_FENCE.length);
    const endIdx = rest.indexOf("```");
    if (endIdx === -1) {
      segments.push({ type: "mermaid", content: rest.trim() });
      break;
    }
    segments.push({ type: "mermaid", content: rest.slice(0, endIdx).trim() });
    rest = rest.slice(endIdx + 3);
  }
  return segments;
}
