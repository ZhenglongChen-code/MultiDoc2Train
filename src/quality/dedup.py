from datasketch import MinHash
from ..core.models import ParsedDocument
from ..core.config import Config


class Deduplicator:
    def __init__(self, config: Config):
        self.config = config
        self.seen_hashes: set[tuple] = set()

    def is_duplicate(self, doc: ParsedDocument) -> bool:
        m = MinHash(num_perm=128)
        for word in doc.text.split()[:10000]:
            m.update(word.encode("utf-8"))
        hash_val = tuple(m.digest())

        if hash_val in self.seen_hashes:
            return True

        self.seen_hashes.add(hash_val)
        return False

    def reset(self):
        self.seen_hashes.clear()
