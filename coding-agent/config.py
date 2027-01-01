"""Settings for the local model, the workspace fence, and test runs."""

from pathlib import Path

MODEL = "qwen2.5:7b"
TEMPERATURE = 0.2
WORKSPACE = Path(__file__).resolve().parent / "workspace"
TEST_TIMEOUT_SECONDS = 30
MAX_ITERATIONS = 30
