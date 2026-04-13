from abc import ABC, abstractmethod
from .models import ParsedDocument, SwiftSample

if __name__ == "__main__":
    from .config import Config


class BaseParser(ABC):
    @abstractmethod
    def parse(self, file_path: str, config: "Config") -> ParsedDocument:
        ...

    @abstractmethod
    def supported_extensions(self) -> list[str]:
        ...


class BaseFormatter(ABC):
    @abstractmethod
    def format(self, document: ParsedDocument, config: "Config") -> list[SwiftSample]:
        ...
