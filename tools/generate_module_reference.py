#!/usr/bin/env python3
"""Generate the Python module and interface reference for SDRangel FT8 Analytics."""

import argparse
import ast
import hashlib
import os
from collections import Counter
from pathlib import Path
import subprocess
import sys
import tempfile
import tokenize
from urllib.parse import quote


VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "MODULE_REFERENCE.md"

GROUPS = (
    "FT8 V1 and shared components",
    "FT8 V2",
    "SDRangel Build Manager",
    "SDRangel Dependency Manager",
    "Web dashboard tools",
    "Project maintenance",
    "Other Python modules",
)

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def module_files():
    """Return tracked Python files and include this generator itself."""
    result = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "*.py"],
        cwd=ROOT,
    )

    files = {
        Path(os.fsdecode(item))
        for item in result.split(b"\0")
        if item
    }

    files.add(Path(__file__).resolve().relative_to(ROOT))

    for path in files:
        source = ROOT / path

        if (
            not source.is_file()
            or source.is_symlink()
            or not source.resolve().is_relative_to(ROOT)
        ):
            raise ValueError(f"Invalid source path: {path}")

    return sorted(files, key=lambda p: p.as_posix())


def module_group(path):
    """Assign a source file to its documentation section."""
    name = path.as_posix()

    if name.startswith("tools/sdrangel-build/dependencies/"):
        return GROUPS[3]

    if name.startswith("tools/sdrangel-build/"):
        return GROUPS[2]

    if name.startswith("tools/"):
        return GROUPS[5]

    if name.startswith("web/"):
        return GROUPS[4]

    if path.name.startswith("ft8_v2_"):
        return GROUPS[1]

    if path.name.startswith("ft8_"):
        return GROUPS[0]

    return GROUPS[6]


def source_link(path, line=None):
    """Build a relative source link for the documentation directory."""
    link = "../" + quote(path.as_posix(), safe="/-._")

    if line is not None:
        link += f"#L{line}"

    return link


def summary(node):
    """Return the first non-empty line of a Python docstring."""
    value = ast.get_docstring(node) or ""

    for line in value.splitlines():
        if line.strip():
            return line.strip()

    return ""


def escape(value):
    """Escape text for use in Markdown tables."""
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("|", "&#124;")
        .replace("\n", " ")
    )


def function_signature(node):
    """Render parameters while suppressing concrete default values."""
    args = node.args
    positional = list(args.posonlyargs) + list(args.args)

    required = len(positional) - len(args.defaults)
    parts = []

    for index, arg in enumerate(positional):
        value = arg.arg

        if index >= required:
            value += "=..."

        parts.append(value)

        if index + 1 == len(args.posonlyargs):
            parts.append("/")

    if args.vararg:
        parts.append("*" + args.vararg.arg)
    elif args.kwonlyargs:
        parts.append("*")

    for arg, default in zip(args.kwonlyargs, args.kw_defaults):
        value = arg.arg

        if default is not None:
            value += "=..."

        parts.append(value)

    if args.kwarg:
        parts.append("**" + args.kwarg.arg)

    return "(" + ", ".join(parts) + ")"


class DefinitionVisitor(ast.NodeVisitor):
    """Collect Python definitions and their lexical scopes."""

    def __init__(self):
        """Initialize the scope stack and definition inventory."""
        self.scope = []
        self.items = []

    def collect(self, node):
        """Record a definition and recursively inspect its body."""
        parents = [name for name, kind in self.scope]
        qualified = ".".join([*parents, node.name])

        if isinstance(node, ast.ClassDef):
            kind = "Class"
            signature = qualified

        else:
            if self.scope and self.scope[-1][1] == "Class":
                kind = "Method"
            elif self.scope:
                kind = "Nested function"
            else:
                kind = "Function"

            signature = qualified + function_signature(node)

            if isinstance(node, ast.AsyncFunctionDef):
                signature = "async " + signature

        self.items.append(
            {
                "kind": kind,
                "name": qualified,
                "signature": signature,
                "line": node.lineno,
                "description": summary(node),
            }
        )

        self.scope.append((node.name, kind))
        self.generic_visit(node)
        self.scope.pop()

    def visit_ClassDef(self, node):
        """Visit a class definition."""
        self.collect(node)

    def visit_FunctionDef(self, node):
        """Visit a synchronous function definition."""
        self.collect(node)

    def visit_AsyncFunctionDef(self, node):
        """Visit an asynchronous function definition."""
        self.collect(node)


