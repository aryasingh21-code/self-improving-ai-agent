import os
import shutil
import tempfile


def _safe_write(path: str, content: str):
    """
    Atomically write content to a file.

    Prevents partially-written files if something goes wrong.
    """

    directory = os.path.dirname(path) or "."

    fd, temp_path = tempfile.mkstemp(dir=directory)

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)

        os.replace(temp_path, path)

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def write_file(
    repo_path: str,
    path: str,
    content: str = None,
    old_str: str = None,
    new_str: str = None,
    **kwargs,
):
    """
    Modify or overwrite a file.

    Supports two modes:

    1. Patch mode
       old_str -> new_str

    2. Overwrite mode
       content=<full file>
    """

    full_path = os.path.abspath(os.path.join(repo_path, path))
    repo_root = os.path.abspath(repo_path)


    print("WRITE DEBUG")
    print("repo_path :", repo_path)
    print("path      :", path)
    print("full_path :", full_path)
    print("exists    :", os.path.exists(full_path))
    print("cwd       :", os.getcwd())
    print("----------------")
    ############################################################
    # Prevent escaping repository
    ############################################################

    if not full_path.startswith(repo_root):
        return f"Error: path '{path}' escapes repository."

    ############################################################
    # PATCH MODE
    ############################################################

    if old_str is not None:

        if not os.path.isfile(full_path):
            return f"Error: file not found: {path}"

        try:
            with open(full_path, "r", encoding="utf-8") as f:
                current = f.read()

        except Exception as e:
            return f"Error reading file: {e}"

        occurrences = current.count(old_str)

        if occurrences == 0:
            return (
                f"Error: old_str not found in '{path}'. "
                "Read the file again and copy the exact text."
            )

        if occurrences > 1:
            return (
                f"Error: old_str occurs {occurrences} times in '{path}'. "
                "Include more surrounding context."
            )

        updated = current.replace(old_str, new_str or "", 1)

        backup_path = full_path + ".bak"

        try:

            shutil.copy2(full_path, backup_path)

            _safe_write(full_path, updated)

            return (
                "WRITE SUCCESS\n"
                f"Patched '{path}'.\n"
                "Run tests before making additional edits."
            )

        except Exception as e:

            try:
                if os.path.exists(backup_path):
                    shutil.copy2(backup_path, full_path)
            except Exception:
                pass

            return (
                f"Error writing '{path}'. "
                f"Original file restored from backup.\n{e}"
            )

    ############################################################
    # OVERWRITE MODE
    ############################################################

    if content is None:
        return (
            "Error: provide either:\n"
            "- content\n"
            "- old_str and new_str"
        )

    os.makedirs(os.path.dirname(full_path) or ".", exist_ok=True)

    backup_path = None

    if os.path.exists(full_path):
        backup_path = full_path + ".bak"

        try:
            shutil.copy2(full_path, backup_path)
        except Exception as e:
            return f"Error creating backup: {e}"

    try:

        _safe_write(full_path, content)

        message = (
            f"Wrote {len(content.splitlines())} lines to '{path}'."
        )

        if backup_path:
            message += (
                f"\nCreated backup: {os.path.basename(backup_path)}"
            )

        return message

    except Exception as e:

        if backup_path and os.path.exists(backup_path):
            try:
                shutil.copy2(backup_path, full_path)
            except Exception:
                pass

        return (
            f"Error writing '{path}'. "
            f"Original file restored.\n{e}"
        )