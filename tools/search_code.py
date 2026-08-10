import os
import re

from config import IGNORE_DIRS


def search_code(
    repo_path: str,
    query: str,
    file_suffix: str = None,
    regex: bool = False,
    ignore_case: bool = True,
    context: int = 1,
    max_results: int = 50,
    **kwargs,
):
    """
    Search the repository.

    Features
    --------
    • literal or regex search
    • optional file suffix filter
    • surrounding context lines
    • alphabetically sorted output
    """

    flags = re.IGNORECASE if ignore_case else 0

    try:
        pattern = re.compile(query if regex else re.escape(query), flags)
    except re.error as e:
        return f"Invalid regex: {e}"

    matches = []

    for root, dirs, files in os.walk(repo_path):
        dirs[:] = sorted([d for d in dirs if d not in IGNORE_DIRS])

        for fname in sorted(files):

            if file_suffix and not fname.endswith(file_suffix):
                continue

            full_path = os.path.join(root, fname)
            rel_path = os.path.relpath(full_path, repo_path)

            try:
                with open(
                    full_path,
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                ) as f:
                    lines = f.readlines()
            except Exception:
                continue

            for idx, line in enumerate(lines):

                if not pattern.search(line):
                    continue

                start = max(0, idx - context)
                end = min(len(lines), idx + context + 1)

                snippet = []

                for j in range(start, end):

                    prefix = ">" if j == idx else " "

                    snippet.append(
                        f"{prefix} {j+1:4d} | {lines[j].rstrip()}"
                    )

                matches.append(
                    (
                        rel_path,
                        idx + 1,
                        "\n".join(snippet),
                    )
                )

                if len(matches) >= max_results:
                    break

            if len(matches) >= max_results:
                break

        if len(matches) >= max_results:
            break

    if not matches:
        return f"No matches found for '{query}'."

    matches.sort(key=lambda x: (x[0], x[1]))

    output = [
        f"Found {len(matches)} match(es) for '{query}':",
        "",
    ]

    for path, line_no, snippet in matches:
        output.append(f"{path}:{line_no}")
        output.append(snippet)
        output.append("")

    return "\n".join(output)