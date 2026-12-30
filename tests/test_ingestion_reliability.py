import unittest
from unittest.mock import Mock, patch

import producer as pipeline
import state


class IngestionReliabilityTest(unittest.TestCase):

    def setUp(self):
        # Create an isolated SQLite database in RAM
        with patch.object(state, "DB_PATH", ":memory:"):
            self.conn = state.init_db()

        self.addCleanup(self.conn.close)

    def test_delivery_failure_and_retry(self):
        article = {
            "article_id": "test-001",
            "ticker": "TSLA",
            "headline": "Test news",
            "content": "Test article",
        }

        fake_kafka = Mock()
        fake_kafka.flush.return_value = 0

        with (
            patch.object(pipeline, "producer", fake_kafka),
            patch.object(pipeline, "TICKERS", ["TSLA"]),
            patch.object(
                pipeline,
                "fetch_news",
                return_value=[article],
            ),
            patch.object(
                pipeline,
                "normalize_article",
                return_value=article,
            ),
        ):
            # Case 1: Kafka delivery fails
            fake_kafka.produce.side_effect = (
                lambda **kwargs: kwargs["callback"](
                    "Simulated delivery failure", None
                )
            )

            with self.assertRaises(RuntimeError):
                pipeline.poll_once(self.conn)

            self.assertFalse(
                state.is_sent(self.conn, "test-001")
            )

            # Case 2: Retry succeeds
            message = Mock()
            message.partition.return_value = 0
            message.offset.return_value = 42

            fake_kafka.produce.side_effect = (
                lambda **kwargs: kwargs["callback"](
                    None, message
                )
            )

            pipeline.poll_once(self.conn)

            self.assertTrue(
                state.is_sent(self.conn, "test-001")
            )

            # Case 3: Existing article is skipped
            pipeline.poll_once(self.conn)

            self.assertEqual(
                fake_kafka.produce.call_count, 2
            )


if __name__ == "__main__":
    unittest.main()