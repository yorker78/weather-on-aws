FROM python:3.15-slim

WORKDIR /app

COPY requirements.txt /app/
RUN pip3 install --no-cache-dir -r requirements.txt

COPY loader.py /app/

CMD ["python3", "loader.py"]