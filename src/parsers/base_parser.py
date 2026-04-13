import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ..core.base import BaseParser
from ..core.models import ParsedDocument

_parser_registry: dict[str, type[BaseParser]] = {}


def register_parser(cls: type[BaseParser]) -> type[BaseParser]:
    for ext in cls().supported_extensions():
        _parser_registry[ext.lower()] = cls
        _parser_registry[ext.lower().lstrip(".")] = cls
    return cls


def get_parser(file_path: str) -> BaseParser | None:
    ext = Path(file_path).suffix.lower()
    parser_cls = _parser_registry.get(ext)
    if parser_cls is None:
        ext_no_dot = ext.lstrip(".")
        parser_cls = _parser_registry.get(ext_no_dot)
    return parser_cls() if parser_cls else None


def get_registered_parsers() -> dict[str, type[BaseParser]]:
    return dict(_parser_registry)
