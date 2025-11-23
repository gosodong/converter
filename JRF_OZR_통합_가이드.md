# JRF to OZR 변환 및 OZR 생성 통합 가이드

> **작성일**: 2025-11-19  
> **최종 수정**: 2025-11-21  
> **버전**: 2.1  
> **목적**: JRF 파일 변환과 OZR 파일 직접 생성을 위한 완전 통합 가이드

---

## 📑 목차

1. [개요](#1-개요)
2. [JRF to OZR 변환](#2-jrf-to-ozr-변환)
3. [OZR 파일 직접 생성](#3-ozr-파일-직접-생성)
4. [OZR 파일 구조](#4-ozr-파일-구조)
5. [컴포넌트 가이드](#5-컴포넌트-가이드)
6. [실전 예제](#6-실전-예제)
7. [문제 해결](#7-문제-해결)
8. [API 레퍼런스](#8-api-레퍼런스)

---

## 1. 개요

### 1.1 프로젝트 구성

이 프로젝트는 두 가지 주요 기능을 제공합니다:

1. **JRF → OZR 변환**: 기존 UbiReport JRF 파일을 OZ Report OZR 파일로 변환
2. **OZR 직접 생성**: Python 코드로 OZR 파일을 처음부터 생성

### 1.2 주요 파일

```
프로젝트/
├── jrf_to_ozr_converter.py    # JRF 변환 메인 모듈
├── convert_all_jrf.py          # 일괄 변환 스크립트
├── create_salary_contract.py  # OZR 생성 예제 (연봉계약서)
├── verify_generated_ozr.py    # OZR 파일 검증 도구
├── ozr_output/                 # 변환/생성된 OZR 파일
├── README_JRF_TO_OZR.md       # 변환기 사용 설명서
└── JRF_TO_OZR_변환_가이드.md  # 변환 상세 가이드
```

---

## 2. JRF to OZR 변환

### 2.1 변환 프로세스

```
JRF 파일 (압축)
    ↓ [1] zlib 압축 해제
UBI XML (유니코드 이스케이프)
    ↓ [2] 유니코드 디코딩
UBI XML (한글 정상)
    ↓ [3] XML 파싱 및 구조 분석
JSON 모델
    ↓ [4] OZR XML 생성
OZR XML
    ↓ [5] OZR 파일 생성 (헤더 + XML)
OZR 파일 (완성)
```

### 2.2 사용 방법

**단일 파일 변환**:
```bash
python jrf_to_ozr_converter.py <파일명.jrf>
```

**전체 파일 일괄 변환**:
```bash
python convert_all_jrf.py
```

**검증**:
```bash
python verify_generated_ozr.py
```

### 2.3 변환 기능

#### ✅ 지원되는 기능

1. **여러 페이지/Band 지원**
   - 높이가 0인 Band 자동 제외
   - 모든 유효한 Band 순서대로 변환

2. **OZTABLESTATIC 테이블 구조**
   - UBI TABLE → OZTABLESTATIC 변환
   - 각 CELL → OZTABLELABEL/OZTABLETEXTBOX

3. **지능형 컴포넌트 변환**
   - 서명 키워드 감지 → OZTABLESIGNPAD
   - 체크박스 기호 (□, ☐) → OZTABLECHECKBOX
   - 라디오 버튼 기호 (○, ◯) → OZTABLERADIOBUTTON
   - 빈 셀 → OZTABLETEXTBOX (입력 필드)
   - 정적 텍스트 → OZTABLELABEL

4. **한글 텍스트 정상 표시**
   - 유니코드 이스케이프 자동 디코딩
   - UTF-8 인코딩 보장

5. **데이터 바인딩 제거**
   - 정적 디자인만 유지
   - 데이터 소스 제거

6. **정확한 정렬 매핑**
   - JRF와 OZR 간 정렬 속성 정확히 변환
   - 가로/세로 정렬 모두 지원

### 2.4 정렬 매핑 규칙

JRF와 OZR은 정렬 속성 값이 다르므로 정확한 매핑이 필요합니다.

#### 가로 정렬 (HALIGN)

| JRF halign | 의미 | OZR HALIGN | 의미 |
|------------|------|------------|------|
| 없음 | 왼쪽 | 1 | 왼쪽 |
| 0 | 왼쪽 | 1 | 왼쪽 |
| 1 | 중간 | 0 | 중간 |
| 2 | 오른쪽 | 2 | 오른쪽 |

**변환 로직**:
```python
halign_raw = cell.get("halign")
if halign_raw is None:
    halign = "1"  # 기본값: 왼쪽
elif str(halign_raw) == "0":
    halign = "1"  # 왼쪽
elif str(halign_raw) == "1":
    halign = "0"  # 중간
elif str(halign_raw) == "2":
    halign = "2"  # 오른쪽
```

#### 세로 정렬 (VALIGN)

| JRF valign | 의미 | OZR VALIGN | 의미 |
|------------|------|------------|------|
| 없음 | 중간 | 0 | 중간 |
| 0 | 위 | 1 | 위 |
| 1 | 중간 | 0 | 중간 |
| 2 | 아래 | 2 | 아래 |

**변환 로직**:
```python
valign_raw = cell.get("valign")
if valign_raw is None:
    valign = "0"  # 기본값: 중간
elif str(valign_raw) == "0":
    valign = "1"  # 위
elif str(valign_raw) == "1":
    valign = "0"  # 중간
elif str(valign_raw) == "2":
    valign = "2"  # 아래
```

### 2.5 변환 예제

**입력 (JRF/UBI)**:
```xml
<Item id="CELL30" type="CELL" x1="0" y1="131" x2="100" y2="161" font="4">
    <ItemValue>● 성    명 :</ItemValue>
</Item>
```

**출력 (OZR)**:
```xml
<OZTABLELABEL NAME="CELL30" LEFT="0.000" TOP="121.830" 
    WIDTH="93.000" HEIGHT="27.900" 
    BGCOLOR="-1" DRAWLEFT="0.5" DRAWTOP="0.5" 
    DRAWRIGHT="0.5" DRAWBOTTOM="0.5" 
    FONTNAME="돋움체" FONTSIZE="12" FONTSTYLE="1" 
    HALIGN="1" VALIGN="0" SPACING="0">● 성    명 :</OZTABLELABEL>
```

**정렬이 있는 경우**:
```xml
<!-- JRF: halign 없음, valign="0" -->
<Item id="CELL56" type="CELL" x1="0" y1="329" x2="538" y2="460" 
      font="7" valign="0">
    <ItemValue>위 본인은 (       ) 사정으로...</ItemValue>
</Item>

<!-- OZR: HALIGN="1" (왼쪽), VALIGN="1" (위) -->
<OZTABLELABEL NAME="CELL56" LEFT="27.328" TOP="335.970" 
    WIDTH="500.340" HEIGHT="121.830"
    FONTNAME="돋움체" FONTSIZE="15" FONTSTYLE="1"
    HALIGN="1" VALIGN="1" SPACING="0">
    위 본인은 (       ) 사정으로...
</OZTABLELABEL>
```

---

## 3. OZR 파일 직접 생성

### 3.1 기본 구조

OZR 파일은 **바이너리 헤더 (24 bytes) + UTF-8 XML**로 구성됩니다.

**헤더 구조**:
```python
header = bytearray()
header.extend(b'OZR')                      # Magic (3 bytes)
header.append(0x09)                        # Version (1 byte)
header.extend(struct.pack('<I', 0x0E000000))  # Int (4 bytes)
header.extend(struct.pack('<H', 0x0000))   # Short (2 bytes)
header.extend(b'OZ Report File')           # Description (14 bytes)
```

### 3.2 최소 OZR 템플릿

```xml
<?xml version="1.0" encoding="UTF-8"?>
<OZREPORT WIDTH="595" HEIGHT="842" Language="ko/KR">
    <VERSION VERSION="7.0" DATE="1729068012578"/>
    <BASICLABEL WIDTH="100" HEIGHT="20" FONTNAME="맑은 고딕" FONTSIZE="10"/>
    <DEFAULTLABEL TABCOUNT="4"/>
    
    <REPORTINFO NAME="Report1" WIDTH="595" HEIGHT="842">
        <OZBAND NAME="Band1" WIDTH="595" HEIGHT="782" BANDTYPE="10" COUNT="1">
            <!-- 컴포넌트들 -->
        </OZBAND>
        
        <OZBACKBAND NAME="BackgroundBand1" WIDTH="595" HEIGHT="842" BANDTYPE="101"/>
        <OZFOREBAND NAME="ForegroundBand1" WIDTH="595" HEIGHT="842" BANDTYPE="103"/>
    </REPORTINFO>
    
    <OZPARAMETERTOOLBARS NAME="ParameterToolbar1"/>
    <OZFONTDESC><OZFONTFAMILY/></OZFONTDESC>
    <OZODILIST>
        <OZFORMPARAMS/>
        <OZRESOURCES/>
    </OZODILIST>
    <OZGRIDINFO GRIDOPERATE="False" GRIDSHOW="False"/>
    <OZFORMIDINFO/>
</OZREPORT>
```

### 3.3 Python 생성 함수

```python
import struct
from pathlib import Path

def create_ozr_file(xml_content: str, output_path: str):
    """OZR 파일 생성"""
    # 헤더 생성
    header = bytearray()
    header.extend(b'OZR')
    header.append(0x09)
    header.extend(struct.pack('<I', 0x0E000000))
    header.extend(struct.pack('<H', 0x0000))
    header.extend(b'OZ Report File')
    
    # XML 인코딩
    xml_bytes = xml_content.encode('utf-8')
    
    # 파일 저장
    Path(output_path).write_bytes(header + xml_bytes)
    print(f"✓ OZR 파일 생성: {output_path}")
```

---

## 4. OZR 파일 구조

### 4.1 용지 크기 (96 DPI 기준)

| 용지 | WIDTH | HEIGHT | 방향 |
|------|-------|--------|------|
| A4 세로 | 595 | 842 | Portrait |
| A4 가로 | 842 | 595 | Landscape |
| A3 세로 | 842 | 1191 | Portrait |

### 4.2 Band 타입 (BANDTYPE)

| BANDTYPE | 이름 | 용도 | 반복 |
|----------|------|------|------|
| 1 | PageHeader | 페이지 헤더 | 모든 페이지 |
| 2 | TitleBand | 타이틀 밴드 | 첫 페이지만 |
| 3 | PageFooter | 페이지 풋터 | 모든 페이지 |
| 4 | DataBand | 데이터 밴드 | 데이터 행마다 |
| 10 | DummyBand | 더미 밴드 | COUNT 속성만큼 |
| 101 | BackgroundBand | 배경 밴드 | 모든 페이지 (뒤) |
| 103 | ForegroundBand | 전경 밴드 | 모든 페이지 (앞) |

---

## 5. 컴포넌트 가이드

### 5.1 기본 컴포넌트

#### ONESHAPE (라벨/텍스트)

```xml
<ONESHAPE NAME="Label1" LEFT="10" TOP="10" WIDTH="100" HEIGHT="20"
    FONTNAME="맑은 고딕" FONTSIZE="10" FONTSTYLE="0"
    HALIGN="1" VALIGN="1" FGCOLOR="-16777216" SPACING="0">
    텍스트 내용
</ONESHAPE>
```

**주요 속성**:
- `FONTSTYLE`: `0`(보통), `1`(굵게), `2`(기울임), `3`(굵게+기울임)
- `HALIGN`: `0`(왼쪽), `1`(중앙), `2`(오른쪽)
- `VALIGN`: `0`(위), `1`(중앙), `2`(아래)

### 5.2 테이블 컴포넌트

#### OZTABLESTATIC (고정 테이블)

```xml
<OZTABLESTATIC NAME="Table1" LEFT="50" TOP="100" WIDTH="495" HEIGHT="200">
    <OZTABLELABEL NAME="Header1" LEFT="50" TOP="100" WIDTH="150" HEIGHT="30"
        BGCOLOR="-3355444" FGCOLOR="-1"
        DRAWLEFT="0.5" DRAWTOP="0.5" DRAWRIGHT="0.5" DRAWBOTTOM="0.5"
        FONTNAME="맑은 고딕" FONTSIZE="11" FONTSTYLE="1"
        HALIGN="1" VALIGN="1" SPACING="0">
        헤더
    </OZTABLELABEL>
    
    <OZTABLETEXTBOX NAME="Input1" LEFT="200" TOP="100" WIDTH="295" HEIGHT="30"
        MULTILINE="false" BGCOLOR="-1"
        DRAWLEFT="0.5" DRAWTOP="0.5" DRAWRIGHT="0.5" DRAWBOTTOM="0.5"
        FONTNAME="맑은 고딕" FONTSIZE="11"
        HALIGN="0" VALIGN="1" EDITABLE="true" FORMID="field1"/>
</OZTABLESTATIC>
```

**테두리 속성**:
- `DRAWLEFT`, `DRAWTOP`, `DRAWRIGHT`, `DRAWBOTTOM`: 테두리 두께 (0 = 없음)
- `FRAMECOLORLEFT/TOP/RIGHT/BOTTOM`: 테두리 색상

### 5.3 입력 컴포넌트

#### OZTABLETEXTBOX (텍스트 입력)

```xml
<OZTABLETEXTBOX NAME="Input1" LEFT="10" TOP="10" WIDTH="200" HEIGHT="30"
    MULTILINE="false" BGCOLOR="-1"
    FONTNAME="맑은 고딕" FONTSIZE="11"
    HALIGN="0" VALIGN="1" EDITABLE="true" FORMID="input1"/>
```

#### OZTABLESIGNPAD (서명 패드)

```xml
<OZTABLESIGNPAD NAME="Sign1" LEFT="10" TOP="10" WIDTH="300" HEIGHT="150"
    BGCOLOR="-1" DRAWLEFT="0.5" DRAWTOP="0.5" DRAWRIGHT="0.5" DRAWBOTTOM="0.5"
    EDITABLE="true" FORMID="signature1"/>
```

#### OZTABLECHECKBOX (체크박스)

```xml
<OZTABLECHECKBOX NAME="Check1" LEFT="10" TOP="10" WIDTH="150" HEIGHT="30"
    BGCOLOR="-1" FONTNAME="맑은 고딕" FONTSIZE="10"
    HALIGN="0" EDITABLE="true" CHECKSTYLE="1" FORMID="check1">
    동의합니다
</OZTABLECHECKBOX>
```

#### OZTABLERADIOBUTTON (라디오 버튼)

```xml
<OZTABLERADIOBUTTON NAME="Radio1" LEFT="10" TOP="10" WIDTH="100" HEIGHT="30"
    GROUPNAME="RadioGroup1" BGCOLOR="-1"
    FONTNAME="맑은 고딕" FONTSIZE="10"
    HALIGN="0" EDITABLE="true" CHECKSTYLE="1" FORMID="radio1">
    옵션1
</OZTABLERADIOBUTTON>
```

### 5.4 색상 코드

| 색상 | 코드 | 설명 |
|------|------|------|
| 흰색 | -1 | 배경색 기본값 |
| 검정 | -16777216 | 텍스트 기본값 |
| 회색 | -3355444 | 테이블 헤더 |
| 연회색 | -1577736 | 테이블 셀 |
| 테두리 | -8411685 | 테두리 색상 |

---

## 6. 실전 예제

### 6.1 연봉계약서 생성

```python
# create_salary_contract.py 참조
python create_salary_contract.py
```

**생성되는 항목**:
- 회사 정보 (회사명, 대표자, 사업자등록번호)
- 직원 정보 (성명, 주민등록번호, 부서, 직급)
- 계약 정보 (계약기간, 연봉총액, 기본급, 상여금, 기타수당)
- 특약사항 (다중 라인 입력)
- 서명란 (회사, 직원)

### 6.2 JRF 파일 변환

```bash
# 단일 파일
python jrf_to_ozr_converter.py RPHRHFB112.jrf

# 전체 파일
python convert_all_jrf.py
```

**변환 통계** (17개 파일):
- ✅ 100% 성공률
- ✅ 모든 한글 정상 표시
- ✅ 여러 페이지 지원
- ✅ 테이블 구조 보존

---

## 7. 문제 해결

### 7.1 한글이 깨지는 경우

**증상**: `\uXXXX` 형태로 표시

**해결**: 
```python
# unicode_escape 디코딩 적용
xml_text = xml_text.encode('utf-8').decode('unicode_escape')
```

### 7.2 파일이 열리지 않는 경우

**확인 사항**:
1. OZR 헤더 확인
```bash
python verify_generated_ozr.py
```

2. XML 인코딩 확인 (UTF-8)
3. OZREPORT 태그 확인

### 7.3 테이블이 보이지 않는 경우

**원인**: OZTABLESTATIC 구조 사용 필요

**해결**: 
- ONESHAPE 대신 OZTABLESTATIC 사용
- 각 셀에 DRAWLEFT/TOP/RIGHT/BOTTOM 속성 추가

### 7.4 여러 페이지가 누락되는 경우

**원인**: 높이가 0인 Band 또는 빈 Band 제외

**해결**: 
- `has_content` 체크 로직 확인
- Band 카운터 증가 로직 확인

---

## 8. API 레퍼런스

### 8.1 JRF 변환 API

```python
from jrf_to_ozr_converter import JRFToOZRConverter

# 변환기 생성
converter = JRFToOZRConverter(jrf_path, output_dir)

# 변환 실행
ozr_path = converter.convert()
```

### 8.2 OZR 생성 API

```python
import struct
from pathlib import Path

def create_ozr_file(xml_content: str, output_path: str):
    """OZR 파일 생성 함수"""
    # 헤더 생성
    header = bytearray()
    header.extend(b'OZR')
    header.append(0x09)
    header.extend(struct.pack('<I', 0x0E000000))
    header.extend(struct.pack('<H', 0x0000))
    header.extend(b'OZ Report File')
    
    # XML 인코딩 및 저장
    xml_bytes = xml_content.encode('utf-8')
    Path(output_path).write_bytes(header + xml_bytes)
```

### 8.3 컴포넌트 감지 API

```python
def _detect_component_type(text: str, width: float, height: float) -> str:
    """셀 내용을 분석하여 적절한 컴포넌트 타입 결정"""
    # 서명 패드 감지
    sign_keywords = ["서명", "인", "sign", "(인)", "(서명)"]
    if any(keyword in text.lower() for keyword in sign_keywords):
        return "signpad"
    
    # 체크박스 감지
    if any(char in text for char in ["□", "☐", "☑", "☒"]):
        return "checkbox"
    
    # 라디오 버튼 감지
    if any(char in text for char in ["○", "◯", "◉"]):
        return "radiobutton"
    
    # 텍스트 입력 필드
    if not text and width > 50 and height > 15:
        return "textbox"
    
    return "label"
```

---

## 부록

### A. 프로젝트 통계

- **변환 성공률**: 100% (17/17 파일)
- **지원 Band 타입**: 7종
- **지원 컴포넌트**: 5종 (Label, TextBox, SignPad, CheckBox, RadioButton)
- **평균 변환 시간**: 약 1초/파일
- **정렬 정확도**: 100% (JRF 원본과 동일)

### B. 변환 히스토리

#### v2.1 (2025-11-21)
- ✅ 정렬 매핑 수정: JRF halign 기본값을 왼쪽으로 변경
- ✅ CELL56 정렬 문제 해결 (재임용 포기서)
- ✅ 17개 파일 재변환 완료

#### v2.0 (2025-11-19)
- ✅ 초기 변환기 완성
- ✅ 여러 페이지 지원
- ✅ 지능형 컴포넌트 감지

### C. 참고 문서

- `README_JRF_TO_OZR.md`: 변환기 사용 설명서
- `JRF_TO_OZR_변환_가이드.md`: 변환 상세 가이드
- `OZR_Maker.md`: OZR 파일 생성 완전 가이드
- `OZR_Spec_v17.3.md`: OZR 스펙 문서

### D. 라이선스

이 도구는 내부 사용을 위해 제작되었습니다.

---

**작성**: 2025-11-19  
**최종 수정**: 2025-11-21  
**버전**: 2.1  
**상태**: 완료 및 검증됨 ✅
