FROM node:22.17.0-slim AS frontend
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts
COPY web ./web
COPY scripts ./scripts
COPY docs ./docs
COPY schemas ./schemas
COPY scenarios ./scenarios
COPY tests/fixtures ./tests/fixtures
RUN node scripts/build.mjs

FROM python:3.12.12-slim
WORKDIR /app
COPY requirements-online.txt ./
RUN pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r requirements-online.txt
COPY core ./core
COPY backend ./backend
COPY schemas ./schemas
COPY models ./models
COPY --from=frontend /build/dist ./dist
ENV UAV_STORE=/data
EXPOSE 8000
CMD ["python","-m","uvicorn","backend.app:app","--host","0.0.0.0","--port","8000","--workers","1"]
