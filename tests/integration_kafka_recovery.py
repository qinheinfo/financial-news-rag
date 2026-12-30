from unittest.mock import patch
from uuid import uuid4

import producer as pipeline
import state


assert pipeline.TOPIC == "financial-news-recovery-test"

article_id = f"recovery-test-{uuid4().hex}"

article = {
    "article_id": article_id,
    "ticker": "TSLA",
    "headline": "Recovery test",
    "content": "Synthetic recovery test article",
}

with patch.object(state, "DB_PATH", ":memory:"):
    conn = state.init_db()

try:
    with (
        patch.object(pipeline, "TICKERS", ["TSLA"]),
        patch.object(
            pipeline, "fetch_news", return_value=[article]
        ),
        patch.object(
            pipeline, "normalize_article", return_value=article
        ),
    ):
        print("TEST 1: Kafka unavailable")

        try:
            pipeline.poll_once(conn)
        except RuntimeError as error:
            print(f"Expected failure: {error}")
        else:
            raise AssertionError("Expected delivery failure")

        assert not state.is_sent(conn, article_id)
        print("PASS: Article not marked as sent")

        input(
            "\nRestart Kafka in another terminal. "
            "Press Enter when Kafka is ready..."
        )

        print("\nTEST 2: Kafka recovery")

        pipeline.poll_once(conn)

        assert state.is_sent(conn, article_id)
        print("PASS: Article delivered after recovery")

        print("\nTEST 3: Duplicate prevention")

        pipeline.poll_once(conn)

        print("Recovery test completed.")

finally:
    conn.close()