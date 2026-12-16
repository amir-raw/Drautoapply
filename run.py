import sys
import uvicorn
from backend.app.config import DB_PATH

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

if __name__ == "__main__":
    print(f">> DrAutoApply starting on http://127.0.0.1:8000")
    print(f">> Local Database: {DB_PATH}")
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, reload=False)

