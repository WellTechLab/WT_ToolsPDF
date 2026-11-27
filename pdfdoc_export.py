#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 웰텍연구소
"""문서관리(CD10-010) PDF 처리 스크립트.

사용: python3 pdfdoc_export.py <작업 JSON 파일>

  - 명령줄 인자는 작업 JSON 파일 경로 하나뿐이다. 파일명·사용자 문자열은 모두 JSON 안에 둔다.
  - 표준 출력 첫 줄은 SUCCESS 또는 "ERROR <사유>". SUCCESS 면 다음 줄에 결과 JSON 한 줄.
  - 결과 파일은 작업 JSON 의 workdir 안에만 만든다(이름은 호출 측이 정한 outname).
  - 같은 작업 JSON 과 같은 입력 파일이면 같은 결과 파일을 만든다(날짜·시각을 스스로 넣지 않음).

action
  info   : {"file", "ext"}  ->  {"pages": n, "type": "pdf"|"png"|"jpg"}
  export : {"mode": "S"|"M", "zip", "font", "resolution", "workdir", "company",
            "cover", "divider", "items": [...], "outname"}
           ->  {"files": [{"name", "pages", "size"}], "warnings": [...]}

형식 전체는 schema/job.schema.json, 설명은 README.md 를 본다.
좌표 x, y, width 는 mm(쪽 왼쪽 위 기준), 글자 크기는 pt. 0 이면 기본값을 쓴다.
"""
import json
import os
import re
import shutil
import sys
import zipfile

try:
    import pymupdf
except Exception:  # pragma: no cover
    print("ERROR pymupdf not installed")
    sys.exit(2)

MM = 72.0 / 25.4                       # 1mm (pt)
A4_W, A4_H = 595.276, 841.890          # A4 세로 (pt)
STAMP_MARGIN = 10 * MM                 # 직인 기본 위치의 쪽 가장자리 여백
STAMP_WIDTH_MM = 30                    # 직인 기본 너비
STAMP_DATE_GAP = 4 * MM                # 직인 아래 날짜 글자 기준선까지 거리
STAMP_DATE_SIZE = 8                    # 날짜 글자 크기 (pt)
TPL_TOP, TPL_BOTTOM, TPL_SIDE = 22 * MM, 22 * MM, 15 * MM   # 템플릿 위 문서 배치 영역 여백
TITLE_SIZE = 24                        # 표지·간지 제목 기본 크기 (pt)
FONT_NAME = "dmfont"
SAFE_OUT = re.compile(r"^[A-Za-z0-9_.\-]{1,64}$")
IMAGE_EXT = ("png", "jpg", "jpeg")
ZIP_TIME = (1980, 1, 1, 0, 0, 0)       # ZIP 안 파일 시각 고정 (같은 입력 -> 같은 결과)


class JobError(Exception):
    """사용자에게 돌려줄 짧은 사유."""


def fail(msg):
    msg = str(msg).replace("\r", " ").replace("\n", " ")[:200]
    sys.stdout.write("ERROR " + msg + "\n")
    sys.stdout.flush()
    sys.exit(2)


# ---------------------------------------------------------------------------
# 입력 값 읽기
# ---------------------------------------------------------------------------
def as_num(v, default=0.0):
    if isinstance(v, bool):
        return default
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.strip())
        except ValueError:
            return default
    return default


def as_bool(v, default=False):
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        s = v.strip().upper()
        if s in ("T", "TRUE", "Y", "1"):
            return True
        if s in ("F", "FALSE", "N", "0"):
            return False
    if isinstance(v, (int, float)):
        return v != 0
    return default


def as_str(v):
    return v if isinstance(v, str) else ""


def norm_ext(ext, path=""):
    e = as_str(ext).lower().lstrip(".")
    if not e and path:
        e = os.path.splitext(path)[1].lower().lstrip(".")
    return "jpg" if e == "jpeg" else e


def out_path(workdir, name):
    if not SAFE_OUT.match(name or "") or ".." in name:
        raise JobError("bad outname")
    return os.path.join(workdir, name)


# ---------------------------------------------------------------------------
# 파일 열기
# ---------------------------------------------------------------------------
def load_pixmap(path, max_dpi, page_w, page_h):
    """이미지를 읽어, 쪽에 꽉 채웠을 때 max_dpi 를 넘으면 줄인 Pixmap 을 돌려준다."""
    pix = pymupdf.Pixmap(path)
    if pix.colorspace and pix.colorspace.n not in (1, 3):   # CMYK 등은 RGB 로
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    if max_dpi and max_dpi > 0 and pix.width > 0 and pix.height > 0:
        scale = min(page_w / pix.width, page_h / pix.height)      # pt / px
        dpi = 72.0 / scale
        if dpi > max_dpi:
            f = max_dpi / dpi
            w, h = max(1, int(round(pix.width * f))), max(1, int(round(pix.height * f)))
            pix = pymupdf.Pixmap(pix, w, h, None)
    return pix


