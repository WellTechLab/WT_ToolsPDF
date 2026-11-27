# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 웰텍연구소
import sys
import pymupdf

def delete_image_from_pdf(page_number, target_xref, pdf_path, output_path):
    try:
        # PDF 문서 열기
        with pymupdf.open(pdf_path) as doc:
            # 지정된 페이지 가져오기
            page = doc[page_number]
            
            # 이미지 삭제 실행 (xref 번호 기준)
            page.delete_image(target_xref)
            
            # 변경 사항 저장 (가비지 컬렉션을 위해 정화 옵션 권장)
            doc.save(output_path, garbage=3, deflate=True)
            
        print("SUCCESS: Image deleted and saved to", output_path)
    except Exception as e:
        print(f"ERROR: {e}")
        howtousage()

def howtousage():
    print("\n[Usage]")
    print("python3 pdfimgdelete.py <Page_No> <Image_Xref> <Input_PDF> <Output_PDF>")
    print("\n* Page_No: 0부터 시작하는 페이지 번호")
    print("* Image_Xref: 삭제할 이미지의 객체 번호(xref)")

if __name__ == '__main__':
    # 인자 개수 확인 (스크립트명 포함 5개)
    if len(sys.argv) == 5:
        try:
            p_no = int(sys.argv[1])
            xref = int(sys.argv[2])
            in_pdf = sys.argv[3]
            out_pdf = sys.argv[4]
            
            delete_image_from_pdf(p_no, xref, in_pdf, out_pdf)
        except ValueError:
            print("ERROR: Page Number and Xref must be integers.")
            howtousage()
    else:
        howtousage()