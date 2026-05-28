# Dockerfile
FROM python:3.9-slim

RUN apt-get update && \n    apt-get install -y --no-install-recommends gcc && \n    pip install --upgrade pip setuptools wheel

WORKDIR /app
COPY . .
pip install -r requirements.txt
EXPOSE 8080
CMD ["python", "src/app.py"]