def internal_imports(tree, path, files):
    """Identify statically resolvable imports of project modules."""
    found = set()

    for node in ast.walk(tree):
        names = []

        if isinstance(node, ast.Import):
            names = [
                (alias.name, 0)
                for alias in node.names
            ]

        elif isinstance(node, ast.ImportFrom):
            if node.module:
                names.append((node.module, node.level))

            for alias in node.names:
                if alias.name != "*":
                    name = ".".join(
                        part for part in (node.module, alias.name)
                        if part
                    )
                    names.append((name, node.level))

        for name, level in names:
            relative = Path(*name.split("."))

            if level:
                parent = path.parent

                for _ in range(level - 1):
                    parent = parent.parent

                bases = [parent]
            else:
                bases = [path.parent, Path(".")]

            for base in bases:
                candidates = (
                    (base / relative).with_suffix(".py"),
                    base / relative / "__init__.py",
                )

                match = next(
                    (item for item in candidates if item in files),
                    None,
                )

                if match is not None:
                    if match != path:
                        found.add(match)
                    break

    return sorted(found, key=lambda p: p.as_posix())


def analyze(path, files):
    """Parse a source module without importing or executing it."""
    with tokenize.open(ROOT / path) as stream:
        text = stream.read()

    tree = ast.parse(text, filename=str(path))

    visitor = DefinitionVisitor()
    visitor.visit(tree)

    expected = sum(
        isinstance(node, (*FUNCTIONS, ast.ClassDef))
        for node in ast.walk(tree)
    )

    if len(visitor.items) != expected:
        raise ValueError(f"Incomplete definition inventory: {path}")

    return {
        "path": path,
        "group": module_group(path),
        "description": summary(tree),
        "lines": len(text.splitlines()),
        "definitions": visitor.items,
        "imports": internal_imports(tree, path, files),
    }


