# MultiDoc2Train 全面重构实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 Demo 级别的多文档转换工具重构为生产级 Pipeline 架构，支持 PDF 图片提取、完整文本解析，输出 MS-Swift 多模态标准格式（PT + SFT）。

**Architecture:** 三层 Pipeline 架构 — Parsers（文档解析）→ Quality（质量控制）→ Formatters（MS-Swift 格式化），通过 Pipeline 编排器串联，每种文档类型独立 Parser，支持插件式扩展。

**Tech Stack:** Python 3.13, PyMuPDF (fitz) PDF引擎, trafilatura/BS4 HTML解析, Pydantic 数据模型, uv 包管理

---

## 文件结构总览

| 文件 | 操作 | 职责 |
|------|------|------|
| `src/core/__init__.py` | 新建 | 包导出 |
| `src/core/config.py` | 新建 | 全局配置（输出模式/质量阈值/路径） |
| `src/core/models.py` | 新建 | Pydantic 数据模型（ParsedDocument, SwiftSample 等） |
| `src/core/base.py` | 新建 | BaseParser / BaseFormatter 抽象基类 |
| `src/core/pipeline.py` | 新建 | Pipeline 编排器 |
| `src/parsers/__init__.py` | 新建 | Parser 注册表 |
| `src/parsers/base_parser.py` | 新建 | Parser 接口 + 工厂方法 |
| `src/parsers/pdf_parser.py` | 新建 | PyMuPDF PDF 解析（文本+图片+表格） |
| `src/parsers/html_parser.py` | 新建 | HTML 解析（正文+图片） |
| `src/parsers/markdown_parser.py` | 新建 | Markdown 解析 |
| `src/formatters/__init__.py` | 新建 | Formatter 导出 |
| `src/formatters/base_formatter.py` | 新建 | Formatter 抽象基类 |
| `src/formatters/ms_swift_formatter.py` | 新建 | MS-Swift 标准格式化（PT/SFT/多模态） |
| `src/quality/__init__.py` | 新建 | 质量控制导出 |
| `src/quality/filter.py` | 新建 | 质量过滤器 |
| `src/quality/dedup.py` | 新建 | MinHash 去重器 |
| `src/main.py` | 重写 | CLI 入口，使用新 Pipeline |
| `src/data_processor.py` | 删除 | 旧代码，被新架构替代 |
| `pyproject.toml` | 保留 | 已有依赖足够 |

---

### Task 1: 核心数据模型与配置

**Files:**
- Create: `src/core/__init__.py`
- Create: `src/core/config.py`
- Create: `src/core/models.py`

- [ ] **Step 1: 创建 core 包初始化**

```python
# src/core/__init__.py
from .config import Config
from .models import ParsedDocument, ParsedImage, SwiftSample, SwiftMessage

__all__ = ["Config", "ParsedDocument", "ParsedImage", "SwiftSample", "SwiftMessage"]
```

- [ ] **Step 2: 实现配置模块**

```python
# src/core/config.py
from pathlib import Path
from enum import Enum


class OutputMode(str, Enum):
    PT = "pt"
    SFT = "sft"


class Config:
    def __init__(
        self,
        output_mode: OutputMode = OutputMode.PT,
        min_text_length: int = 100,
        max_text_length: int = 100000,
        alpha_ratio_threshold: float = 0.3,
        dedup_threshold: float = 0.8,
        image_extract: bool = True,
        image_dir: str = "./data/images",
        output_dir: str = "./data/output",
        system_prompt: str = "",
    ):
        self.output_mode = output_mode
        self.min_text_length = min_text_length
        self.max_text_length = max_text_length
        self.alpha_ratio_threshold = alpha_ratio_threshold
        self.dedup_threshold = dedup_threshold
        self.image_extract = image_extract
        self.image_dir = Path(image_dir)
        self.output_dir = Path(output_dir)
        self.system_prompt = system_prompt

    def ensure_dirs(self):
        self.image_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
```

