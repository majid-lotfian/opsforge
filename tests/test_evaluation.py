import unittest
from evaluation.costs import calculate
from evaluation.audit_labels import audit
from evaluation.answer_review import summarize, DIMENSIONS

class EvaluationTests(unittest.TestCase):
    def test_missing_usage(self):
        result=calculate([{"metrics":{"chat_input_tokens":1000000,"chat_output_tokens":0}}],
                         {"chat_input":2,"chat_output":4,"embedding":1})
        self.assertEqual(result["observed_total"],"2")
        self.assertFalse(result["complete"])
        self.assertEqual(result["missing_rows"]["embedding_tokens"],1)

    def test_coverage(self):
        result=audit([{"id":"1","split":"development","category":"network",
                       "expected_root_cause":"cause","expected_resolution":None}])
        self.assertEqual(result["coverage"]["all"]["both_present"],0)
        self.assertEqual(result["coverage"]["all"]["expected_root_cause_present"],1)

    def test_missing_reference_unscored(self):
        row={"review_id":"a","reference":{},"scores":dict.fromkeys(DIMENSIONS)}
        row["scores"]["root_cause"]=2
        with self.assertRaises(ValueError):
            summarize([row],{"a":{"variant":"baseline","case":"1"}})
