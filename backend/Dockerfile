FROM python:3.12-slim
WORKDIR /app
COPY requirements-online.txt ./
RUN pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r requirements-online.txt
COPY core ./core
COPY backend ./backend
COPY dist ./dist
ENV UAV_STORE=/data
EXPOSE 8000
CMD ["python","-m","uvicorn","backend.app:app","--host","0.0.0.0","--port","8000"]