- [ ] **Step 3: 实现 Pydantic 数据模型**

```python
# src/core/models.py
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
        return self.model_dump_json(exclude_none=True, exclude={"messages": {"__all__": {"role", "content"}}}) + "\n"
```

- [ ] **Step 4: 验证模型能正确序列化**

Run: `uv run python -c "from src.core.models import *; print(SwiftMessage(role='assistant', content='test').model_dump_json())"`
Expected: 输出合法 JSON 字符串

---

### Task 2: 抽象基类定义

**Files:**
- Create: `src/core/base.py`
- Create: `src/formatters/base_formatter.py`
- Create: `src/parsers/base_parser.py`

- [ ] **Step 1: 定义 BaseParser 抽象基类**

```python
# src/core/base.py
from abc import ABC, abstractmethod
from .models import ParsedDocument, SwiftSample


class BaseParser(ABC):
    @abstractmethod
    def parse(self, file_path: str, config: "Config") -> ParsedDocument:
        ...

    @abstractmethod
    def supported_extensions(self) -> list[str]:
        ...


class BaseFormatter(ABC):
    @abstractmethod
    def format(self, document: ParsedDocument, config: "Config") -> SwiftSample:
        ...
```

- [ ] **Step 2: 定义 Parser 注册工厂**

```python
# src/parsers/base_parser.py
from ..core.base import BaseParser
from ..core.models import ParsedDocument, Config

_parser_registry: dict[str, type[BaseParser]] = {}


def register_parser(cls: type[BaseParser]) -> type[BaseParser]:
    for ext in cls().supported_extensions():
        _parser_registry[ext] = cls
    return cls


def get_parser(file_path: str) -> BaseParser | None:
    from pathlib import Path
    ext = Path(file_path).suffix.lower()
    parser_cls = _parser_registry.get(ext)
    if parser_cls is None:
        ext_no_dot = ext.lstrip(".")
        parser_cls = _parser_registry.get(ext_no_dot)
    return parser_cls() if parser_cls else None
```

- [ ] **Step 3: 定义 Formatter 基类**

```python
# src/formatters/base_formatter.py
from abc import ABC, abstractmethod
from ..core.models import ParsedDocument, SwiftSample, Config


class BaseFormatter(ABC):
    @abstractmethod
    def format(self, document: ParsedDocument, config: Config) -> list[SwiftSample]:
        ...
```

- [ ] **Step 4: 验证基类可导入**

Run: `uv run python -c "from src.core.base import BaseParser, BaseFormatter; from src.parsers.base_parser import register_parser, get_parser; print('OK')"`
Expected: 无报错

---

### Task 3: PDF 解析器（PyMuPDF + 图片提取）

**Files:**
- Create: `src/parsers/pdf_parser.py`
- Create: `src/parsers/__init__.py`

- [ ] **Step 1: 实现 PDF Parser 核心逻辑**

