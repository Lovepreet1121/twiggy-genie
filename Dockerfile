FROM python:3.13-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY data data
COPY genie genie
WORKDIR /app/backend
ENV PYTHONUNBUFFERED=1
# Hosting services give the port in $PORT. The Genie calls the MCP server on the same port.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
