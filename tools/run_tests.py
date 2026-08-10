import subprocess
import sys


def run_tests(repo_path: str, path: str = "", timeout: int = 120, **kwargs) -> str:
    cmd = [sys.executable, "-m", "pytest", "-v", "--tb=short"]

    if path:
        cmd.append(path)

    try:
        result = subprocess.run(
            cmd,
            cwd=repo_path,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    except subprocess.TimeoutExpired:
        return "Error: test run timed out."

    output = (
        f"Python: {sys.executable}\n\n"
        + (result.stdout or "")
        + "\n"
        + (result.stderr or "")
    )

    status = "PASSED" if result.returncode == 0 else "FAILED"

    return f"Test run {status} (exit code {result.returncode}):\n{output}"