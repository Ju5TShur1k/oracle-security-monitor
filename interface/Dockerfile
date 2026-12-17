FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py database.py reports.py ./
COPY templates ./templates
COPY static ./static
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--threads", "4", "app:app"]
