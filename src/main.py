import argparse
from pathlib import Path
from src.core.config import Config, OutputMode
from src.core.pipeline import Pipeline


def main():
    parser = argparse.ArgumentParser(description="MultiDoc2Train - 多文档转MS-Swift训练数据")
    parser.add_argument("--input", "-i", type=str, default="./data",
                       help="输入文件或目录路径 (default: ./data)")
    parser.add_argument("--output", "-o", type=str, default="ms_swift_data.jsonl",
                       help="输出JSONL文件名 (default: ms_swift_data.jsonl)")
    parser.add_argument("--mode", "-m", choices=["pt", "sft"], default="pt",
                       help="输出模式: pt=预训练, sft=监督微调 (default: pt)")
    parser.add_argument("--system-prompt", "-s", type=str, default="",
                       help="SFT模式的系统提示词")
    parser.add_argument("--no-images", action="store_true",
                       help="禁用图片提取")
    parser.add_argument("--min-length", type=int, default=100,
                       help="最小文本长度 (default: 100)")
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