```python
# src/parsers/pdf_parser.py
import fitz
from pathlib import Path
from .base_parser import register_parser
from ..core.base import BaseParser
from ..core.models import ParsedDocument, ParsedImage, Config


@register_parser
class PdfParser(BaseParser):
    def supported_extensions(self) -> list[str]:
        return [".pdf"]

    def parse(self, file_path: str, config: Config) -> ParsedDocument:
        doc = fitz.open(file_path)
        all_text_parts: list[tuple[int, str, float]] = []
        all_images: list[ParsedImage] = []
        img_counter = 0

        for page_idx, page in enumerate(doc):
            text_blocks = page.get_text("dict")["blocks"]
            page_images = page.get_images(full=True)

            sorted_blocks = sorted(
                text_blocks,
                key=lambda b: b.get("bbox", (0, 0))[1]
            )

            for block in sorted_blocks:
                if block["type"] == 0:
                    block_text = "".join(
                        line["text"] for line in block.get("lines", [])
                    )
                    if block_text.strip():
                        y_pos = block["bbox"][1]
                        all_text_parts.append((page_idx, block_text, y_pos))

                elif block["type"] == 1:
                    pass

            for img_info in page_images:
                if not config.image_extract:
                    continue
                xref = img_info[0]
                try:
                    base_image = doc.extract_image(xref)
                    if base_image and base_image["image"]:
                        img_bytes = base_image["image"]
                        img_ext = base_image["ext"]
                        img_filename = f"{Path(file_path).stem}_p{page_idx}_{img_counter}.{img_ext}"
                        img_path = config.image_dir / img_filename
                        img_path.write_bytes(img_bytes)

                        rel_path = img_path.relative_to(Path.cwd())
                        parsed_img = ParsedImage(
                            path=rel_path,
                            page_idx=page_idx,
                            position=(0, 0, 0, 0),
                            original_order=img_counter,
                        )
                        all_images.append(parsed_img)
                        img_counter += 1
                except Exception:
                    continue

        doc.close()

        full_text = "\n".join(text for _, text, _ in all_text_parts)

        if all_images and all_text_parts:
            full_text = self._insert_image_placeholders(all_text_parts, all_images)

        metadata = {
            "total_pages": page_idx + 1 if 'page_idx' in dir() else 0,
            "image_count": len(all_images),
        }

        return ParsedDocument(
            source_type="pdf",
            source_path=file_path,
            text=full_text,
            images=all_images,
            metadata=metadata,
        )

    def _insert_image_placeholders(
        self,
        text_parts: list[tuple[int, str, float]],
        images: list[ParsedImage],
    ) -> str:
        result_lines: list[str] = []
        img_idx = 0
        current_page = -1

        for page_idx, text, y_pos in text_parts:
            if page_idx != current_page:
                if current_page >= 0:
                    while img_idx < len(images) and images[img_idx].page_idx == current_page:
                        result_lines.append("<image>")
                        img_idx += 1
                current_page = page_idx

            while img_idx < len(images) and images[img_idx].page_idx == page_idx:
                result_lines.append("<image>")
                img_idx += 1

            result_lines.append(text)

        while img_idx < len(images):
            result_lines.append("<image>")
            img_idx += 1

        return "\n".join(result_lines)
```

- [ ] **Step 2: 创建 parsers 包导出**

```python
# src/parsers/__init__.py
from .base_parser import get_parser, register_parser
from .pdf_parser import PdfParser

__all__ = ["get_parser", "register_parser", "PdfParser"]
```

- [ ] **Step 3: 用现有测试 PDF 验证解析**

Run: `uv run python -c "
from src.parsers import PdfParser
from src.core.config import Config
c = Config()
p = PdfParser()
doc = p.parse('./data/pdf/llava_paper.pdf', c)
print(f'Text length: {len(doc.text)}')
print(f'Images: {len(doc.images)}')
print(f'First 200 chars: {doc.text[:200]}')
"`
Expected: 输出文本长度 > 5000，图片数量 >= 0，前200字符为论文内容

---

### Task 4: HTML 解析器

**Files:**
- Create: `src/parsers/html_parser.py`

- [ ] **Step 1: 实现 HTML Parser**

