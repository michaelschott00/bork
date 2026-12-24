FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
USER 1000
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--no-control-socket", "--access-logfile", "-", "app:app"]
