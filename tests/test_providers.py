from icm.config import Settings
from icm.providers.tokenizers.tiktoken import TiktokenTokenizer


def test_truncate_respects_limit():
    tokenizer = TiktokenTokenizer()
    assert tokenizer.count_text(tokenizer.truncate_text("привет мир " * 100, 20)) <= 20


def test_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("ICM_CONTEXT_LIMIT", raising=False)
    env = tmp_path / ".env"
    env.write_text("ICM_CONTEXT_LIMIT=16000\n", encoding="utf-8")
    assert Settings.from_env(str(env)).context_limit == 16000
