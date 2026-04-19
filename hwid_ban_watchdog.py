#!/usr/bin/env python3
"""
HWID Ban Watchdog для Remnawave
Периодически проверяет HWID устройств и отключает пользователей с забаненными HWID.

Использование:
  1. Установите переменные окружения или отредактируйте конфиг ниже
  2. Добавьте забаненные HWID в файл banned_hwids.txt (по одному на строку)
  3. Запустите: python3 hwid_ban_watchdog.py

Требования:
  pip install requests
"""

import os
import sys
import time
import json
import logging
import requests
from datetime import datetime
from pathlib import Path

# ============================================================
# КОНФИГУРАЦИЯ
# ============================================================

# URL панели Remnawave (без trailing slash)
PANEL_URL = os.getenv("REMNAWAVE_URL", "http://127.0.0.1:3000")

# API токен (создайте в панели: API Tokens)
API_TOKEN = os.getenv("REMNAWAVE_TOKEN", "YOUR_API_TOKEN_HERE")

# Файл с забаненными HWID (по одному на строку)
BANNED_HWIDS_FILE = os.getenv("BANNED_HWIDS_FILE", "banned_hwids.txt")

# Интервал проверки в секундах (по умолчанию 60 сек)
CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "60"))

# Лог файл
LOG_FILE = os.getenv("LOG_FILE", "hwid_watchdog.log")

# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("hwid-watchdog")


class RemnawaveAPI:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
        )

    def get_all_hwid_devices(self) -> dict:
        """Получить все зарегистрированные HWID устройства."""
        resp = self.session.get(
            f"{self.base_url}/api/hwid/devices",
        )
        resp.raise_for_status()
        return resp.json()

    def disable_user(self, user_uuid: str) -> dict:
        """Отключить пользователя."""
        resp = self.session.post(
            f"{self.base_url}/api/users/{user_uuid}/actions/disable",
        )
        resp.raise_for_status()
        return resp.json()


def load_banned_hwids(filepath: str) -> set:
    """Загрузить список забаненных HWID из файла."""
    path = Path(filepath)
    if not path.exists():
        path.write_text("# Добавьте забаненные HWID по одному на строку\n")
        logger.info(f"Создан файл {filepath} — добавьте туда HWID для бана")
        return set()

    hwids = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            hwids.add(line.lower())
    return hwids


def check_and_ban(api: RemnawaveAPI, banned_hwids: set):
    """Проверить всех пользователей и отключить с забаненными HWID."""
    if not banned_hwids:
        return

    try:
        result = api.get_all_hwid_devices()
        devices = result.get("response", {}).get("devices", [])
        if not isinstance(devices, list):
            logger.warning(f"Неожиданный формат ответа: {result}")
            return

        banned_users = set()

        for device in devices:
            hwid = (device.get("hwid") or "").lower()
            user_uuid = device.get("userUuid") or device.get("user_uuid")

            if hwid in banned_hwids and user_uuid:
                banned_users.add(user_uuid)

        for user_uuid in banned_users:
            try:
                api.disable_user(user_uuid)
                logger.warning(
                    f"ЗАБАНЕН пользователь {user_uuid} — обнаружен запрещённый HWID"
                )
            except requests.HTTPError as e:
                if e.response.status_code in (400, 409):
                    # Уже отключён
                    logger.debug(f"Пользователь {user_uuid} уже отключён")
                else:
                    logger.error(f"Ошибка при бане {user_uuid}: {e}")

    except requests.RequestException as e:
        logger.error(f"Ошибка API: {e}")


def main():
    logger.info("=" * 50)
    logger.info("HWID Ban Watchdog запущен")
    logger.info(f"Панель: {PANEL_URL}")
    logger.info(f"Интервал проверки: {CHECK_INTERVAL} сек")
    logger.info(f"Файл банов: {BANNED_HWIDS_FILE}")
    logger.info("=" * 50)

    if API_TOKEN == "YOUR_API_TOKEN_HERE":
        logger.error("Установите API токен! (переменная REMNAWAVE_TOKEN)")
        sys.exit(1)

    api = RemnawaveAPI(PANEL_URL, API_TOKEN)

    while True:
        # Перечитываем файл каждый раз — можно добавлять HWID на лету
        banned_hwids = load_banned_hwids(BANNED_HWIDS_FILE)

        if banned_hwids:
            logger.info(
                f"Проверка... забаненных HWID: {len(banned_hwids)}"
            )
            check_and_ban(api, banned_hwids)
        else:
            logger.debug("Список забаненных HWID пуст, пропускаем")

        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    main()
