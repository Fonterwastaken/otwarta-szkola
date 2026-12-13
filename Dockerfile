FROM python:3.12-slim
WORKDIR /app
COPY requirements-optional.txt ./
ARG FULL=0
RUN pip install --no-cache-dir 'tzdata>=2025.2' && if [ "$FULL" = "1" ]; then pip install --no-cache-dir -r requirements-optional.txt; fi
COPY *.py ./
COPY web ./web
RUN mkdir /data && chown -R 10001:10001 /data
USER 10001:10001
EXPOSE 8000
CMD ["python","server.py","--host","0.0.0.0","--db","/data/demo.sqlite3"]