def image_to_pdf(path, max_dpi):
    """이미지 한 장을 A4 한 쪽 PDF 로. 가로가 긴 이미지는 A4 가로. 비율 유지, 가운데."""
    probe = pymupdf.Pixmap(path)
    landscape = probe.width > probe.height
    probe = None
    pw, ph = (A4_H, A4_W) if landscape else (A4_W, A4_H)
    pix = load_pixmap(path, max_dpi, pw, ph)
    doc = pymupdf.open()
    page = doc.new_page(width=pw, height=ph)
    page.insert_image(page.rect, pixmap=pix, keep_proportion=True)
    return doc


def open_source(path, ext, max_dpi=0):
    """문서·양식 파일을 PDF Document 로 연다. PNG·JPG 는 A4 한 쪽으로 바꾼다."""
    path = as_str(path)
    if not path or not os.path.isfile(path):
        raise JobError("file not found")
    ext = norm_ext(ext, path)
    if ext == "pdf":
        try:
            doc = pymupdf.open(path, filetype="pdf")
        except Exception:
            raise JobError("broken pdf")
        if doc.needs_pass:
            doc.close()
            raise JobError("encrypted pdf")
        if doc.page_count <= 0:
            doc.close()
            raise JobError("empty pdf")
        return doc
    if ext in IMAGE_EXT:
        try:
            return image_to_pdf(path, max_dpi)
        except JobError:
            raise
        except Exception:
            raise JobError("broken image")
    raise JobError("unsupported ext")


# ---------------------------------------------------------------------------
# 글자
# ---------------------------------------------------------------------------
class Ctx:
    def __init__(self, job):
        self.font_path = as_str(job.get("font"))
        self.font = None
        self.warnings = []
        if self.font_path and os.path.isfile(self.font_path):
            try:
                self.font = pymupdf.Font(fontfile=self.font_path)
            except Exception:
                self.font = None
        if self.font is None:
            self.warn("글꼴 파일 없음: 한글이 보이지 않을 수 있음")
        self.company = as_str(job.get("company"))
        self.resolution = as_num(job.get("resolution"), 0)

    def warn(self, msg):
        if msg not in self.warnings:
            self.warnings.append(msg)

    def fontname(self, page):
        if self.font is None:
            return "helv"
        page.insert_font(fontname=FONT_NAME, fontfile=self.font_path)
        return FONT_NAME

    def width(self, s, size):
        if self.font is not None:
            return self.font.text_length(s, fontsize=size)
        return pymupdf.get_text_length(s, fontname="helv", fontsize=size)

    def text(self, page, x, y, s, size=10, align="left"):
        """기준선 (x, y) 에 한 줄. align: left / center / right."""
        if not s:
            return
        w = self.width(s, size)
        if align == "center":
            x -= w / 2
        elif align == "right":
            x -= w
        page.insert_text((x, y), s, fontname=self.fontname(page), fontsize=size, color=(0, 0, 0))

    def title(self, page, title, x_mm, y_mm, size):
        """표지·간지 제목. x 가 0 이면 가운데 정렬, y 가 0 이면 쪽 세로 가운데."""
        if not title:
            return
        size = size if size > 0 else TITLE_SIZE
        r = page.rect
        fn = self.fontname(page)
        if x_mm > 0:
            rect = pymupdf.Rect(x_mm * MM, 0, r.width - TPL_SIDE, r.height)
            align = pymupdf.TEXT_ALIGN_LEFT
        else:
            rect = pymupdf.Rect(TPL_SIDE, 0, r.width - TPL_SIDE, r.height)
            align = pymupdf.TEXT_ALIGN_CENTER
        rect.y0 = y_mm * MM if y_mm > 0 else r.height / 2 - size
        rc = page.insert_textbox(rect, title, fontname=fn, fontsize=size, align=align, color=(0, 0, 0))
        if rc < 0:
            self.warn("제목이 쪽에 다 들어가지 않음: " + title[:40])


def subst(fmt, ctx, item, page_no=None, total=None):
    s = as_str(fmt)
    s = s.replace("{Company}", ctx.company)
    s = s.replace("{Title}", as_str(item.get("title")))
    s = s.replace("{Category}", as_str(item.get("category")))
    if page_no is not None:
        s = s.replace("{Page}", str(page_no)).replace("{Total}", str(total))
    return s


# ---------------------------------------------------------------------------
# 양식·템플릿·원본 대조필
# ---------------------------------------------------------------------------
def form_page(ctx, form):
    """양식(표지·간지·템플릿) 첫 쪽만 담은 한 쪽 Document."""
    src = open_source(form.get("file"), form.get("ext"), ctx.resolution)
    out = pymupdf.open()
    out.insert_pdf(src, from_page=0, to_page=0)
    src.close()
    return out


