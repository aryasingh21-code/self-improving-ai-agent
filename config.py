import os
from dotenv import load_dotenv

load_dotenv()

# Ollama connection — no API key needed, just a local server
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# Agent behavior
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "8"))
REPO_PATH = os.getenv("REPO_PATH", "./eval/sample_repo")

# Directories that tools should never walk into
IGNORE_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".mypy_cache", ".pytest_cache"}
