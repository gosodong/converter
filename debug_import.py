import sys
print(f"Python version: {sys.version}")
try:
    import jrf_to_ozr_converter
    print("Import successful")
except Exception as e:
    print(f"Import failed: {e}")
    import traceback
    traceback.print_exc()