def apply_template(ctx, doc, item):
    """템플릿 쪽 위에 문서 쪽을 하나씩 줄여 얹고 머리말·꼬리말·쪽 번호를 넣는다."""
    tpl = item["template"]
    tsrc = form_page(ctx, tpl)
    tr = tsrc[0].rect
    out = pymupdf.open()
    total = doc.page_count
    area = pymupdf.Rect(TPL_SIDE, TPL_TOP, tr.width - TPL_SIDE, tr.height - TPL_BOTTOM)
    for i in range(total):
        page = out.new_page(width=tr.width, height=tr.height)
        page.show_pdf_page(page.rect, tsrc, 0)
        page.show_pdf_page(area, doc, i, keep_proportion=True)
        hdr = subst(tpl.get("header"), ctx, item)
        ftr = subst(tpl.get("footer"), ctx, item)
        pn = subst(tpl.get("pagenum"), ctx, item, i + 1, total)
        if hdr:
            ctx.text(page, tr.width / 2, 12 * MM, hdr, 9, "center")
        if ftr:
            ctx.text(page, TPL_SIDE, tr.height - 8 * MM, ftr, 8, "left")
        if pn:
            ctx.text(page, tr.width / 2, tr.height - 12 * MM, pn, 9, "center")
    tsrc.close()
    doc.close()
    return out


def apply_stamp(ctx, doc, stamp):
    """원본 대조필: 직인 PNG 를 쪽 위에 겹쳐 찍고, date 가 있으면 직인 아래에 날짜를 쓴다."""
    path = as_str(stamp.get("file"))
    if not path or not os.path.isfile(path):
        ctx.warn("직인 파일 없음")
        return
    try:
        pix = pymupdf.Pixmap(path)
    except Exception:
        ctx.warn("직인 파일을 읽을 수 없음")
        return
    ratio = pix.height / pix.width if pix.width else 1.0
    pix = None
    width_mm = as_num(stamp.get("width"))
    width = (width_mm if width_mm > 0 else STAMP_WIDTH_MM) * MM
    height = width * ratio
    date = as_str(stamp.get("date"))
    date_h = (STAMP_DATE_GAP + 1 * MM) if date else 0
    sx, sy = as_num(stamp.get("x")), as_num(stamp.get("y"))
    pos = as_str(stamp.get("position")).upper() or "TR"
    if pos not in ("TR", "TL", "BR", "BL"):
        pos = "TR"
    pages = range(doc.page_count) if as_bool(stamp.get("allpages"), True) else range(min(1, doc.page_count))
    xref = 0
    for i in pages:
        page = doc[i]
        r = page.rect
        if sx > 0 or sy > 0:
            x0, y0 = sx * MM, sy * MM
        else:
            x0 = STAMP_MARGIN if pos.endswith("L") else r.width - STAMP_MARGIN - width
            y0 = STAMP_MARGIN if pos.startswith("T") else r.height - STAMP_MARGIN - height - date_h
        rect = pymupdf.Rect(x0, y0, x0 + width, y0 + height)
        if xref:
            page.insert_image(rect, xref=xref, keep_proportion=True, overlay=True)
        else:
            xref = page.insert_image(rect, filename=path, keep_proportion=True, overlay=True)
        if date:   # 직인 아래 가운데. 글자가 직인보다 길어도 쪽 밖으로 나가지 않게
            tw = ctx.width(date, STAMP_DATE_SIZE)
            tx = min(max(x0 + (width - tw) / 2, 2 * MM), r.width - 2 * MM - tw)
            ctx.text(page, tx, y0 + height + STAMP_DATE_GAP, date, STAMP_DATE_SIZE, "left")


def build_item(ctx, item):
    doc = open_source(item.get("file"), item.get("ext"), ctx.resolution)
    if isinstance(item.get("template"), dict):
        doc = apply_template(ctx, doc, item)
    if isinstance(item.get("stamp"), dict):
        apply_stamp(ctx, doc, item["stamp"])
    return doc


# ---------------------------------------------------------------------------
# 저장
# ---------------------------------------------------------------------------
def save_pdf(doc, path):
    """글꼴을 쓴 글자만 남기고(서브셋), 정보 사전(만든 날짜 등)을 비우고 압축 저장.
    같은 내용이면 같은 바이트가 나오게 한다."""
    try:
        doc.subset_fonts()
    except Exception as e:  # 서브셋에 실패해도 결과는 만든다(파일만 커짐)
        sys.stderr.write("subset_fonts: %r\n" % (e,))
    doc.set_metadata({})
    doc.save(path, garbage=4, deflate=True, no_new_id=True)


def file_result(path, name, pages):
    return {"name": name, "pages": pages, "size": os.path.getsize(path)}


