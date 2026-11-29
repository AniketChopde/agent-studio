import React from "react";

interface FormattedMessageProps {
  content: string;
}

/**
 * Lightweight, XSS-safe Markdown renderer for structured AI responses:
 * headings (###, ##), bullet/numbered lists, **bold**, `code`, and clickable links.
 */
export const FormattedMessage: React.FC<FormattedMessageProps> = ({ content }) => {
  if (!content) return null;

  // Normalize cases where an LLM streams headings or bullets inline without newlines
  const normalized = content
    .replace(/\s+(#{1,3}\s+)/g, "\n\n$1")
    .replace(/\s+(\*\s+\*\*)/g, "\n* **")
    .replace(/\s+(-\s+\*\*)/g, "\n- **");

  const lines = normalized.split(/\r?\n/);

  const renderInline = (text: string): React.ReactNode[] => {
    // Tokenize [label](url), bare https://... urls, **bold**, and `code`
    const tokenRegex =
      /(\[[^\]]+\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s)\],]+|\*\*[^*]+\*\*|`[^`]+`)/g;
    const parts = text.split(tokenRegex);

    return parts.map((part, idx) => {
      if (!part) return null;

      // Markdown link [label](url)
      const mdLink = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
      if (mdLink) {
        return (
          <a
            key={idx}
            href={mdLink[2]}
            target="_blank"
            rel="noopener noreferrer"
            className="text-sky-600 hover:underline font-medium break-all"
          >
            {mdLink[1]}
          </a>
        );
      }

      // Bare URL
      if (/^https?:\/\/[^\s]+$/.test(part)) {
        return (
          <a
            key={idx}
            href={part}
            target="_blank"
            rel="noopener noreferrer"
            className="text-sky-600 hover:underline break-all"
          >
            {part}
          </a>
        );
      }

      // Bold **text**
      if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
        return (
          <strong key={idx} className="font-semibold text-slate-900">
            {part.slice(2, -2)}
          </strong>
        );
      }

      // Inline code `code`
      if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
        return (
          <code
            key={idx}
            className="px-1 py-0.5 rounded bg-slate-200/70 text-slate-800 font-mono text-[11px]"
          >
            {part.slice(1, -1)}
          </code>
        );
      }

      return <React.Fragment key={idx}>{part}</React.Fragment>;
    });
  };

  const elements: React.ReactNode[] = [];
  let listItems: { ordered: boolean; text: string }[] = [];

  const flushList = (keyPrefix: string) => {
    if (listItems.length === 0) return;
    const isOrdered = listItems[0].ordered;
    const Tag = isOrdered ? "ol" : "ul";
    elements.push(
      <Tag
        key={keyPrefix}
        className={`my-1.5 pl-4 space-y-1 ${
          isOrdered ? "list-decimal" : "list-disc"
        } text-slate-700`}
      >
        {listItems.map((item, i) => (
          <li key={i} className="leading-relaxed">
            {renderInline(item.text)}
          </li>
        ))}
      </Tag>
    );
    listItems = [];
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();

    if (!line) {
      flushList(`list-${idx}`);
      return;
    }

    // Headings
    const headingMatch = line.match(/^(#{1,3})\s+(.+)$/);
    if (headingMatch) {
      flushList(`list-${idx}`);
      const level = headingMatch[1].length;
      elements.push(
        <div
          key={`h-${idx}`}
          className={`font-semibold text-slate-900 ${
            level === 1
              ? "text-sm mt-3 mb-1 border-b border-slate-200 pb-1"
              : level === 2
              ? "text-[13px] mt-2.5 mb-1"
              : "text-xs uppercase tracking-wide text-slate-700 mt-2.5 mb-1"
          }`}
        >
          {renderInline(headingMatch[2])}
        </div>
      );
      return;
    }

    // Unordered list (* or -)
    const ulMatch = line.match(/^[\*\-]\s+(.+)$/);
    if (ulMatch) {
      if (listItems.length > 0 && listItems[0].ordered) {
        flushList(`list-${idx}`);
      }
      listItems.push({ ordered: false, text: ulMatch[1] });
      return;
    }

    // Ordered list (1. )
    const olMatch = line.match(/^\d+\.\s+(.+)$/);
    if (olMatch) {
      if (listItems.length > 0 && !listItems[0].ordered) {
        flushList(`list-${idx}`);
      }
      listItems.push({ ordered: true, text: olMatch[1] });
      return;
    }

    // Regular paragraph
    flushList(`list-${idx}`);
    elements.push(
      <p key={`p-${idx}`} className="my-1 leading-relaxed text-slate-800">
        {renderInline(line)}
      </p>
    );
  });

  flushList("list-end");

  return <div className="space-y-0.5 text-xs break-words">{elements}</div>;
};
