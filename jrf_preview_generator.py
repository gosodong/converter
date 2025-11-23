import io
from typing import Dict, Any, List
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import Color, black, white

# 한글 폰트 등록 (시스템에 맑은 고딕이 있다고 가정, 없으면 기본 폰트 사용)
try:
    # 윈도우 기본 폰트 경로
    pdfmetrics.registerFont(TTFont('Malgun', 'C:/Windows/Fonts/malgun.ttf'))
    DEFAULT_FONT = 'Malgun'
except:
    try:
        # 대체 경로
        pdfmetrics.registerFont(TTFont('Malgun', 'malgun.ttf'))
        DEFAULT_FONT = 'Malgun'
    except:
        DEFAULT_FONT = 'Helvetica'  # 한글 깨짐 주의

class JRFPreviewGenerator:
    """JRF 모델을 PDF로 렌더링하여 미리보기 생성"""
    
    def __init__(self, ubi_model: Dict[str, Any]):
        self.model = ubi_model
        
    def generate(self) -> bytes:
        """PDF 생성 후 바이트로 반환"""
        buffer = io.BytesIO()
        
        # 페이지 크기 설정 (기본 A4)
        # JRF는 보통 픽셀 또는 포인트 단위. 여기서는 A4에 맞게 스케일링하거나 그대로 사용
        # UBI Default: 19.579cm x 27.94cm
        page_width = 19.579 * 28.3465  # ~555 pt
        page_height = 27.94 * 28.3465  # ~792 pt
        
        c = canvas.Canvas(buffer, pagesize=(page_width, page_height))
        
        # 폰트 설정
        c.setFont(DEFAULT_FONT, 10)
        
        # Band 순회 및 렌더링
        current_y = page_height  # PDF는 좌하단이 (0,0)이므로 상단에서 시작
        
        bands = self.model.get("bands", [])
        
        # 상단 여백 (임의)
        margin_top = 0
        current_y -= margin_top
        
        for band in bands:
            height = float(band.get("height", 0))
            
            # 페이지 넘김 체크 (간단하게 구현)
            if current_y - height < 0:
                c.showPage()
                current_y = page_height - margin_top
                c.setFont(DEFAULT_FONT, 10)
            
            # Band 영역 그리기 (디버깅용)
            # c.setStrokeColorRGB(0.9, 0.9, 0.9)
            # c.rect(0, current_y - height, page_width, height)
            
            # Band 내부 아이템 렌더링
            self._draw_items(c, band.get("items", []), current_y, height)
            
            # Band 내부 테이블 렌더링
            self._draw_tables(c, band.get("tables", []), current_y, height)
            
            current_y -= height
            
        c.save()
        buffer.seek(0)
        return buffer.read()
    
    def _draw_items(self, c: canvas.Canvas, items: List[Dict[str, Any]], band_y_top: float, band_height: float):
        """Band 내의 아이템 그리기"""
        for item in items:
            # 좌표 변환 (JRF: Top-Left 기준 -> PDF: Bottom-Left 기준)
            # Item의 y는 Band 내의 상대 좌표
            x = float(item.get("left", 0))
            y = float(item.get("top", 0))
            w = float(item.get("width", 0))
            h = float(item.get("height", 0))
            
            # PDF 좌표계로 변환 (Band의 Top에서 y만큼 내려온 위치)
            pdf_y = band_y_top - y - h
            
            # 텍스트 값
            text = item.get("value", "")
            if not text:
                # value가 없으면 colname이나 colinfo 확인 (데이터 바인딩 된 경우)
                # 미리보기에서는 필드명이라도 보여줌
                text = item.get("colname", "") or item.get("colinfo", "")
            
            # 스타일 적용
            font_size = int(item.get("fontsize", 10))
            c.setFont(DEFAULT_FONT, font_size)
            
            # 아이템 타입별 처리
            item_type = item.get("type", "")
            
            if item_type in ["LABEL", "TEXT", "CELL"]:
                c.drawString(x, pdf_y + h/2 - font_size/3, text) # 수직 중앙 정렬 대략 맞춤
            elif item_type == "LINE":
                c.line(x, band_y_top - y, x + w, band_y_top - y - h)
            elif item_type == "RECTANGLE":
                c.rect(x, pdf_y, w, h)
                
    def _draw_tables(self, c: canvas.Canvas, tables: List[Dict[str, Any]], band_y_top: float, band_height: float):
        """Band 내의 테이블 그리기"""
        for table in tables:
            table_x = float(table.get("rx", 0))
            table_y = float(table.get("ry", 0))
            
            cells = table.get("cells", [])
            for cell in cells:
                # Cell 좌표는 Table 내 상대 좌표
                cx = float(cell.get("left", 0))
                cy = float(cell.get("top", 0))
                cw = float(cell.get("width", 0))
                ch = float(cell.get("height", 0))
                
                # 전체 페이지 기준 좌표
                abs_x = table_x + cx
                abs_y_top = band_y_top - table_y - cy
                pdf_y = abs_y_top - ch
                
                # 셀 테두리 그리기
                c.setStrokeColor(black)
                c.setLineWidth(0.5)
                c.rect(abs_x, pdf_y, cw, ch)
                
                # 텍스트 그리기
                text = cell.get("value", "")
                if not text:
                    text = cell.get("colname", "") or cell.get("colinfo", "")
                    
                if text:
                    font_size = int(cell.get("fontsize", 9))
                    c.setFont(DEFAULT_FONT, font_size)
                    
                    # 정렬 처리 (간단하게)
                    halign = cell.get("halign", "1") # 0:Left, 1:Center, 2:Right (JRF 기준 아님, 확인 필요)
                    # JRF: 0=Left, 1=Center, 2=Right
                    
                    text_x = abs_x + 2 # Padding
                    if halign == "1": # Center
                        text_x = abs_x + cw / 2 - c.stringWidth(text, DEFAULT_FONT, font_size) / 2
                    elif halign == "2": # Right
                        text_x = abs_x + cw - c.stringWidth(text, DEFAULT_FONT, font_size) - 2
                        
                    c.drawString(text_x, pdf_y + ch/2 - font_size/3, text)
