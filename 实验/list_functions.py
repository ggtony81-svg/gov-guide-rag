"""
第一个实验：把一个 Python 项目里的函数都列出来。

用法：
    python list_functions.py <代码目录>

例如：
    python list_functions.py D:/code/flask

它只读取文件内容、分析语法结构，不会执行被读取的代码。
"""

import ast
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# 这些目录不用看
SKIP_DIRS = {".git", "venv", ".venv", "__pycache__", "node_modules", "build", "dist"}


def iter_py_files(root: Path):
    for path in root.rglob("*.py"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def main():
    if len(sys.argv) < 2:
        print("用法: python list_functions.py <代码目录>")
        return

    root = Path(sys.argv[1])
    if not root.exists():
        print(f"目录不存在: {root}")
        return

    total = 0
    files = 0

    for path in iter_py_files(root):
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source)
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue

        funcs = [
            node
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        if not funcs:
            continue

        files += 1
        total += len(funcs)
        print(f"\n{path.relative_to(root)}  ({len(funcs)} functions)")
        for fn in funcs[:10]:
            print(f"  - {fn.name}  (line {fn.lineno})")
        if len(funcs) > 10:
            print(f"  ... and {len(funcs) - 10} more")

    print(f"\nScanned {files} files, found {total} functions.")


if __name__ == "__main__":
    main()
