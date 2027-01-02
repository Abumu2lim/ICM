"""/compress: the user shortens the active chat. The saved chat is not touched."""
import logging

from .engines.compression import CODE, THINK

log = logging.getLogger("icm")
PREFIX = "Summary of the earlier conversation:\n"


PROMPT = (
    "Summarize this conversation so that it can continue without the original messages. "
    "Keep what the user asked for, requirements, decisions, names and the current state. "
    "For texts you wrote that the user may want to change, keep their wording or main "
    "points. Code is kept separately, do not repeat it. Write in the user's language.")


def _ask_model(icm, earlier: str, old: list[dict]) -> str:
    parts = [f"Earlier summary:\n{earlier}"] if earlier else []
    parts += [f"{m['role']}: {CODE.sub('[code]', m['content'])}" for m in old]
    transcript = "\n\n".join(parts)[-icm.settings.context_limit:]
    try:
        # Reasoning models spend thousands of tokens thinking before they answer.
        answer = icm.llm.generate([{"role": "system", "content": PROMPT},
                                   {"role": "user", "content": transcript}],
                                  temperature=0.1, max_tokens=6000)
    except Exception as exc:
        log.warning("Model summary failed: %s", exc)
        return ""
    return icm.tokenizer.truncate_text(THINK.sub("", answer).strip(),
                                       icm.settings.max_summary_tokens)


def compress(icm, history: list[dict], keep: int):
    """Return (new_history, summary), or None if there is nothing old enough.

    Keeps the last `keep` turns as they are. The newest code from the older part
    is carried over whole: without it the model would rewrite the program.
    """
    previous, body = "", history
    if history and history[0]["role"] == "system" and history[0]["content"].startswith(PREFIX):
        previous, body = history[0]["content"][len(PREFIX):], history[1:]
    starts = [i for i, m in enumerate(body) if m["role"] == "user"]
    if len(starts) <= keep:
        return None
    cut = starts[-keep]
    old, recent = body[:cut], body[cut:]

    tokenizer, limit = icm.tokenizer, icm.settings.max_summary_tokens
    earlier = CODE.sub("", previous).replace("Latest code:", "").strip()
    summary = _ask_model(icm, earlier, old)
    if not summary:  # the model is unavailable: excerpts are better than nothing
        added = icm.context.compressor.summarize(old, limit)
        lines = [line for line in f"{earlier}\n{added}".splitlines()
                 if line.strip() and not line.rstrip().endswith(":")]
        # Too long: drop the oldest lines, but never the first one (the goal).
        while len(lines) > 2 and tokenizer.count_text("\n".join(lines)) > limit:
            del lines[1]
        summary = "\n".join(lines)
    # Every block of the newest message with code: a program may have several files.
    for text in reversed([previous] + [m["content"] for m in old]):
        blocks = [m.group(0) for m in CODE.finditer(text)]
        if blocks:
            missing = [x for x in blocks if not any(x in m["content"] for m in recent)]
            if missing:
                summary += "\nLatest code:\n" + "\n".join(missing)
            break
    return [{"role": "system", "content": PREFIX + summary}, *recent], summary
