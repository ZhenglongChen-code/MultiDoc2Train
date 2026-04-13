from pathlib import Path
from enum import Enum


class OutputMode(str, Enum):
    PT = "pt"
    SFT = "sft"


class Config:
    def __init__(
        self,
        output_mode: OutputMode = OutputMode.PT,
        min_text_length: int = 100,
        max_text_length: int = 100000,
        alpha_ratio_threshold: float = 0.3,
        dedup_threshold: float = 0.8,
        image_extract: bool = True,
        image_dir: str | Path | None = None,
        output_dir: str = "./data/output",
        system_prompt: str = "",
    ):
        self.output_mode = output_mode
        self.min_text_length = min_text_length
        self.max_text_length = max_text_length
        self.alpha_ratio_threshold = alpha_ratio_threshold
        self.dedup_threshold = dedup_threshold
        self.image_extract = image_extract
        self.output_dir = Path(output_dir)
        self.image_dir = Path(image_dir) if image_dir else self.output_dir / "images"
        self.system_prompt = system_prompt

    def setup_image_dir(self, output_file_name: str):
        import re
        stem = re.sub(r"\.jsonl?$", "", output_file_name)
        self.image_dir = self.output_dir / f"{stem}_images"

    def ensure_dirs(self):
        self.output_dir.mkdir(parents=True, exist_ok=True)
        if self.image_extract:
            self.image_dir.mkdir(parents=True, exist_ok=True)
