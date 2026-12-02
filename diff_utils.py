"""
diff_utils.py
=============
Generates a themed, side-by-side HTML diff between the original code and
the AI-corrected code (synopsis 2.4 — "side-by-side visual diffs").
"""

import difflib


def make_side_by_side_diff(original: str, corrected: str) -> str:
    """Returns an HTML <table> (difflib.HtmlDiff) styled via style.css."""
    original_lines = original.splitlines()
    corrected_lines = corrected.splitlines()

    differ = difflib.HtmlDiff(wrapcolumn=70)
    table_html = differ.make_table(
        original_lines,
        corrected_lines,
        fromdesc="Original Code",
        todesc="Corrected Code",
        context=False,
    )

    # difflib emits a bare <table>; wrap it so our CSS can scope + scroll it.
    return f'<div class="diff-wrapper">{table_html}</div>'


def diff_stats(original: str, corrected: str) -> dict:
    """Quick line-level added/removed/unchanged counts for the metric cards."""
    original_lines = original.splitlines()
    corrected_lines = corrected.splitlines()

    matcher = difflib.SequenceMatcher(None, original_lines, corrected_lines)
    added = removed = unchanged = 0

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            unchanged += (i2 - i1)
        elif tag == "replace":
            removed += (i2 - i1)
            added += (j2 - j1)
        elif tag == "delete":
            removed += (i2 - i1)
        elif tag == "insert":
            added += (j2 - j1)

    return {"added": added, "removed": removed, "unchanged": unchanged}
