# 多模态大模型预训练数据处理流水线

本项目实现了一个数据处理流水线，用于将HTML、PDF和Markdown文件转换为ModelScope JSONL格式的训练数据。

## 功能特点

- **多格式支持**：处理HTML、PDF和Markdown文件
- **质量过滤**：对文本进行长度、特殊字符比例和重复词检测
- **去重处理**：使用MinHash算法检测重复内容
- **语言检测**：自动检测文本语言（中文/英文）
- **ModelScope格式**：输出符合ModelScope要求的JSONL格式

## 项目结构

```
MultiDoc2Train/
├── src/                # 源代码
│   ├── data_processor.py  # 数据处理核心类
│   ├── main.py           # 主脚本
│   ├── data/            # 测试数据
│   │   ├── html/        # HTML文件
│   │   ├── pdf/         # PDF文件
│   │   └── markdown/    # Markdown文件
│   └── output/          # 输出目录
└── requirements.txt     # 依赖包
```

## 安装依赖

```bash
pip install requests beautifulsoup4 lxml trafilatura pdfplumber pymupdf markdown datasketch
```

## 使用方法

1. **准备数据**：将HTML、PDF和Markdown文件放入对应目录
2. **运行脚本**：
   ```bash
   cd src && python main.py
   ```
3. **查看输出**：处理后的JSONL文件将保存在 `output/modelscope_data.jsonl`

## 数据处理流程

1. **HTML处理**：使用trafilatura提取清洁文本，失败时使用BeautifulSoup作为备选
2. **PDF处理**：使用pdfplumber提取文本内容
3. **Markdown处理**：转换为HTML后提取纯文本
4. **质量过滤**：检查文本长度、特殊字符比例和重复词
5. **去重处理**：使用MinHash算法检测重复内容
6. **语言检测**：基于字符集检测文本语言
7. **格式转换**：生成ModelScope JSONL格式

## 输出格式

```json
{
  "id": "sample_1",
  "text": "文本内容",
  "modality": "text",
  "quality_score": 0.9,
  "source": "数据源",
  "language": "zh" // 或 "en"
}
```

## 示例数据

项目会自动下载以下测试数据：
1. **HTML**：Towards Data Science上的多模态大模型介绍文章
2. **PDF**：LLaVA论文
3. **Markdown**：多模态大模型研究报告（示例文件）

## 扩展建议

1. **图像支持**：添加图像质量评估和描述生成
2. **视频支持**：添加视频帧采样和描述生成
3. **多语言支持**：集成更准确的语言检测工具
4. **并行处理**：添加多线程或异步处理以提高效率
5. **更多格式**：支持Word、Excel等其他文档格式
