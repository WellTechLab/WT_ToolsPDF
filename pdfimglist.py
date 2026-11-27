# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 웰텍연구소
import sys
import pymupdf

def list_image_in_pdf(pdf_document):
    try:
        with pymupdf.open(pdf_document) as doc:
            # Loop through each page in the PDF
            for page_number in range(len(doc)):
                page = doc[page_number]
                images = page.get_images(full=False)  # Get all images on the page
                for img_index, img in enumerate(images):
                    xref = img[0]  # XREF of the image
                    base_image = doc.extract_image(xref)  # Extract image metadata
                    image_bytes = base_image["image"]  # Image binary data
                    image_width = base_image["width"]
                    image_height = base_image["height"]
                    image_format = base_image["ext"]  # Image format (e.g., png, jpeg)
                    image_size = base_image["size"]
                    print(f"{page_number}|", end='')
                    print(f"{img_index}|", end='')
                    print(f"{xref}|", end='')
                    print(f"{image_format}|", end='')
                    print(f"{image_width}|{image_height}|", end='')
                    print(f"{image_size}|{img[7]}")
        print("SUCCESS")
    except :
        print("ERROR")
        howtousage()

def list_xobjects_in_pdf(pdf_document):
    doc = pymupdf.open(pdf_document)
    # Loop through each page
    for page_number in range(len(doc)):
        page = doc.load_page(page_number)
        xobjects = page.get_page_xobjects()
        print(f"XObject Count: {len(xobjects)}")
        if len(xobjects) > 0:
            for xref, xobject in xobjects.items():
                print(f"XObject XREF: {xref}")
                print(f"Type: {xobject['/Type']}")
                print(f"Subtype: {xobject['/Subtype']}")
                print(f"Width: {xobject.get('/Width', 'N/A')}")
                print(f"Height: {xobject.get('/Height', 'N/A')}")
                print(f"ColorSpace: {xobject.get('/ColorSpace', 'N/A')}")
                print(f"BBox: {xobject.get('/BBox', 'N/A')}")
                print("-" * 40)
        else:
            print(f"Page {page_number} has no XObjects.")
    doc.close()

def howtousage():
    print("Usage: python3 pdfimglist.py <PDF File>")
    print("Response: Page No|Image No|XREF(Object ID)|Fromat|Width|height|Size|Ref(O0-Refs)")


if __name__ == '__main__':
    if len(sys.argv) == 2:
        list_image_in_pdf(sys.argv[1])
    else:
        howtousage()

    # Open the PDF file
    #pdf_document = "example.pdf"
    #doc = pymupdf.open(pdf_document)
