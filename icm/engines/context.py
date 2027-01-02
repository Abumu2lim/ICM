import json

from ..models import ContextResult
from ..utils.validation import validate_messages
from .compression import strip_noise

IMAGE_TOKENS = 1024  # rough allowance per image part


class ContextEngine:
    def __init__(self, settings, tokenizer, memory, compressor):
        self.settings = settings
        self.tokenizer = tokenizer
        self.memory = memory
        self.compressor = compressor

    def count(self, messages: list[dict]) -> int:
        total = 0
        for message in messages:
            content = message.get("content")
            if isinstance(content, list):
                for part in content:
                    if part.get("type") == "text":
                        total += self.tokenizer.count_text(part.get("text", ""))
                    else:
                        total += IMAGE_TOKENS
            else:
                total += self.tokenizer.count_text(content or "")
            if message.get("tool_calls"):
                total += self.tokenizer.count_text(
                    json.dumps(message["tool_calls"], ensure_ascii=False))
            total += 8
        return total

    def build(self, messages, query=None, budget=None, extra_tokens=0,
              memory_limit=None) -> ContextResult:
        """Fit messages into the budget. System messages and the last turn survive."""
        validate_messages(messages)
        s = self.settings
        if budget is None:
            budget = s.context_limit - min(s.reserved_output_tokens, s.context_limit // 2)
        budget -= extra_tokens  # tool schemas
        if budget <= 0:
            raise ValueError("No token budget left for messages")
        original = self.count(messages)

        system = [m for m in messages if m["role"] in ("system", "developer")]
        history = [m for m in messages if m["role"] not in ("system", "developer")]

        # A turn starts at a user message, so tool calls stay with their results.
        turns: list[list[dict]] = []
        for message in history:
            if message["role"] == "user" or not turns:
                turns.append([])
            turns[-1].append(message)

        if query is None:
            query = next((m["content"] for m in reversed(history)
                          if m["role"] == "user" and isinstance(m.get("content"), str)), "")
        records = self.memory.search(
            query, s.memory_search_limit if memory_limit is None else memory_limit)
        memory_text, memory_ids = "", []
        for record in records:
            candidate = (memory_text or "Relevant long-term memory:") + \
                f"\n- [{record.category}] {record.content}"
            if self.tokenizer.count_text(candidate) <= min(1024, budget // 5):
                memory_text = candidate
                memory_ids.append(record.id)

        summary = ""

        def assemble():
            head = [dict(m) for m in system]
            body = [dict(m) for turn in turns for m in turn]
            if summary:
                note = "Summary of the earlier conversation:\n" + summary
                # One system message only: many local chat templates reject two.
                if head and isinstance(head[-1].get("content"), str):
                    head[-1]["content"] += "\n\n" + note
                else:
                    head.append({"role": "system", "content": note})
            if memory_text:
                # Attached to the last user message so the prompt prefix stays
                # unchanged and LM Studio can reuse its prompt cache.
                for message in reversed(body):
                    if message["role"] == "user" and isinstance(message.get("content"), str):
                        message["content"] = f"{memory_text}\n\n{message['content']}"
                        break
                else:
                    head.append({"role": "system", "content": memory_text})
            return head + body

        compressed = False
        if not s.compression_enabled:
            trigger = budget
        elif s.compression_threshold > 0:
            trigger = min(s.compression_threshold, budget)
        else:
            trigger = int(budget * s.compression_ratio)
        if self.count(assemble()) > trigger and history:
            flat = strip_noise([m for turn in turns for m in turn])
            iterator = iter(flat)
            turns = [[next(iterator) for _ in turn] for turn in turns]
            compressed = flat != history
            old = []
            while len(turns) > 1 and (
                    len(turns) > s.keep_recent_turns or self.count(assemble()) > trigger):
                old += turns.pop(0)
            if old:
                compressed = True
                room = trigger - self.count(assemble()) - 32
                summary = self.compressor.summarize(
                    old, min(s.max_summary_tokens, room, budget // 5), query)

        # Hard limit: drop extras, then cut the longest recent text in the middle.
        if self.count(assemble()) > budget:
            summary = ""
        if self.count(assemble()) > budget:
            memory_text, memory_ids = "", []
        warnings = []
        while self.count(assemble()) > budget:
            candidates = [m for turn in turns for m in turn
                          if isinstance(m.get("content"), str) and len(m["content"]) > 400]
            if not candidates:
                warnings.append("Context is still above budget: the system prompt or "
                                "the newest turn is too large.")
                break
            target = max(candidates, key=lambda m: len(m["content"]))
            text = target["content"]
            keep = len(text) // 3
            shorter = text[:keep] + "\n[... middle truncated ...]\n" + text[-keep:]
            for turn in turns:
                for index, message in enumerate(turn):
                    if message is target:
                        turn[index] = {**message, "content": shorter}
            compressed = True
            warnings = ["A long message was truncated in the middle."]

        self.memory.mark_used(memory_ids)
        final = assemble()
        return ContextResult(final, self.count(final), original, budget + extra_tokens,
                             memory_ids, compressed, warnings)
