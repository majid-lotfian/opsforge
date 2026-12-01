import json
import unittest
from app.evidence import source_excerpts, evidence_batches

class EvidenceTests(unittest.TestCase):
    def test_complete_source(self):
        comments = [{"comment_id":i,"body":"x"*1500+" END "+str(i)} for i in range(55)]
        row = {"title":"incident","body":"b"*9000}
        excerpts = source_excerpts(row,comments)
        self.assertEqual("".join(v for k,v in excerpts.items() if k.startswith("body:")),row["body"])
        for c in comments:
            self.assertEqual("".join(v for k,v in excerpts.items() if k.startswith(f"comment_{c['comment_id']}:")),c["body"])
        batches = list(evidence_batches(excerpts,4096))
        self.assertGreater(len(batches),1)
        self.assertEqual({k:v for b in batches for k,v in b.items()},excerpts)
        for b in batches:
            self.assertLessEqual(len(json.dumps(b,ensure_ascii=False).encode("utf-8")),4096)

    def test_unicode(self):
        excerpts = source_excerpts({"title":"عنوان","body":"😀"*3000},[])
        batches = list(evidence_batches(excerpts,4096))
        self.assertEqual({k:v for b in batches for k,v in b.items()},excerpts)
