import fitz
from pathlib import Path
from .base_parser import register_parser
from ..core.base import BaseParser
from ..core.models import ParsedDocument, ParsedImage
from ..core.config import Config


@register_parser
class PdfParser(BaseParser):
    def supported_extensions(self) -> list[str]:
        return [".pdf"]

    def parse(self, file_path: str, config: Config) -> ParsedDocument:
        doc = fitz.open(file_path)
        page_texts: list[str] = []
        all_images: list[ParsedImage] = []
        img_counter = 0
        total_pages = len(doc)

        for page_idx in range(total_pages):
            page = doc[page_idx]
            page_text = page.get_text("text")
            if page_text.strip():
                page_texts.append(page_text.strip())

            if config.image_extract:
                page_images = page.get_images(full=True)
                for img_info in page_images:
                    xref = img_info[0]
                    try:
                        base_image = doc.extract_image(xref)
                        if base_image and base_image.get("image"):
                            img_bytes = base_image["image"]
                            img_ext = base_image.get("ext", "png")
                            img_counter += 1
                            img_filename = f"{img_counter}.{img_ext}"
                            img_path = config.image_dir / img_filename
                            img_path.write_bytes(img_bytes)

                            rel_path = img_path.relative_to(config.output_dir)
                            all_images.append(ParsedImage(
                                path=rel_path,
                                page_idx=page_idx,
                                original_order=img_counter,
                            ))
                    except Exception as e:
                        print(f"[WARN] Failed to extract image xref={xref} on page {page_idx}: {e}")
                        continue

        doc.close()

        full_text = self._build_text_with_images(page_texts, all_images, total_pages)

        if all_images:
            print(f"[INFO] Extracted {len(all_images)} images from {Path(file_path).name} -> {config.image_dir}")

        return ParsedDocument(
            source_type="pdf",
            source_path=file_path,
            text=full_text,
            images=all_images,
            metadata={"total_pages": total_pages, "image_count": len(all_images)},
        )

    def _build_text_with_images(
        self,
        page_texts: list[str],
        images: list[ParsedImage],
        total_pages: int,
    ) -> str:
        if not images:
            return "\n\n".join(page_texts)

        images_by_page: dict[int, list[ParsedImage]] = {}
        for img in images:
            pg = img.page_idx if img.page_idx is not None else 0
            images_by_page.setdefault(pg, []).append(img)

        parts: list[str] = []
        for page_idx in range(total_pages):
            page_imgs = images_by_page.get(page_idx, [])
            if page_imgs:
                parts.append(" ".join(["<image>"] * len(page_imgs)))
            if page_idx < len(page_texts):
                parts.append(page_texts[page_idx])

        return "\n\n".join(parts)