def render(modules):
    """Generate a deterministic Markdown reference."""
    lines = [
        "# Python Module Reference",
        "",
        "This reference is generated from the Python source files",
        "of SDRangel FT8 Analytics.",
        "",
        "The linked source files are authoritative.",
        "",
        "## Reading this reference",
        "",
        "- Module descriptions use the first line of each module docstring.",
        "- Source links point directly to the corresponding definitions.",
        "- Optional parameters use `=...` to omit concrete default values.",
        "- Type annotations are omitted from the compact signatures.",
        "- A dash indicates that no description is available.",
        "- Internal imports are determined by static source analysis.",
        "- Dynamically resolved imports may be absent.",
        "- Private and nested definitions are included for maintenance.",
        "",
        "## Project inventory",
        "",
        "| Component | Modules | Lines | Functions | Methods | Nested | Classes |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]

    total = Counter()
    groups = {}

    for group in GROUPS:
        selected = [
            module for module in modules
            if module["group"] == group
        ]

        if not selected:
            continue

        groups[group] = selected
        counts = Counter()

        counts["modules"] = len(selected)
        counts["lines"] = sum(m["lines"] for m in selected)

        for module in selected:
            counts["module_docs"] += bool(module["description"])

            for item in module["definitions"]:
                counts[item["kind"]] += 1
                counts["definitions"] += 1
                counts["documented"] += bool(item["description"])

        total.update(counts)

        lines.append(
            f"| {group} | {counts['modules']} | {counts['lines']} | "
            f"{counts['Function']} | {counts['Method']} | "
            f"{counts['Nested function']} | {counts['Class']} |"
        )

    lines.append(
        f"| **Total** | **{total['modules']}** | **{total['lines']}** | "
        f"**{total['Function']}** | **{total['Method']}** | "
        f"**{total['Nested function']}** | **{total['Class']}** |"
    )

    lines.extend([
        "",
        "## Documentation coverage",
        "",
        "| Item | Documented | Total | Coverage |",
        "|---|---:|---:|---:|",
    ])

    for label, good, count in (
        ("Modules", total["module_docs"], total["modules"]),
        (
            "Functions, methods and classes",
            total["documented"],
            total["definitions"],
        ),
    ):
        rate = 100 * good / count if count else 0
        lines.append(f"| {label} | {good} | {count} | {rate:.1f}% |")

    lines.extend([
        "",
        "## Module index",
        "",
        "| Module | Purpose |",
        "|---|---|",
    ])

    for selected in groups.values():
        for module in selected:
            path = module["path"]
            desc = escape(module["description"]) or "-"

            lines.append(
                f"| [`{path.as_posix()}`]({source_link(path)}) | {desc} |"
            )

    for group, selected in groups.items():
        lines.extend(["", f"## {group}"])

        for module in selected:
            path = module["path"]
            desc = escape(module["description"]) or "-"

            lines.extend([
                "",
                f"### `{path.as_posix()}`",
                "",
                desc,
                "",
                f"[View source]({source_link(path)})",
            ])

            if module["imports"]:
                links = [
                    f"[`{item.name}`]({source_link(item)})"
                    for item in module["imports"]
                ]

                lines.extend([
                    "",
                    "**Internal imports**",
                    "",
                    ", ".join(links),
                ])

            if not module["definitions"]:
                lines.extend([
                    "",
                    "No function or class definitions.",
                ])
                continue

            lines.extend([
                "",
                "| Kind | Definition | Description |",
                "|---|---|---|",
            ])

            for item in module["definitions"]:
                link = source_link(path, item["line"])
                signature = item["signature"]
                description = escape(item["description"]) or "-"

                lines.append(
                    f"| {item['kind']} | "
                    f"[`{signature}`]({link}) | {description} |"
                )

    lines.extend([
        "",
        "## Regeneration",
        "",
        "Run from the repository root.",
        "",
        "```bash",
        "python3 tools/generate_module_reference.py",
        "```",
        "",
        "Check whether the generated reference is current.",
        "",
        "```bash",
        "python3 tools/generate_module_reference.py --check",
        "```",
        "",
        f"Generator version {VERSION}",
        "",
        "[Generator source](../tools/generate_module_reference.py)",
        "",
        "[Project README](../README.md)",
        "",
        "[Historical V1 source documentation](SOURCE_CODE.md)",
        "",
    ])

    return "\n".join(lines)


def write_atomic(path, text):
    """Replace the generated document atomically."""
    if path.is_symlink():
        raise ValueError(f"Refusing symbolic link: {path}")

    path.parent.mkdir(parents=True, exist_ok=True)

    temp = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            delete=False,
        ) as stream:
            temp = Path(stream.name)
            stream.write(text)

        temp.chmod(0o644)
        os.replace(temp, path)

    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main():
    """Generate the reference or verify an existing document."""
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--version",
        action="version",
        version=VERSION,
    )

    parser.add_argument(
        "--check",
        action="store_true",
        help="Check the existing document without modifying it",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT,
        help="Markdown output file",
    )

    args = parser.parse_args()
    output = args.output.absolute()

    if output.suffix.lower() != ".md":
        parser.error("Output must be a Markdown file")

    files = module_files()
    file_set = set(files)
    modules = [analyze(path, file_set) for path in files]

    text = render(modules)
    data = text.encode("utf-8")

    print("Generator:", VERSION)
    print("Modules:", len(modules))
    print("Source lines:", sum(m["lines"] for m in modules))
    print(
        "Definitions:",
        sum(len(m["definitions"]) for m in modules),
    )
    print("Markdown lines:", len(text.splitlines()))
    print("SHA256:", hashlib.sha256(data).hexdigest())

    if args.check:
        if not output.is_file() or output.read_bytes() != data:
            print("Module reference is missing or outdated.", file=sys.stderr)
            return 1

        print("Module reference is current.")
        return 0

    write_atomic(output, text)

    print("Generated:", output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
