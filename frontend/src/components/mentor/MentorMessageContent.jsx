import "katex/dist/katex.min.css";
import { Check, Copy } from "lucide-react";
import { useState } from "react";
import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import rehypeSanitize, { defaultSchema } from "rehype-sanitize";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";

const SAFE_MATH_SCHEMA = {
  ...defaultSchema,
  tagNames: [
    ...(defaultSchema.tagNames || []),
    "math",
    "semantics",
    "mrow",
    "mi",
    "mo",
    "mn",
    "msup",
    "msub",
    "msubsup",
    "mfrac",
    "msqrt",
    "mroot",
    "mtable",
    "mtr",
    "mtd",
    "mtext",
    "mspace",
    "mover",
    "munder",
    "munderover",
    "annotation",
    "span",
    "div",
    "svg",
    "path",
    "line",
  ],
  attributes: {
    ...defaultSchema.attributes,
    "*": [...(defaultSchema.attributes?.["*"] || []), "className", "style"],
    span: ["className", "style", "aria-hidden"],
    annotation: ["encoding"],
    math: ["xmlns", "display"],
    svg: ["xmlns", "width", "height", "viewBox", "preserveAspectRatio"],
    path: ["d", "fill", "stroke"],
    line: ["x1", "y1", "x2", "y2", "stroke", "strokeWidth"],
  },
};

function CodeBlock({ className, children, ...props }) {
  const [copied, setCopied] = useState(false);
  const raw = String(children ?? "").replace(/\n$/, "");
  const isBlock = Boolean(className) || raw.includes("\n");
  const langMatch = /language-([\w-]+)/.exec(className || "");

  if (!isBlock) {
    return (
      <code
        className="rounded-md bg-[var(--glass-bg-subtle)] px-1.5 py-0.5 font-mono text-[0.85em] text-text-primary border border-border-token"
        {...props}
      >
        {children}
      </code>
    );
  }

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(raw);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // clipboard unavailable
    }
  };

  return (
    <div className="my-3 overflow-hidden rounded-xl border border-border-token bg-black/30 dark:bg-black/45">
      <div className="flex items-center justify-between border-b border-border-token px-3 py-1.5 text-[11px] text-text-muted">
        <span className="font-mono uppercase tracking-wider">
          {langMatch ? langMatch[1] : "code"}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 rounded-md px-2 py-0.5 hover:bg-[var(--glass-bg-subtle)] hover:text-text-primary transition cursor-pointer"
          aria-label="Copy code block"
        >
          {copied ? (
            <>
              <Check className="h-3 w-3 text-emerald-400" />
              Copied
            </>
          ) : (
            <>
              <Copy className="h-3 w-3" />
              Copy
            </>
          )}
        </button>
      </div>
      <pre className="overflow-x-auto p-3 text-xs leading-relaxed text-text-primary">
        <code className={className} {...props}>
          {raw}
        </code>
      </pre>
    </div>
  );
}

export function MentorMessageContent({ content }) {
  return (
    <div className="mentor-prose text-sm leading-relaxed text-text-primary space-y-2 break-words">
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkMath]}
        rehypePlugins={[
          [rehypeKatex, { strict: false, trust: false }],
          [rehypeSanitize, SAFE_MATH_SCHEMA],
        ]}
        components={{
          code: CodeBlock,
          h1: ({ children }) => <h3 className="text-base font-semibold pt-2">{children}</h3>,
          h2: ({ children }) => <h4 className="text-sm font-semibold pt-2">{children}</h4>,
          h3: ({ children }) => <h5 className="text-sm font-semibold pt-1.5">{children}</h5>,
          p: ({ children }) => <p className="leading-relaxed">{children}</p>,
          ul: ({ children }) => <ul className="list-disc pl-5 space-y-1">{children}</ul>,
          ol: ({ children }) => <ol className="list-decimal pl-5 space-y-1">{children}</ol>,
          blockquote: ({ children }) => (
            <blockquote className="rounded-r-xl border-l-2 border-accent/60 bg-[var(--glass-bg-subtle)] px-3 py-2 text-xs text-text-secondary space-y-1">
              {children}
            </blockquote>
          ),
          table: ({ children }) => (
            <div className="my-2 overflow-x-auto rounded-xl border border-border-token">
              <table className="w-full text-xs border-collapse">{children}</table>
            </div>
          ),
          th: ({ children }) => (
            <th className="border-b border-border-token bg-[var(--glass-bg-subtle)] px-3 py-2 text-left font-semibold">
              {children}
            </th>
          ),
          td: ({ children }) => (
            <td className="border-b border-border-token/60 px-3 py-1.5 align-top">{children}</td>
          ),
          a: ({ href, children }) => (
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              className="text-accent underline underline-offset-2 hover:opacity-85"
            >
              {children}
            </a>
          ),
        }}
      >
        {content || ""}
      </ReactMarkdown>
    </div>
  );
}
