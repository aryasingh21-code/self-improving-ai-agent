import subprocess


# Commands that should never be executed.
BLOCKED_SUBSTRINGS = [
    "rm -rf",
    "rmdir /s",
    "del /f",
    "format ",
    "mkfs",
    "dd if=",
    ":(){:|:&};:",
    "> /dev/sda",
]


# Git commands we explicitly encourage.
SAFE_GIT_COMMANDS = {
    "git status",
    "git diff",
    "git diff --stat",
}


def _run(command: str, cwd: str, timeout: int):
    result = subprocess.run(
        command,
        shell=True,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )

    output = ""

    if result.stdout:
        output += result.stdout

    if result.stderr:
        output += "\n" + result.stderr

    output = output.strip()

    if not output:
        output = "(no output)"

    return (
        result.returncode,
        output[-5000:],      # don't overwhelm the LLM
    )


def shell_tool(
    repo_path: str,
    command: str,
    timeout: int = 60,
    **kwargs,
):
    """
    Execute a shell command inside the repository.

    Primarily intended for Git inspection.

    Examples:

        git status

        git diff

        git diff --stat
    """

    command = command.strip()

    ###########################################################
    # Block dangerous commands
    ###########################################################

    lowered = command.lower()

    for blocked in BLOCKED_SUBSTRINGS:
        if blocked in lowered:
            return (
                f"Error: blocked dangerous command:\n"
                f"{command}"
            )

    ###########################################################
    # Execute
    ###########################################################

    try:

        code, output = _run(
            command,
            repo_path,
            timeout,
        )

    except subprocess.TimeoutExpired:
        return "Error: command timed out."

    except Exception as e:
        return f"Error executing command:\n{e}"

    ###########################################################
    # Pretty formatting for Git commands
    ###########################################################

    if command in SAFE_GIT_COMMANDS:

        return (
            f"Git command executed successfully.\n\n"
            f"Command:\n"
            f"{command}\n\n"
            f"Exit Code: {code}\n\n"
            f"{output}"
        )

    ###########################################################
    # Generic formatting
    ###########################################################

    return (
        f"Command:\n"
        f"{command}\n\n"
        f"Exit Code: {code}\n\n"
        f"{output}"
    )