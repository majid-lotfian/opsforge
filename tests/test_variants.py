import unittest
from app.variants import VARIANTS, lexical_rank

class VariantTests(unittest.TestCase):
    def test_one_factor(self):
        baseline = VARIANTS["baseline"]
        for name, variant in VARIANTS.items():
            differing={k for k in vars(baseline) if getattr(baseline,k)!=getattr(variant,k)}
            expected={"baseline":set(),"keyword":{"retrieval"},"complete-evidence":{"evidence"},"investigator-only":{"review"},"llm-only":{"retrieval","review"}}
            self.assertIn(name,expected)
            self.assertEqual(differing,expected[name])

    def test_lexical_rank(self):
        rows = [{"issue_id":1,"title":"other","body":"scheduler"},
                {"issue_id":2,"title":"scheduler","body":""},
                {"issue_id":3,"title":"other","body":""}]
        self.assertEqual([r["issue_id"] for r in lexical_rank(rows, ["scheduler"])], [2,1])
