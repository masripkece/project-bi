FROM python:3.10-slim

# Buat user non-root sesuai standar keamanan Hugging Face Spaces
RUN useradd -m -u 1000 user

WORKDIR /app

# Install dependensi Python terlebih dahulu untuk memanfaatkan Docker layer cache
COPY --chown=user requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Salin seluruh kode aplikasi dan dataset
COPY --chown=user . /app

USER user

ENV PYTHONUNBUFFERED=1 \
    FLASK_DEBUG=false \
    PORT=7860

EXPOSE 7860

CMD ["gunicorn", "app:app", "--workers", "1", "--threads", "4", "--timeout", "120", "--bind", "0.0.0.0:7860"]
