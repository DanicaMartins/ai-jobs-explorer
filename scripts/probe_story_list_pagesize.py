"""
Probe: one story_list call with page_size=1000 (same query/filters as Stage 2).

Does not save data, story_count, languages, or scrape URLs.
"""

from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
API_REQUESTS_USED = 1
PAGE_SIZE = 1000

QUERY = (
    '("artificial intelligence" OR "AI" OR "generative AI" OR "ChatGPT" OR "Claude" OR '
    '"large language model" OR LLM OR automation OR "machine learning") '
    "AND "
    '(jobs OR employment OR workers OR workplace OR workforce OR hiring OR layoffs OR '
    '"job cuts" OR reskilling OR upskilling OR "Accounting" OR "Data & Analytics" OR '
    '"Software Development" OR "Arts & Entertainments" OR '
    '"Marketing Media & Communications" OR "Scientific Research & Development" OR '
    '"job market")'
)

START_DATE = date(2020, 1, 1)
END_DATE = date(2026, 5, 29)
US_NATIONAL_COLLECTION_ID = 34412234


def load_api_key() -> str:
    load_dotenv(REPO_ROOT / ".env")
    api_key = os.getenv("MEDIACLOUD_API_KEY", "").strip()
    if not api_key or api_key == "your_key_here":
        print(
            "Error: MEDIACLOUD_API_KEY is missing or still the placeholder in .env\n"
            f"  Expected file: {REPO_ROOT / '.env'}\n"
            "  Add your key from https://search.mediacloud.org/ and run again.",
            file=sys.stderr,
        )
        sys.exit(1)
    return api_key


def main() -> None:
    api_key = load_api_key()
    import mediacloud.api
    import mediacloud.error

    search = mediacloud.api.SearchApi(api_key)
    succeeded = False
    row_count = 0
    error_message: str | None = None
    pagination_token_present = False

    print("Probe: one story_list request (page_size=1000)...")
    print(f"  Dates: {START_DATE} to {END_DATE}")
    print(f"  Collection: US National Online News (id={US_NATIONAL_COLLECTION_ID})\n")

    try:
        stories, pagination_token = search.story_list(
            QUERY,
            START_DATE,
            END_DATE,
            collection_ids=[US_NATIONAL_COLLECTION_ID],
            page_size=PAGE_SIZE,
        )
        succeeded = True
        row_count = len(stories)
        pagination_token_present = pagination_token is not None
    except mediacloud.error.APIResponseError as exc:
        error_message = str(exc)
        if hasattr(exc, "data") and isinstance(exc.data, dict):
            note = exc.data.get("note")
            if note:
                error_message = f"{error_message} — {note}"
    except Exception as exc:
        error_message = f"{type(exc).__name__}: {exc}"

    print("=" * 60)
    print("STORY_LIST PAGE_SIZE PROBE")
    print("=" * 60)
    print(f"1. Request succeeded: {succeeded}")
    print(f"2. Rows returned: {row_count}")
    print(f"3. Error: {error_message if error_message else '(none)'}")
    print(f"4. Pagination token present: {pagination_token_present}")
    print(f"5. Estimated API requests used: {API_REQUESTS_USED}")
    print("=" * 60)

    if not succeeded:
        sys.exit(1)


if __name__ == "__main__":
    main()