```python
# src/parsers/html_parser.py
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse
import requests
from .base_parser import register_parser
from ..core.base import BaseParser
from ..core.models import ParsedDocument, ParsedImage, Config


@register_parser
class HtmlParser(BaseParser):
    def supported_extensions(self) -> list[str]:
        return [".html", ".htm", ".xhtml"]

    def parse(self, file_path: str, config: Config) -> ParsedDocument:
        with open(file_path, "r", encoding="utf-8") as f:
            html_content = f.read()

        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html_content, "lxml")

        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        extracted = trafilatura.extract(html_content)
        main_text = extracted if extracted else soup.get_text(separator="\n", strip=True)

        images: list[ParsedImage] = []
        if config.image_extract:
            img_tags = soup.find_all("img")
            img_counter = 0
            base_url = self._detect_base_url(soup, file_path)

            for img_tag in img_tags[:50]:
                src = img_tag.get("src") or img_tag.get("data-src")
                if not src:
                    continue

                full_url = urljoin(base_url, src) if self._is_url(src) else src
                caption = img_tag.get("alt") or img_tag.get("title")

                try:
                    if full_url.startswith(("http://", "https://")):
                        resp = requests.get(full_url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
                        if resp.status_code == 200:
                            ext = self._get_ext_from_url(full_url, resp)
                            img_filename = f"html_{Path(file_path).stem}_{img_counter}.{ext}"
                            img_path = config.image_dir / img_filename
                            img_path.write_bytes(resp.content)

                            rel_path = img_path.relative_to(Path.cwd())
                            images.append(ParsedImage(
                                path=rel_path,
                                caption=caption,
                                original_order=img_counter,
                            ))
                            img_counter += 1
                except Exception:
                    continue

        return ParsedDocument(
            source_type="html",
            source_path=file_path,
            text=main_text,
            images=images,
            metadata={"image_count": len(images)},
        )

    def _detect_base_url(self, soup, file_path: str) -> str:
        base_tag = soup.find("base")
        if base_tag and base_tag.get("href"):
            return base_tag["href"]
        return f"file://{Path(file_path).resolve()}"

    def _is_url(self, s: str) -> bool:
        return s.startswith(("http://", "https://", "//"))

    def _get_ext_from_url(self, url: str, response=None) -> str:
        parsed = urlparse(url)
        path = parsed.path.lower()
        if ".png" in path:
            return "png"
        if ".jpg" in path or ".jpeg" in path:
            return "jpg"
        if ".gif" in path:
            return "gif"
        if ".webp" in path:
            return "webp"
        ct = response.headers.get("Content-Type", "") if response else ""
        if "png" in ct:
            return "png"
        if "jpeg" in ct or "jpg" in ct:
            return "jpg"
        return "png"

import trafilatura
```

- [ ] **Step 2: 验证 HTML 解析**

Run: `uv run python -c "
from src.parsers.html_parser import HtmlParser
from src.core.config import Config
import glob
html_files = glob.glob('./data/html/*.html')
if html_files:
    p = HtmlParser()
    doc = p.parse(html_files[0], Config())
    print(f'Text length: {len(doc.text)}')
else:
    print('No HTML files found')
"`
Expected: 正常解析或提示无文件

---

### Task 5: Markdown 解析器

**Files:**
- Create: `src/parsers/markdown_parser.py`

- [ ] **Step 1: 实现 Markdown Parser**

```python
# src/parsers/markdown_parser.py
import re
from pathlib import Path
import markdown as md_lib
from bs4 import BeautifulSoup
from .base_parser import register_parser
from ..core.base import BaseParser
from ..core.models import ParsedDocument, ParsedImage, Config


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
            img_pattern = r'!\[([^\]]*)\]\(([^)]+)\)'
            matches = re.findall(img_pattern, md_content)
            for idx, (alt, img_path) in enumerate(matches):
                full_path = Path(file_path).parent / img_path
                if full_path.exists():
                    dest_name = f"md_{Path(file_path).stem}_{idx}{full_path.suffix}"
                    dest = config.image_dir / dest_name
                    import shutil
                    shutil.copy2(full_path, dest)

                    rel_path = dest.relative_to(Path.cwd())
                    images.append(ParsedImage(
                        path=rel_path,
                        caption=alt or None,
                        original_order=idx,
                    ))

        if images:
            text = self._inject_placeholders(md_content, text, images)

        return ParsedDocument(
            source_type="markdown",
            source_path=file_path,
            text=text,
            images=images,
            metadata={"image_count": len(images)},
        )

    def _inject_placeholders(self, raw_md: str, clean_text: str, images: list) -> str:
        lines = clean_text.split("\n")
        result = []
        img_iter = iter(images)
        next_img = next(img_iter, None)

        for line in lines:
            if next_img and next_img.caption and next_img.caption in line:
                result.append(f"<image>\n{line}")
                next_img = next(img_iter, None)
            else:
                result.append(line)

        while next_img:
            result.append("<image>")
            next_img = next(img_iter, None)

        return "\n".join(result)
```

