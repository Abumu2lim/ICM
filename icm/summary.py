"""Summary mode: the model sees a rolling summary, facts, code and recent messages.

The history itself is never changed. Facts are kept apart from the summary and
are only added to, so rewriting the summary cannot lose them.
"""
import json
import logging

from .engines.compression import CODE, THINK

log = logging.getLogger("icm")
MAX_VERSIONS = 10
SHELL = ("```bash", "```sh", "```shell", "```powershell", "```cmd", "```console")

PROMPT = """You maintain notes about a conversation. Update them with the new messages.
Answer in the user's language, exactly in this form:
SUMMARY:
short summary of the whole conversation so far
FACTS:
- Category: one fact
Categories: Technology, Requirement, Decision, Constraint, Project, Detail.
List only facts that are new. Never include passwords or keys. Do not repeat code."""


def parse(answer: str) -> tuple[str, list[str]]:
    text = THINK.sub("", answer).strip()
    head, _, tail = text.partition("FACTS:")
    summary = head.replace("SUMMARY:", "").strip()
    facts = [line.strip()[2:].strip() for line in tail.splitlines() if line.strip().startswith("- ")]
    return summary, facts


def code_blocks(messages: list[dict]) -> list[str]:
    """Code written so far, newest last.

    A newer block that repeats most lines of an older one is a new version of it.
    A short snippet does not repeat most of a file, so the file stays.
    """
    kept: list[tuple[set[str], str]] = []
    for message in messages:
        for match in CODE.finditer(message["content"]):
            lines = {line.strip() for line in match.group(1).splitlines() if line.strip()}
            if lines and not match.group(0).lower().startswith(SHELL):
                kept = [(old, block) for old, block in kept if len(old & lines) < 0.6 * len(old)]
                kept.append((lines, match.group(0)))
    return [block for _, block in kept]


class SummaryState:
    def __init__(self, versions: list[dict] | None = None):
        self.versions = versions or []

    @property
    def current(self) -> dict:
        return self.versions[-1] if self.versions else {"summary": "", "facts": [], "covered": 0}

    @classmethod
    def load(cls, store, chat_id: int | None) -> "SummaryState":
        if chat_id is None:
            return cls()
        with store.connect() as db:
            row = db.execute("SELECT versions FROM chat_state WHERE chat_id=?", (chat_id,)).fetchone()
        return cls(json.loads(row[0]) if row else [])

    def save(self, store, chat_id: int | None) -> None:
        if chat_id is None:
            return
        with store.connect() as db:
            db.execute("INSERT OR REPLACE INTO chat_state(chat_id, versions) VALUES(?,?)",
                       (chat_id, json.dumps(self.versions, ensure_ascii=False)))

    def pending_turns(self, history: list[dict], keep: int) -> int:
        """Turns old enough to be summarized but not summarized yet."""
        rest = history[self.current["covered"]:]
        return max(0, sum(m["role"] == "user" for m in rest) - keep)

    def update(self, icm, history: list[dict], keep: int) -> int:
        """Fold old turns into the notes. Returns the tokens spent, 0 if nothing changed."""
        starts = [i for i, m in enumerate(history) if m["role"] == "user"]
        if keep and len(starts) <= keep:
            return 0
        cut, now = (starts[-keep] if keep else len(history)), self.current
        if cut <= now["covered"]:
            return 0
        new = "\n\n".join(f"{m['role']}: {CODE.sub('[code]', m['content'])}"
                          for m in history[now["covered"]:cut])
        request = (f"Current summary:\n{now['summary'] or '-'}\n\n"
                   f"New messages:\n{new[-icm.settings.context_limit:]}")
        messages = [{"role": "system", "content": PROMPT}, {"role": "user", "content": request}]
        try:
            answer = icm.llm.generate(messages, temperature=0.1, max_tokens=6000)
        except Exception as exc:
            log.warning("Summary update failed: %s", exc)
            return 0
        summary, facts = parse(answer)
        if not summary:
            return 0  # keep the old notes; the full history is still sent
        summary = icm.tokenizer.truncate_text(summary, icm.settings.max_summary_tokens)
        known = {f.casefold() for f in now["facts"]}
        merged = now["facts"] + [f for f in facts if f.casefold() not in known]
        self.versions = (self.versions + [
            {**now, "summary": summary, "facts": merged, "covered": cut}])[-MAX_VERSIONS:]
        # The server's count includes the model's reasoning; ours is only an estimate.
        exact = (icm.llm.last_usage or {}).get("total_tokens")
        return exact or icm.context.count(messages) + icm.tokenizer.count_text(answer)

    def carry_over(self, history: list[dict]) -> "SummaryState":
        """Notes for a new conversation: summary, facts and code of this one."""
        now = self.current
        earlier = [{"content": block} for block in now.get("code", [])]
        return SummaryState([{"summary": now["summary"], "facts": list(now["facts"]), "covered": 0,
                              "code": code_blocks(earlier + history), "carried": True}])

    @property
    def carried(self) -> bool:
        return bool(self.current.get("carried"))

    def view(self, icm, history: list[dict]) -> list[dict]:
        """The messages to send instead of the full history."""
        now = self.current
        if not now["summary"]:
            return history
        parts = ["Summary of the earlier conversation:\n" + now["summary"]]
        if now["facts"]:
            parts.append("Facts (if two disagree, the later one is newer; ask when unsure):\n"
                         + "\n".join(f"- {f}" for f in now["facts"]))
        earlier = [{"content": block} for block in now.get("code", [])]
        blocks = code_blocks(earlier + history[:now["covered"]])
        limit = icm.settings.context_limit // 3
        while blocks and icm.tokenizer.count_text("\n".join(blocks)) > limit:
            blocks.pop(0)  # oldest first
        if blocks:
            parts.append("Code written so far:\n" + "\n".join(blocks))
        return [{"role": "system", "content": "\n\n".join(parts)}, *history[now["covered"]:]]
