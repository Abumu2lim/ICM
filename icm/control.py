"""Switching models and context size in LM Studio."""
import httpx

from .i18n import t


class ModelControl:
    def __init__(self, llm):
        self.llm = llm

    def models(self) -> list[dict]:
        return [m for m in self.llm.models() if m.get("type") == "llm"]

    @staticmethod
    def loaded(models: list[dict]):
        """(model, context_length) of the first loaded model, or None."""
        for model in models:
            for instance in model.get("loaded_instances") or []:
                return model, instance["config"]["context_length"]
        return None

    def switch(self, key: str, context_length: int) -> None:
        """Replace the loaded LLMs with one; restore them if loading fails."""
        previous = [(m["key"], i["id"], i["config"]["context_length"])
                    for m in self.models() for i in m.get("loaded_instances") or []]
        for _, instance_id, _ in previous:
            self.llm.unload(instance_id)
        try:
            self.llm.load(key, context_length)
        except httpx.HTTPError as exc:
            restored = bool(previous)
            for old_key, _, old_length in previous:
                try:
                    self.llm.load(old_key, old_length)
                except httpx.HTTPError:
                    restored = False
            response = getattr(exc, "response", None)
            detail = response.text[:300] if response is not None else str(exc)
            note = t("Previous model restored.") if restored else t("No model is loaded now.")
            raise RuntimeError(t("LM Studio could not load it: {}").format(detail) + "\n" + note) from exc


def bar(used: int, total: int, width: int = 20) -> str:
    filled = min(width, max(1 if used else 0, round(width * used / total))) if total else 0
    percent = round(100 * used / total) if total else 0
    return f"{'█' * filled}{'░' * (width - filled)}  {used}/{total} ({percent}%)"
