declare module "@tntd/react-markdown-mermaid" {
  import type { ComponentType } from "react";

  export interface MermaidConfig {
    theme?: string;
    flowchart?: { useMaxWidth?: boolean };
    sequence?: { useMaxWidth?: boolean };
    gantt?: { useMaxWidth?: boolean };
  }

  export interface MermaidBlockProps {
    code: string;
    mermaidConfig?: MermaidConfig;
    id?: string;
    className?: string;
    style?: React.CSSProperties;
    onLoad?: () => void;
    onError?: (error: Error) => void;
    onRender?: () => void;
    showLoading?: boolean;
    loadingText?: string;
    errorText?: string;
  }

  export const MermaidBlock: ComponentType<MermaidBlockProps>;
  export function rehypeMermaid(options?: { mermaidConfig?: MermaidConfig }): (tree: unknown) => void;
}
