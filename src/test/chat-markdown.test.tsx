import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ChatMarkdown } from "@/components/chat-markdown";

describe("assistant Markdown", () => {
  it("renders styled structure and contains wide tables", () => {
    const content = [
      "## Résumé", "", "**Data**", "", "- Kafka", "- `SQL`", "",
      "| Stage | Stack |", "| --- | --- |", "| Leyton | Kafka |", "",
      "[Portfolio](https://example.com)",
    ].join("\n");
    const { container } = render(<ChatMarkdown content={content} streaming={false} />);
    expect(screen.getByRole("heading", { name: "Résumé" })).toBeInTheDocument();
    expect(container.querySelector("strong")).toHaveTextContent("Data");
    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    expect(container.querySelector("code")).toHaveTextContent("SQL");
    expect(screen.getByRole("table").parentElement).toHaveClass("overflow-x-auto");
    expect(screen.getByRole("link", { name: "Portfolio" })).toHaveAttribute("rel", "noopener noreferrer");
    expect(screen.getByRole("link", { name: "Portfolio" })).toHaveAttribute("target", "_blank");
    expect(container).not.toHaveTextContent("| --- |");
  });

  it("discards raw HTML, remote images, and unsafe links", () => {
    const { container } = render(<ChatMarkdown streaming={false} content={
      '<img src="x" onerror="alert(1)" />\n\n![hidden](https://example.com/pixel)\n\n[Unsafe](javascript:alert%281%29)'
    } />);
    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByText("Unsafe")).not.toHaveAttribute("href", expect.stringMatching(/^javascript:/));
  });

  it("defers an unfinished table while earlier Markdown is already visible", () => {
    const { container, rerender } = render(<ChatMarkdown content={"**Ready**\n\n| A | B |\n| --- | -"} streaming />);
    expect(container.querySelector("strong")).toHaveTextContent("Ready");
    expect(container).not.toHaveTextContent("| ---");
    rerender(<ChatMarkdown content={"**Ready**\n\n| A | B |\n| --- | --- |\n| 1 | 2 |"} streaming />);
    expect(screen.getByRole("table")).toBeInTheDocument();
  });
});
