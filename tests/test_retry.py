import unittest
from unittest.mock import patch

import requests
import producer as pipeline


class RetryTest(unittest.TestCase):

    def test_kafka_recovery(self):
        with (
            patch.object(
                pipeline,
                "poll_once",
                side_effect=[
                    pipeline.DeliveryError("Kafka unavailable"),
                    None,
                    KeyboardInterrupt,
                ],
            ) as poll,
            patch.object(pipeline.time, "sleep") as sleep,
        ):
            with self.assertRaises(KeyboardInterrupt):
                pipeline.run_forever(None)

            self.assertEqual(poll.call_count, 3)
            self.assertEqual(sleep.call_count, 2)

    def test_api_timeout_recovery(self):
        with (
            patch.object(
                pipeline,
                "poll_once",
                side_effect=[
                    requests.Timeout("API timeout"),
                    None,
                    KeyboardInterrupt,
                ],
            ) as poll,
            patch.object(pipeline.time, "sleep"),
        ):
            with self.assertRaises(KeyboardInterrupt):
                pipeline.run_forever(None)

            self.assertEqual(poll.call_count, 3)

    def test_invalid_api_key(self):
        response = requests.Response()
        response.status_code = 401

        error = requests.HTTPError(
            "Unauthorized",
            response=response,
        )

        with (
            patch.object(
                pipeline,
                "poll_once",
                side_effect=error,
            ) as poll,
            patch.object(pipeline.time, "sleep") as sleep,
        ):
            with self.assertRaises(requests.HTTPError):
                pipeline.run_forever(None)

            self.assertEqual(poll.call_count, 1)
            sleep.assert_not_called()

    def test_retry_limit(self):
        with (
            patch.object(
                pipeline,
                "poll_once",
                side_effect=pipeline.DeliveryError(
                    "Kafka unavailable"
                ),
            ) as poll,
            patch.object(pipeline.time, "sleep") as sleep,
        ):
            with self.assertRaises(pipeline.DeliveryError):
                pipeline.run_forever(None)

            self.assertEqual(
                poll.call_count,
                pipeline.MAX_CONSECUTIVE_FAILURES,
            )

            self.assertEqual(
                sleep.call_count,
                pipeline.MAX_CONSECUTIVE_FAILURES - 1,
            )


if __name__ == "__main__":
    unittest.main()