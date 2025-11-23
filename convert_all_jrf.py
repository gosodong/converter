"""
모든 JRF 파일을 OZR로 일괄 변환하는 스크립트
"""

import sys
from pathlib import Path
from jrf_to_ozr_converter import JRFToOZRConverter


def main():
    # 커맨드 라인 인자로 디렉토리 경로 받기
    target_dir = Path('.')
    if len(sys.argv) > 1:
        target_dir = Path(sys.argv[1])
    
    if not target_dir.exists() or not target_dir.is_dir():
        print(f"오류: 디렉토리가 존재하지 않습니다: {target_dir}")
        return

    # 대상 디렉토리의 모든 JRF 파일 찾기 (재귀적)
    jrf_files = sorted(target_dir.rglob('*.jrf'))
    
    if not jrf_files:
        print("JRF 파일을 찾을 수 없습니다.")
        return
    
    print(f"총 {len(jrf_files)}개의 JRF 파일을 변환합니다.\n")
    
    success_count = 0
    failed_files = []
    
    for jrf_file in jrf_files:
        try:
            print(f"{'='*60}")
            print(f"변환 시작: {jrf_file.name}")
            print(f"{'='*60}")
            
            converter = JRFToOZRConverter(jrf_file)
            ozr_path = converter.convert()
            
            print(f"✓ 변환 완료: {ozr_path}")
            print()
            success_count += 1
            
        except Exception as e:
            print(f"✗ 변환 실패: {jrf_file.name}")
            print(f"  오류: {e}")
            print()
            failed_files.append((jrf_file.name, str(e)))
    
    print(f"{'='*60}")
    print(f"변환 완료: {success_count}/{len(jrf_files)} 성공")
    print(f"{'='*60}")
    
    if failed_files:
        print("\n실패한 파일 목록:")
        for filename, error in failed_files:
            print(f"  - {filename}: {error}")


if __name__ == '__main__':
    main()
