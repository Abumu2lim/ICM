import logging
import re

from ..utils.scoring import lexical_score

log = logging.getLogger("icm")

THINK = re.compile(r"<think>.*?</think>\s*", re.DOTALL)
CODE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)
IMPORTANT = re.compile(
    r"error|exception|traceback|todo|must|never|decid|ошибк|нужно|надо|нельзя|важно|"
    r"решили|def |class |[\w/\\]+\.\w{1,5}\b", re.IGNORECASE)

SUMMARY_PROMPT = (
    "Summarize this earlier part of a conversation for the assistant that will continue "
    "it. Keep goals, decisions, constraints, file names, identifiers, errors and open "
    "tasks. Be terse. Use the language of the conversation.")


def strip_noise(messages: list[dict]) -> list[dict]:
    """Cheap savings that lose nothing the model still needs.

    Removes old <think> blocks and earlier copies of identical large blocks.
    The newest message is never touched.
    """
    result = [dict(m) for m in messages]
    seen: set[str] = set()
    for index in range(len(result) - 1, -1, -1):  # newest first: the last copy survives
        message = result[index]
        content = message.get("content")
        if not isinstance(content, str):
            continue
        if message["role"] == "assistant" and index < len(result) - 1:
            content = THINK.sub("", content)

        def dedupe(match):
            body = match.group(1).strip()
            if len(body) < 200:
                return match.group(0)
            if body in seen:
                return "[code block omitted: identical copy appears later]"
            seen.add(body)
            return match.group(0)

        content = CODE.sub(dedupe, content)
        if message["role"] in ("tool", "user") and len(content) >= 500:
            if content in seen:
                content = "[omitted: identical text appears later]"
            else:
                seen.add(content)
        message["content"] = content
    return result


def _text(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, list):
        content = " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    calls = ", ".join(c.get("function", {}).get("name", "")
                      for c in message.get("tool_calls") or [])
    return (content or "") + (f" [called: {calls}]" if calls else "")


class Compressor:
    def __init__(self, tokenizer, mode: str = "extractive", llm=None):
        self.tokenizer = tokenizer
        self.mode = mode
        self.llm = llm
        self._cache: dict[tuple[str, int], str] = {}

    def summarize(self, messages: list[dict], max_tokens: int, query: str | None = None) -> str:
        if max_tokens <= 0 or not messages:
            return ""
        if self.mode == "llm" and self.llm:
            transcript = "\n".join(f"{m['role']}: {_text(m)}" for m in messages)
            key = (transcript, max_tokens)
            if key not in self._cache:
                # Keep the newest part if the transcript itself is huge.
                clipped = transcript[-max_tokens * 8:]
                try:
                    answer = self.llm.generate(
                        [{"role": "system", "content": SUMMARY_PROMPT},
                         {"role": "user", "content": clipped}],
                        temperature=0.1, max_tokens=max_tokens * 2)
                    answer = THINK.sub("", answer).strip()
                    if answer:
                        self._cache.clear()
                        self._cache[key] = self.tokenizer.truncate_text(answer, max_tokens)
                except Exception as exc:
                    log.warning("LLM summary failed, using extractive: %s", exc)
            if key in self._cache:
                return self._cache[key]
        return self._extract(messages, max_tokens, query)

    def _extract(self, messages: list[dict], max_tokens: int, query: str | None = None) -> str:
        lines = []
        for position, message in enumerate(messages):
            text = CODE.sub(
                lambda m: f" [code: {m.group(1).strip().splitlines()[0][:80]}] "
                if m.group(1).strip() else " ", _text(message))
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
            if not sentences:
                continue
            picked = sentences[:1] + [s for s in sentences[1:] if IMPORTANT.search(s)][:3]
            line = f"- {message['role']}: " + self.tokenizer.truncate_text(
                " ".join(picked), 120)
            # Messages that share words with the current question come first: an old
            # fact the question asks about must not lose to recent small talk.
            relevance = round(lexical_score(query, text), 3) if query else 0.0
            # The first request usually states the goal, so it ranks next.
            priority = (relevance, position == 0, message["role"] == "user", position)
            lines.append((priority, position, line))
        chosen, used = [], 0
        for _, position, line in sorted(lines, reverse=True):
            cost = self.tokenizer.count_text(line) + 1
            if used + cost <= max_tokens:
                chosen.append((position, line))
                used += cost
        return "\n".join(line for _, line in sorted(chosen))
