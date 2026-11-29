/** Accessible HamzaOS slide-over with starter prompts, streamed replies, and sources.
 * Props: open state, language, translated labels, and optional contextual prompt.
 */
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowUpRight, Bot, LoaderCircle, Send } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import type { PortfolioCopy, Language } from "@/lib/portfolio-i18n";
import { streamChatMessage, type ChatSource } from "@/services/api";

interface HamzaOSDrawerProps {
  open: boolean;
  language: Language;
  copy: PortfolioCopy;
  initialPrompt: string | null;
  onOpenChange: (open: boolean) => void;
  onPromptHandled: (prompt: null) => void;
}

interface AssistantMessage {
  id: string;
  role: "assistant" | "user";
  content: string;
  sources: ChatSource[];
}

export function HamzaOSDrawer({
  open,
  language,
  copy,
  initialPrompt,
  onOpenChange,
  onPromptHandled,
}: HamzaOSDrawerProps) {
  const [messages, setMessages] = useState<AssistantMessage[]>([
    { id: "welcome", role: "assistant", content: copy.assistant.welcome, sources: [] },
  ]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const streamingRef = useRef(false);
  const messageCounter = useRef(0);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setMessages((current) => {
      const firstMessage = current[0];
      if (current.length === 1 && firstMessage?.id === "welcome") {
        return [{ ...firstMessage, content: copy.assistant.welcome }];
      }
      return current;
    });
  }, [copy.assistant.welcome]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, streaming]);

  const sendMessage = useCallback(async (rawMessage: string) => {
    const message = rawMessage.trim();
    if (!message || streamingRef.current) return;

    streamingRef.current = true;
    setStreaming(true);
    setInput("");
    messageCounter.current += 1;
    const userId = `user-${messageCounter.current}`;
    const assistantId = `assistant-${messageCounter.current}`;
    setMessages((current) => [
      ...current,
      { id: userId, role: "user", content: message, sources: [] },
      { id: assistantId, role: "assistant", content: "", sources: [] },
    ]);

    try {
      const result = await streamChatMessage(message, language, (chunk) => {
        setMessages((current) =>
          current.map((item) =>
            item.id === assistantId ? { ...item, content: item.content + chunk } : item,
          ),
        );
      });
      setMessages((current) =>
        current.map((item) => (item.id === assistantId ? { ...item, sources: result.sources } : item)),
      );
    } catch {
      setMessages((current) =>
        current.map((item) =>
          item.id === assistantId
            ? {
                ...item,
                content:
                  language === "fr"
                    ? "Je n’ai pas pu préparer cette réponse. Reformulez votre question."
                    : "I couldn’t prepare that reply. Please rephrase your question.",
              }
            : item,
        ),
      );
    } finally {
      streamingRef.current = false;
      setStreaming(false);
    }
  }, [language]);

  useEffect(() => {
    if (!open || !initialPrompt) return;
    void sendMessage(initialPrompt);
    onPromptHandled(null);
  }, [initialPrompt, onPromptHandled, open, sendMessage]);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendMessage(input);
  }

  return (
    <Sheet onOpenChange={onOpenChange} open={open}>
      <SheetContent className="chat-drawer sm:max-w-none" side="right">
        <SheetHeader className="chat-header">
          <div className="chat-identity">
            <span className="chat-mark"><Bot aria-hidden="true" /></span>
            <div>
              <p className="eyebrow">{copy.assistant.eyebrow}</p>
              <SheetTitle className="chat-title">{copy.assistant.title}</SheetTitle>
            </div>
            <span className="chat-status"><span aria-hidden="true" /> ONLINE</span>
          </div>
          <SheetDescription className="chat-description">{copy.assistant.description}</SheetDescription>
        </SheetHeader>

        <div className="chat-start-block">
          <p className="eyebrow">{copy.assistant.starterLabel}</p>
          <div className="starter-list">
            {copy.assistant.prompts.map((prompt) => (
              <Button
                className="starter-chip"
                disabled={streaming}
                key={prompt}
                onClick={() => void sendMessage(prompt)}
                size="sm"
                variant="outline"
              >
                {prompt}
                <ArrowUpRight aria-hidden="true" />
              </Button>
            ))}
          </div>
        </div>

        <div className="chat-scroll" ref={scrollRef} role="log" aria-live="polite" aria-relevant="additions text">
          {messages.map((message) => (
            <article className={`chat-message chat-message-${message.role}`} key={message.id}>
              {message.role === "assistant" && <span className="message-avatar"><Bot aria-hidden="true" /></span>}
              <div className="message-body">
                <p>{message.content || (streaming ? copy.assistant.thinking : "")}</p>
                {message.sources.length > 0 && (
                  <div className="message-sources">
                    <span>{copy.assistant.sourceLabel}</span>
                    {message.sources.map((source) => (
                      <a
                        className="source-link"
                        href={source.href}
                        key={`${message.id}-${source.href}`}
                        onClick={() => onOpenChange(false)}
                      >
                        {source.label}
                        <ArrowUpRight aria-hidden="true" />
                      </a>
                    ))}
                  </div>
                )}
              </div>
            </article>
          ))}
        </div>

        <form className="chat-composer" onSubmit={handleSubmit}>
          <Input
            aria-label={copy.assistant.inputPlaceholder}
            maxLength={500}
            onChange={(event) => setInput(event.currentTarget.value)}
            placeholder={copy.assistant.inputPlaceholder}
            value={input}
          />
          <Button aria-label={copy.assistant.send} disabled={streaming || input.trim().length === 0} size="icon" type="submit">
            {streaming ? <LoaderCircle aria-hidden="true" className="spin-icon" /> : <Send aria-hidden="true" />}
          </Button>
        </form>
      </SheetContent>
    </Sheet>
  );
}