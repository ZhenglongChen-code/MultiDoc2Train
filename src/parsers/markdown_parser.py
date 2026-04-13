import re
import shutil
from pathlib import Path
import markdown as md_lib
from bs4 import BeautifulSoup
from .base_parser import register_parser
from ..core.base import BaseParser
from ..core.models import ParsedDocument, ParsedImage
from ..core.config import Config


@register_parser
class MarkdownParser(BaseParser):
    def supported_extensions(self) -> list[str]:
        return [".md", ".markdown"]

    def parse(self, file_path: str, config: Config) -> ParsedDocument:
        with open(file_path, "r", encoding="utf-8") as f:
            md_content = f.read()

        html = md_lib.markdown(md_content, extensions=["extra"])
        soup = BeautifulSoup(html, "lxml")
        text = soup.get_text(separator="\n", strip=True)

        images: list[ParsedImage] = []
        if config.image_extract:
            images = self._extract_images(md_content, file_path, config)

        if images:
            text = self._inject_image_placeholders(md_content, text, images)

        return ParsedDocument(
            source_type="markdown",
            source_path=file_path,
            text=text,
            images=images,
            metadata={"image_count": len(images)},
        )

    def _extract_images(self, md_content: str, file_path: str, config: Config) -> list[ParsedImage]:
        images: list[ParsedImage] = []
        img_pattern = r'!\[([^\]]*)\]\(([^)]+)\)'
        matches = re.findall(img_pattern, md_content)
        counter = 0

        for idx, (alt, img_rel_path) in enumerate(matches):
            full_path = Path(file_path).parent / img_rel_path
            if full_path.exists() and full_path.is_file():
                counter += 1
                ext = full_path.suffix.lstrip(".") or "png"
                dest_name = f"{counter}.{ext}"
                dest = config.image_dir / dest_name
                shutil.copy2(full_path, dest)

                rel_path = dest.relative_to(config.output_dir)
                images.append(ParsedImage(
                    path=rel_path,
                    caption=alt or None,
                    original_order=counter,
                ))

        return images

    @staticmethod
    def _inject_image_placeholders(raw_md: str, clean_text: str, images: list[ParsedImage]) -> str:
        alt_texts = {img.caption for img in images if img.caption}
        if not alt_texts:
            prefix = " ".join(["<image>"] * len(images))
            return f"{prefix}\n\n{clean_text}"

        lines = clean_text.split("\n")
        result: list[str] = []
        used = set()

        for line in lines:
            result.append(line)
            for img in images:
                if img.caption and img.caption in line and id(img) not in used:
                    result.append("<image>")
                    used.add(id(img))

        unused_count = len(images) - len(used)
        if unused_count > 0:
            result.insert(0, " ".join(["<image>"] * unused_count))

        return "\n".join(result)
