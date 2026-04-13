from ..core.models import ParsedDocument
from ..core.config import Config


class QualityFilter:
    def __init__(self, config: Config):
        self.config = config

    def check(self, doc: ParsedDocument) -> tuple[bool, str]:
        text = doc.text
        if not text or not text.strip():
            return False, "empty text"

        if len(text) < self.config.min_text_length:
            return False, f"text too short: {len(text)} < {self.config.min_text_length}"

        if len(text) > self.config.max_text_length:
            return False, f"text too long: {len(text)} > {self.config.max_text_length}"

        alpha_count = sum(c.isalpha() for c in text)
        alpha_ratio = alpha_count / len(text) if text else 0
        if alpha_ratio < self.config.alpha_ratio_threshold:
            return False, f"alpha ratio too low: {alpha_ratio:.2f} < {self.config.alpha_ratio_threshold}"

        words = text.split()
        if words:
            unique_ratio = len(set(words)) / len(words)
            if unique_ratio < 0.3:
                return False, f"low uniqueness: {unique_ratio:.2f}"

        return True, "ok"
