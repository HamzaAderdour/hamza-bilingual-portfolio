import { ChatMarkdown } from "@/components/chat-markdown";
/** Accessible MiniMe slide-over with starter prompts, streamed replies, and sources.
 * Props: open state, language, and translated labels.
 */
import { memo, useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowUpRight, Bot, LoaderCircle, Send } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { portfolioCopy, type PortfolioCopy, type Language } from "@/lib/portfolio-i18n";
import { ChatStreamError, streamChatMessage, type ChatErrorCode, type ChatSource, type ChatTurn } from "@/services/api";

interface MiniMeDrawerProps {
  open: boolean;
  language: Language;
  copy: PortfolioCopy;
  onOpenChange: (open: boolean) => void;
  onCloseAutoFocus: (event: Event) => void;
}

interface AssistantMessage {
  id: string;
  role: "assistant" | "user";
  content: string;
  sources: ChatSource[];
  complete?: boolean;
  error?: ChatErrorCode;
  language?: Language;
}

const MessageBubble = memo(function MessageBubble({
  message,
  thinking,
  sourceLabel,
  onClose,
  errorLabel,
  retryLabel,
  onRetry,
}: {
  message: AssistantMessage;
  thinking: string;
  sourceLabel: string;
  onClose: () => void;
  errorLabel: string;
  retryLabel: string;
  onRetry?: (() => void) | undefined;
}) {
  return (
    <article className={`chat-message chat-message-${message.role}`}>
      {message.role === "assistant" && (
        <span className="message-avatar">
          <Bot aria-hidden="true" />
        </span>
      )}
      <div className="message-body">
        {message.content ? (
          message.role === "user" ? <p>{message.content}</p> : (
            <ChatMarkdown content={message.content} streaming={!message.complete && !message.error} />
          )
        ) : !message.error && (
          <span className="typing-indicator" role="status" aria-label={thinking}>
            <i /><i /><i />
          </span>
        )}
        {message.error && (
          <div role="status">
            <p>{errorLabel}</p>
            {onRetry && <Button size="sm" variant="outline" onClick={onRetry}>{retryLabel}</Button>}
          </div>
        )}
        {message.sources.length > 0 && (
          <div className="message-sources">
            <span>{sourceLabel}</span>
            {message.sources.map((source) => (
              <a
                className="source-link"
                href={source.href}
                key={`${message.id}-${source.href}`}
                onClick={onClose}
              >
                {source.label}
                <ArrowUpRight aria-hidden="true" />
              </a>
            ))}
          </div>
        )}
      </div>
    </article>
  );
});