- [ ] **Step 2: 用测试 MD 文件验证**

Run: `uv run python -c "
from src.parsers.markdown_parser import MarkdownParser
from src.core.config import Config
p = MarkdownParser()
doc = p.parse('./data/markdown/multimodal_research.md', Config())
print(f'Text length: {len(doc.text)}')
print(f'Images: {len(doc.images)}')
print(doc.text[:300])
"`
Expected: 文本长度 > 200，内容包含中文研究报告文字

---

### Task 6: 质量控制模块

**Files:**
- Create: `src/quality/__init__.py`
- Create: `src/quality/filter.py`
- Create: `src/quality/dedup.py`

- [ ] **Step 1: 实现质量过滤器**

```python
# src/quality/filter.py
from ..core.models import ParsedDocument
from ..core.config import Config


class QualityFilter:
    def __init__(self, config: Config):
        self.config = config

    def check(self, doc: ParsedDocument) -> tuple[bool, str]:
        text = doc.text
        if not text or not text.strip():
            return False, "empty text"

        if len(text) < self.config.min_text_length:
            return False, f"text too short: {len(text)} < {self.config.min_text_length}"

        if len(text) > self.config.max_text_length:
            return False, f"text too long: {len(text)} > {self.config.max_text_length}"

        alpha_count = sum(c.isalpha() for c in text)
        alpha_ratio = alpha_count / len(text) if text else 0
        if alpha_ratio < self.config.alpha_ratio_threshold:
            return False, f"alpha ratio too low: {alpha_ratio:.2f} < {self.config.alpha_ratio_threshold}"

        words = text.split()
        if words:
            unique_ratio = len(set(words)) / len(words)
            if unique_ratio < 0.3:
                return False, f"low uniqueness: {unique_ratio:.2f}"

        return True, "ok"
```

- [ ] **Step 2: 实现去重器**

```python
# src/quality/dedup.py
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
```

- [ ] **Step 3: 创建 quality 包导出并验证**

```python
# src/quality/__init__.py
from .filter import QualityFilter
from .dedup import Deduplicator

__all__ = ["QualityFilter", "Deduplicator"]
```

Run: `uv run python -c "
from src.quality import QualityFilter, Deduplicator
from src.core.config import Config
from src.core.models import ParsedDocument
c = Config()
qf = QualityFilter(c)
dd = Deduplicator(c)
doc = ParsedDocument(source_type='markdown', source_path='test.md', text='Hello world! ' * 200)
ok, reason = qf.check(doc)
print(f'Quality: {ok} ({reason})')
dup = dd.is_duplicate(doc)
dup2 = dd.is_duplicate(doc)
print(f'Dup1: {dup}, Dup2: {dup2}')  # Dup1=False, Dup2=True
"`
Expected: Quality ok, 第一次不重复，第二次重复

---

### Task 7: MS-Swift 格式化器

**Files:**
- Create: `src/formatters/__init__.py`
- Create: `src/formatters/ms_swift_formatter.py`

- [ ] **Step 1: 实现 MS-Swift Formatter**

```python
# src/formatters/ms_swift_formatter.py
from .base_formatter import BaseFormatter
from ..core.models import ParsedDocument, SwiftSample, SwiftMessage, Config
from ..core.config import OutputMode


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

        messages = []
        if config.system_prompt:
            messages.append(SwiftMessage(role="system", content=config.system_prompt))

        messages.append(SwiftMessage(role="user", content=f"请总结以下内容：\n{user_content}"))
        messages.append(SwiftMessage(role="assistant", content=doc.text[:2000] + "..."))

        return [SwiftSample(messages=messages, images=image_paths)]
```

