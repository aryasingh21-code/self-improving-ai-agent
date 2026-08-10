import json
from pathlib import Path


LOG_DIR = Path(__file__).parent.parent / "logs"


def load_logs():
    """
    Load every execution log from the logs directory.

    Returns:
        list[dict]: Execution logs sorted by timestamp.
    """

    logs = []

    if not LOG_DIR.exists():
        return logs

    for log_file in sorted(LOG_DIR.glob("*.json")):
        try:
            with open(log_file, "r", encoding="utf-8") as f:
                data = json.load(f)

                if isinstance(data, list):
                    for log in data:
                        log["log_file"] = log_file.name
                        logs.append(log)
                else:
                    data["log_file"] = log_file.name
                    logs.append(data)

        except Exception as e:
            print(f"Failed to read {log_file.name}: {e}")

    print("LOG DIR:", LOG_DIR.resolve())
    print("FILES FOUND:", list(LOG_DIR.glob("*.json")))
    print("LOG COUNT:", len(logs))
    return logs



MEMORY_FILE = (
    Path(__file__).parent.parent
    / "memory"
    / "memory.json"
)


def load_memory():
    """
    Load the agent's persistent memory.
    """

    if not MEMORY_FILE.exists():
        return []

    try:
        with open(
            MEMORY_FILE,
            "r",
            encoding="utf-8",
        ) as f:
            return json.load(f)

    except Exception as e:
        print(f"Failed to read memory.json: {e}")
        return []