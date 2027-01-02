"""Interface language. The English text is the key; missing keys stay English."""

LANGUAGES = ("ru", "en")
_current = "en"

RU = {
    "No memory found: {}": "Память не найдена: {}",
    "Memory already exists, nothing overwritten: {}": "Память уже есть, ничего не перезаписано: {}",
    "Memory copied to {}": "Память скопирована в {}",
    "No connection to LM Studio: {}": "Нет связи с LM Studio: {}",
    "(max context {})": "(макс. контекст {})",
    "Number (Enter = cancel): ": "Номер (Enter — отмена): ",
    "No such model: {}": "Нет такой модели: {}",
    "No model is loaded. Run: icm model": "Модель не загружена. Выполните: icm model",
    "Model: {}": "Модель: {}",
    "Last request:": "Последний запрос:",
    "Change the context size? [y/N] ": "Изменить размер контекста? [y/N] ",
    "New size (maximum {}): ": "Новый размер (максимум {}): ",
    "unknown": "неизвестно",
    "Size must be from 512 to {}.": "Размер должен быть от 512 до {}.",
    "the model maximum": "максимума модели",
    "Loading {} with context {}, this can take a while...": "Загружаю {} с контекстом {}, это может занять время...",
    "Done.": "Готово.",
    "Context size for this model [{}]: ": "Размер контекста для этой модели [{}]: ",
    "Warning: {} models are loaded at once and share memory. Use /model to keep only one.":
        "Внимание: загружено моделей: {}, они делят память. Оставить одну: /model",
    "LM Studio could not load it: {}": "LM Studio не смогла загрузить модель: {}",
    "Previous model restored.": "Прежняя модель восстановлена.",
    "No model is loaded now.": "Сейчас модель не загружена.",
    "create the database": "создать базу",
    "copy memory from an old version": "перенести память из старой версии",
    "check the LM Studio connection": "проверить связь с LM Studio",
    "run the proxy": "запустить прокси",
    "show token savings": "показать экономию токенов",
    "save a fact to long-term memory": "сохранить в долговременную память",
    "forget automatically after N days": "забыть через N дней",
    "show what is in long-term memory": "показать память",
    "search text; omit to list everything": "текст для поиска; без него показать всё",
    "include done, archived, expired": "включая выполненные, архивные и просроченные",
    "created in the last N days": "созданные за последние N дней",
    "move memories to the archive": "убрать в архив",
    "delete for good": "удалить навсегда",
    "bring memories back": "вернуть из архива",
    "mark tasks as done": "отметить задачи выполненными",
    "change a memory, keeping the old value": "изменить запись с сохранением старой",
    "show old values of a memory": "показать прежние значения",
    "merge duplicate memories": "объединить дубликаты",
    "do not ask": "не спрашивать",
    "list the models in LM Studio": "список моделей LM Studio",
    "choose and load a model": "выбрать и загрузить модель",
    "number or name": "номер или название",
    "show and change the context size": "показать и изменить контекст",
    "choose the language": "выбрать язык",
    "Database ready: {}": "База готова: {}",
    "Saved, id {}": "Сохранено, id {}",
    "Warning: similar to #{}: {}": "Внимание: похоже на #{}: {}",
    "  If it replaces the old one: icm forget {}": "  Если новая заменяет старую: icm forget {}",
    "used": "исп.",
    "Nothing found.": "Ничего не найдено.",
    "deleted": "удалено",
    "archived": "в архиве",
    "restored": "восстановлено",
    "done": "выполнено",
    "updated": "изменено",
    "nothing to change": "менять нечего",
    "until {}": "до {}",
    "No earlier versions.": "Прежних версий нет.",
    "No duplicates.": "Дубликатов нет.",
    "keep    #{}: {}": "оставить #{}: {}",
    "archive #{}: {}": "в архив  #{}: {}",
    "Merge? [y/N] ": "Объединить? [y/N] ",
    "Merged. Undo one with: icm restore ID": "Объединено. Вернуть запись: icm restore ID",
    "Nothing changed.": "Ничего не изменено.",
    "Memories: {}\nRequests: {}\nTokens sent: {}\nTokens saved: {}":
        "Записей в памяти: {}\nЗапросов: {}\nОтправлено токенов: {}\nСэкономлено токенов: {}",
    "Models:": "Модели:",
    "none": "нет",
    "No connection to {}: {}": "Нет связи с {}: {}",
    "Loaded context length:": "Контекст загруженной модели:",
    "WARNING: ICM_CONTEXT_LIMIT is larger than the model's context.":
        "ВНИМАНИЕ: ICM_CONTEXT_LIMIT больше контекста модели.",
    "Base URL for your client: {}/v1\nMemory and stats: icm memory, icm stats":
        "Адрес для клиента: {}/v1\nПамять и статистика: icm memory, icm stats",
    "Language: {}": "Язык: {}",
    "Model: {} · context: {}": "Модель: {} · контекст: {}",
    "No model. Start the LM Studio server, then /model": "Нет модели. Включите сервер LM Studio, затем /model",
    "/help commands · /exit quit": "/help команды · /exit выход",
    "Unknown command /{}. See /help": "Неизвестная команда /{}. Список: /help",
    "thinking...": "думает...",
    " [stopped]": " [остановлено]",
    "context": "контекст",
    "request": "запрос",
    "memory": "память",
    "saved": "сэкономлено",
    "New conversation.": "Новый разговор.",
    "No saved chats.": "Сохранённых разговоров нет.",
    "Nothing to preserve yet.": "Пока нечего сохранять.",
    "Could not summarize, the conversation was not cleared.": "Не удалось составить сводку, разговор не очищен.",
    "New conversation. The model keeps notes about the previous one.":
        "Новый разговор. Модель получит заметки о прошлом.",
    "updating the summary...": "обновляю сводку...",
    "Summary updated (cost about {} tokens).": "Сводка обновлена (потрачено около {} токенов).",
    "Summary not changed.": "Сводка не изменилась.",
    "Summary mode: {}": "Режим сводки: {}",
    "No summary yet. It appears after {} messages, or run /summary update.":
        "Сводки пока нет. Появится после {} сообщений, или выполните /summary update.",
    "Summary mode is on: use /summary update.": "Включён режим сводки: используйте /summary update.",
    "on": "включено",
    "off": "выключено",
    "Auto compression: {}, threshold: {}": "Автосжатие: {}, порог: {}",
    "Nothing to compress: only {} turns or fewer.": "Сжимать нечего: ходов не больше {}.",
    "Context: {} -> {} tokens": "Контекст: {} -> {} токенов",
    "No gain, nothing changed.": "Выигрыша нет, ничего не изменено.",
    "Apply? [y/N] ": "Применить? [y/N] ",
    "Compressed. The saved chat is still complete.": "Сжато. Сохранённый разговор остался полным.",
    "No chat #{}.": "Разговора #{} нет.",
    "Chat #{} deleted.": "Разговор #{} удалён.",
    "Chat #{} opened.": "Открыт разговор #{}.",
    "Error: {}": "Ошибка: {}",
}

