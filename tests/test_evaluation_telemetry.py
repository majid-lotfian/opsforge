import json
import unittest
from app.telemetry import evaluation_messages

class EvaluationMessagesTest(unittest.TestCase):
    def test_message_format_and_allowlist(self):
        inputs, outputs = evaluation_messages("Test title", "Synthetic incident",
            {"summary": "Check scheduler", "secret": "not exported"})
        self.assertEqual(json.loads(inputs)[0]["role"], "user")
        answer = json.loads(json.loads(outputs)[0]["parts"][0]["content"])
        self.assertEqual(answer["summary"], "Check scheduler")
        self.assertNotIn("secret", answer)
