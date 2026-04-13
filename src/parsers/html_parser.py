import re
import trafilatura
from pathlib import Path
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
from .base_parser import register_parser
from ..core.base import BaseParser
from ..core.models import ParsedDocument, ParsedImage
from ..core.config import Config


@register_parser
class HtmlParser(BaseParser):
    def supported_extensions(self) -> list[str]:
        return [".html", ".htm", ".xhtml"]

    def parse(self, file_path: str, config: Config) -> ParsedDocument:
        with open(file_path, "r", encoding="utf-8") as f:
            html_content = f.read()

        soup = BeautifulSoup(html_content, "lxml")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        extracted = trafilatura.extract(html_content)
        main_text = extracted if extracted else soup.get_text(separator="\n", strip=True)

        images: list[ParsedImage] = []
        if config.image_extract:
            images = self._extract_images(soup, file_path, config)

        return ParsedDocument(
            source_type="html",
            source_path=file_path,
            text=main_text,
            images=images,
            metadata={"image_count": len(images)},
        )

    def _extract_images(self, soup, file_path: str, config: Config) -> list[ParsedImage]:
        images: list[ParsedImage] = []
        img_tags = soup.find_all("img")
        base_url = self._detect_base_url(soup, file_path)
        counter = 0

        for idx, img_tag in enumerate(img_tags[:50]):
            src = img_tag.get("src") or img_tag.get("data-src")
            if not src:
                continue

            full_url = urljoin(base_url, src) if self._is_url(src) else src
            caption = img_tag.get("alt") or img_tag.get("title")

            try:
                if full_url.startswith(("http://", "https://")):
                    resp = requests.get(full_url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
                    if resp.status_code == 200 and len(resp.content) > 1000:
                        ext = self._get_ext_from_url(full_url, resp)
                        counter += 1
                        img_filename = f"{counter}.{ext}"
                        img_path = config.image_dir / img_filename
                        img_path.write_bytes(resp.content)

                        rel_path = img_path.relative_to(config.output_dir)
                        images.append(ParsedImage(
                            path=rel_path,
                            caption=caption or None,
                            original_order=counter,
                        ))
            except Exception as e:
                print(f"[WARN] Failed to download image from {full_url}: {e}")
                continue

        return images

    def _detect_base_url(self, soup, file_path: str) -> str:
        base_tag = soup.find("base")
        if base_tag and base_tag.get("href"):
            return base_tag["href"]
        return f"file://{Path(file_path).resolve()}"

    @staticmethod
    def _is_url(s: str) -> bool:
        return s.startswith(("http://", "https://", "//"))

    @staticmethod
    def _get_ext_from_url(url: str, response=None) -> str:
        path = urlparse(url).path.lower()
        if ".png" in path:
            return "png"
        if any(x in path for x in [".jpg", ".jpeg"]):
            return "jpg"
        if ".webp" in path:
            return "webp"
        ct = response.headers.get("Content-Type", "") if response else ""
        if "png" in ct:
            return "png"
        if any(x in ct for x in ["jpeg", "jpg"]):
            return "jpg"
        return "png"
