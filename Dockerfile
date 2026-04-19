FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir requests

COPY hwid_ban_watchdog.py .
COPY banned_hwids.txt .

CMD ["python3", "-u", "hwid_ban_watchdog.py"]
