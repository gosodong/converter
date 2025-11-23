import os
import sys
from pathlib import Path
from typing import Union

# 상위 디렉토리의 모듈을 임포트하기 위해 경로 추가
sys.path.append(str(Path(__file__).parent.parent))

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from jrf_to_ozr_converter import JRFDecompressor, UBIXMLParser, OZRGenerator
from jrf_preview_generator import JRFPreviewGenerator

app = FastAPI(title="JRF to OZR Converter Service")

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 디렉토리 설정
BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
STATIC_DIR = BASE_DIR / "static"
TEMPLATE_DIR = BASE_DIR / "templates"

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
STATIC_DIR.mkdir(exist_ok=True)

# 정적 파일 서빙
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

@app.get("/")
async def read_root():
    return FileResponse(TEMPLATE_DIR / "index.html")

@app.post("/convert")
async def convert_jrf(files: list[UploadFile] = File(...)):
    results = []
    errors = []
    
    for file in files:
        if not file.filename.endswith('.jrf'):
            errors.append({
                "filename": file.filename,
                "error": "Only .jrf files are allowed"
            })
            continue
        
        try:
            # 파일 저장
            file_path = UPLOAD_DIR / file.filename
            with open(file_path, "wb") as buffer:
                content = await file.read()
                buffer.write(content)
                
            # 1. JRF 압축 해제
            xml_text = JRFDecompressor.decompress(file_path)
            
            # 2. 파싱
            model = UBIXMLParser.parse(xml_text)
            
            # 3. JRFToOZRConverter 사용하여 변환
            from jrf_to_ozr_converter import JRFToOZRConverter, OZRCompressor
            
            # OZR XML 생성
            converter = OZRGenerator(model)
            ozr_xml = converter.generate()
            
            # OZR 파일 저장
            ozr_filename = file.filename.replace('.jrf', '.ozr')
            ozr_path = OUTPUT_DIR / ozr_filename
            OZRCompressor.compress(ozr_xml, ozr_path)
            
            # 4. PDF 미리보기 생성
            preview_gen = JRFPreviewGenerator(model)
            pdf_bytes = preview_gen.generate()
            
            pdf_filename = file.filename.replace('.jrf', '.pdf')
            pdf_path = OUTPUT_DIR / pdf_filename
            with open(pdf_path, "wb") as f:
                f.write(pdf_bytes)
                
            results.append({
                "filename": file.filename,
                "ozr_url": f"/download/{ozr_filename}",
                "preview_url": f"/preview/{pdf_filename}",
                "status": "success"
            })
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            errors.append({
                "filename": file.filename,
                "error": str(e)
            })
    
    return JSONResponse({
        "results": results,
        "errors": errors,
        "total": len(files),
        "success": len(results),
        "failed": len(errors)
    })

@app.get("/download/{filename}")
async def download_file(filename: str):
    file_path = OUTPUT_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(file_path, filename=filename)

@app.get("/preview/{filename}")
async def preview_file(filename: str):
    file_path = OUTPUT_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(file_path, media_type="application/pdf")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
