import os
import sys
import uvicorn

# Đảm bảo thư mục backend luôn nằm trong sys.path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

if __name__ == "__main__":
    # Khởi chạy server FastAPI tại http://127.0.0.1:8000
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)


