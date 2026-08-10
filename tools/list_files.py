from pathlib import Path

def list_files(repo_path: str, max_files: int = 200):
    files = []

    for file in Path(repo_path).rglob("*"):
        if file.is_file():
            files.append(str(file.relative_to(repo_path)))

    files.sort()

    if len(files) > max_files:
        files = files[:max_files]

    return "\n".join(files)