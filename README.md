# WT_ToolsPDF

HR 서버가 PDF를 처리할 때 부르는 Python 스크립트 모음입니다. 스크립트는 [PyMuPDF](https://pymupdf.readthedocs.io/)를 쓰고, 라이선스는 **AGPL-3.0-or-later**입니다 ([LICENSE](LICENSE)).

- 서버 프로그램은 PDF 라이브러리 없이 이 스크립트를 따로 실행해 결과를 받습니다. 넘기는 값은 명령줄 인자 또는 작업 JSON 파일입니다.
- 이 저장소 자체가 서버의 `tools/pdf` 폴더입니다. 서버의 `tools/pdf` 폴더를 이 저장소의 clone으로 바꾸면 호출 경로 `./tools/pdf/<스크립트>.py`를 그대로 쓸 수 있습니다.

```
WT_ToolsPDF/                (= 서버의 tools/pdf/)
├── pdfimglist.py           PDF 안 이미지 목록
├── pdfimgreplace.py        PDF 안 이미지 바꾸기
├── pdfimgdelete.py         PDF 안 이미지 지우기
├── pdfdoc_export.py        문서관리: 쪽수 확인, 분리·병합·ZIP·표지·간지·템플릿·원본 대조필
├── requirements.txt
├── schema/job.schema.json  pdfdoc_export.py 작업 JSON 형식
├── tests/                  시험 (시험 자료는 코드로 만듦)
└── docs/                   운영 문서
```

## 설치

Python 3.12 기준입니다 (3.10 이상이면 동작합니다).

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt     # PyMuPDF==1.28.0
```

Ubuntu 서버라면 시스템 Python에 바로 설치해도 됩니다: `sudo apt install python3-pip` → `pip3 install PyMuPDF==1.28.0`

한글을 넣는 기능(표지·간지 제목, 머리말·꼬리말·쪽 번호, 날인 날짜)에는 한글 TTF 글꼴 파일이 있어야 합니다. 예: 나눔고딕(무료 글꼴, Ubuntu `fonts-nanum` 패키지). 글꼴 경로는 코드에 넣지 않고 작업 JSON의 `font`로 받습니다.

## 출력 규칙 (모든 스크립트 공통)

호출 측은 표준 출력의 **각 줄 앞부분이 `SUCCESS` 또는 `ERROR`인지**를 보고 성공·실패를 판단합니다.

| 스크립트 | 성공 | 실패 |
|---|---|---|
| pdfimglist.py | 이미지 한 줄씩 출력하고 **마지막 줄**에 `SUCCESS` | `ERROR` + 사용법 |
| pdfimgreplace.py | `SUCCESS` | `ERROR` + 사용법 |
| pdfimgdelete.py | `SUCCESS: Image deleted and saved to <출력>` | `ERROR: <사유>` + 사용법 |
| pdfdoc_export.py | 첫 줄 `SUCCESS`, 둘째 줄 결과 JSON | 첫 줄 `ERROR <사유>`, 종료 코드 2 |

## pdfimglist.py — 이미지 목록

```sh
python3 pdfimglist.py <PDF 파일>
```

이미지마다 한 줄씩 `쪽 번호|쪽 안 이미지 번호|XREF(객체 번호)|형식|너비|높이|크기(바이트)|이름`을 출력합니다. 쪽 번호와 이미지 번호는 0부터 셉니다.

```
0|0|7|png|64|64|323|fzImg0
0|1|11|png|80|40|247|fzImg1
SUCCESS
```

교체·삭제할 이미지의 XREF는 이 목록에서 고릅니다. 너비·높이·크기를 보고 대상을 찾습니다. 여러 쪽이 같은 XREF를 함께 쓰고 있으면, 교체했을 때 그 쪽들도 모두 바뀝니다.

## pdfimgreplace.py — 이미지 바꾸기

```sh
python3 pdfimgreplace.py <쪽 번호> <XREF> <새 이미지 파일> <입력 PDF> <출력 PDF>
```

## pdfimgdelete.py — 이미지 지우기

```sh
python3 pdfimgdelete.py <쪽 번호> <XREF> <입력 PDF> <출력 PDF>
```

지운 이미지 자리는 PyMuPDF가 1×1 빈 이미지로 바꿉니다. 그래서 이미지 목록에는 너비 1, 높이 1로 남습니다.

## pdfdoc_export.py — 문서관리 (쪽수 확인·추출)

```sh
python3 pdfdoc_export.py <작업 JSON 파일>
```

- 명령줄 인자는 **작업 JSON 파일 경로 하나**만 받습니다. 파일 경로, 제목, 회사명 같은 사용자 문자열은 모두 JSON 안에 넣습니다. 명령줄에 넣지 않으므로 따옴표나 명령 주입 문제가 생기지 않습니다.
- 결과 파일은 JSON의 `workdir` 안에만 만듭니다. 이름은 호출 측이 정한 `outname`이고, 영숫자·`_`·`-`·`.`만 쓸 수 있습니다.
- **같은 입력이면 같은 결과**를 만듭니다. 날짜·시각을 스스로 넣지 않고, PDF 정보 사전(만든 날짜 등)은 비우며, PDF /ID와 ZIP 안 파일 시각은 고정합니다. 날인 날짜는 입력값(`stamp.date`)으로만 받습니다. 그래서 추출 이력을 「다시 만들기」하면 처음과 같은 파일이 나옵니다.
- 형식 전체는 [schema/job.schema.json](schema/job.schema.json)에 있습니다.

### action `info` — 종류·쪽수

```json
{"action": "info", "file": "/data/upload/a.pdf", "ext": "pdf"}
```

```
SUCCESS
{"pages": 3, "type": "pdf"}
```

PNG·JPG는 1쪽으로 셉니다. 손상된 PDF는 `ERROR broken pdf`, 암호가 걸린 PDF는 `ERROR encrypted pdf`입니다.

### action `export` — 추출

| 키 | 내용 |
|---|---|
| `mode` | `S` 분리(문서마다 파일 하나) / `M` 병합(파일 하나) |
| `zip` | `S`일 때 ZIP 하나로 묶기 |
| `font` | 한글 TTF 경로 (없으면 기본 글꼴을 쓰고 경고) |
| `resolution` | 이미지를 PDF로 바꿀 때 기준 dpi. 이보다 높은 이미지는 줄이고, 낮은 이미지는 키우지 않습니다 |
| `workdir` | 결과를 만들 폴더 |
| `company` | `{Company}` 자리에 넣을 값 |
| `cover` | (`M`) 맨 앞 표지: `file` `ext` `title` `x` `y` `size` |
| `divider` | (`M`) 문서마다 앞에 넣는 간지: `file` `ext` `x` `y` `size` (제목은 각 문서의 `title`) |
| `items[]` | 문서: `file` `ext` `title` `category` `template` `stamp` `outname` `arcname` |
| `outname` | `M` 결과 이름(기본 `merge.pdf`), `S`+ZIP 결과 이름(기본 `result.zip`) |

처리 순서 (문서마다):
1. **열기**: PDF는 그대로 엽니다. PNG·JPG는 A4 한 쪽 PDF로 바꿉니다. 가로가 긴 이미지는 A4 가로로, 비율을 유지해 가운데에 놓습니다.
2. **템플릿** (`template`): 양식 첫 쪽 위에 문서 쪽을 하나씩 줄여 얹습니다(`show_pdf_page`, 벡터 그대로). 배치 영역의 여백은 위·아래 22mm, 좌우 15mm입니다.
   - 머리말 `header`: 위 12mm, 가운데
   - 꼬리말 `footer`: 아래 8mm, 왼쪽
   - 쪽 번호 `pagenum`: 아래 12mm, 가운데
   - 치환할 수 있는 값: `{Company}` `{Title}` `{Category}` `{Page}` `{Total}`
3. **원본 대조필** (`stamp`): 직인 PNG(투명 가능)를 쪽 위에 겹쳐 찍습니다.
   - 위치 `position`: `TR` `TL` `BR` `BL` (가장자리에서 10mm). `x`·`y`(mm)를 주면 그 위치에 찍습니다.
   - 너비 `width`: mm, 기본 30
   - 찍는 쪽 `allpages`: 모든 쪽 / 첫 쪽만
   - `date`: 값이 있으면 직인 아래에 그 글자를 씁니다.

`M`일 때: [표지] + 문서마다 [간지 + 문서] → PDF 하나.
`S`일 때: 문서마다 `outname` 파일 하나. 원본이 PNG이고 `outname`이 `.png`이며 템플릿·날인이 없으면 원본을 그대로 복사합니다. `zip`이면 `arcname`(한글 가능)으로 ZIP 하나를 만들고 낱개 파일은 지웁니다.

좌표·너비는 mm(쪽 왼쪽 위 기준), 글자 크기는 pt입니다. 값이 0이면 기본값을 씁니다(제목 가운데 정렬, 크기 24pt 등).

```json
{
  "action": "export", "mode": "M", "zip": false,
  "font": "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
  "resolution": 200, "workdir": "/var/tmp/job_0001/", "company": "예시 주식회사",
  "cover": {"file": "/data/form/cover.pdf", "ext": "pdf", "title": "입찰 제출 서류", "x": 0, "y": 0, "size": 28},
  "divider": {"file": "/data/form/divider.png", "ext": "png", "x": 0, "y": 0, "size": 0},
  "items": [
    {"sortno": 1, "file": "/data/doc/1.pdf", "ext": "pdf", "title": "사업자등록증", "category": "사업자",
     "template": {"file": "/data/form/tpl.pdf", "ext": "pdf", "header": "{Company}", "footer": "{Title}", "pagenum": "- {Page} / {Total} -"},
     "stamp": {"file": "/data/form/stamp.png", "position": "TR", "x": 0, "y": 0, "width": 30, "allpages": true, "date": "2026-11-27"}}
  ],
  "outname": "merge.pdf"
}
```

```
SUCCESS
{"files": [{"name": "merge.pdf", "pages": 4, "size": 61234}], "warnings": []}
```

`warnings`에는 글꼴 파일 없음, 직인 파일 없음, 제목이 쪽에 다 들어가지 않음 같은 경고가 들어갑니다. 경고가 있어도 결과 파일은 만듭니다. 결과 파일 이름 규칙(순번·회사·카테고리·날짜)과 만료 문서 경고는 호출 측이 정해 넘깁니다.

`ERROR` 사유: `usage` `job read` `action` `mode` `workdir` `no items` `bad outname` `file not found` `broken pdf` `encrypted pdf` `empty pdf` `broken image` `unsupported ext`. 예상하지 못한 오류는 예외 이름만 표준 출력에 쓰고, 자세한 내용은 표준 오류에 씁니다.

## 시험

```sh
.venv/bin/python -m unittest discover -s tests -v
```

- 시험용 PDF·PNG·JPG는 [tests/fixtures.py](tests/fixtures.py)가 임시 폴더에 만듭니다. 실제 문서는 쓰지 않습니다.
- 한글 글꼴은 환경 변수 `PDFDOC_TEST_FONT`로 지정합니다. 지정하지 않으면 흔한 나눔고딕 위치를 찾습니다.
- 넣은 글자를 다시 추출하면 공백이 `\xa0`로 나옵니다. 그래서 시험에서는 이 공백을 보통 공백으로 바꾼 뒤 비교합니다.
- 두 스크립트 폴더(예: 운영 판과 이 저장소 판)의 기존 스크립트 결과를 비교하려면: `python3 tests/legacy_compare.py <스크립트 폴더> <임시 폴더>`를 폴더마다 실행해 출력 JSON을 diff로 비교합니다. 결과 PDF의 md5는 PyMuPDF가 저장할 때마다 /ID를 새로 붙이므로 같은 판끼리도 다릅니다.

## 서버에 두기

서버의 `tools/pdf` 폴더를 이 저장소의 clone으로 둡니다. 서버 프로그램은 `tools` 폴더의 부모 폴더에서 `python3 ./tools/pdf/<스크립트>.py …`로 부릅니다. 자세한 순서는 [docs/배포_안내.md](docs/배포_안내.md)에 있습니다.

```sh
cd <서버의 tools 폴더>
git clone https://github.com/WellTechLab/WT_ToolsPDF.git pdf
cd pdf && git pull         # 이후 갱신
```

## 라이선스

Copyright (C) 2025-2026 웰텍연구소

이 프로그램은 자유 소프트웨어입니다. GNU Affero General Public License 3판 또는 (선택에 따라) 그 이후 판의 조건에 따라 다시 배포하거나 고칠 수 있습니다. 전문은 [LICENSE](LICENSE)에 있습니다. 이 저장소가 쓰는 PyMuPDF도 AGPL-3.0입니다 (Artifex Software).
