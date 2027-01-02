"""When does summary mode pay off? Needs the LM Studio server and a loaded model.

    python benchmark/summary_bench.py

The dialogue is scripted (answers are canned), so only the summary updates call
the model. Dialogue sizes are estimates; summary costs are the server's counts.
It checks what the model would SEE, not how well it would answer.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from icm import ICM, Settings  # noqa: E402
from icm.control import ModelControl  # noqa: E402
from icm.summary import SummaryState  # noqa: E402

FIRST = ("Напиши API на FastAPI с базой MySQL для списка задач. Обязательно: комментарии "
         "на русском, без Docker, пароли хранить только как хеш bcrypt.")
FEATURES = ["search", "done_filter", "priority", "deadline", "tags", "users", "login",
            "pagination", "sorting", "export_csv", "stats", "archive", "reminders"]
REQUIRED = ["FastAPI", "MySQL", "Docker", "bcrypt"]


def code(count: int) -> str:
    functions = "".join(
        f'\n\n@app.get("/{name}")\ndef {name}(db=Depends(get_db)):\n    # Обработчик {name}\n'
        f'    rows = db.query(Task).filter(Task.{name}_flag.is_(True)).all()\n'
        f'    return {{"{name}": [row.title for row in rows]}}' for name in FEATURES[:count])
    return ("```python\nfrom fastapi import FastAPI, Depends\nfrom db import get_db, Task\n"
            f"app = FastAPI(){functions}\n```")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        icm = ICM(str(Path(tmp) / "bench.db"), Settings.from_env())
        control = ModelControl(icm.llm)
        found = control.loaded(control.models())
        if not found:
            raise SystemExit("No model is loaded.")
        icm.llm.model = found[0]["key"]
        s, state, history = icm.settings, SummaryState(), []
        full_total = summary_total = 0
        paid_off = None
        print("model:", icm.llm.model)
        print(f"{'turn':>4}{'full':>8}{'summary':>9}{'cost':>8}")
        for turn in range(1, len(FEATURES) + 1):
            request = FIRST if turn == 1 else f"Добавь функцию {FEATURES[turn - 1]}."
            history.append({"role": "user", "content": request})
            cost = 0
            if state.pending_turns(history, s.keep_recent_turns) >= s.summary_every:
                cost = state.update(icm, history, s.keep_recent_turns)
            view = state.view(icm, history)
            full, short = icm.context.count(history), icm.context.count(view)
            full_total += full
            summary_total += short + cost
            if paid_off is None and state.versions and summary_total < full_total:
                paid_off = turn
            print(f"{turn:>4}{full:>8}{short:>9}{cost:>8}")
            history.append({"role": "assistant", "content": code(turn)})
        seen = "\n".join(m["content"] for m in view)
        missing = [word for word in REQUIRED if word.lower() not in seen.lower()]
        lost = [n for n in FEATURES[:len(FEATURES) - 1] if f"def {n}(" not in seen]
        print(f"\nsent in total: full {full_total}, summary mode {summary_total} (with summary cost)")
        print(f"change: {100 * (summary_total - full_total) / full_total:+.0f}%")
        print("pays off from turn:", paid_off or "never in this dialogue")
        print("summary updates that worked:", len(state.versions))
        print("requirements missing:", missing or "none")
        print("functions missing from the code:", lost or "none")


if __name__ == "__main__":
    main()
