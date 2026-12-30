from enum import StrEnum


class MemoryType(StrEnum):
    FACT = "fact"            # stable statements: "the database is PostgreSQL"
    EVENT = "event"          # something that happened: "release shipped on Friday"
    KNOWLEDGE = "knowledge"  # explanations and how things work
    SKILL = "skill"          # how to do something: steps, commands
    TASK = "task"            # current work that still has to be done

    @classmethod
    def parse(cls, value: str) -> "MemoryType":
        try:
            return cls(str(value).strip().lower())
        except ValueError:
            allowed = ", ".join(cls)
            raise ValueError(f"Unknown memory type '{value}'. Allowed: {allowed}") from None
