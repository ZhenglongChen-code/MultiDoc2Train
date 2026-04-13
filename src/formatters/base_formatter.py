from abc import ABC, abstractmethod
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ..core.models import ParsedDocument, SwiftSample
from ..core.config import Config


class BaseFormatter(ABC):
    @abstractmethod
    def format(self, document: ParsedDocument, config: Config) -> list[SwiftSample]:
        ...
