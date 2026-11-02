"""Shared test setup."""

from pathlib import Path

from dotenv import load_dotenv

# Load the .env file at the root of the repository, so the integration tests find PostgreSQL
# without exporting the variables by hand. Variables already set (e.g. in CI) are kept.
load_dotenv(Path(__file__).parent.parent / ".env", override=False)
