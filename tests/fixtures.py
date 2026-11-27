# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 웰텍연구소
"""시험용 PDF·이미지를 코드로 만든다. 실제 회사·고객 문서는 쓰지 않는다."""
import os

import pymupdf

MM = 72.0 / 25.4


def font_path():
    """시험용 한글 글꼴. 환경 변수 PDFDOC_TEST_FONT 가 있으면 그것, 없으면 흔한 나눔고딕 위치."""
    cand = [os.environ.get("PDFDOC_TEST_FONT", ""),
            "/Library/Fonts/NanumGothic.ttf",
            os.path.expanduser("~/Library/Fonts/NanumGothic.ttf"),
            "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"]
    for p in cand:
        if p and os.path.isfile(p):
            return p
    return ""


def text_pdf(path, pages, label="DOC", size=(595.276, 841.890)):
    """쪽마다 '<label> page n' 글자와 네모가 있는 PDF."""
    doc = pymupdf.open()
    for i in range(pages):
        p = doc.new_page(width=size[0], height=size[1])
        p.draw_rect(pymupdf.Rect(40, 40, size[0] - 40, size[1] - 40), color=(0, 0, 1), width=2)
        p.insert_text((72, 120), "%s page %d" % (label, i + 1), fontsize=20)
    doc.save(path)
    doc.close()
    return path


def png(path, w, h, rgb=(200, 30, 30), alpha=False):
    """단색 PNG. alpha=True 면 가운데 원만 보이고 나머지는 투명."""
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, w, h), alpha)
    pix.clear_with(0)
    cx, cy, r2 = w / 2, h / 2, (min(w, h) / 2 - 2) ** 2
    for y in range(h):
        for x in range(w):
            inside = (x - cx) ** 2 + (y - cy) ** 2 <= r2
            if alpha:
                pix.set_pixel(x, y, (rgb + (255,)) if inside else (0, 0, 0, 0))
            else:
                pix.set_pixel(x, y, rgb if inside else (255, 255, 255))
    pix.save(path)
    return path


def big_png(path, w, h):
    """해상도 줄이기 시험용 큰 이미지(줄무늬)."""
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, w, h), False)
    pix.clear_with(255)
    for x in range(0, w, 40):
        pix.set_rect(pymupdf.IRect(x, 0, x + 20, h), (30, 90, 160))
    pix.save(path)
    return path


def jpg(path, w, h):
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, w, h), False)
    pix.clear_with(180)
    pix.set_rect(pymupdf.IRect(0, 0, w // 2, h), (40, 160, 60))
    pix.save(path, output="jpg")
    return path


def image_pdf(path, img_a, img_b):
    """0쪽에 이미지 2개, 1쪽에 이미지 1개(같은 이미지 재사용 포함)인 PDF. 기존 스크립트 시험용."""
    doc = pymupdf.open()
    p0 = doc.new_page()
    p0.insert_text((72, 72), "image test", fontsize=14)
    p0.insert_image(pymupdf.Rect(72, 100, 172, 200), filename=img_a)
    p0.insert_image(pymupdf.Rect(300, 100, 400, 150), filename=img_b)
    p1 = doc.new_page()
    p1.insert_image(pymupdf.Rect(72, 100, 172, 200), filename=img_a)
    doc.save(path)
    doc.close()
    return path


def encrypted_pdf(path):
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "secret")
    doc.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="u", owner_pw="o")
    doc.close()
    return path


def make_all(d):
    """시험 자료 전부를 폴더 d 에 만든다. {이름: 경로}"""
    os.makedirs(d, exist_ok=True)
    j = lambda n: os.path.join(d, n)
    f = {}
    f["doc2"] = text_pdf(j("doc2.pdf"), 2, "DOC2")
    f["doc3"] = text_pdf(j("doc3.pdf"), 3, "DOC3")
    f["land"] = text_pdf(j("land.pdf"), 1, "LAND", size=(841.890, 595.276))
    f["tpl"] = text_pdf(j("tpl.pdf"), 1, "TEMPLATE")
    f["cover"] = text_pdf(j("cover.pdf"), 1, "COVER")
    f["divider"] = text_pdf(j("divider.pdf"), 1, "DIVIDER")
    f["stamp"] = png(j("stamp.png"), 120, 120, alpha=True)
    f["img_port"] = png(j("img_port.png"), 200, 300)
    f["img_land"] = png(j("img_land.png"), 300, 200, rgb=(30, 120, 30))
    f["img_big"] = big_png(j("img_big.png"), 3000, 4000)
    f["img_jpg"] = jpg(j("img.jpg"), 240, 320)
    f["img_a"] = png(j("img_a.png"), 64, 64, rgb=(10, 10, 200))
    f["img_b"] = png(j("img_b.png"), 80, 40, rgb=(200, 200, 10))
    f["img_new"] = png(j("img_new.png"), 64, 64, rgb=(10, 180, 10), alpha=True)
    f["imgpdf"] = image_pdf(j("imgpdf.pdf"), f["img_a"], f["img_b"])
    f["enc"] = encrypted_pdf(j("enc.pdf"))
    with open(j("broken.pdf"), "wb") as fp:
        fp.write(b"%PDF-1.7\nnot really a pdf\n")
    f["broken"] = j("broken.pdf")
    return f
