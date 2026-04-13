from pydantic import BaseModel
from typing import Literal
from pathlib import PurePath


class ParsedImage(BaseModel):
    path: PurePath
    page_idx: int | None = None
    position: tuple[int, int, int, int] | None = None
    caption: str | None = None
    original_order: int = 0


class ParsedDocument(BaseModel):
    source_type: Literal["pdf", "html", "markdown"]
    source_path: str
    text: str
    images: list[ParsedImage] = []
    metadata: dict = {}


class SwiftMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class SwiftSample(BaseModel):
    messages: list[SwiftMessage]
    images: list[str] = []
    videos: list[str] = []
    audios: list[str] = []

    def to_jsonl_line(self) -> str:
        import json
        return self.model_dump_json(exclude_none=True, ensure_ascii=False) + "\n"
