# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 웰텍연구소
import sys
import pymupdf

#def replace_image_in_pdf(pdf_path, page_number, old_image_xref, new_image_path, output_path):
def replace_image_in_pdf(page_number, old_image_xref, new_image_path, pdf_path, output_path):
    try:
        with pymupdf.open(pdf_path) as doc:
            page = doc[page_number]

            with open(new_image_path, "rb") as f:
                new_image_data = f.read()

            #page.replace_image(old_image_xref, new_image_data)
            page.replace_image(old_image_xref, filename=new_image_path)
            doc.save(output_path)
        print("SUCCESS")
    except :
        print("ERROR")
        howtousage()

def howtousage():
    print("Usage: python3 pdfimgreplace.py <PDF Page No> <Image Object No> <New_Image File> <Input PDF File> <Output PDF File>")


if __name__ == '__main__':
    if len(sys.argv) == 6:
        #replace_image(sys.argv[1], sys.argv[2])
        replace_image_in_pdf(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5])
    else:
        howtousage()

    #pdf_path = "test.pdf"
    #page_number = 0  # Replace with the actual page number (0-based index)
    #old_image_xref = 5 # Replace with the actual xref of the image to replace
    #new_image_path = "testsign.png"
    #output_path = "test2.pdf"
    #replace_image_in_pdf(pdf_path, page_number, old_image_xref, new_image_path, output_path)