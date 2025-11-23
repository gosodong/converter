"""
JRF to OZR Converter
JRF 파일을 OZR 파일로 변환하는 파이프라인

변환 단계:
1. JRF -> XML (압축 해제)
2. UBI XML 파싱 (구조 분석)
3. OZR XML 생성 (구조 변환)
4. OZR 파일 생성 (압축)
"""

import json
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Any
import xml.etree.ElementTree as ET


class JRFDecompressor:
    """JRF 파일을 XML로 압축 해제"""
    
    @staticmethod
    def decompress(jrf_path: Path) -> str:
        """JRF 파일을 압축 해제하여 XML 문자열 반환"""
        data = jrf_path.read_bytes()
        
        # zlib 압축 해제 시도
        try:
            decompressed = zlib.decompress(data)
        except zlib.error:
            # zlib 헤더 찾기
            headers = [b"\x78\x01", b"\x78\x5E", b"\x78\x9C", b"\x78\xDA"]
            start = -1
            for h in headers:
                idx = data.find(h)
                if idx != -1:
                    start = idx
                    break
            
            if start == -1:
                raise ValueError(f"zlib header not found in {jrf_path.name}")
            
            decompressed = zlib.decompress(data[start:])
        
        # 인코딩 감지 및 디코딩
        xml_text = None
        for enc in ("utf-8", "utf-16", "cp949", "euc-kr", "latin-1"):
            try:
                xml_text = decompressed.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        
        if xml_text is None:
            raise ValueError(f"Failed to decode {jrf_path.name}")
        
        # 유니코드 이스케이프 시퀀스를 실제 문자로 변환
        # \uXXXX 형태를 실제 한글로 변환
        try:
            # unicode_escape로 디코딩 (Python 문자열 리터럴 형식)
            xml_text = xml_text.encode('utf-8').decode('unicode_escape')
        except:
            # 변환 실패 시 원본 그대로 사용
            pass
        
        return xml_text


class UBIXMLParser:
    """UBI XML 구조 파싱"""
    
    @staticmethod
    def parse(xml_text: str) -> Dict[str, Any]:
        """UBI XML을 파싱하여 구조화된 데이터 반환"""
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            # cp949로 재시도
            root = ET.fromstring(xml_text.encode('utf-8'))
        
        model = {
            "report": {},
            "page": {},
            "args": [],
            "dbinfos": [],
            "sqlinfos": [],
            "fonts": [],
            "borders": [],
            "bands": [],
            "components": []
        }
        
        # Report 속성
        if root.tag == "Report":
            model["report"] = root.attrib
        
        # General 정보
        general = root.find("General")
        if general is not None:
            model["general"] = general.attrib
        
        # PageInfo
        page = root.find("PageInfo")
        if page is not None:
            model["page"] = page.attrib
        
        # ArgInfo (파라미터)
        for arg in root.findall("ArgInfo"):
            model["args"].append(arg.attrib)
        
        # DBInfo
        for db in root.findall("DBInfo"):
            model["dbinfos"].append(db.attrib)
        
        # SQLInfo
        for sql in root.findall("SQLInfo"):
            sql_item = sql.attrib.copy()
            
            # SQL 쿼리 텍스트
            sql_text_el = sql.find("Sql")
            if sql_text_el is not None:
                sql_item["sql"] = sql_text_el.text or ""
            
            # 컬럼 정보
            columns = []
            for col in sql.findall("ColumnInfo"):
                columns.append(col.attrib)
            sql_item["columns"] = columns
            
            model["sqlinfos"].append(sql_item)
        
        # FontInfos
        fonts_parent = root.find("FontInfos")
        if fonts_parent is not None:
            for f in fonts_parent.findall("FontInfo"):
                model["fonts"].append(f.attrib)
        
        # BorderInfos
        borders_parent = root.find("BorderInfos")
        if borders_parent is not None:
            for b in borders_parent.findall("BorderInfo"):
                border_props = {}
                for prop in b.findall("Property"):
                    border_props[prop.attrib.get("id", "")] = prop.attrib
                model["borders"].append(border_props)
        
        # BC (Body Content) - Bands and Components
        bc = root.find("BC")
        if bc is not None:
            # Bands (재귀적으로 모든 Band 찾기)
            def parse_band(band_el, parent_items=[]):
                band_data = band_el.attrib.copy()
                band_data["items"] = []
                band_data["tables"] = []
                
                # Band 내 직접 아이템들만 (Comp 내부 제외)
                for item in band_el.findall("Item"):
                    item_data = parse_item(item)
                    band_data["items"].append(item_data)
                
                # Band 내 Comp 처리 (중첩된 Band 내부의 Comp는 제외)
                # 직접 자식 Comp만 찾기
                for comp in band_el.findall("Comp"):
                    comp_type = comp.get("type", "")
                    
                    if comp_type == "TABLE":
                        # TABLE은 별도로 저장
                        table_data = comp.attrib.copy()
                        table_data["type"] = "TABLE"
                        table_data["cells"] = []
                        
                        for item in comp.findall("Item"):
                            item_data = parse_item(item)
                            table_data["cells"].append(item_data)
                        
                        band_data["tables"].append(table_data)
                    elif comp_type == "MDC":
                        # MDC (Multi Data Component) 내부의 Band를 찾아서 처리
                        # MDC 안의 Band는 별도로 파싱되므로 여기서는 건너뜀
                        pass
                    else:
                        # 다른 Comp의 직접 자식 Item만
                        for item in comp.findall("Item"):
                            item_data = parse_item(item)
                            band_data["items"].append(item_data)
                
                return band_data
            
            def parse_item(item_el):
                item_data = item_el.attrib.copy()
                
                # ItemValue
                val_el = item_el.find("ItemValue")
                if val_el is not None and val_el.text:
                    item_data["value"] = val_el.text.strip()
                # colname은 value로 설정하지 않음 (데이터 바인딩 제거)
                
                # ItemExpr
                exprs = []
                for expr in item_el.findall("ItemExpr"):
                    expr_text = expr.text or ""
                    exprs.append({
                        "prop": expr.attrib.get("prop"),
                        "expr": expr_text.strip()
                    })
                item_data["exprs"] = exprs
                
                # 좌표 계산 (x1, y1, x2, y2 -> left, top, width, height)
                if "x1" in item_data and "y1" in item_data:
                    x1 = float(item_data.get("x1", "0"))
                    y1 = float(item_data.get("y1", "0"))
                    x2 = float(item_data.get("x2", "0"))
                    y2 = float(item_data.get("y2", "0"))
                    
                    item_data["left"] = str(x1)
                    item_data["top"] = str(y1)
                    item_data["width"] = str(x2 - x1)
                    item_data["height"] = str(y2 - y1)
                
                return item_data
            
            # 모든 Band 찾기 (재귀적으로 .//Band로 모든 하위 Band 탐색)
            for band in bc.findall(".//Band"):
                band_data = parse_band(band)
                model["bands"].append(band_data)
        
        return model