export function MiniMeDrawer({
  open,
  language,
  copy,
  onOpenChange,
  onCloseAutoFocus,
}: MiniMeDrawerProps) {
  const [messages, setMessages] = useState<AssistantMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const streamingRef = useRef(false);
  const messageCounter = useRef(0);
  const historyRef = useRef<ChatTurn[]>([]);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "auto" });
  }, [messages, streaming]);

  const sendMessage = useCallback(
    async (rawMessage: string, languageMode: "auto" | "ui" = "auto", locale = language) => {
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

      const pace = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      let answer = "";
      try {
        const result = await streamChatMessage(message, locale, (chunk) => {
          answer += chunk;
          setMessages((current) =>
            current.map((item) =>
              item.id === assistantId ? { ...item, content: item.content + chunk } : item,
            ),
          );
        }, historyRef.current, pace, languageMode);
        if (answer.trim()) {
          const assistant: ChatTurn = { role: "assistant", content: Array.from(answer.trim()).slice(0, 2000).join("") };
          const visitor: ChatTurn = { role: "user", content: message };
          historyRef.current = [...historyRef.current, visitor, assistant].slice(-6);
        }
        setMessages((current) =>
          current.map((item) =>
            item.id === assistantId ? { ...item, complete: true, sources: result.sources, language: result.language ?? locale } : item,
          ),
        );
      } catch (error) {
        const code = error instanceof ChatStreamError ? error.code : answer ? "interrupted" : "unavailable";
        setMessages((current) =>
          current.map((item) =>
            item.id === assistantId
              ? {
                  ...item,
                  error: code,
                }
              : item,
          ),
        );
      } finally {
        streamingRef.current = false;
        setStreaming(false);
      }
    },
    [language],
  );

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendMessage(input);
  }

  const closeDrawer = useCallback(() => onOpenChange(false), [onOpenChange]);
  const latest = messages.at(-1);
  const question = messages.at(-2)?.content ?? "";
  const answerLocale = latest?.language ?? language;
  const projectTopic = (text: string) =>
    /bid.?connect/i.test(text) ? "bidconnect"
      : /aerovelo|nour/i.test(text) ? "aerovelo"
      : /smart.?city|leyton/i.test(text) ? "smartCity"
      : /givenchy|viseo|anaplan/i.test(text) ? "epm"
      : /camunda|quote.automation|devis b2b/i.test(text) ? "camunda"
      : /hotel|hôtel/i.test(text) ? "hotel"
      : /real estate|immobili|avm/i.test(text) ? "realEstate"
      : null;
  const citedProject = (latest?.sources ?? []).map(source => projectTopic(source.label)).find(Boolean);
  const topic = projectTopic(question) ?? citedProject
    ?? (/rag|minime|retriev|documents|\\b(ai|ia)\\b/i.test(question) ? "ai"
      : /pfe|internship|stage|disponib|available|formation|study/i.test(question) ? "pfe"
      : "general");
  const suggestions = portfolioCopy[answerLocale].assistant.follow[topic].filter((prompt) => prompt !== question);

  return (
    <Sheet onOpenChange={onOpenChange} open={open}>
      <SheetTrigger asChild>
        <Button
          className="chat-launcher fixed bottom-6 right-6 z-40 rounded-full shadow-lg"
          aria-label={copy.header.ask}
        >
          <Bot aria-hidden="true" /> MiniMe
        </Button>
      </SheetTrigger>
      <SheetContent
        className="chat-drawer sm:max-w-none"
        overlayClassName="chat-overlay"
        closeLabel={copy.assistant.close}
        onCloseAutoFocus={onCloseAutoFocus}
        side="right"
      >
        <SheetHeader className="chat-header">
          <div className="chat-identity">
            <span className="chat-mark">
              <Bot aria-hidden="true" />
            </span>
            <div>
              <p className="eyebrow">{copy.assistant.eyebrow}</p>
              <SheetTitle className="chat-title">{copy.assistant.title}</SheetTitle>
            </div>
            <span className="chat-status">
              <span aria-hidden="true" /> {copy.assistant.online}
            </span>
          </div>
          <SheetDescription className="chat-description">
            {copy.assistant.description}
          </SheetDescription>
        </SheetHeader>

        {messages.length === 0 && (
          <div className="chat-start-block">
            <p>{copy.assistant.welcome}</p>
            <p className="eyebrow">{copy.assistant.starterLabel}</p>
            <div className="starter-list">
              {copy.assistant.prompts.map((prompt) => (
                <Button
                  className="starter-chip"
                  disabled={streaming}
                  key={prompt}
                  onClick={() => void sendMessage(prompt, "ui")}
                  size="sm"
                  variant="outline"
                >
                  {prompt}
                  <ArrowUpRight aria-hidden="true" />
                </Button>
              ))}
            </div>
          </div>
        )}

        <div
          className="chat-scroll"
          ref={scrollRef}
          role="log"
          aria-live="polite"
          aria-relevant="additions text"
        >
          {messages.map((message) => (
            <div key={message.id}>
              <MessageBubble
                message={message}
                thinking={copy.assistant.thinking}
                sourceLabel={copy.assistant.sourceLabel}
                onClose={closeDrawer}
                errorLabel={message.error === "unavailable" ? copy.assistant.unavailable : copy.assistant.interrupted}
                retryLabel={copy.assistant.retry}
                onRetry={message === latest && message.error ? () => void sendMessage(question) : undefined}
              />
              {message === latest && message.complete && (
                <div className="starter-list follow-up-list" data-follow-ups>
                  {suggestions.map((prompt) => (
                    <Button
                      key={prompt}
                      className="starter-chip h-auto whitespace-normal text-left"
                      size="sm"
                      variant="outline"
                      onClick={() => void sendMessage(prompt, "ui", answerLocale)}
                    >
                      {prompt}
                    </Button>
                  ))}
                </div>
              )}
            </div>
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
          <Button
            aria-label={copy.assistant.send}
            disabled={streaming || input.trim().length === 0}
            size="icon"
            type="submit"
          >
            {streaming ? (
              <LoaderCircle aria-hidden="true" className="spin-icon" />
            ) : (
              <Send aria-hidden="true" />
            )}
          </Button>
        </form>
      </SheetContent>
    </Sheet>
  );
}
