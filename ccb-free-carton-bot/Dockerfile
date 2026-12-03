FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
# Settings come from environment variables on the host (never put the token in the image):
#   TELEGRAM_BOT_TOKEN, ALLOWED_USER_IDS, SHEET_ID, GOOGLE_SERVICE_ACCOUNT_JSON (path to the key file)
CMD ["python", "bot.py"]
