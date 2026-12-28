FROM python:3.15-slim

WORKDIR /app

COPY requirements.txt /app/
RUN pip3 install --no-cache-dir -r requirements.txt

COPY app.py models.py accuracy.sql /app/

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]