HELP = {
    "en": """  /memory [text]    show or search memory
  /remember text    save to memory
  /forget ID        move to the archive
  /models           list models
  /model [number]   switch model
  /context [size]   show or change the context size
  /stats            tokens saved
  /lang ru|en       language
  /summary          show summary and facts
  /summary on|off, update, undo, reset
  /compress [N]     shorten the chat, keep N turns
  /compress auto on|off, threshold N, status
  /chat             saved chats
  /chat N           open a chat
  /chat delete N    delete a chat
  /clear            start a new conversation
  /clear --preserve new one, keeping notes
  /exit             quit (Ctrl+C stops an answer)""",
    "ru": """  /memory [текст]    показать память или найти
  /remember текст    сохранить в память
  /forget ID         убрать в архив
  /models            список моделей
  /model [номер]     сменить модель
  /context [размер]  показать или изменить контекст
  /stats             сколько токенов сэкономлено
  /lang ru|en        язык
  /summary           показать сводку и факты
  /summary on|off, update, undo, reset
  /compress [N]      сжать разговор, оставить N ходов
  /compress auto on|off, threshold N, status
  /chat              сохранённые разговоры
  /chat N            открыть разговор
  /chat delete N     удалить разговор
  /clear             новый разговор
  /clear --preserve  новый, с заметками о прошлом
  /exit              выход (Ctrl+C останавливает ответ)""",
}


def set_language(code: str) -> None:
    global _current
    _current = code if code in LANGUAGES else "en"


def language() -> str:
    return _current


def t(text: str) -> str:
    return RU.get(text, text) if _current == "ru" else text
