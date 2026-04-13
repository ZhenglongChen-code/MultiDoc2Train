from .base_formatter import BaseFormatter
from ..core.models import ParsedDocument, SwiftSample, SwiftMessage
from ..core.config import Config, OutputMode


class MsSwiftFormatter(BaseFormatter):
    def format(self, document: ParsedDocument, config: Config) -> list[SwiftSample]:
        image_paths = [str(img.path) for img in document.images]

        if config.output_mode == OutputMode.PT:
            return self._format_pt(document, image_paths)
        else:
            return self._format_sft(document, image_paths, config)

    def _format_pt(self, doc: ParsedDocument, image_paths: list[str]) -> list[SwiftSample]:
        content = doc.text
        if image_paths:
            placeholders = " ".join(["<image>"] * len(image_paths))
            content = f"{placeholders}\n{content}"

        return [SwiftSample(
            messages=[SwiftMessage(role="assistant", content=content)],
            images=image_paths,
        )]

    def _format_sft(
        self,
        doc: ParsedDocument,
        image_paths: list[str],
        config: Config,
    ) -> list[SwiftSample]:
        user_content = doc.text
        if image_paths:
            placeholders = " ".join(["<image>"] * len(image_paths))
            user_content = f"{placeholders}\n{user_content}"

        messages: list[SwiftMessage] = []
        if config.system_prompt:
            messages.append(SwiftMessage(role="system", content=config.system_prompt))

        messages.append(SwiftMessage(role="user", content=f"请总结以下内容：\n{user_content}"))
        summary_text = doc.text[:2000] + ("..." if len(doc.text) > 2000 else "")
        messages.append(SwiftMessage(role="assistant", content=summary_text))

        return [SwiftSample(messages=messages, images=image_paths)]
