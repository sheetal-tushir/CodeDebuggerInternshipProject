"""
loc_utils.py
============
Precise Line of Code (LOC) and physical line analysis engine.
Distinguishes:
  - Physical lines
  - Non-empty lines
  - Comment-only lines (with multi-line comment & docstring support)
  - Blank lines excluded from LOC
  - Executable LOC
Preserves original source line numbering for all diagnostics.
"""

from typing import Dict

_LANG_ALIASES = {
    "py": "python",
    "python": "python",
    "js": "javascript",
    "javascript": "javascript",
    "ts": "typescript",
    "typescript": "typescript",
    "c": "c",
    "cpp": "cpp",
    "c++": "cpp",
    "cxx": "cpp",
    "cs": "csharp",
    "c#": "csharp",
    "csharp": "csharp",
    "java": "java",
}


def compute_loc_metrics(code: str, language: str = "python") -> Dict[str, int]:
    """
    Computes precise Line-Of-Code (LOC) metrics:
      - Physical lines: total lines in source
      - Non-empty lines: lines containing non-whitespace characters
      - Comment-only lines: lines containing exclusively comments
      - Blank lines: blank or whitespace-only lines (excluded from LOC)
      - Executable LOC: non-empty, non-comment lines containing executable code

    Preserves original source line numbering for all diagnostic reporting.
    """
    if not code:
        return {
            "physical_lines": 0,
            "non_empty_lines": 0,
            "comment_lines": 0,
            "blank_lines": 0,
            "executable_loc": 0,
        }

    lines = code.splitlines()
    physical_lines = len(lines)
    blank_lines = 0
    comment_lines = 0
    executable_loc = 0

    lang = _LANG_ALIASES.get(str(language).strip().lower(), "python")
    in_block_comment = False
    block_quote_char = None
    triple_quotes = ('"""', "'''")

    for line in lines:
        stripped = line.strip()
        if not stripped:
            blank_lines += 1
            continue

        if lang == "python":
            if not in_block_comment:
                found_quote = None
                for tq in triple_quotes:
                    if stripped.startswith(tq):
                        found_quote = tq
                        break
                if found_quote:
                    rest = stripped[3:]
                    if found_quote in rest:
                        comment_lines += 1
                        continue
                    else:
                        in_block_comment = True
                        block_quote_char = found_quote
                        comment_lines += 1
                        continue
                elif stripped.startswith("#"):
                    comment_lines += 1
                    continue
                else:
                    executable_loc += 1
            else:
                comment_lines += 1
                if block_quote_char and block_quote_char in stripped:
                    in_block_comment = False
                    block_quote_char = None
        else:
            # JavaScript, TypeScript, C, C++, C#, Java
            if not in_block_comment:
                if stripped.startswith("/*"):
                    if "*/" in stripped:
                        comment_lines += 1
                        continue
                    else:
                        in_block_comment = True
                        comment_lines += 1
                        continue
                elif stripped.startswith("//"):
                    comment_lines += 1
                    continue
                else:
                    executable_loc += 1
            else:
                comment_lines += 1
                if "*/" in stripped:
                    in_block_comment = False

    non_empty_lines = physical_lines - blank_lines
    return {
        "physical_lines": physical_lines,
        "non_empty_lines": non_empty_lines,
        "comment_lines": comment_lines,
        "blank_lines": blank_lines,
        "executable_loc": executable_loc,
    }
