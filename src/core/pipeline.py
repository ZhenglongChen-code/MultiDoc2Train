import json
from pathlib import Path
from ..parsers.base_parser import get_parser
from ..formatters.ms_swift_formatter import MsSwiftFormatter
from ..quality.filter import QualityFilter
from ..quality.dedup import Deduplicator
from ..core.models import SwiftSample
from ..core.config import Config


class Pipeline:
    def __init__(self, config: Config):
        self.config = config
        self.formatter = MsSwiftFormatter()
        self.quality_filter = QualityFilter(config)
        self.deduplicator = Deduplicator(config)
        self.stats = {"total": 0, "passed": 0, "filtered": 0, "duplicates": 0, "no_parser": 0}

    def process_file(self, file_path: str) -> SwiftSample | None:
        self.stats["total"] += 1
        parser = get_parser(file_path)
        if parser is None:
            self.stats["no_parser"] += 1
            print(f"[SKIP] No parser for: {file_path}")
            return None

        doc = parser.parse(file_path, self.config)

        ok, reason = self.quality_filter.check(doc)
        if not ok:
            self.stats["filtered"] += 1
            print(f"[FILTER] {file_path}: {reason}")
            return None

        if self.deduplicator.is_duplicate(doc):
            self.stats["duplicates"] += 1
            print(f"[DUP] {file_path}")
            return None

        samples = self.formatter.format(doc, self.config)
        self.stats["passed"] += 1
        return samples[0] if samples else None

    def process_batch(self, file_paths: list[str], output_file: str = "output.jsonl") -> Path:
        self.config.setup_image_dir(output_file)
        self.config.ensure_dirs()
        output_path = self.config.output_dir / output_file

        with open(output_path, "w", encoding="utf-8") as f:
            for file_path in file_paths:
                sample = self.process_file(file_path)
                if sample:
                    f.write(sample.model_dump_json(exclude_none=True, ensure_ascii=False) + "\n")

        self._print_stats()
        return output_path

    def scan_directory(self, dir_path: str, output_file: str = "output.jsonl") -> Path:
        extensions = {".pdf", ".html", ".htm", ".md", ".markdown"}
        files = [
            str(p) for p in Path(dir_path).rglob("*")
            if p.is_file() and p.suffix.lower() in extensions
        ]
        return self.process_batch(files, output_file)

    def _print_stats(self):
        print(f"\n{'=' * 40}")
        print(f"Pipeline Stats:")
        print(f"  Total files:     {self.stats['total']}")
        print(f"  Passed:          {self.stats['passed']}")
        print(f"  Filtered:        {self.stats['filtered']}")
        print(f"  Duplicates:      {self.stats['duplicates']}")
        print(f"  No parser:       {self.stats['no_parser']}")
        print(f"  Image dir:       {self.config.image_dir}")
        print(f"{'=' * 40}")
