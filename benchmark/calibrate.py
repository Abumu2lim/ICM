"""Measure real embedding similarities to choose a threshold.

Usage (LM Studio server running, embedding model loaded):
    python benchmark/calibrate.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from icm.config import Settings  # noqa: E402
from icm.providers.embeddings.remote import RemoteEmbeddingProvider  # noqa: E402
from icm.utils.scoring import cosine  # noqa: E402

RELATED = [
    ("что мне осталось сделать с отчётом?", "Доделать отчёт"),
    ("какая база данных в проекте?", "Проект использует базу PostgreSQL версии 15"),
    ("с какой СУБД работает хранилище заказов?", "Для хранения заказов выбрали PostgreSQL"),
    ("до какого числа нужно отдать документ?", "Крайний срок сдачи отчёта 14 марта"),
    ("по какому номеру обращаться к платежам?", "Сервис оплаты слушает порт 9443"),
    ("нужна ли нам контейнеризация?", "Решили обойтись без Docker"),
    ("какой логин у пользователя для тестов?", "Тестового пользователя зовут ivan_test"),
    ("как запустить проверки?", "Тесты запускаются командой pytest"),
]
UNRELATED = [
    ("Привет! Ответь одним предложением.", "Доделать отчёт"),
    ("Привет, как дела?", "Проект использует базу PostgreSQL версии 15"),
    ("Расскажи анекдот про кота", "Сервис оплаты слушает порт 9443"),
    ("Какая завтра погода?", "Решили обойтись без Docker"),
    ("Посоветуй фильм на вечер", "Тесты запускаются командой pytest"),
    ("Спасибо, всё понятно", "Крайний срок сдачи отчёта 14 марта"),
    ("Как приготовить плов?", "Для хранения заказов выбрали PostgreSQL"),
    ("Напиши стихотворение о море", "Тестового пользователя зовут ivan_test"),
]


def main() -> None:
    s = Settings.from_env(str(ROOT / ".env"))
    model = RemoteEmbeddingProvider(s.base_url, s.embedding_model, s.api_key)
    print("model:", s.embedding_model)
    for name, q_prefix, p_prefix in (("plain", "", ""), ("e5", "query: ", "passage: ")):
        print(f"\n== {name}")
        results = {}
        for label, pairs in (("related", RELATED), ("unrelated", UNRELATED)):
            vectors = model.encode_many([q_prefix + q for q, _ in pairs] +
                                        [p_prefix + p for _, p in pairs])
            scores = [cosine(a, b) for a, b in zip(vectors[:len(pairs)], vectors[len(pairs):])]
            results[label] = scores
            print(f"{label:<10}", " ".join(f"{x:.3f}" for x in scores))
        low, high = min(results["related"]), max(results["unrelated"])
        print(f"min related {low:.3f} | max unrelated {high:.3f} | gap {low - high:+.3f}")


if __name__ == "__main__":
    main()
