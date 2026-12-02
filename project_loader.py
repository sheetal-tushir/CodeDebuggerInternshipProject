"""
project_loader.py
==================
Handles code uploads:
  - Language detection by file extension (Python, JS/TS, Java, C/C++, Go,
    Rust, Ruby, PHP — detection works for all; deep AST-based analysis and
    sandbox execution remain Python-only, see RUNTIME_SUPPORTED_LANGUAGES).
  - ZIP project extraction into a real temp directory, preserving folder
    structure, so local imports (`from models import User`) can actually
    resolve when the project is executed in the sandbox.
  - A lightweight cross-file "project map" (imports/functions/classes per
    file) fed to the LLM as context, so it doesn't flag legitimate local
    imports as missing/undefined.
"""

import ast
import os
import tempfile
import zipfile
from typing import Dict, List, Optional

LANGUAGE_BY_EXTENSION = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".c": "c",
    ".h": "c",
    ".hpp": "cpp",
    ".go": "go",
    ".rs": "rust",
    ".rb": "ruby",
    ".cs": "csharp",
    ".php": "php",
}

RUNTIME_SUPPORTED_LANGUAGES = {
    "python", "java", "javascript", "typescript", "c", "cpp", "csharp", "go", "rust", "ruby", "php"
}

MAX_ZIP_FILES = 200
MAX_ZIP_TOTAL_BYTES = 8_000_000


def detect_language(filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower()
    return LANGUAGE_BY_EXTENSION.get(ext, "unknown")


def build_python_file_summary(code: str) -> dict:
    """Extract imports/top-level functions/classes for the cross-file project map."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return {"imports": [], "functions": [], "classes": [], "parse_error": True}

    imports, functions, classes = [], [], []
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.Import):
            imports.extend(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append(f"{node.module}" if node.module else "(relative import)")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node.name)
        elif isinstance(node, ast.ClassDef):
            classes.append(node.name)

    return {"imports": imports, "functions": functions, "classes": classes, "parse_error": False}


def extract_zip_project(zip_bytes: bytes) -> Dict:
    """
    Extracts an uploaded ZIP into a fresh temp directory (caller should
    call cleanup_project() when done with it — e.g. at the end of the
    Streamlit session or once results are no longer needed for sandboxing).

    Returns: {tmpdir, files: [{rel_path, language, content}], project_map, skipped}
    """
    tmpdir = tempfile.mkdtemp(prefix="debugger_project_")
    files = []
    skipped = []
    total_bytes = 0

    tmp_zip_path = os.path.join(tempfile.gettempdir(), next(tempfile._get_candidate_names()) + ".zip")
    with open(tmp_zip_path, "wb") as f:
        f.write(zip_bytes)

    try:
        with zipfile.ZipFile(tmp_zip_path) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue

                norm = os.path.normpath(info.filename)
                # Path traversal guard — never let a zip entry escape tmpdir.
                if norm.startswith("..") or os.path.isabs(norm):
                    skipped.append(info.filename)
                    continue
                if len(files) >= MAX_ZIP_FILES or total_bytes + info.file_size > MAX_ZIP_TOTAL_BYTES:
                    skipped.append(info.filename)
                    continue

                dest_path = os.path.join(tmpdir, norm)
                os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                data = zf.read(info)
                with open(dest_path, "wb") as out:
                    out.write(data)

                total_bytes += info.file_size
                language = detect_language(norm)
                try:
                    text = data.decode("utf-8")
                except UnicodeDecodeError:
                    text = None

                files.append({"rel_path": norm, "language": language, "content": text})
    finally:
        try:
            os.unlink(tmp_zip_path)
        except OSError:
            pass

    project_map = {}
    for f in files:
        if f["language"] == "python" and f["content"] is not None:
            project_map[f["rel_path"]] = build_python_file_summary(f["content"])

    return {"tmpdir": tmpdir, "files": files, "project_map": project_map, "skipped": skipped}


def cleanup_project(tmpdir: Optional[str]):
    if not tmpdir or not os.path.isdir(tmpdir):
        return
    import shutil
    shutil.rmtree(tmpdir, ignore_errors=True)


def format_project_context(project_map: dict, exclude_path: Optional[str] = None) -> str:
    """Turns the project map into a short text block for LLM prompts."""
    lines = []
    for path, summary in project_map.items():
        if path == exclude_path:
            continue
        parts = []
        if summary.get("classes"):
            parts.append("classes: " + ", ".join(summary["classes"]))
        if summary.get("functions"):
            parts.append("functions: " + ", ".join(summary["functions"]))
        if parts:
            lines.append(f"- {path}: {'; '.join(parts)}")
    return "\n".join(lines)


def known_local_module_names(files: List[dict]) -> set:
    """Module names a local import could legitimately refer to (for the sandbox's dependency preflight check)."""
    names = set()
    for f in files:
        stem = os.path.splitext(os.path.basename(f["rel_path"]))[0]
        if stem and stem != "__init__":
            names.add(stem)
    return names