def write_zip(zpath, made):
    used = set()
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path, name, _pages, arc in made:
            arc = os.path.basename(arc.replace("\\", "/")) or name
            base, dot, ext = arc.rpartition(".")
            n = 2
            cand = arc
            while cand in used:
                cand = "%s(%d).%s" % (base, n, ext) if dot else "%s(%d)" % (arc, n)
                n += 1
            used.add(cand)
            info = zipfile.ZipInfo(cand, date_time=ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(path, "rb") as f:
                zf.writestr(info, f.read())


# ---------------------------------------------------------------------------
# action
# ---------------------------------------------------------------------------
def do_info(job):
    path, ext = as_str(job.get("file")), norm_ext(job.get("ext"), as_str(job.get("file")))
    if ext in IMAGE_EXT:
        if not os.path.isfile(path):
            raise JobError("file not found")
        try:
            pymupdf.Pixmap(path)
        except Exception:
            raise JobError("broken image")
        return {"pages": 1, "type": ext}
    doc = open_source(path, ext)
    pages = doc.page_count
    doc.close()
    return {"pages": pages, "type": "pdf"}


def do_export(job):
    workdir = as_str(job.get("workdir"))
    if not workdir or not os.path.isdir(workdir):
        raise JobError("workdir")
    ctx = Ctx(job)
    mode = as_str(job.get("mode")).upper()
    items = job.get("items")
    if not isinstance(items, list) or not items or not all(isinstance(i, dict) for i in items):
        raise JobError("no items")
    files = []

    if mode == "M":
        merged = pymupdf.open()
        cover = job.get("cover")
        if isinstance(cover, dict):
            c = form_page(ctx, cover)
            ctx.title(c[0], as_str(cover.get("title")), as_num(cover.get("x")), as_num(cover.get("y")), as_num(cover.get("size")))
            merged.insert_pdf(c)
            c.close()
        divider = job.get("divider")
        for item in items:
            if isinstance(divider, dict):
                d = form_page(ctx, divider)
                ctx.title(d[0], as_str(item.get("title")), as_num(divider.get("x")), as_num(divider.get("y")), as_num(divider.get("size")))
                merged.insert_pdf(d)
                d.close()
            doc = build_item(ctx, item)
            merged.insert_pdf(doc)
            doc.close()
        name = as_str(job.get("outname")) or "merge.pdf"
        path = out_path(workdir, name)
        pages = merged.page_count
        save_pdf(merged, path)
        merged.close()
        files.append(file_result(path, name, pages))

    elif mode == "S":
        made = []
        for idx, item in enumerate(items):
            name = as_str(item.get("outname")) or "item_%04d.pdf" % (idx + 1)
            path = out_path(workdir, name)
            ext = norm_ext(item.get("ext"), as_str(item.get("file")))
            plain = not isinstance(item.get("template"), dict) and not isinstance(item.get("stamp"), dict)
            if name.lower().endswith(".png") and ext == "png" and plain:
                src = as_str(item.get("file"))
                if not os.path.isfile(src):
                    raise JobError("file not found")
                shutil.copyfile(src, path)      # 바꿀 것이 없는 PNG 는 원본 그대로
                pages = 1
            else:
                doc = build_item(ctx, item)
                pages = doc.page_count
                save_pdf(doc, path)
                doc.close()
            made.append((path, name, pages, as_str(item.get("arcname")) or name))
        if as_bool(job.get("zip")):
            zname = as_str(job.get("outname")) or "result.zip"
            zpath = out_path(workdir, zname)
            write_zip(zpath, made)
            for path, _n, _p, _a in made:
                if os.path.abspath(path) != os.path.abspath(zpath):
                    os.remove(path)
            files.append(file_result(zpath, zname, sum(m[2] for m in made)))
        else:
            for path, name, pages, _a in made:
                files.append(file_result(path, name, pages))
    else:
        raise JobError("mode")
    return {"files": files, "warnings": ctx.warnings}


def main():
    if len(sys.argv) != 2:
        fail("usage: pdfdoc_export.py <job.json>")
    try:
        with open(sys.argv[1], "r", encoding="utf-8") as f:
            job = json.load(f)
        if not isinstance(job, dict):
            raise ValueError
    except Exception:
        fail("job read")
    action = job.get("action")
    try:
        if action == "info":
            res = do_info(job)
        elif action == "export":
            res = do_export(job)
        else:
            raise JobError("action")
    except JobError as e:
        fail(str(e))
    except Exception as e:  # 예상하지 못한 오류: 자세한 내용은 표준 오류로만
        sys.stderr.write("pdfdoc_export: %r\n" % (e,))
        fail(type(e).__name__)
    sys.stdout.write("SUCCESS\n")
    sys.stdout.write(json.dumps(res, ensure_ascii=False))
    sys.stdout.write("\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
