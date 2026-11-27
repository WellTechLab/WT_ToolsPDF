# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 웰텍연구소
"""pdfdoc_export.py 시험. 스크립트를 서버와 같은 방식(명령줄 인자 = 작업 JSON 경로)으로 실행한다.

실행: python -m unittest discover -s tests -v
한글 글꼴: 환경 변수 PDFDOC_TEST_FONT (없으면 흔한 나눔고딕 위치를 찾음)
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

import pymupdf

sys.path.insert(0, os.path.dirname(__file__))
import fixtures  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "pdfdoc_export.py")
MM = fixtures.MM
A4 = (595.276, 841.890)


def norm(s):
    """넣은 글자를 다시 뽑으면 공백이 \\xa0 로 나온다 — 비교 전에 보통 공백으로."""
    return s.replace("\xa0", " ")


def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="pdfdoc_test_")
        cls.f = fixtures.make_all(os.path.join(cls.tmp, "src"))
        cls.font = fixtures.font_path()
        if not cls.font:
            raise unittest.SkipTest("한글 글꼴 없음: PDFDOC_TEST_FONT 를 지정")

    @classmethod
    def tearDownClass(cls):
        if not os.environ.get("PDFDOC_KEEP"):
            shutil.rmtree(cls.tmp, ignore_errors=True)

    def workdir(self, name=None):
        d = tempfile.mkdtemp(prefix=(name or self._testMethodName) + "_", dir=self.tmp)
        return d

    def run_job(self, job, workdir=None):
        wd = workdir or job.get("workdir") or self.workdir()
        path = os.path.join(wd, "job.json")
        with open(path, "w", encoding="utf-8") as fp:
            json.dump(job, fp, ensure_ascii=False)
        p = subprocess.run([sys.executable, SCRIPT, path], capture_output=True, text=True)
        lines = p.stdout.split("\n")
        first = lines[0]
        res = json.loads(lines[1]) if first == "SUCCESS" else None
        return first, res, p

    def export(self, **kw):
        job = {"action": "export", "font": self.font, "company": "가나다 주식회사", "resolution": 200,
               "workdir": self.workdir()}
        job.update(kw)
        first, res, p = self.run_job(job)
        self.assertEqual(first, "SUCCESS", p.stdout + p.stderr)
        return job["workdir"], res

    def page_text(self, path, i):
        with pymupdf.open(path) as d:
            return norm(d[i].get_text())

    def images(self, path, i):
        with pymupdf.open(path) as d:
            return d[i].get_image_info(xrefs=True)


class TestInfo(Base):
    def test_pdf_pages(self):
        first, res, _ = self.run_job({"action": "info", "file": self.f["doc3"], "ext": "pdf"}, self.workdir())
        self.assertEqual(first, "SUCCESS")
        self.assertEqual(res, {"pages": 3, "type": "pdf"})

    def test_image_is_one_page(self):
        for key, ext in (("img_port", "png"), ("img_jpg", "jpg")):
            first, res, _ = self.run_job({"action": "info", "file": self.f[key], "ext": ext}, self.workdir())
            self.assertEqual((first, res), ("SUCCESS", {"pages": 1, "type": ext}))

    def test_errors(self):
        cases = [({"action": "info", "file": self.f["broken"], "ext": "pdf"}, "ERROR broken pdf"),
                 ({"action": "info", "file": self.f["enc"], "ext": "pdf"}, "ERROR encrypted pdf"),
                 ({"action": "info", "file": self.f["doc2"] + ".none", "ext": "pdf"}, "ERROR file not found"),
                 ({"action": "info", "file": self.f["doc2"], "ext": "docx"}, "ERROR unsupported ext"),
                 ({"action": "nothing"}, "ERROR action")]
        for job, want in cases:
            first, _, p = self.run_job(job, self.workdir("err"))
            self.assertEqual(first, want)
            self.assertEqual(p.returncode, 2)

    def test_bad_job_file(self):
        p = subprocess.run([sys.executable, SCRIPT, os.path.join(self.tmp, "none.json")], capture_output=True, text=True)
        self.assertEqual(p.stdout.split("\n")[0], "ERROR job read")
        p = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True)
        self.assertTrue(p.stdout.startswith("ERROR usage"))


class TestMerge(Base):
    def test_merge_cover_divider(self):
        """병합: 표지 + (간지 + 문서) x 2. 이미지 문서는 A4 한 쪽."""
        wd, res = self.export(mode="M", outname="merge.pdf",
                              cover={"file": self.f["cover"], "ext": "pdf", "title": "입찰 제출 서류", "x": 0, "y": 0, "size": 28},
                              divider={"file": self.f["divider"], "ext": "pdf", "x": 0, "y": 0, "size": 0},
                              items=[{"sortno": 1, "file": self.f["doc2"], "ext": "pdf", "title": "사업자등록증", "category": "사업자"},
                                     {"sortno": 2, "file": self.f["img_port"], "ext": "png", "title": "납세 증명서", "category": "세금"}])
        out = os.path.join(wd, "merge.pdf")
        self.assertEqual(res["files"], [{"name": "merge.pdf", "pages": 6, "size": os.path.getsize(out)}])
        self.assertEqual(res["warnings"], [])
        self.assertIn("입찰 제출 서류", self.page_text(out, 0))
        self.assertIn("COVER page 1", self.page_text(out, 0))
        self.assertIn("사업자등록증", self.page_text(out, 1))
        self.assertIn("DOC2 page 2", self.page_text(out, 3))
        self.assertIn("납세 증명서", self.page_text(out, 4))
        self.assertEqual(len(self.images(out, 5)), 1)
        self.assertLess(os.path.getsize(out), 400 * 1024, "글꼴 서브셋이 안 됨")

    def test_title_position_mm(self):
        wd, _ = self.export(mode="M", outname="merge.pdf",
                            cover={"file": self.f["cover"], "ext": "pdf", "title": "왼쪽 제목", "x": 30, "y": 50, "size": 20},
                            items=[{"file": self.f["doc2"], "ext": "pdf", "title": "A"}])
        with pymupdf.open(os.path.join(wd, "merge.pdf")) as d:
            r = d[0].search_for("왼쪽")
        self.assertTrue(r)
        self.assertAlmostEqual(r[0].x0, 30 * MM, delta=2)
        self.assertGreater(r[0].y0, 50 * MM - 2)
        self.assertLess(r[0].y0, 50 * MM + 25)

    def test_cover_from_image(self):
        wd, res = self.export(mode="M", outname="merge.pdf",
                              cover={"file": self.f["img_land"], "ext": "png", "title": "이미지 표지"},
                              items=[{"file": self.f["doc2"], "ext": "pdf", "title": "A"}])
        with pymupdf.open(os.path.join(wd, "merge.pdf")) as d:
            self.assertEqual(d.page_count, 3)
            self.assertAlmostEqual(d[0].rect.width, A4[1], delta=0.5)   # 가로 이미지 -> A4 가로


class TestSplit(Base):
    def test_split_files(self):
        wd, res = self.export(mode="S", zip=False,
                              items=[{"file": self.f["doc3"], "ext": "pdf", "title": "A", "outname": "item_0001.pdf", "arcname": "01_가.pdf"},
                                     {"file": self.f["img_port"], "ext": "png", "title": "B", "outname": "item_0002.png", "arcname": "02_나.png"},
                                     {"file": self.f["img_jpg"], "ext": "jpg", "title": "C", "outname": "item_0003.pdf", "arcname": "03_다.pdf"}])
        names = [x["name"] for x in res["files"]]
        self.assertEqual(names, ["item_0001.pdf", "item_0002.png", "item_0003.pdf"])
        self.assertEqual([x["pages"] for x in res["files"]], [3, 1, 1])
        self.assertEqual(md5(os.path.join(wd, "item_0002.png")), md5(self.f["img_port"]))   # 바꿀 것 없는 PNG 는 원본 그대로
        with pymupdf.open(os.path.join(wd, "item_0003.pdf")) as d:
            self.assertEqual(tuple(round(v, 1) for v in d[0].rect[2:]), (round(A4[0], 1), round(A4[1], 1)))

    def test_zip(self):
        wd, res = self.export(mode="S", zip=True, outname="result.zip",
                              items=[{"file": self.f["doc2"], "ext": "pdf", "title": "A", "outname": "item_0001.pdf", "arcname": "01_가나다_사업자.pdf"},
                                     {"file": self.f["doc3"], "ext": "pdf", "title": "B", "outname": "item_0002.pdf", "arcname": "01_가나다_사업자.pdf"},
                                     {"file": self.f["img_port"], "ext": "png", "title": "C", "outname": "item_0003.png", "arcname": "../03_그림.png"}])
        self.assertEqual(len(res["files"]), 1)
        self.assertEqual(res["files"][0]["name"], "result.zip")
        self.assertEqual(res["files"][0]["pages"], 6)
        with zipfile.ZipFile(os.path.join(wd, "result.zip")) as z:
            self.assertEqual(z.namelist(), ["01_가나다_사업자.pdf", "01_가나다_사업자(2).pdf", "03_그림.png"])
            self.assertTrue(all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in z.infolist()))
        self.assertEqual(sorted(os.listdir(wd)), ["job.json", "result.zip"])   # 낱개 파일은 지움

    def test_bad_outname(self):
        for bad in ("../x.pdf", "a/b.pdf", "한글.pdf", ""):
            job = {"action": "export", "mode": "M", "font": self.font, "workdir": self.workdir("bad"), "outname": bad or "x y.pdf",
                   "items": [{"file": self.f["doc2"], "ext": "pdf"}]}
            first, _, _ = self.run_job(job)
            self.assertEqual(first, "ERROR bad outname")

    def test_bad_mode_workdir_items(self):
        wd = self.workdir("bad")
        base = {"action": "export", "font": self.font, "workdir": wd, "items": [{"file": self.f["doc2"], "ext": "pdf"}]}
        self.assertEqual(self.run_job(dict(base, mode="X"), wd)[0], "ERROR mode")
        self.assertEqual(self.run_job(dict(base, mode="M", workdir=wd + "/none"), wd)[0], "ERROR workdir")
        self.assertEqual(self.run_job(dict(base, mode="M", items=[]), wd)[0], "ERROR no items")
        self.assertEqual(self.run_job(dict(base, mode="M", items=[{"file": self.f["enc"], "ext": "pdf"}]), wd)[0], "ERROR encrypted pdf")


class TestTemplate(Base):
    def test_template_header_footer_pagenum(self):
        """PDF 안 PDF(show_pdf_page): 템플릿 위에 문서 쪽을 얹고 치환 글자를 넣는다."""
        tpl = {"file": self.f["tpl"], "ext": "pdf", "header": "{Company} - {Category}",
               "footer": "{Title} 사본", "pagenum": "- {Page} / {Total} -"}
        wd, res = self.export(mode="M", outname="merge.pdf",
                              items=[{"file": self.f["doc3"], "ext": "pdf", "title": "법인 등기", "category": "등기", "template": tpl},
                                     {"file": self.f["land"], "ext": "pdf", "title": "가로 문서", "category": "기타", "template": tpl}])
        out = os.path.join(wd, "merge.pdf")
        self.assertEqual(res["files"][0]["pages"], 4)
        t = self.page_text(out, 1)
        for s in ("TEMPLATE page 1", "DOC3 page 2", "가나다 주식회사 - 등기", "법인 등기 사본", "- 2 / 3 -"):
            self.assertIn(s, t)
        t = self.page_text(out, 3)
        self.assertIn("LAND page 1", t)
        self.assertIn("- 1 / 1 -", t)
        with pymupdf.open(out) as d:
            r = d[3].search_for("LAND page 1")[0]
            area = pymupdf.Rect(15 * MM, 22 * MM, A4[0] - 15 * MM, A4[1] - 22 * MM)
            self.assertTrue(area.contains(r), "문서가 템플릿 배치 영역 밖")

    def test_template_from_image(self):
        tpl = {"file": self.f["img_port"], "ext": "png", "header": "", "footer": "", "pagenum": "{Page}"}
        wd, res = self.export(mode="S", items=[{"file": self.f["doc2"], "ext": "pdf", "title": "A", "template": tpl, "outname": "item_0001.pdf"}])
        self.assertEqual(res["files"][0]["pages"], 2)
        self.assertIn("DOC2 page 2", self.page_text(os.path.join(wd, "item_0001.pdf"), 1))


class TestStamp(Base):
    def stamp_rects(self, path):
        with pymupdf.open(path) as d:
            return [[pymupdf.Rect(i["bbox"]) for i in p.get_image_info()] for p in d]

    def one(self, stamp, src="doc2"):
        wd, res = self.export(mode="S", items=[{"file": self.f[src], "ext": "pdf", "title": "A", "stamp": stamp, "outname": "item_0001.pdf"}])
        return os.path.join(wd, "item_0001.pdf"), res

    def test_positions(self):
        W, H, m, w = A4[0], A4[1], 10 * MM, 30 * MM
        dh = 5 * MM   # 날짜 자리
        want = {"TR": (W - m - w, m), "TL": (m, m), "BR": (W - m - w, H - m - w - dh), "BL": (m, H - m - w - dh)}
        for pos, (x0, y0) in want.items():
            out, _ = self.one({"file": self.f["stamp"], "position": pos, "x": 0, "y": 0, "width": 30, "allpages": True, "date": "2026-11-27"})
            for rects in self.stamp_rects(out):
                self.assertEqual(len(rects), 1)
                self.assertAlmostEqual(rects[0].x0, x0, delta=0.5, msg=pos)
                self.assertAlmostEqual(rects[0].y0, y0, delta=0.5, msg=pos)
                self.assertAlmostEqual(rects[0].width, w, delta=0.5)
            self.assertIn("2026-11-27", self.page_text(out, 1))

    def test_direct_mm_and_size_first_page(self):
        out, _ = self.one({"file": self.f["stamp"], "position": "TR", "x": 100, "y": 150, "width": 45, "allpages": False, "date": ""}, "doc3")
        rects = self.stamp_rects(out)
        self.assertEqual([len(r) for r in rects], [1, 0, 0])
        self.assertAlmostEqual(rects[0][0].x0, 100 * MM, delta=0.5)
        self.assertAlmostEqual(rects[0][0].y0, 150 * MM, delta=0.5)
        self.assertAlmostEqual(rects[0][0].width, 45 * MM, delta=0.5)
        self.assertNotIn("2026", self.page_text(out, 0))

    def test_transparent_png_and_bool_text(self):
        out, _ = self.one({"file": self.f["stamp"], "position": "bl", "width": 30, "allpages": "T", "date": "원본대조필 2026.11.27"}, "doc3")
        with pymupdf.open(out) as d:
            xrefs = {x[0] for p in d for x in p.get_images(full=True)}
            self.assertEqual(len(xrefs), 1, "직인 이미지는 한 번만 넣고 재사용")
            smask = d.xref_get_key(xrefs.pop(), "SMask")
            self.assertEqual(smask[0], "xref", "투명 PNG 의 알파가 없음")
        self.assertEqual([len(r) for r in self.stamp_rects(out)], [1, 1, 1])
        self.assertIn("원본대조필 2026.11.27", self.page_text(out, 2))

    def test_long_date_stays_on_page(self):
        date = "원본대조필 확인 2026년 11월 27일 담당 확인"
        for pos in ("BR", "BL"):
            out, _ = self.one({"file": self.f["stamp"], "position": pos, "width": 20, "date": date})
            with pymupdf.open(out) as d:
                r = d[0].search_for("2026")
                self.assertTrue(r)
                words = [w for w in d[0].get_text("words") if "원본대조필" in w[4] or "확인" in w[4]]
                self.assertGreaterEqual(min(w[0] for w in words), 0)
                self.assertLessEqual(max(w[2] for w in words), d[0].rect.width)

    def test_stamp_on_template_and_merge(self):
        tpl = {"file": self.f["tpl"], "ext": "pdf", "header": "{Title}", "footer": "", "pagenum": ""}
        wd, res = self.export(mode="M", outname="merge.pdf",
                              items=[{"file": self.f["img_port"], "ext": "png", "title": "이미지 문서", "template": tpl,
                                      "stamp": {"file": self.f["stamp"], "position": "TR", "width": 25, "date": "2026-11-27"}}])
        rects = self.stamp_rects(os.path.join(wd, "merge.pdf"))[0]
        self.assertEqual(len(rects), 2)   # 템플릿 위에 얹은 이미지 문서 1 + 직인 1
        stamp = [r for r in rects if abs(r.width - 25 * MM) < 0.5]
        self.assertEqual(len(stamp), 1)
        self.assertAlmostEqual(stamp[0].x1, A4[0] - 10 * MM, delta=0.5)
        self.assertAlmostEqual(stamp[0].y0, 10 * MM, delta=0.5)

    def test_missing_stamp_warns(self):
        out, res = self.one({"file": self.f["stamp"] + ".none", "position": "TR"})
        self.assertEqual(res["warnings"], ["직인 파일 없음"])
        self.assertEqual(sum(len(r) for r in self.stamp_rects(out)), 0)


class TestImage(Base):
    def test_image_to_a4_orientation(self):
        wd, _ = self.export(mode="S", items=[
            {"file": self.f["img_port"], "ext": "png", "title": "A", "outname": "a.pdf"},
            {"file": self.f["img_land"], "ext": "png", "title": "B", "outname": "b.pdf"}])
        with pymupdf.open(os.path.join(wd, "a.pdf")) as d:
            self.assertAlmostEqual(d[0].rect.width, A4[0], delta=0.5)
            bbox = pymupdf.Rect(d[0].get_image_info()[0]["bbox"])
            self.assertAlmostEqual(bbox.width / bbox.height, 200 / 300, delta=0.01)   # 비율 유지
        with pymupdf.open(os.path.join(wd, "b.pdf")) as d:
            self.assertAlmostEqual(d[0].rect.width, A4[1], delta=0.5)

    def test_resolution_downscale(self):
        """큰 이미지는 resolution(dpi) 기준으로 줄인다. 작은 이미지는 키우지 않는다."""
        for dpi in (150, 300):
            wd, _ = self.export(mode="S", resolution=dpi, items=[{"file": self.f["img_big"], "ext": "png", "title": "A", "outname": "a.pdf"}])
            with pymupdf.open(os.path.join(wd, "a.pdf")) as d:
                info = d[0].get_image_info()[0]
                eff = info["width"] / (pymupdf.Rect(info["bbox"]).width / 72)
                self.assertLessEqual(eff, dpi + 1)
                self.assertGreater(eff, dpi - 5)
        wd, _ = self.export(mode="S", resolution=600, items=[{"file": self.f["img_port"], "ext": "png", "title": "A", "outname": "a.pdf"}])
        with pymupdf.open(os.path.join(wd, "a.pdf")) as d:
            self.assertEqual(d[0].get_image_info()[0]["width"], 200)


class TestMisc(Base):
    def test_no_font_warning(self):
        wd, res = self.export(mode="M", outname="m.pdf", font="/none/font.ttf",
                              items=[{"file": self.f["doc2"], "ext": "pdf", "title": "A",
                                      "stamp": {"file": self.f["stamp"], "date": "2026-11-27"}}])
        self.assertEqual(res["warnings"], ["글꼴 파일 없음: 한글이 보이지 않을 수 있음"])

    def test_same_input_same_output(self):
        """추출 이력 '다시 만들기': 같은 작업 JSON 이면 결과 파일 바이트가 같아야 한다."""
        tpl = {"file": self.f["tpl"], "ext": "pdf", "header": "{Company}", "footer": "{Title}", "pagenum": "{Page}/{Total}"}
        st = {"file": self.f["stamp"], "position": "BR", "width": 30, "allpages": True, "date": "2026-11-27"}
        jobs = [dict(mode="M", outname="merge.pdf",
                     cover={"file": self.f["cover"], "ext": "pdf", "title": "표지"},
                     divider={"file": self.f["divider"], "ext": "pdf"},
                     items=[{"file": self.f["doc3"], "ext": "pdf", "title": "가", "category": "c", "template": tpl, "stamp": st},
                            {"file": self.f["img_big"], "ext": "png", "title": "나", "stamp": st}]),
                dict(mode="S", zip=True, outname="result.zip",
                     items=[{"file": self.f["doc2"], "ext": "pdf", "title": "가", "stamp": st, "outname": "item_0001.pdf", "arcname": "01_가.pdf"},
                            {"file": self.f["img_port"], "ext": "png", "title": "나", "outname": "item_0002.png", "arcname": "02_나.png"}])]
        for kw in jobs:
            wd1, r1 = self.export(**kw)
            wd2, r2 = self.export(**kw)
            self.assertEqual(r1, r2)
            name = r1["files"][0]["name"]
            self.assertEqual(md5(os.path.join(wd1, name)), md5(os.path.join(wd2, name)), name)


if __name__ == "__main__":
    unittest.main()
