# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 웰텍연구소
"""기존 스크립트(pdfimglist / pdfimgreplace / pdfimgdelete) 결과를 모아 JSON 으로 출력한다.

사용: python3 legacy_compare.py <스크립트 폴더> <작업 폴더>
  작업 폴더에 시험 자료를 만들고, 스크립트를 서버와 같은 명령줄로 실행해 표준 출력과
  결과 PDF 의 이미지 목록을 모은다. 두 스크립트 폴더(예: 서버 판·저장소 판)의 출력을
  diff 로 비교하는 데 쓴다. 출력에서 작업 폴더 경로는 <W> 로 바꾼다.
"""
import hashlib
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fixtures  # noqa: E402


def run(args, w):
    p = subprocess.run([sys.executable] + args, capture_output=True, text=True)
    return {"args": [a.replace(w, "<W>") for a in args[1:]], "rc": p.returncode,
            "stdout": p.stdout.replace(w, "<W>").splitlines()}


def image_rows(stdout):
    rows = [r.split("|") for r in stdout if r.count("|") == 7]
    return rows


def main():
    sdir, w = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    f = fixtures.make_all(os.path.join(w, "src"))
    out = os.path.join(w, "out")
    os.makedirs(out, exist_ok=True)
    s = lambda n: os.path.join(sdir, n)
    r = {}
    r["list"] = run([s("pdfimglist.py"), f["imgpdf"]], w)
    rows = image_rows(r["list"]["stdout"])
    xa = int([x for x in rows if x[0] == "0" and x[1] == "0"][0][2])    # 0쪽 첫 이미지
    xb = int([x for x in rows if x[0] == "0" and x[1] == "1"][0][2])    # 0쪽 둘째 이미지
    r["list_usage"] = run([s("pdfimglist.py")], w)
    r["list_bad"] = run([s("pdfimglist.py"), f["broken"]], w)

    rep = os.path.join(out, "replaced.pdf")
    r["replace"] = run([s("pdfimgreplace.py"), "0", str(xa), f["img_new"], f["imgpdf"], rep], w)
    r["replace_list"] = run([s("pdfimglist.py"), rep], w)
    r["replace_bad"] = run([s("pdfimgreplace.py"), "0", "99999", f["img_new"], f["imgpdf"], os.path.join(out, "x.pdf")], w)
    r["replace_usage"] = run([s("pdfimgreplace.py"), "0"], w)

    dele = os.path.join(out, "deleted.pdf")
    r["delete"] = run([s("pdfimgdelete.py"), "0", str(xb), f["imgpdf"], dele], w)
    r["delete_list"] = run([s("pdfimglist.py"), dele], w)
    r["delete_bad"] = run([s("pdfimgdelete.py"), "a", "b", f["imgpdf"], dele], w)
    r["delete_usage"] = run([s("pdfimgdelete.py")], w)

    for k, p in (("replaced_md5", rep), ("deleted_md5", dele)):
        with open(p, "rb") as fp:
            r[k] = hashlib.md5(fp.read()).hexdigest()
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
