from ..base import TokenizerBase


class TiktokenTokenizer(TokenizerBase):
    """Estimate only: a local model's own tokenizer may differ."""

    def __init__(self, encoding: str = "o200k_base"):
        try:
            import tiktoken

            self.encoder = tiktoken.get_encoding(encoding)
        except Exception:  # not installed, or no network for the first download
            self.encoder = None

    def count_text(self, text: str) -> int:
        if not text:
            return 0
        if self.encoder is not None:
            return len(self.encoder.encode(text, disallowed_special=()))
        # Bytes, not characters: Cyrillic is much denser in tokens than Latin.
        return (len(text.encode("utf-8")) + 2) // 3

    def truncate_text(self, text: str, max_tokens: int) -> str:
        if max_tokens <= 0:
            return ""
        if self.count_text(text) <= max_tokens:
            return text
        low, high = 0, len(text)
        while low < high:
            mid = (low + high + 1) // 2
            if self.count_text(text[:mid]) <= max_tokens:
                low = mid
            else:
                high = mid - 1
        return text[:low]
