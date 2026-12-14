FROM node:22-bookworm-slim AS boardui
WORKDIR /build
COPY package.json ./
COPY frontend ./frontend
COPY vendor/boardui ./vendor/boardui
RUN npm install --no-audit --no-fund --ignore-scripts --package-lock=false && npm run build:boardui

FROM python:3.12-slim
WORKDIR /app
COPY requirements-optional.txt ./
ARG FULL=0
RUN pip install --no-cache-dir 'tzdata>=2025.2' && if [ "$FULL" = "1" ]; then pip install --no-cache-dir -r requirements-optional.txt; fi
COPY *.py ./
COPY web ./web
COPY --from=boardui /build/web/boardui-runtime.css /build/web/boardui-react.js /build/web/boardui-recipes.js ./web/
RUN mkdir /data && chown -R 10001:10001 /data
USER 10001:10001
EXPOSE 8000
CMD ["python","server.py","--host","0.0.0.0","--db","/data/demo.sqlite3"]
