FROM python:3.11-slim
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY src /app/src
COPY examples /app/examples
EXPOSE 22503
CMD ["python3", "-m", "wearreel", "--vault", "/state", "serve", "--bind", "0.0.0.0", "--port", "22503"]
