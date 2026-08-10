import os


def read_file(
    repo_path: str,
    path: str,
    start_line: int = None,
    end_line: int = None,
    **kwargs,
) -> str:
    """
    Read a file from the repository.

    Optional:
        start_line
        end_line

    If omitted, returns the whole file.
    """

    full_path = os.path.join(repo_path, path)
    print("READ DEBUG")
    print("repo_path :", repo_path)
    print("path      :", path)
    print("full_path :", full_path)
    print("exists    :", os.path.exists(full_path))
    print("----------------")

    if not os.path.abspath(full_path).startswith(os.path.abspath(repo_path)):
        return f"Error: path '{path}' escapes the repository root."

    if not os.path.isfile(full_path):
        return f"Error: file not found: {path}"

    try:
        with open(full_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception as e:
        return f"Error reading file: {e}"

    total = len(lines)

    if start_line is None:
        start_line = 1

    if end_line is None:
        end_line = total

    start_line = max(1, start_line)
    end_line = min(total, end_line)

    if start_line > end_line:
        return "Error: start_line must be <= end_line."

    selected = lines[start_line - 1:end_line]

    numbered = "".join(
        f"{i:4d} | {line}"
        for i, line in enumerate(selected, start=start_line)
    )

    return (
        f"Contents of {path} "
        f"(lines {start_line}-{end_line} of {total}):\n"
        f"{numbered}"
    )