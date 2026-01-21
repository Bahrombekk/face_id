import ast
import os
import sys
import subprocess
import sysconfig
from typing import Set, Dict

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILE = "requirements_server.txt"


def find_python_files(root: str) -> list[str]:
    files = []
    for dirpath, _, filenames in os.walk(root):
        if ".venv" in dirpath:
            continue
        for f in filenames:
            if f.endswith(".py"):
                files.append(os.path.join(dirpath, f))
    return files


def extract_imports(file_path: str) -> Set[str]:
    imports = set()
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read())
    except Exception:
        return imports

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                imports.add(n.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.add(node.module.split(".")[0])

    return imports


def get_stdlib_modules() -> Set[str]:
    stdlib_path = sysconfig.get_paths()["stdlib"]
    stdlib = set()

    for root, dirs, files in os.walk(stdlib_path):
        for f in files:
            if f.endswith(".py"):
                stdlib.add(f.replace(".py", ""))
    return stdlib


def get_installed_packages() -> Dict[str, str]:
    result = subprocess.run(
        [sys.executable, "-m", "pip", "freeze"],
        capture_output=True,
        text=True
    )

    packages = {}
    for line in result.stdout.splitlines():
        if "==" in line:
            name, version = line.split("==", 1)
            packages[name.lower()] = version
    return packages


def main():
    py_files = find_python_files(PROJECT_ROOT)

    used_imports: Set[str] = set()
    for f in py_files:
        used_imports.update(extract_imports(f))

    stdlib = get_stdlib_modules()
    installed = get_installed_packages()

    final = {}

    for imp in used_imports:
        key = imp.lower()
        if key in stdlib:
            continue
        if key in installed:
            final[key] = installed[key]

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for name in sorted(final):
            f.write(f"{name}=={final[name]}\n")

    print("✅ requirements_server.txt tayyor")
    print(f"📦 Faqat ishlatilayotgan paketlar: {len(final)}")


if __name__ == "__main__":
    main()
