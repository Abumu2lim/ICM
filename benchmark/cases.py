"""Synthetic long dialogues: a fact, filler exchanges, then a question about the fact.

easy: fact at the start, question reuses the fact's words.
hard: fact in the middle, question paraphrased, a wrong look-alike fact follows it.
Each case has a distinctive phrase that must survive compression for the answer to exist.
"""

EASY = [
    ("Проект использует базу PostgreSQL версии 15", "какая база данных в проекте?", "PostgreSQL"),
    ("Дедлайн сдачи отчёта 14 марта", "когда дедлайн отчёта?", "14 марта"),
    ("Порт сервиса оплаты 9443", "какой порт у сервиса оплаты?", "9443"),
    ("Мы решили не использовать Docker", "решили ли мы использовать Docker?", "не использовать Docker"),
    ("Ошибка ImportError возникает из-за файла utils_legacy.py", "из-за какого файла ошибка импорта?", "utils_legacy.py"),
    ("Тестовый пользователь называется ivan_test", "как зовут тестового пользователя?", "ivan_test"),
]

# (fact, paraphrased question, expected phrase, look-alike wrong fact)
HARD = [
    ("Для хранения заказов выбрали PostgreSQL версии 15", "с какой СУБД работает хранилище заказов?",
     "PostgreSQL", "Для кеша временно поставили Redis, это не основная база."),
    ("Крайний срок сдачи отчёта назначен на 14 марта", "до какого числа нужно отдать документ?",
     "14 марта", "Черновик отчёта набросали к 2 февраля, он уже не актуален."),
    ("Сервис оплаты слушает порт 9443", "по какому номеру порта обращаться к платежам?",
     "9443", "Сервис уведомлений слушает порт 8025, его не трогаем."),
    ("Решили обойтись без Docker, контейнеры не нужны", "нужна ли нам контейнеризация?",
     "без Docker", "Обсуждали Kubernetes, но тогда ещё не было решения."),
    ("Ошибка импорта появляется из-за старого файла utils_legacy.py", "какой файл провоцирует сбой импорта?",
     "utils_legacy.py", "Файл utils_new.py мы переписали и проверили, там всё в порядке."),
    ("Тестового пользователя зовут ivan_test, он нужен для регрессии", "какой логин у пользователя для тестов?",
     "ivan_test", "Администратора зовут admin_prod, с ним работать не надо."),
]

TOPICS = ["парсинг логов", "настройка nginx", "миграция базы", "тесты на pytest",
          "кеширование запросов", "ревью кода", "деплой в контейнер", "очередь задач"]

SIZES = [10, 25, 50]


def filler(i: int) -> tuple[str, str]:
    topic = TOPICS[i % len(TOPICS)]
    user = f"Шаг {i}: как лучше организовать {topic} в модуле номер {i}? Опиши варианты и минусы."
    assistant = (
        f"Для {topic} в модуле {i} обычно выбирают один из трёх подходов. "
        f"Первый проще в поддержке, но медленнее на больших объёмах, особенно когда записей больше {i * 1000}. "
        f"Второй быстрее, но требует настройки и внимательного контроля ошибок. "
        f"Третий подходит, если нагрузка неравномерная, так как учитывает пики. "
        f"Я бы начал с первого варианта и измерил время на реальных данных шага {i}.")
    return user, assistant


def _dialogue(size: int, opening: list[dict], question: str, middle_at: int | None = None) -> list[dict]:
    messages = [{"role": "system", "content": "Ты помощник разработчика."}]
    for i in range(1, size + 1):
        if middle_at is not None and i == middle_at:
            messages += opening
        user, assistant = filler(i)
        messages += [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]
    if middle_at is None:
        messages = messages[:1] + opening + messages[1:]
    messages.append({"role": "user", "content": question})
    return messages


def build_cases(kind: str = "hard") -> list[dict]:
    cases = []
    if kind == "easy":
        for idx, (fact, question, expected) in enumerate(EASY):
            opening = [{"role": "user", "content": f"Запомни: {fact}. Продолжим с деталями."},
                       {"role": "assistant", "content": "Хорошо, запомнил."}]
            for size in SIZES:
                cases.append({"id": f"e{idx}-n{size}", "question": f"Напомни, {question}",
                              "expected": expected,
                              "messages": _dialogue(size, opening, f"Напомни, {question}")})
        return cases
    for idx, (fact, question, expected, distractor) in enumerate(HARD):
        opening = [{"role": "user", "content": fact},
                   {"role": "assistant", "content": "Принято."},
                   {"role": "user", "content": distractor},
                   {"role": "assistant", "content": "Понял, это не меняет основного решения."}]
        for size in SIZES:
            cases.append({"id": f"h{idx}-n{size}", "question": question, "expected": expected,
                          "messages": _dialogue(size, opening, question, middle_at=size // 2)})
    return cases
