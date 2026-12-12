import { memo } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

const markdownComponents: Components = {
  a({ node: _node, ...props }) {
    return <a {...props} target="_blank" rel="noopener noreferrer" />;
  },
  table({ node: _node, ...props }) {
    return <div className="message-table overflow-x-auto" tabIndex={0}><table {...props} /></div>;
  },
};

function streamingMarkdown(content: string) {
  const lines = content.split("\n");
  const last = lines.at(-1) ?? "";
  const previous = lines.at(-2);
  // Wait for the separator line to finish before asking the parser to render a table.
  if (previous?.includes("|") && /^[\t |:\-]+$/.test(last) && last.includes("|")) {
    return lines.slice(0, -2).join("\n");
  }
  if (last.trimStart().startsWith("|") && !previous?.trim()) {
    return lines.slice(0, -1).join("\n");
  }
  return content;
}

export const ChatMarkdown = memo(function ChatMarkdown({ content, streaming }: {
  content: string;
  streaming: boolean;
}) {
  return (
    <div className="message-markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={markdownComponents}
        skipHtml
        disallowedElements={["img"]}
      >
        {streaming ? streamingMarkdown(content) : content}
      </ReactMarkdown>
    </div>
  );
});
