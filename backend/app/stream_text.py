"""Incremental cleanup for prose around Markdown and source markers."""
import re


def clean_extracted_prose(text):
    # Protect fenced/inline code and URLs before normalizing known extraction artifacts.
    parts = re.split(r"(`{3,}[\s\S]*?`{3,}|~{3,}[\s\S]*?~{3,}|`[^`\n]+`|https?://[^\s)>]+)", text)
    for index in range(0, len(parts), 2):
        prose = re.sub(r"(?<=\w)([–—])(?=\w)", r" \1 ", parts[index])
        prose = re.sub(r"(?<=[–—])(?=[A-Za-zÀ-ÿ])", " ", prose)
        prose = re.sub(r"\b(dé|micro)-[ \t]*\n?[ \t]*(coupl\w*|services?)\b",
                       lambda match: "".join(match.groups()), prose, flags=re.IGNORECASE)
        parts[index] = prose
    return "".join(parts)


class MarkdownProse:
    def __init__(self):
        self.spaces = ""
        self.delimiter = ""
        self.inline_ticks = 0
        self.fence = ""
        self.line_start = True
        self.indent = 0
        self.last = ""

    def feed(self, text, *, final=False):
        output = []

        def emit(value):
            if value:
                output.append(value)
                self.last = value[-1]

        def flush_delimiter(next_char):
            run = self.delimiter
            self.delimiter = ""
            if not run:
                return
            if self.fence:
                if (self.line_start and run[0] == self.fence[0]
                        and len(run) >= len(self.fence) and next_char in {"", "\t", " ", "\n", "\r"}):
                    self.fence = ""
            elif not self.inline_ticks and self.line_start and self.indent <= 3 and len(run) >= 3:
                self.fence = run
            elif run[0] == "`":
                if not self.inline_ticks:
                    self.inline_ticks = len(run)
                elif len(run) == self.inline_ticks:
                    self.inline_ticks = 0
            emit(self.spaces)
            self.spaces = ""
            emit(run)
            self.line_start = False

        for char in text:
            if char == "`" or (char == "~" and not self.inline_ticks and self.line_start):
                if self.delimiter and self.delimiter[0] != char:
                    flush_delimiter(char)
                self.delimiter += char
                continue
            flush_delimiter(char)
            protected = self.fence or self.inline_ticks or self.indent >= 4
            if char == "\n":
                if len(self.spaces) >= 2:
                    emit(self.spaces)
                self.spaces = ""
                emit(char)
                self.line_start = True
                self.indent = 0
            elif self.line_start and char in " \t":
                self.indent += 4 if char == "\t" else 1
                emit(char)
            elif protected:
                emit(char)
                self.line_start = False
            elif char in "⟟�⟧":
                continue
            elif char in " \t":
                self.spaces += char
            else:
                if char == "," and self.last in {".", ","}:
                    self.spaces = ""
                    continue
                if (self.spaces and char not in ",.") or (self.last in ("–", "—") and char.isalpha()):
                    # Keep the single space before French : ; ! ? punctuation.
                    emit(" ")
                self.spaces = ""
                emit(char)
                self.line_start = False
        if final:
            flush_delimiter("")
        return "".join(output)


async def without_citations(raw, sources, used):
    pending = ""
    closing = ""
    async for token in raw:
        if not token:
            continue
        pending += token
        while pending:
            if closing:
                stripped = pending.lstrip(" \t")
                if not stripped:
                    break
                if stripped.startswith(closing):
                    pending = stripped[1:]
                closing = ""
            before, marker, rest = pending.partition("⟦")
            if not marker:
                # A trailing opener may belong to a citation split across provider chunks.
                before = re.sub(r"[ \t]*(?:[([][ \t]*)?\Z", "", before)
                if before:
                    yield before
                pending = pending[len(before):]
                break
            wrapper = re.search(r"([([])[ \t]*\Z", before)
            if wrapper:
                before = before[:wrapper.start()]
            if before:
                yield before.rstrip(" \t")
            key, end, remaining = rest.partition("⟧")
            if not end:
                pending = (wrapper[1] if wrapper else "") + marker + key
                break
            if key in sources and sources[key] not in used:
                used.append(sources[key])
            pending = remaining
            closing = {"(": ")", "[": "]"}[wrapper[1]] if wrapper else ""
    if pending and "⟦" not in pending:
        yield pending


async def visible_chunks(raw, sources, used):
    cleaner = MarkdownProse()
    leading = ""
    started = False
    async for text in without_citations(raw, sources, used):
        clean = cleaner.feed(text)
        if not started and not clean.strip():
            leading = (leading + clean)[-1024:]
            continue
        if clean:
            yield leading + clean
            leading = ""
            started = True
    tail = cleaner.feed("", final=True)
    if tail.strip() or (started and tail):
        yield leading + tail