class OZRGenerator:
    """OZR XML 생성"""
    
    def __init__(self, ubi_model: Dict[str, Any]):
        self.model = ubi_model
        self.form_ids = []  # 입력 컴포넌트 추적
    
    def generate(self) -> str:
        """UBI 모델을 OZR XML로 변환"""
        # 페이지 크기 계산
        # 19.579cm x 27.94cm를 포인트로 변환 (1cm = 28.3465 pt)
        # 19.579cm = 554.995 pt, 27.94cm = 792.001 pt
        page = self.model.get("page", {})
        paper_width_cm = 19.579
        paper_height_cm = 27.94
        paper_width = paper_width_cm * 28.3465  # 554.995 pt
        paper_height = paper_height_cm * 28.3465  # 792.001 pt
        
        # WIDTH, HEIGHT는 paper_width, paper_height와 동일하게 설정
        width = paper_width
        height = paper_height
        
        # XML 생성 - 실제 OZR 구조에 맞춤
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '',
            f'<OZREPORT WIDTH="{width:.3f}" HEIGHT="{height:.3f}" VIRTUALX="0.9" VIRTUALY="0.9" MAPMODE="4" DisplayDPI="96" FontDPI="0" Antialiasing="true" REPORTTYPE="1" GRIDSIZE="0.567, 0.567" JSCRIPTRULE="1" InputVertRule="true" TableBindAndShrink="true" InputVertAlign="true" AdjustLabelCenter="true" InputBoxMultiLineRule="true" InputTextExVertAlign="true" ButtonFlatStyleMouseOver="true" IgnoreTextoutVertMargin="true" SCREENTOOL="1" IGNORENULLDATA="false" Language="ko/KR">',
            '',
            '<VERSION VERSION="7.0" DATE="1729068012578"/>',
            '',
            '<BASICLABEL WIDTH="100" HEIGHT="20" BGCOLOR="-1" TRANSPARENT="false" BackgroundAlpha="255" CLIP="false" DRAWLEFT="1" DRAWTOP="1" DRAWRIGHT="1" DRAWBOTTOM="1" DASHLEFT="" DASHTOP="" DASHRIGHT="" DASHBOTTOM="" DASHOFFSETLEFT="" DASHOFFSETTOP="" DASHOFFSETRIGHT="" DASHOFFSETBOTTOM="" FRAMECOLORLEFT="-16777216" FRAMECOLORTOP="-16777216" FRAMECOLORRIGHT="-16777216" FRAMECOLORBOTTOM="-16777216" FrameDrawingMode="2" RADIUSTOPLEFT="0" RADIUSTOPRIGHT="0" RADIUSBOTTOMRIGHT="0" RADIUSBOTTOMLEFT="0" FGCOLOR="-16777216" FONTNAME="굴림" FONTSIZE="10" FONTSTYLE="0" STRETCHTYPE="1" HALIGN="0" VALIGN="1" TEXTROTATION="0" EFFECT="Basic" SPACING="0.000" FONTSTRETCH="100" WRAPSPACE="0" LEFTMARGIN="2" TOPMARGIN="2" RIGHTMARGIN="2" BOTTOMMARGIN="2" AUTOSIZE="false" AUTOFONTSIZE="false" WORDWRAP="true" WORDWRAPTYPE="1" CRLFTOLF="false" TABCOUNT="4" USEGRADIENT="False" GRADIENTCOLOR="-1" GRADIENTTYPE="6"/>',
            '',
            '<DEFAULTLABEL TABCOUNT="4"/>',
            '',
            f'<REPORTINFO NAME="Report1" ReportVirtualSize="{width:.3f}, {height:.3f}" LEFTMARGIN="0" TOPMARGIN="0" RIGHTMARGIN="0" BOTTOMMARGIN="0" BOOKBINDING="0" SUBDATALIST="" PAPERWIDTH="{paper_width:.3f}" PAPERHEIGHT="{paper_height:.3f}" WIDTH="{width:.3f}" HEIGHT="{height:.3f}">',
            '',
        ]
        
        # Bands 변환
        current_y = 0
        band_names = []
        band_counter = 1  # 실제 생성된 Band 번호
        
        for idx, band in enumerate(self.model.get("bands", [])):
            band_id = band.get("id", f"Band{idx+1}")
            band_title = band.get("title", "")
            band_height = float(band.get("height", "20")) * 0.93
            
            # 높이가 0인 Band는 건너뛰기 (OZ Report에서 지원하지 않음)
            if band_height <= 0:
                continue
            
            # Band 타입 결정 (모두 정적 Band로 변환)
            band_type = "10"  # DummyBand (데이터 반복 없음)
            band_type_name = "OZBAND"
            
            if "header" in band_id.lower() or "header" in band_title.lower():
                band_type = "2"  # TitleBand
            elif "footer" in band_id.lower() or "footer" in band_title.lower():
                band_type = "2"  # TitleBand로 변경
            # data/detail도 DummyBand로 처리 (데이터 바인딩 제거)
            
            band_name = f"Band{band_counter}"
            band_names.append(band_name)
            
            # Band 내 아이템들을 컴포넌트로 변환
            band_items = []
            for item in band.get("items", []):
                comp_xml = self._convert_item_to_component(item)
                if comp_xml:
                    band_items.append(comp_xml)
            
            # Band 내 TABLE들을 개별 컴포넌트로 변환
            for table in band.get("tables", []):
                table_comps = self._convert_table_to_components(table)
                band_items.extend(table_comps)
            
            # items나 tables가 있는 Band만 생성 (빈 Band 제외)
            has_content = len(band.get("items", [])) > 0 or len(band.get("tables", [])) > 0
            
            # 실제 컴포넌트가 있는지 확인 (빈 items 제외)
            has_real_content = len(band_items) > 0
            
            if has_content and has_real_content:
                lines.append(f'<{band_type_name} NAME="{band_name}" WIDTH="{width:.3f}" HEIGHT="{band_height:.3f}" REPEATNUM="1" BANDTYPE="{band_type}" COUNT="3" HEADERDUMMY="" FOOTERDUMMY="">')
                
                # 변환된 컴포넌트가 있으면 추가
                if band_items:
                    for comp_xml in band_items:
                        lines.append('')
                        lines.append(comp_xml)
                
                lines.append('')
                lines.append(f'</{band_type_name}>')
                lines.append('')
                
                current_y += band_height
                band_counter += 1  # Band가 생성될 때만 카운터 증가
        
        # 기본 밴드가 없으면 추가
        if not self.model.get("bands"):
            lines.append(f'<OZBAND NAME="TitleBand1" WIDTH="{width:.3f}" HEIGHT="53.291" BANDTYPE="2" COUNT="1" HEADERDUMMY="" FOOTERDUMMY="">')
            lines.append('')
            lines.append('<ONESHAPE NAME="Label1" LEFT="20" TOP="16" WIDTH="120" HEIGHT="20" SPACING="0">Converted from JRF</ONESHAPE>')
            lines.append('')
            lines.append('</OZBAND>')
            lines.append('')
            
            lines.append(f'<OZBAND NAME="ContentBand1" WIDTH="{width:.3f}" HEIGHT="100" BANDTYPE="10" COUNT="1" HEADERDUMMY="" FOOTERDUMMY="">')
            lines.append('')
            lines.append('<ONESHAPE NAME="Label2" LEFT="20" TOP="20" WIDTH="100" HEIGHT="20" SPACING="0">Content Band</ONESHAPE>')
            lines.append('')
            lines.append('</OZBAND>')
            lines.append('')
        
        # Background/Foreground Bands
        lines.append(f'<OZBACKBAND NAME="BackgroundBand1" WIDTH="{width:.3f}" HEIGHT="{height:.3f}" BANDTYPE="101"/>')
        lines.append('')
        lines.append(f'<OZFOREBAND NAME="ForegroundBand1" WIDTH="{width:.3f}" HEIGHT="{height:.3f}" BANDTYPE="103"/>')
        lines.append('')
        
        lines.append('</REPORTINFO>')
        lines.append('')
        
        # Parameter Toolbars
        lines.append('<OZPARAMETERTOOLBARS NAME="ParameterToolbar1"/>')
        lines.append('')
        
        # Font Description
        lines.append('<OZFONTDESC>')
        lines.append('')
        lines.append('<OZFONTFAMILY/>')
        lines.append('')
        lines.append('</OZFONTDESC>')
        lines.append('')
        
        # 데이터 소스 제거 (정적 디자인만 유지)
        lines.append('<OZODILIST>')
        lines.append('')
        lines.append('<OZFORMPARAMS/>')
        lines.append('')
        lines.append('<OZRESOURCES/>')
        lines.append('')
        lines.append('</OZODILIST>')
        lines.append('')
        
        # Grid Info
        lines.append('<OZGRIDINFO GRIDOPERATE="False" GRIDSHOW="False" GRIDX="0.567" GRIDY="0.567" GRIDTYPE="1"/>')
        lines.append('')
        
        # Form ID Info - 입력 컴포넌트 등록
        lines.append('<OZFORMIDINFO>')
        for form_id in self.form_ids:
            lines.append(f'<OZFORMID FORMID="{form_id["formid"]}" SENDABLE="True" VALUEMEANINGCODE="0" COMPNAME="{form_id["name"]}" COMPTYPE="{form_id["type"]}" CONTAINER=".Report1"/>')
        lines.append('</OZFORMIDINFO>')
        lines.append('')
        
        lines.append('</OZREPORT>')
        
        return '\n'.join(lines)
    
    def _convert_item_to_component(self, item: Dict[str, Any]) -> str:
        """UBI Item을 OZR Component로 변환 (데이터 바인딩 제거, 정적 디자인만)"""
        item_type = item.get("type", "")
        
        # 기본 속성 (포인트를 OZ 단위로 변환)
        left = float(item.get("left", "0")) * 0.93
        top = float(item.get("top", "0")) * 0.93
        width = float(item.get("width", "100")) * 0.93
        height = float(item.get("height", "20")) * 0.93
        
        # 텍스트 값
        value = item.get("value", "")
        name = item.get("id", f"Field{id(item)}")
        
        # 폰트 속성 추출
        font_attrs = self._get_font_attributes(item)
        
        # 모든 타입을 정적 텍스트로 변환 (데이터 바인딩 제거)
        if item_type == "CELL":
            colname = item.get("colname", "")
            colinfo = item.get("colinfo", "")
            display_text = ""
            
            # value가 최우선 (ItemValue)
            if value:
                display_text = value
            elif colinfo:
                # colinfo만 있고 value가 없으면 데이터 필드 (빈 칸)
                display_text = ""
            elif colname:
                # colname만 있는 경우
                if colname.startswith(":"):
                    display_text = ""
                else:
                    # 표현식 정리
                    display_text = colname.replace("'", "").strip()
                    # 함수 호출이나 복잡한 표현식은 빈 칸으로
                    if "(" in display_text or "+" in display_text or "[A]" in display_text:
                        display_text = ""
                    # 단순 필드명도 빈 칸으로
                    elif display_text and not " " in display_text:
                        if all(c.isupper() or c.isdigit() or c == '_' for c in display_text):
                            display_text = ""
            
            return f'<ONESHAPE NAME="{name}" LEFT="{left:.3f}" TOP="{top:.3f}" WIDTH="{width:.3f}" HEIGHT="{height:.3f}" {font_attrs} SPACING="0">{display_text}</ONESHAPE>'
        
        elif item_type == "USERCOLUMN":
            # 사용자 정의 컬럼
            if value:
                display_text = value.replace("'", "").strip()
                
                # 변수나 함수 호출이 포함된 표현식은 제거
                if "(" in display_text or "+" in display_text or "[A]" in display_text or display_text.startswith(":"):
                    display_text = ""
                # 단순 필드명 (공백 없고 대문자+언더스코어)도 제거
                elif display_text and not " " in display_text:
                    if all(c.isupper() or c.isdigit() or c == '_' for c in display_text):
                        display_text = ""
                
                # 빈 칸이 아니면 표시
                if display_text:
                    return f'<ONESHAPE NAME="{name}" LEFT="{left:.3f}" TOP="{top:.3f}" WIDTH="{width:.3f}" HEIGHT="{height:.3f}" {font_attrs} SPACING="0">{display_text}</ONESHAPE>'
            return ""
        
        elif item_type == "TEXT" or item_type == "LABEL":
            # 정적 텍스트
            return f'<ONESHAPE NAME="{name}" LEFT="{left:.3f}" TOP="{top:.3f}" WIDTH="{width:.3f}" HEIGHT="{height:.3f}" {font_attrs} SPACING="0">{value}</ONESHAPE>'
        
        elif item_type == "FIELD":
            # 데이터 필드를 빈 칸으로 변환
            return f'<ONESHAPE NAME="{name}" LEFT="{left:.3f}" TOP="{top:.3f}" WIDTH="{width:.3f}" HEIGHT="{height:.3f}" {font_attrs} SPACING="0"></ONESHAPE>'
        
        elif item_type == "IMAGE":
            # 이미지 - 빈 박스로
            return f'<ONESHAPE NAME="{name}" LEFT="{left:.3f}" TOP="{top:.3f}" WIDTH="{width:.3f}" HEIGHT="{height:.3f}" {font_attrs} SPACING="0"></ONESHAPE>'
        
        elif item_type == "LINE":
            # 라인
            return f'<OZLINE NAME="{name}" LEFT="{left:.3f}" TOP="{top:.3f}" WIDTH="{width:.3f}" HEIGHT="{height:.3f}"/>'
        
        return ""
    
    def _convert_table_to_components(self, table: Dict[str, Any]) -> list:
        """UBI TABLE을 OZTABLESTATIC 구조로 변환 (서명, 체크박스, 라디오버튼 포함)"""
        # TABLE 기본 속성
        left = float(table.get("rx", "0")) * 0.93
        top = float(table.get("ry", "0")) * 0.93
        t_width = float(table.get("rwidth", "100")) * 0.93
        t_height = float(table.get("rheight", "100")) * 0.93
        
        # 페이지 크기 (19.579cm x 27.94cm = 554.995 x 792.001 pt)
        page_width = 19.579 * 28.3465  # 554.995 pt
        page_height = 27.94 * 28.3465  # 792.001 pt
        
        # 테이블을 중앙에 배치하기 위한 여백 계산
        # 좌우 여백: (페이지 너비 - 테이블 너비) / 2
        # 상하 여백: 상단 30pt 정도 여유
        horizontal_margin = max(20, (page_width - t_width) / 2)
        vertical_margin = 30
        
        # 테이블 위치 조정 (원래 위치가 0에 가까우면 중앙 배치)
        if left < 50:  # 원래 왼쪽에 붙어있으면
            left = horizontal_margin
        if top < 50:  # 원래 위쪽에 붙어있으면
            top = vertical_margin
        
        table_name = table.get("id", "Table1")
        cells = table.get("cells", [])
        
        if not cells:
            return []
        
        # OZTABLESTATIC 시작
        lines = [
            f'<OZTABLESTATIC NAME="{table_name}" LEFT="{left:.3f}" TOP="{top:.3f}" WIDTH="{t_width:.3f}" HEIGHT="{t_height:.3f}">'
        ]
        
        # 라디오 버튼 그룹 관리
        radio_group_counter = 1
        
        # 각 셀을 적절한 컴포넌트로 변환
        for idx, cell in enumerate(cells):
            # 셀의 원래 위치 (테이블 내 상대 위치)
            cell_left_rel = float(cell.get("left", "0")) * 0.93
            cell_top_rel = float(cell.get("top", "0")) * 0.93
            cell_width = float(cell.get("width", "100")) * 0.93
            cell_height = float(cell.get("height", "20")) * 0.93
            
            # 테이블의 새 위치를 반영한 절대 위치
            cell_left = left + cell_left_rel
            cell_top = top + cell_top_rel
            
            # 텍스트 값
            value = cell.get("value", "")
            name = cell.get("id", f"Cell{id(cell)}")
            colname = cell.get("colname", "")
            colinfo = cell.get("colinfo", "")
            
            # 폰트 속성 추출
            font_attrs = self._get_font_attributes(cell)
            
            # 테두리 속성 (모두 표시, 검정색)
            border_attrs = 'BGCOLOR="-1" DRAWLEFT="0.5" DRAWTOP="0.5" DRAWRIGHT="0.5" DRAWBOTTOM="0.5" FRAMECOLORLEFT="-16777216" FRAMECOLORTOP="-16777216" FRAMECOLORRIGHT="-16777216" FRAMECOLORBOTTOM="-16777216"'
            
            # 정렬 추출 및 변환
            # JRF -> OZR 매핑
            # JRF halign: 없음=왼쪽, 0=왼쪽, 1=중간, 2=오른쪽
            # OZR HALIGN: 0=중간, 1=왼쪽, 2=오른쪽
            halign_raw = cell.get("halign")
            if halign_raw is None:
                halign = "1"  # 기본값: 왼쪽
            elif str(halign_raw) == "0":
                halign = "1"  # 왼쪽
            elif str(halign_raw) == "1":
                halign = "0"  # 중간
            elif str(halign_raw) == "2":
                halign = "2"  # 오른쪽
            else:
                halign = "1"  # 기본값: 왼쪽
            
            # JRF valign: 없음=중간, 0=위, 1=중간, 2=아래
            # OZR VALIGN: 0=중간, 1=위쪽, 2=아래쪽
            valign_raw = cell.get("valign")
            if valign_raw is None:
                valign = "0"  # 기본값: 중간
            elif str(valign_raw) == "0":
                valign = "1"  # 위쪽
            elif str(valign_raw) == "1":
                valign = "0"  # 중간
            elif str(valign_raw) == "2":
                valign = "2"  # 아래쪽
            else:
                valign = "0"  # 기본값: 중간
            
            # 텍스트 결정 - value가 최우선
            display_text = ""
            if value:
                # ItemValue가 있으면 항상 사용 (colinfo나 colname보다 우선)
                display_text = value
            elif colinfo:
                # colinfo만 있고 value가 없으면 데이터 필드 (빈 칸)
                display_text = ""
            elif colname:
                # colname만 있는 경우
                if colname.startswith(":"):
                    # 데이터 바인딩
                    display_text = ""
                else:
                    # 표현식 정리
                    display_text = colname.replace("'", "").strip()
                    # 함수 호출이나 복잡한 표현식은 빈 칸으로
                    if "(" in display_text or "+" in display_text or "[A]" in display_text:
                        display_text = ""
                    # 단순 필드명도 빈 칸으로
                    elif display_text and not " " in display_text:
                        if all(c.isupper() or c.isdigit() or c == '_' for c in display_text):
                            display_text = ""
            
            # 컴포넌트 타입 결정
            component_type = self._detect_component_type(display_text, cell_width, cell_height)
            
            if component_type == "signpad":
                # 서명 패드 (텍스트 포함)
                formid = f"{name}_sign"
                cell_xml = f'<OZTABLESIGNPAD NAME="{name}" LEFT="{cell_left:.3f}" TOP="{cell_top:.3f}" WIDTH="{cell_width:.3f}" HEIGHT="{cell_height:.3f}" {border_attrs} {font_attrs} HALIGN="{halign}" VALIGN="{valign}" EDITABLE="true" FORMID="{formid}">{display_text}</OZTABLESIGNPAD>'
                lines.append(cell_xml)
                # FORMID 등록
                self.form_ids.append({"formid": formid, "name": name, "type": "SignPad"})
                
            elif component_type == "checkbox":
                # 체크박스
                # 체크박스 기호 제거
                label_text = display_text.replace("□", "").replace("☐", "").replace("☑", "").replace("☒", "").replace("[ ]", "").strip()
                formid = f"{name}_check"
                cell_xml = f'<OZTABLECHECKBOX NAME="{name}" LEFT="{cell_left:.3f}" TOP="{cell_top:.3f}" WIDTH="{cell_width:.3f}" HEIGHT="{cell_height:.3f}" {border_attrs} {font_attrs} HALIGN="{halign}" VALIGN="{valign}" EDITABLE="true" CHECKSTYLE="1" FORMID="{formid}">{label_text}</OZTABLECHECKBOX>'
                lines.append(cell_xml)
                # FORMID 등록
                self.form_ids.append({"formid": formid, "name": name, "type": "InputCheckBox"})
                
            elif component_type == "radiobutton":
                # 라디오 버튼
                # 라디오 버튼 기호 제거
                label_text = display_text.replace("○", "").replace("◯", "").replace("◉", "").replace("●", "").replace("( )", "").strip()
                group_name = f"RadioButtonGroup{radio_group_counter}"
                formid = f"{name}_radio"
                cell_xml = f'<OZTABLERADIOBUTTON NAME="{name}" LEFT="{cell_left:.3f}" TOP="{cell_top:.3f}" WIDTH="{cell_width:.3f}" HEIGHT="{cell_height:.3f}" GROUPNAME="{group_name}" {border_attrs} {font_attrs} HALIGN="{halign}" VALIGN="{valign}" EDITABLE="true" CHECKSTYLE="1" FORMID="{formid}">{label_text}</OZTABLERADIOBUTTON>'
                lines.append(cell_xml)
                # FORMID 등록
                self.form_ids.append({"formid": formid, "name": name, "type": "InputRadioButton"})
                
            elif component_type == "textbox":
                # 텍스트 입력 필드 (데이터 필드)
                formid = f"{name}_text"
                cell_xml = f'<OZTABLETEXTBOX NAME="{name}" LEFT="{cell_left:.3f}" TOP="{cell_top:.3f}" WIDTH="{cell_width:.3f}" HEIGHT="{cell_height:.3f}" MULTILINE="false" {border_attrs} {font_attrs} HALIGN="{halign}" VALIGN="{valign}" EDITABLE="true" FORMID="{formid}"/>'
                lines.append(cell_xml)
                # FORMID 등록
                self.form_ids.append({"formid": formid, "name": name, "type": "InputTextBox"})
                
            else:
                # 일반 라벨
                cell_xml = f'<OZTABLELABEL NAME="{name}" LEFT="{cell_left:.3f}" TOP="{cell_top:.3f}" WIDTH="{cell_width:.3f}" HEIGHT="{cell_height:.3f}" {border_attrs} {font_attrs} HALIGN="{halign}" VALIGN="{valign}" SPACING="0">{display_text}</OZTABLELABEL>'
                lines.append(cell_xml)
        
        lines.append('</OZTABLESTATIC>')
        
        # 하나의 문자열로 반환하되, 리스트로 감싸서 반환
        return ['\n'.join(lines)]
    
    def _get_font_attributes(self, item: Dict[str, Any]) -> str:
        """아이템의 폰트 속성을 OZR 형식으로 반환"""
        font_name = "굴림"  # 기본값
        font_size = "10"
        font_style = "0"  # 0=보통, 1=굵게, 2=기울임, 3=굵게+기울임
        
        # fontid 또는 font로 FontInfo 찾기 (인덱스 기반)
        fontid = item.get("fontid", item.get("font", ""))
        if fontid:
            try:
                # fontid는 인덱스 번호 (예: "0", "1", "2"...)
                font_idx = int(fontid)
                fonts = self.model.get("fonts", [])
                if 0 <= font_idx < len(fonts):
                    font = fonts[font_idx]
                    font_name = font.get("name", font_name)
                    font_size = font.get("size", font_size)
                    style = font.get("style", "0")
                    
                    # UBI style을 OZ style로 변환
                    # UBI: 0=보통, 1=굵게, 2=기울임, 4=밑줄
                    # OZ: 0=보통, 1=굵게, 2=기울임, 3=굵게+기울임
                    style_int = int(style)
                    if style_int & 1:  # 굵게
                        if style_int & 2:  # 기울임도 있으면
                            font_style = "3"
                        else:
                            font_style = "1"
                    elif style_int & 2:  # 기울임만
                        font_style = "2"
                    else:
                        font_style = "0"
            except (ValueError, IndexError):
                pass
        
        # 아이템에 직접 폰트 속성이 있는 경우 (우선순위 높음)
        if "fontname" in item:
            font_name = item["fontname"]
        if "fontsize" in item:
            font_size = item["fontsize"]
        if "fontstyle" in item:
            font_style = item["fontstyle"]
        
        return f'FONTNAME="{font_name}" FONTSIZE="{font_size}" FONTSTYLE="{font_style}"'
    
    def _detect_component_type(self, text: str, width: float, height: float) -> str:
        """셀 내용을 분석하여 적절한 컴포넌트 타입 결정"""
        if not text:
            # 빈 셀이고 크기가 충분히 크면 입력 필드
            if width > 50 and height > 15:
                return "textbox"
            return "label"
        
        text_lower = text.lower()
        
        # 서명 패드 감지 (정확한 키워드만)
        sign_keywords = ["서명", "sign", "(인)", "(서명)", "날인", "도장", "싸인", "서명/인"]
        # "인"은 단독으로 있거나 괄호 안에 있을 때만
        if any(keyword in text_lower for keyword in sign_keywords):
            return "signpad"
        # 단독 "인" 체크 (앞뒤에 공백이나 괄호가 있는 경우만)
        import re
        if re.search(r'[\s\(]인[\s\)]', text):
            return "signpad"
        
        # 체크박스 감지 (단독으로 있거나 텍스트 앞에 있는 경우만)
        checkbox_chars = ["□", "☐", "☑", "☒"]
        if any(char in text for char in checkbox_chars) or "[ ]" in text:
            return "checkbox"
        
        # 라디오 버튼 감지 (단독으로 있거나 텍스트 앞에 있는 경우만)
        # ● 기호는 단순 장식이므로 제외
        radio_chars = ["○", "◯", "◉"]
        if any(char in text for char in radio_chars) or "( )" in text:
            return "radiobutton"
        
        # 일반 라벨
        return "label"
    
    def _convert_table_to_oztable(self, table: Dict[str, Any]) -> str:
        """UBI TABLE을 OZ Report의 고정 TABLE로 변환"""
        # TABLE 기본 속성
        left = float(table.get("rx", "0")) * 0.93
        top = float(table.get("ry", "0")) * 0.93
        t_width = float(table.get("rwidth", "100")) * 0.93
        t_height = float(table.get("rheight", "100")) * 0.93
        
        table_name = table.get("id", "Table1")
        cells = table.get("cells", [])
        
        if not cells:
            return ""
        
        # CELL들을 Y 좌표로 정렬하여 행 구조 파악
        cells_sorted = sorted(cells, key=lambda c: (float(c.get("top", "0")), float(c.get("left", "0"))))
        
        # 고유한 Y 좌표로 행 구분
        rows = {}
        for cell in cells_sorted:
            y = float(cell.get("top", "0"))
            if y not in rows:
                rows[y] = []
            rows[y].append(cell)
        
        # OZTABLE 시작 - 고정 테이블 속성 추가
        lines = [
            f'<OZTABLE NAME="{table_name}" LEFT="{left:.3f}" TOP="{top:.3f}" WIDTH="{t_width:.3f}" HEIGHT="{t_height:.3f}" '
            f'BORDERWIDTH="1" BORDERCOLOR="-16777216" CELLSPACING="0" CELLPADDING="2">'
        ]
        
        # 행별로 처리
        for row_y in sorted(rows.keys()):
            row_cells = sorted(rows[row_y], key=lambda c: float(c.get("left", "0")))
            
            lines.append('  <OZTABLEROW>')
            
            for cell in row_cells:
                cell_width = float(cell.get("width", "50")) * 0.93
                cell_height = float(cell.get("height", "20")) * 0.93
                cell_name = cell.get("id", "Cell1")
                cell_value = cell.get("value", "")
                
                # 서명 패드 감지 (인, 서명, sign 등의 키워드)
                is_signature = any(keyword in cell_value.lower() for keyword in ["인", "서명", "sign", "(인)"])
                
                # 체크박스 감지 (□, ☐, [ ] 등)
                is_checkbox = any(char in cell_value for char in ["□", "☐", "☑", "☒"]) or "[ ]" in cell_value
                
                # 라디오 버튼 감지 (○, ◯, ( ) 등)
                is_radio = any(char in cell_value for char in ["○", "◯", "◉", "●"]) or "( )" in cell_value
                
                # 컴포넌트 타입 결정
                if is_signature:
                    # 서명 패드
                    lines.append(f'    <OZTABLECELL NAME="{cell_name}" WIDTH="{cell_width:.3f}" HEIGHT="{cell_height:.3f}">')
                    lines.append(f'      <OZICSIGNPAD NAME="{cell_name}_Sign" WIDTH="{cell_width-4:.3f}" HEIGHT="{cell_height-4:.3f}"/>')
                    lines.append('    </OZTABLECELL>')
                elif is_checkbox:
                    # 체크박스
                    label_text = cell_value.replace("□", "").replace("☐", "").replace("[ ]", "").strip()
                    lines.append(f'    <OZTABLECELL NAME="{cell_name}" WIDTH="{cell_width:.3f}" HEIGHT="{cell_height:.3f}">')
                    lines.append(f'      <OZICCHECKBOX NAME="{cell_name}_Check" TEXT="{label_text}"/>')
                    lines.append('    </OZTABLECELL>')
                elif is_radio:
                    # 라디오 버튼
                    label_text = cell_value.replace("○", "").replace("◯", "").replace("( )", "").strip()
                    lines.append(f'    <OZTABLECELL NAME="{cell_name}" WIDTH="{cell_width:.3f}" HEIGHT="{cell_height:.3f}">')
                    lines.append(f'      <OZICRADIOBUTTON NAME="{cell_name}_Radio" TEXT="{label_text}"/>')
                    lines.append('    </OZTABLECELL>')
                else:
                    # 일반 텍스트 셀
                    # 데이터 바인딩 제거
                    if cell.get("colinfo") or (cell.get("colname", "").startswith(":")):
                        cell_value = ""  # 데이터 필드는 빈 칸
                    
                    lines.append(f'    <OZTABLECELL NAME="{cell_name}" WIDTH="{cell_width:.3f}" HEIGHT="{cell_height:.3f}">')
                    if cell_value:
                        lines.append(f'      {cell_value}')
                    lines.append('    </OZTABLECELL>')
            
            lines.append('  </OZTABLEROW>')
        
        lines.append('</OZTABLE>')
        
        return '\n'.join(lines)


