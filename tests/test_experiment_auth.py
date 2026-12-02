import base64
import json
import unittest
from app.experiment_auth import allowed_experiment

class ExperimentAuthTests(unittest.TestCase):
    def principal(self, client="benchmark", role="Benchmark.Run"):
        return base64.b64encode(json.dumps({"claims":[{"typ":"azp","val":client},{"typ":"roles","val":role}]}).encode()).decode()

    def test_allowed(self):
        self.assertTrue(allowed_experiment(self.principal(), "benchmark", "true"))

    def test_denied(self):
        for principal, client, enabled in [
            (None,"benchmark","true"),
            ("invalid","benchmark","true"),
            (self.principal("other"),"benchmark","true"),
            (self.principal(role="other"),"benchmark","true"),
            (self.principal(),None,"true"),
            (self.principal(),"benchmark","false"),
        ]:
            with self.subTest(principal=principal,client=client,enabled=enabled):
                self.assertFalse(allowed_experiment(principal,client,enabled))
