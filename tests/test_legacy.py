# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 웰텍연구소
"""기존 스크립트 3개의 명령줄·출력 형식 시험 (서버 C++ 가 줄 앞 SUCCESS / ERROR 로 판단)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PDF_DIR = os.path.dirname(HERE)   # 저장소 맨 위 = 서버 tools/pdf


class TestLegacy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = tempfile.mkdtemp(prefix="legacy_test_")
        p = subprocess.run([sys.executable, os.path.join(HERE, "legacy_compare.py"), PDF_DIR, cls.w],
                           capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
        cls.r = json.loads(p.stdout)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.w, ignore_errors=True)

    def test_list(self):
        out = self.r["list"]["stdout"]
        self.assertEqual(out[-1], "SUCCESS")              # 이 스크립트는 SUCCESS 를 마지막 줄에 쓴다
        rows = [x.split("|") for x in out[:-1]]
        self.assertEqual([(x[0], x[1]) for x in rows], [("0", "0"), ("0", "1"), ("1", "0")])
        self.assertEqual([x[3] for x in rows], ["png", "png", "png"])
        self.assertEqual(self.r["list_bad"]["stdout"][0], "ERROR")
        self.assertTrue(self.r["list_usage"]["stdout"][0].startswith("Usage: python3 pdfimglist.py"))

    def test_replace(self):
        self.assertEqual(self.r["replace"]["stdout"], ["SUCCESS"])
        self.assertEqual(self.r["replace_list"]["stdout"][-1], "SUCCESS")
        self.assertEqual(self.r["replace_bad"]["stdout"][0], "ERROR")
        self.assertTrue(self.r["replace_usage"]["stdout"][0].startswith("Usage: python3 pdfimgreplace.py"))

    def test_delete(self):
        self.assertTrue(self.r["delete"]["stdout"][0].startswith("SUCCESS: Image deleted"))
        rows = [x.split("|") for x in self.r["delete_list"]["stdout"] if x.count("|") == 7]
        # PyMuPDF delete_image 는 그 이미지를 1x1 빈 이미지로 바꾼다(원래 동작)
        row = [x for x in rows if x[0] == "0" and x[1] == "1"][0]
        self.assertEqual((row[4], row[5]), ("1", "1"))
        self.assertIn(["1", "0"], [x[:2] for x in rows])   # 다른 쪽 이미지는 그대로
        self.assertTrue(self.r["delete_bad"]["stdout"][0].startswith("ERROR: Page Number and Xref must be integers."))
        self.assertEqual(self.r["delete_usage"]["stdout"][1], "[Usage]")


if __name__ == "__main__":
    unittest.main()
