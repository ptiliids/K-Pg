#!/bin/bash
# K-Pg macOS 빌드 (결과: dist/K-Pg.app) — 맥에서 실행
set -e
cd "$(dirname "$0")"
python3 -m pip install -r requirements.txt pyinstaller pillow
python3 -m PyInstaller --noconfirm --windowed --onedir --name K-Pg --icon app_1024.png --add-data "app.ico:." kpg.py
ditto -c -k --keepParent dist/K-Pg.app dist/K-Pg_mac.zip
echo "완료: dist/K-Pg.app  (배포용 압축: dist/K-Pg_mac.zip)"