- [ ] **Step 2: 创建 formatters 包导出**

```python
# src/formatters/__init__.py
from .ms_swift_formatter import MsSwiftFormatter

__all__ = ["MsSwiftFormatter"]
```

- [ ] **Step 3: 验证 PT 和 SFT 两种模式输出**

Run: `uv run python -c "
from src.formatters import MsSwiftFormatter
from src.core.models import ParsedDocument
from src.core.config import Config, OutputMode
from src.quality.filter import QualityFilter
from src.quality.dedup import Deduplicator

doc = ParsedDocument(source_type='markdown', source_path='test.md',
                     text='这是一段测试文本。' * 50,
                     images=[])

fmt = MsSwiftFormatter()

pt_config = Config(output_mode=OutputMode.PT)
pt_result = fmt.format(doc, pt_config)
print('PT mode:', pt_result[0].model_dump_json(indent=2)[:300])

sft_config = Config(output_mode=OutputMode.SFT, system_prompt='你是助手')
sft_result = fmt.format(doc, sft_config)
print('SFT mode:', sft_result[0].model_dump_json(indent=2)[:400])  
"`
Expected: PT 模式只有 assistant role；SFT 模式有 system → user → assistant 多轮

---

### Task 8: Pipeline 编排器

**Files:**
- Create: `src/core/pipeline.py`

- [ ] **Step 1: 实现 Pipeline 编排器**

```python
# src/core/pipeline.py
import json
from pathlib import Path
from typing import Iterator
from ..parsers.base_parser import get_parser
from ..formatters.ms_swift_formatter import MsSwiftFormatter
from ..quality.filter import QualityFilter
from ..quality.dedup import Deduplicator
from ..core.models import ParsedDocument, SwiftSample, Config


class Pipeline:
    def __init__(self, config: Config):
        self.config = config
        self.formatter = MsSwiftFormatter()
        self.quality_filter = QualityFilter(config)
        self.deduplicator = Deduplicator(config)
        self.stats = {"total": 0, "passed": 0, "filtered": 0, "duplicates": 0}

    def process_file(self, file_path: str) -> SwiftSample | None:
        self.stats["total"] += 1
        parser = get_parser(file_path)
        if parser is None:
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
        print(f"\n{'='*40}")
        print(f"Pipeline Stats:")
        print(f"  Total files:     {self.stats['total']}")
        print(f"  Passed:          {self.stats['passed']}")
        print(f"  Filtered:        {self.stats['filtered']}")
        print(f"  Duplicates:      {self.stats['duplicates']}")
        print(f"{'='*40}")
```

- [ ] **Step 2: 验证 Pipeline 能跑通完整流程**

Run: `uv run python -c "
from src.core.pipeline import Pipeline
from src.core.config import Config, OutputMode
pipe = Pipeline(Config(output_mode=OutputMode.PT))
result = pipe.process_batch(['./data/markdown/multimodal_research.md'], 'test_output.jsonl')
print(f'Output: {result}')
import json
with open(result) as f:
    data = json.loads(f.readline())
    print(json.dumps(data, indent=2, ensure_ascii=False)[:500]) 
"`
Expected: 输出文件包含 MS-Swift 格式的 JSONL，messages 中有 assistant role

---

### Task 9: 重写 CLI 入口 main.py

**Files:**
- Rewrite: `src/main.py`
- Delete: `src/data_processor.py`

- [ ] **Step 1: 重写 main.py 为新的 CLI 入口**

