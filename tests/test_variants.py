import unittest
from app.variants import VARIANTS, lexical_rank, review_reasons, optimized_reasons

class VariantTests(unittest.TestCase):
    def test_one_factor(self):
        baseline = VARIANTS["baseline"]
        for name, variant in VARIANTS.items():
            differing={k for k in vars(baseline) if getattr(baseline,k)!=getattr(variant,k)}
            expected={"baseline":set(),"adaptive":{"adaptive"},"optimized":{"adaptive","optimized"},"keyword":{"retrieval"},"complete-evidence":{"evidence"},"investigator-only":{"review"},"llm-only":{"retrieval","review"}}
            self.assertIn(name,expected)
            self.assertEqual(differing,expected[name])

    def test_lexical_rank(self):
        rows = [{"issue_id":1,"title":"other","body":"scheduler"},
                {"issue_id":2,"title":"scheduler","body":""},
                {"issue_id":3,"title":"other","body":""}]
        self.assertEqual([r["issue_id"] for r in lexical_rank(rows, ["scheduler"])], [2,1])

    def test_adaptive_gate(self):
        evidence=[{"issue_number":1}]
        result={"severity":"low","confidence":"high","likely_causes":[{"supporting_issue_numbers":[1]}],"missing_information":[],"recommended_steps":["Check logs"]}
        self.assertEqual(review_reasons(result,evidence,"full_corpus_semantic"),[])
        self.assertIn("severity",review_reasons({**result,"severity":"high"},evidence,"full_corpus_semantic"))
        self.assertIn("unsupported_top_hypothesis",review_reasons(result,[],"full_corpus_semantic"))
        self.assertIn("confidence",review_reasons({**result,"confidence":"low"},evidence,"full_corpus_semantic"))

    def test_optimized_gate(self):
        result={"severity":"medium","confidence":"medium","likely_causes":[{"supporting_issue_numbers":[1]}],"missing_information":["version"],"recommended_steps":["Check logs"]}
        evidence=[{"issue_number":1}]
        self.assertEqual(optimized_reasons(result,evidence,"full_corpus_semantic"),[])
        self.assertIn("severity",optimized_reasons({**result,"severity":"high"},evidence,"full_corpus_semantic"))
        self.assertIn("confidence",optimized_reasons({**result,"confidence":"low"},evidence,"full_corpus_semantic"))
