from icm.engines.compression import Compressor, strip_noise
from icm.providers.tokenizers.tiktoken import TiktokenTokenizer


def test_old_think_and_duplicate_code_are_removed():
    code = "```py\n" + "print(1)\n" * 40 + "```"
    out = strip_noise([
        {"role": "assistant", "content": "<think>" + "hmm " * 50 + "</think>" + code},
        {"role": "user", "content": code}])
    assert "think" not in out[0]["content"] and "omitted" in out[0]["content"]
    assert out[1]["content"] == code


def test_llm_failure_falls_back_to_extractive():
    class Broken:
        def generate(self, *a, **k):
            raise RuntimeError("down")

    compressor = Compressor(TiktokenTokenizer(), "llm", Broken())
    assert "SQLite" in compressor.summarize(
        [{"role": "user", "content": "Используем SQLite."}], 200)
