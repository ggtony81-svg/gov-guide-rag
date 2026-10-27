#!/usr/bin/env python3
"""Parse a Python repository into function-level chunks (JSONL).

Usage:
    python src/parse_repo.py data/repos/flask --name flask -o data/index/flask_chunks.jsonl
"""

import argparse
import ast
import json
import sys
import tokenize
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SKIP_DIRS = {
    ".git", "venv", ".venv", "__pycache__", "build", "dist",
    "node_modules", ".tox", ".mypy_cache", ".pytest_cache",
    "docs", "examples", "benchmarks",
}
TEST_DIRS = {"tests", "test"}


def iter_py_files(root: Path, include_tests: bool):
    for path in root.rglob("*.py"):
        parts = set(path.relative_to(root).parts)
        if parts & SKIP_DIRS:
            continue
        if not include_tests and parts & TEST_DIRS:
            continue
        yield path


def module_name(root: Path, path: Path) -> str:
    rel = path.relative_to(root).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) if parts else path.stem


def read_source(path: Path):
    try:
        with tokenize.open(path) as f:
            return f.read()
    except (SyntaxError, UnicodeDecodeError, OSError):
        return None


def decorator_name(node) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Call):
        return decorator_name(node.func)
    return ""


def call_name(node) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


class Collector(ast.NodeVisitor):
    def __init__(self, repo: str, file: str, module: str, source: str, tree):
        self.repo = repo
        self.file = file
        self.module = module
        self.source = source
        self.lines = source.splitlines()
        self.class_stack = []
        self.func_stack = []
        self.chunks = []
        self.imports = self._collect_imports(tree)

    def _collect_imports(self, tree):
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.add(alias.name)
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                names = ",".join(alias.name for alias in node.names)
                imports.add(f"{mod}:{names}")
        return sorted(imports)

    def _emit(self, node):
        start = min([node.lineno] + [d.lineno for d in node.decorator_list])
        end = getattr(node, "end_lineno", None) or node.lineno
        snippet = "\n".join(self.lines[start - 1:end])
        qualname = ".".join([self.module] + self.class_stack + [node.name])

        args = [a.arg for a in node.args.posonlyargs]
        args += [a.arg for a in node.args.args]
        args += [a.arg for a in node.args.kwonlyargs]
        if node.args.vararg:
            args.append("*" + node.args.vararg.arg)
        if node.args.kwarg:
            args.append("**" + node.args.kwarg.arg)

        calls = []
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                name = call_name(child.func)
                if name and name not in calls:
                    calls.append(name)

        self.chunks.append({
            "id": f"{self.repo}::{qualname}",
            "repo": self.repo,
            "file": self.file,
            "module": self.module,
            "qualname": qualname,
            "name": node.name,
            "class": self.class_stack[-1] if self.class_stack else "",
            "lineno": node.lineno,
            "end_lineno": end,
            "args": args,
            "decorators": [decorator_name(d) for d in node.decorator_list],
            "docstring": ast.get_docstring(node, clean=True) or "",
            "source": snippet,
            "calls": calls,
            "imports": self.imports,
        })

    def visit_ClassDef(self, node):
        self.class_stack.append(node.name)
        self.generic_visit(node)
        self.class_stack.pop()

    def visit_FunctionDef(self, node):
        if not self.func_stack:
            self._emit(node)
        self.func_stack.append(node.name)
        self.generic_visit(node)
        self.func_stack.pop()

    visit_AsyncFunctionDef = visit_FunctionDef


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("repo_root", type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--include-tests", action="store_true")
    args = parser.parse_args()

    root = args.repo_root.resolve()
    chunks = []
    files = 0
    errors = []

    for path in iter_py_files(root, args.include_tests):
        source = read_source(path)
        if source is None:
            errors.append(str(path))
            continue
        try:
            tree = ast.parse(source, filename=str(path))
        except SyntaxError as exc:
            errors.append(f"{path}: {exc}")
            continue
        files += 1
        rel = path.relative_to(root).as_posix()
        collector = Collector(args.name, rel, module_name(root, path), source, tree)
        collector.visit(tree)
        chunks.extend(collector.chunks)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    stats = {
        "repo": args.name,
        "files_parsed": files,
        "chunks": len(chunks),
        "parse_errors": len(errors),
        "output": str(args.output),
    }
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    if errors:
        print("\nFirst errors:")
        for err in errors[:5]:
            print(" -", err)


if __name__ == "__main__":
    main()