```python
# src/main.py
import argparse
from pathlib import Path
from src.core.config import Config, OutputMode
from src.core.pipeline import Pipeline


def main():
    parser = argparse.ArgumentParser(description="MultiDoc2Train - 多文档转MS-Swift训练数据")
    parser.add_argument("--input", "-i", type=str, default="./data",
                       help="输入文件或目录路径")
    parser.add_argument("--output", "-o", type=str, default="ms_swift_data.jsonl",
                       help="输出JSONL文件名")
    parser.add_argument("--mode", "-m", choices=["pt", "sft"], default="pt",
                       help="输出模式: pt=预训练, sft=监督微调")
    parser.add_argument("--system-prompt", "-s", type=str, default="",
                       help="SFT模式的系统提示词")
    parser.add_argument("--no-images", action="store_true",
                       help="禁用图片提取")
    parser.add_argument("--min-length", type=int, default=100,
                       help="最小文本长度")
    args = parser.parse_args()

    config = Config(
        output_mode=OutputMode(args.mode),
        system_prompt=args.system_prompt,
        image_extract=not args.no_images,
        min_text_length=args.min_length,
    )

    pipe = Pipeline(config)
    input_path = Path(args.input)

    if input_path.is_file():
        result = pipe.process_batch([str(input_path)], args.output)
    elif input_path.is_dir():
        result = pipe.scan_directory(str(input_path), args.output)
    else:
        print(f"Error: {input_path} does not exist")
        return

    print(f"\nDone! Output saved to: {result}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 删除旧的 data_processor.py**

Run: `rm ./src/data_processor.py`

- [ ] **Step 3: 端到端测试 — 用 data 目录下的所有文件**

Run: `uv run python src/main.py --mode pt --input ./data -o test_full.jsonl`
Expected: Pipeline 处理 PDF + MD 文件，输出 MS-Swift 格式 JSONL 到 `./data/output/test_full.jsonl`

- [ ] **Step 4: 验证输出的 JSONL 符合 MS-Swift 规范**

Run: `uv run python -c "
import json
with open('./data/output/test_full.jsonl') as f:
    for i, line in enumerate(f, 1):
        row = json.loads(line)
        assert 'messages' in row, f'Line {i}: missing messages'
        assert isinstance(row['messages'], list), f'Line {i}: messages not list'
        for msg in row['messages']:
            assert 'role' in msg and 'content' in msg, f'Line {i}: bad message'
        if 'images' in row:
            assert isinstance(row['images'], list), f'Line {i}: images not list'
        print(f'Line {i}: OK - role={[m[\"role\"] for m in row[\"messages\"]]}, images={len(row.get(\"images\",[]))}')
print('\\nAll lines valid MS-Swift format!')
"`
Expected: 所有行都打印 OK，最后输出 All lines valid

---

### Task 10: 清理和最终验证

**Files:**
- Verify: 全部文件

- [ ] **Step 1: 运行 SFT 模式端到端测试**

Run: `uv run python src/main.py --mode sft --system-prompt "你是一个文档分析助手" --input ./data -o test_sft.jsonl`
Expected: 输出 SFT 格式，含 system/user/assistant 三轮对话

- [ ] **Step 2: 对比新旧输出差异**

Run: `echo "=== OLD ===" && cat ./src/output/modelscope_data.jsonl | head -1 | python -m json.tool && echo "=== NEW ===" && cat ./data/output/test_full.jsonl | head -1 | python -m json.tool`
Expected: 新格式有 `messages` key，旧格式有 `id/text/modality` key

- [ ] **Step 3: 最终目录结构确认**

Run: `find ./src -name "*.py" | sort`
Expected输出:
```
./src/core/__init__.py
./src/core/base.py
./src/core/config.py
./src/core/models.py
./src/core/pipeline.py
./src/formatters/__init__.py
./src/formatters/base_formatter.py
./src/formatters/ms_swift_formatter.py
./src/main.py
./src/parsers/__init__.py
./src/parsers/base_parser.py
./src/parsers/html_parser.py
./src/parsers/markdown_parser.py
./src/parsers/pdf_parser.py
./src/quality/__init__.py
./src/quality/dedup.py
./src/quality/filter.py
```