class OZRCompressor:
    """OZR 파일 생성 (바이너리 헤더 + XML)"""
    
    @staticmethod
    def compress(xml_text: str, output_path: Path):
        """XML 텍스트에 OZR 헤더를 추가하여 OZR 파일로 저장"""
        import struct
        
        # UTF-8로 인코딩
        xml_bytes = xml_text.encode('utf-8')
        
        # OZR 파일 헤더 구조:
        # - 'OZR' (3 bytes)
        # - 0x09 (1 byte)
        # - 4 bytes (little-endian int) - 보통 0x000E0000
        # - 2 bytes (little-endian short) - 보통 0x0000
        # - 'OZ Report File' (14 bytes)
        # - XML content
        
        header = bytearray()
        header.extend(b'OZR')  # Magic
        header.append(0x09)  # Version marker
        header.extend(struct.pack('<I', 0x0E000000))  # Int value (little-endian)
        header.extend(struct.pack('<H', 0x0000))  # Short value
        header.extend(b'OZ Report File')  # Description
        
        # 헤더 + XML 결합
        ozr_data = header + xml_bytes
        
        # 파일 저장
        output_path.write_bytes(ozr_data)


class JRFToOZRConverter:
    """JRF to OZR 변환 파이프라인"""
    
    def __init__(self, jrf_path: Path, output_dir: Path = None):
        self.jrf_path = jrf_path
        self.output_dir = output_dir or jrf_path.parent / "ozr_output"
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def convert(self) -> Path:
        """전체 변환 프로세스 실행"""
        print(f"[1/4] JRF 압축 해제: {self.jrf_path.name}")
        xml_text = JRFDecompressor.decompress(self.jrf_path)
        
        # 중간 XML 저장 (디버깅용)
        xml_path = self.output_dir / f"{self.jrf_path.stem}_ubi.xml"
        xml_path.write_text(xml_text, encoding='utf-8')
        print(f"      -> {xml_path.name}")
        
        print(f"[2/4] UBI XML 파싱")
        ubi_model = UBIXMLParser.parse(xml_text)
        
        # 중간 JSON 저장 (디버깅용)
        json_path = self.output_dir / f"{self.jrf_path.stem}_model.json"
        json_path.write_text(json.dumps(ubi_model, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f"      -> {json_path.name}")
        
        print(f"[3/4] OZR XML 생성")
        ozr_generator = OZRGenerator(ubi_model)
        ozr_xml = ozr_generator.generate()
        
        # OZR XML 저장
        ozr_xml_path = self.output_dir / f"{self.jrf_path.stem}_ozr.xml"
        ozr_xml_path.write_text(ozr_xml, encoding='utf-8')
        print(f"      -> {ozr_xml_path.name}")
        
        print(f"[4/4] OZR 파일 압축")
        ozr_path = self.output_dir / f"{self.jrf_path.stem}.ozr"
        OZRCompressor.compress(ozr_xml, ozr_path)
        print(f"      -> {ozr_path.name}")
        
        return ozr_path


def main():
    if len(sys.argv) > 1:
        target = Path(sys.argv[1])
    else:
        target = Path('.')
    
    if not target.exists():
        print(f"경로가 존재하지 않습니다: {target}")
        sys.exit(1)
    
    # JRF 파일 찾기
    if target.is_file() and target.suffix.lower() == '.jrf':
        files = [target]
    else:
        files = list(target.glob('*.jrf'))
    
    if not files:
        print("JRF 파일을 찾을 수 없습니다.")
        return
    
    print(f"총 {len(files)}개의 JRF 파일을 변환합니다.\n")
    
    success_count = 0
    for jrf_file in files:
        try:
            print(f"{'='*60}")
            print(f"변환 시작: {jrf_file.name}")
            print(f"{'='*60}")
            
            converter = JRFToOZRConverter(jrf_file)
            ozr_path = converter.convert()
            
            print(f"[OK] 변환 완료: {ozr_path}")
            print()
            success_count += 1
            
        except Exception as e:
            print(f"[FAIL] 변환 실패: {jrf_file.name}")
            print(f"  오류: {e}")
            print()
    
    print(f"{'='*60}")
    print(f"변환 완료: {success_count}/{len(files)} 성공")
    print(f"{'='*60}")


if __name__ == '__main__':
    main()
