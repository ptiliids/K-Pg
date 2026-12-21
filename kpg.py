# -*- coding: utf-8 -*-
"""
K-Pg (Korea – Point georeferencer) — 카카오맵 기반 주소 · 영문주소 · 좌표(DD/DMS/DDM) · 고도 조회기
(1.0까지의 이름: KoreaGeoPicker)

분류학 연구를 위한 채집지 좌표 정보와 표본 레이블 작성에 특화된 프로그램.
한국 지역에서 구글 지도·구글 어스의 좌표(GPS) 정보 접근이 제한되어, 그 대체 프로그램으로 개발되었다.

기능
  - 주소 / 장소명 검색 (카카오 로컬 API: 주소 검색 + 키워드 검색)
  - 좌표 직접 입력 검색 (예: 37.5665, 126.9780  /  37°33'59.4"N 126°58'40.7"E)
  - 지도 클릭 → 그 지점의 주소 역지오코딩 (산지·채집지처럼 주소가 없는 곳)
  - 영문 도로명/지번 주소 (행정안전부 영문주소 API, juso.go.kr)
    · 건물 주소가 없는 지점(산 지번 등)은 행정구역(리·면·군·도)까지만 영문 표기
  - 고도: Open-Meteo (Copernicus DEM GLO-90) → 실패 시 OpenTopoData (SRTM 30 m)
  - 항목별 복사 / 전체 복사 / 라벨용 한 줄 복사
  - [1.4] 라벨 형식 직접 지정 ({PROV} {MCITY} {en_road} {kr_JIBUN} {DMS} {ELEV} … 항목과 [ ] 괄호)
  - [1.1] 검색 초기화 버튼, 최근 조회 지점 10개·즐겨찾기 (사용자 AppData 폴더에 저장)
  - [1.1] 환경부 토지피복지도(2025 중분류)·국립공원 정밀식생도 레이어와 지점별 분류 조회
          (환경공간정보서비스 WMS, 키 불필요)
  - [1.1] 지도 레이어 패널(검색 결과 오른쪽): 기본 지도(일반/스카이뷰/하이브리드) 선택,
          지형정보(등고선)·지적편집도 겹치기, 로드뷰(켜면 지도 아래에 고른 지점의 로드뷰 표시)

필요 패키지
  pip install PySide6 requests

API 키 — [1.3] 사용자가 직접 발급받은 키를 프로그램의 [API 키] 버튼에서 입력
  · 입력한 키는 사용자 AppData 폴더의 keys.json 에 저장 (발급 방법은 [API 키] > [발급 방법 보기])
  · 적용 순서: 사용자 keys.json > exe 옆 config.json(개발용) > 아래 BUILTIN_KEYS(비워 두면 사용자 키만 사용)
  · DEV_MODE = True 로 빌드하면 내장 키로도 지도 오류 진단 창이 나타남
  1) 카카오 REST API 키       : 주소/키워드 검색, 좌표→주소
  2) 카카오 JavaScript 키     : 지도 표시
     - 앱 키 > JavaScript 키 > JavaScript SDK 도메인에  http://localhost  등록
  3) 카카오디벨로퍼스 앱에서 [카카오맵] > [사용 설정] 상태를 ON
  4) (선택) juso.go.kr 영문주소 검색 API 승인키 : 영문 주소
"""

import html
import json
import os
import re
import sys
import threading
import time

import requests
from PySide6.QtCore import QObject, QStandardPaths, QStringListModel, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox,
    QInputDialog, QMenu, QTabWidget,
    QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPushButton,
    QRadioButton, QSplitter, QTextBrowser, QVBoxLayout, QWidget,
)

APP_NAME = "K-Pg"
APP_FULL_NAME = "Korea – Point georeferencer"
OLD_APP_NAME = "KoreaGeoPicker"   # 1.0 때 이름 (기록 파일 옮겨오기용)
TIMEOUT = 8  # 초


# ──────────────────────────────────────────────────────────────
# 설정 파일
# ──────────────────────────────────────────────────────────────
def app_dir():
    """exe로 묶였을 때는 exe가 있는 폴더, 아니면 .py가 있는 폴더."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


# ▼▼▼ 배포 전에 여기에 키를 넣으세요 ▼▼▼
BUILTIN_KEYS = {
    "kakao_rest_key": "",   # 카카오 REST API 키
    "kakao_js_key": "",     # 카카오 JavaScript 키
    "juso_eng_key": "",     # 영문주소 검색 API 승인키 (없으면 빈칸)
}
# True: [설정] 버튼 + 지도 오류 진단 창 표시 (본인용) / False: 배포용
DEV_MODE = False

# 오른쪽 아래에 표시할 제작자 정보 (빈칸이면 표시 안 함)
CREATOR_NAME = "Taeyoung Jang"                  # 이름 / 소속
CREATOR_EMAIL = "ptiliids@gmail.com"     # 이메일 (빈칸이면 생략)
APP_VERSION = "1.4 (21.XII.2026)"
# ▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲

# 우하단 버전을 누르면 열리는 패치노트 (새 버전은 맨 위에 추가)
PATCH_NOTES = [
    ("1.4", "21.XII.2026", [
        "라벨용 한 줄 복사: <b>라벨 형식</b> 칸에 글자와 {항목}을 섞어 원하는 형식으로 지정 "
        "(기본 형식은 이전과 같음, 설정 기억)",
        "라벨 항목 21개: 도(약칭·전체 이름·코드)·광역시, 영문·한글 도로명·지번 주소(소문자 작은 지역부터 / 대문자 큰 지역부터), 산, 좌표, 고도 — "
        "<b>항목 보기</b>에서 확인, <b>미리보기</b>로 결과 확인",
        "[ ] 괄호 안 글자는 항목이 비면 함께 빠지고, 값이 없는 칸은 쉼표와 함께 자동으로 정리",
        "'지번 주소 우선' 체크박스는 형식의 지번 항목({en_jibun} 등)으로 대신 (전에 켜 둔 설정은 자동 반영)",
        "'산 이름 포함'은 형식의 {MTN}을 켜고 끄는 체크박스로 (기본 형식에 [{MTN}, ] 포함, 중복 표기 해결)",
        "<b>기본값</b> 직접 지정: 항목 보기 창 아래쪽에서 [기본값] 버튼이 넣을 형식을 바꿀 수 있음",
        "'큰 단위부터' → <b>영문 주소 큰 단위부터</b> (선택 지점 정보 표시에만 적용)",
        "전남광주통합특별시(2026.7.1 통합): 라벨에는 옛 단위로 표기 — 옛 광주 5개 구는 Gwangju, "
        "나머지 시·군은 Jeonnam Prov. (이전에는 모두 Jeonnam Prov.로 나옴)",
        "오류 안내를 짧게 정리하고 API 키가 화면에 보이지 않게 함, 영문주소 서버 연결이 끊기면 한 번 더 시도",
    ]),
    ("1.3.1", "02.XII.2026", [
        "버그픽스: API 키 창을 연 뒤 프로그램을 끌 때 오류가 나던 문제 수정",
    ]),
    ("1.3", "01.XII.2026", [
        "개인 API 키 사용: 오른쪽 위 <b>[API 키]</b> 버튼에서 직접 발급받은 키 입력",
        "API 키 발급 방법 안내와 <b>연결 테스트</b> 추가, 처음 실행할 때 자동으로 안내",
    ]),
    ("1.2.1", "30.XI.2026", [
        "선택 지점 정보: <b>큰 단위부터</b>를 체크하면 영문 주소 칸에도 반영",
        "라벨용 한 줄 복사: <b>지번 주소 우선</b> 체크박스 추가",
        "가까운 산: 고른 지점 10 km 안의 산을 정상까지 거리순으로 표시, 영문 표기(Mt. Songnisan)",
        "라벨용 한 줄 복사: <b>산 이름 포함</b> 체크박스 추가 (도 바로 뒤에 표기)",
    ]),
    ("1.2", "27.XI.2026", [
        "프로그램 이름 변경: KoreaGeoPicker → <b>K-Pg</b> (Korea – Point georeferencer)",
        "예전 이름으로 저장된 최근 기록·즐겨찾기를 처음 실행할 때 자동으로 옮겨옴",
        "로드뷰: 켜면 지도 아래 패널에 고른 지점 100 m 안의 로드뷰 표시",
        "지도 레이어 정리: 교통정보·자전거도로 제거",
        "라벨용 한 줄 복사: <b>큰 단위부터</b> 체크박스 추가 (설정 기억)",
        "이스터에그 추가",
    ]),
    ("1.1", "27.XI.2026", [
        "지도 레이어 패널: 일반 지도·스카이뷰·하이브리드, 지형·등고선, 지적편집도",
        "환경부 토지피복지도(2025 중분류)·국립공원 정밀식생도 레이어, 범례, 지점별 조회",
        "검색 초기화 버튼, 최근 조회 지점 10개·즐겨찾기(이름 바꾸기), 검색어 자동완성",
        "창·작업표시줄 아이콘",
        "버그픽스",
    ]),
    ("1.0", "25.XI.2026", [
        "주소·장소명·좌표(DD/도분초) 검색, 지도 클릭으로 지점 조회",
        "도로명·지번 주소, 영문 주소(산 지번 포함), 영문 행정구역",
        "좌표 DMS·DD·DDM 표기, 고도(Copernicus 90 m / SRTM 30 m)",
        "항목별·전체 복사, 연구실 형식의 라벨용 한 줄 복사",
    ]),
]


def patch_notes_html():
    out = [f"<h3 style='margin:4px 0 10px'>{APP_NAME} · {APP_FULL_NAME}</h3>"]
    for ver, date, items in PATCH_NOTES:
        out.append(f"<p style='margin:12px 0 4px'><b>v{ver}</b> "
                   f"<span style='color:#888'>({date})</span></p><ul style='margin-top:0'>")
        out += [f"<li>{it}</li>" for it in items]
        out.append("</ul>")
    return "".join(out)


KEY_GUIDE_HTML = """
<h3>API 키 발급 방법</h3>
<p>K-Pg는 지도와 주소 검색에 <b>카카오맵 API</b>를 씁니다. 각자 무료로 키를 발급받아
[API 키] 버튼에 넣으면 됩니다. 처음 한 번만 하면 되고, 10분 정도 걸립니다.</p>

<h4>1. 카카오 API 키 (필수)</h4>
<ol>
<li><a href="https://developers.kakao.com">developers.kakao.com</a>에 카카오 계정으로 로그인합니다.</li>
<li>위쪽 메뉴 <b>[앱]</b>에서 <b>[앱 생성]</b>을 누르고 앱 이름(예: K-Pg),
    회사명(개인은 본인 이름), 카테고리를 넣어 만듭니다.</li>
<li>만든 앱에서 <b>[카카오맵] → [사용 설정]</b>의 상태를 <b>ON</b>으로 바꿉니다.</li>
<li><b>[앱] → [플랫폼 키]</b>에서 <b>REST API 키</b>와 <b>JavaScript 키</b>를 복사합니다.</li>
<li><b>[플랫폼 키] → [JavaScript 키] → [JavaScript SDK 도메인]</b>에
    <code>http://localhost</code> 를 추가하고 저장합니다. (지도가 뜨려면 꼭 필요)</li>
</ol>
<p style="color:#8a4b00">· 카카오맵 무료 사용량은 <b>내 계정에서 카카오맵을 처음 켠 앱</b>에만 주어집니다.
앱 정보에 <b>[카카오맵 무료 쿼터]</b> 표시가 있는지 확인하세요.
예전에 다른 앱에서 카카오맵을 켠 적이 있다면 그 앱의 키를 쓰는 것이 가장 쉽습니다.<br>
· REST API 키의 <b>허용 IP</b>는 설정하지 마세요. (설정하면 검색이 막힐 수 있음)<br>
· 사용량은 앱의 <b>[통계] → [쿼터]</b>에서 볼 수 있습니다.</p>

<h4>2. 영문주소 API 키 (선택 — 영문 주소가 필요할 때)</h4>
<ol>
<li><a href="https://business.juso.go.kr">business.juso.go.kr</a>에서
    <b>API 신청</b> → API 종류 <b>영문주소</b>, 유형 <b>검색 API</b>를 고릅니다.</li>
<li>신청기관 유형 <b>민간기관</b>, 업체명은 소속 또는 본인 이름, 시스템 명은 예) K-Pg,
    URL은 <code>localhost</code>, 서비스망 <b>인터넷 망</b>을 고릅니다.</li>
<li>서비스 용도: <b>운영</b>(본인인증 필요, 오래 사용) 또는 <b>개발</b>(바로 발급, 사용 기간 짧음).</li>
<li>발급된 <b>승인키</b>를 복사합니다. (일반 '도로명주소' 키가 아니라 <b>영문주소</b> 키여야 함)</li>
</ol>

<h4>3. 프로그램에 넣기</h4>
<ol>
<li>K-Pg 오른쪽 위 <b>[API 키]</b>를 누르고 키를 붙여 넣습니다.</li>
<li><b>[연결 테스트]</b>로 세 키가 모두 ✓ 인지 확인한 뒤 <b>[저장]</b>합니다.</li>
</ol>

<h4>잘 안 될 때</h4>
<ul>
<li><b>지도가 안 뜸</b>: JavaScript 키가 맞는지, JavaScript SDK 도메인에 <code>http://localhost</code>가
    있는지, 카카오맵 사용 설정이 ON인지 확인하세요. 등록 직후라면 몇 분 뒤 다시 실행하세요.</li>
<li><b>검색이 안 됨</b>: REST API 키를 JavaScript 키 칸과 바꿔 넣지 않았는지 확인하세요.</li>
<li><b>영문주소 E0001 오류</b>: 영문주소용 승인키인지, 복사할 때 글자가 빠지지 않았는지 확인하세요.</li>
</ul>
<p style="color:#777">키는 이 컴퓨터의 사용자 폴더에만 저장되며 다른 곳으로 보내지지 않습니다.</p>
"""

CONFIG_PATH = os.path.join(app_dir(), "config.json")
ICON_FILE = "app.ico"   # 창·작업표시줄 아이콘 (빌드 시 --add-data 로 함께 넣기)


def resource_path(name):
    """PyInstaller로 묶인 파일(_internal 폴더) 또는 .py 옆의 파일 경로."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def user_keys_path():
    """사용자가 입력한 API 키 저장 위치 (Windows: %APPDATA%\\K-Pg, macOS: ~/Library/Application Support/K-Pg)."""
    base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation) or app_dir()
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "keys.json")


def load_config():
    cfg = dict(BUILTIN_KEYS)
    for path in (CONFIG_PATH, user_keys_path()):       # 뒤에 있는 것이 우선
        try:
            with open(path, "r", encoding="utf-8") as f:
                cfg.update({k: v for k, v in json.load(f).items() if k in BUILTIN_KEYS and v})
        except (OSError, ValueError):
            pass
    return cfg


def load_user_keys():
    try:
        with open(user_keys_path(), "r", encoding="utf-8") as f:
            d = json.load(f)
        return {k: d.get(k, "") for k in BUILTIN_KEYS}
    except (OSError, ValueError):
        return {k: "" for k in BUILTIN_KEYS}


def save_user_keys(keys):
    with open(user_keys_path(), "w", encoding="utf-8") as f:
        json.dump({k: keys.get(k, "") for k in BUILTIN_KEYS}, f, ensure_ascii=False, indent=2)


# ──────────────────────────────────────────────────────────────
# 검색 기록 · 즐겨찾기 (사용자별 AppData 폴더에 저장 → exe 폴더가 읽기 전용이어도 동작)
# ──────────────────────────────────────────────────────────────
MAX_RECENT = 10


class HistoryStore:
    def __init__(self):
        base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
        if not base:
            base = app_dir()
        os.makedirs(base, exist_ok=True)
        self.path = os.path.join(base, "history.json")
        # 예전 이름(KoreaGeoPicker) 폴더의 기록이 있으면 처음 한 번 옮겨옴
        old = os.path.join(os.path.dirname(base), OLD_APP_NAME, "history.json")
        if not os.path.exists(self.path) and os.path.exists(old):
            try:
                with open(old, "rb") as src, open(self.path, "wb") as dst:
                    dst.write(src.read())
            except OSError:
                pass
        self.data = {"queries": [], "recent": [], "favorites": [], "options": {}}
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            for k in self.data:
                if isinstance(loaded.get(k), type(self.data[k])):
                    self.data[k] = loaded[k]
        except (OSError, ValueError):
            pass

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    @staticmethod
    def _same(a, b):
        return (round(a["lat"], 6), round(a["lon"], 6)) == (round(b["lat"], 6), round(b["lon"], 6))

    def add_query(self, q):
        qs = [x for x in self.data["queries"] if x != q]
        self.data["queries"] = ([q] + qs)[:MAX_RECENT]
        self.save()

    def add_recent(self, pt):
        rest = [x for x in self.data["recent"] if not self._same(x, pt)]
        self.data["recent"] = ([pt] + rest)[:MAX_RECENT]
        self.save()

    def add_favorite(self, pt):
        if any(self._same(x, pt) for x in self.data["favorites"]):
            return False
        self.data["favorites"].insert(0, pt)
        self.save()
        return True


# ──────────────────────────────────────────────────────────────
# 좌표 변환 / 파싱
# ──────────────────────────────────────────────────────────────
def to_dms(dd, is_lat, sec_digits=1):
    """십진수 → 도분초. 반올림 자리올림(59.95" → 60")을 정수 연산으로 처리."""
    hemi = ("N" if dd >= 0 else "S") if is_lat else ("E" if dd >= 0 else "W")
    scale = 10 ** sec_digits
    t = round(abs(dd) * 3600 * scale)
    d, rem = divmod(t, 3600 * scale)
    m, s = divmod(rem, 60 * scale)
    width = 3 + sec_digits if sec_digits else 2
    return f"{d}°{m:02d}'{s / scale:0{width}.{sec_digits}f}\"{hemi}"


def to_ddm(dd, is_lat, min_digits=3):
    """십진수 → 도 + 십진 분 (GPS 기기에서 흔한 형식)."""
    hemi = ("N" if dd >= 0 else "S") if is_lat else ("E" if dd >= 0 else "W")
    scale = 10 ** min_digits
    t = round(abs(dd) * 60 * scale)
    d, rem = divmod(t, 60 * scale)
    return f"{d}°{rem / scale:0{3 + min_digits}.{min_digits}f}'{hemi}"


_DD_RE = re.compile(
    r"^\s*([+-]?\d{1,3}(?:\.\d+)?)\s*(?:,|\s)\s*([+-]?\d{1,3}(?:\.\d+)?)\s*$"
)
_DMS_RE = re.compile(
    r"([NSEW])?\s*"
    r"(\d{1,3}(?:\.\d+)?)\s*[°º˚]\s*"
    r"(?:(\d{1,2}(?:\.\d+)?)\s*['′’]\s*)?"
    r"(?:(\d{1,2}(?:\.\d+)?)\s*(?:\"|″|”|'')\s*)?"
    r"([NSEW])?"
)


def parse_coords(text):
    """'37.5665, 126.978' 또는 도분초 문자열 → (lat, lon). 좌표가 아니면 None."""
    m = _DD_RE.match(text)
    if m:
        lat, lon = float(m.group(1)), float(m.group(2))
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return lat, lon
        return None

    if not re.search(r"[°º˚]", text):
        return None
    parts = [p for p in _DMS_RE.findall(text) if p[1]]
    if len(parts) != 2:
        return None

    vals = []
    for pre, d, mi, s, suf in parts:
        v = float(d) + float(mi or 0) / 60 + float(s or 0) / 3600
        hemi = pre or suf
        if hemi in ("S", "W"):
            v = -v
        vals.append((v, hemi))

    (a, ha), (b, hb) = vals
    if ha in ("E", "W") or hb in ("N", "S"):  # 경도가 먼저 온 경우
        a, b = b, a
    if -90 <= a <= 90 and -180 <= b <= 180:
        return a, b
    return None


# ──────────────────────────────────────────────────────────────
# API 클라이언트
# ──────────────────────────────────────────────────────────────
class ApiError(Exception):
    pass


_URL_RE = re.compile(r"https?://[^\s'\"<>)]+")


def net_error_text(e):
    """오류를 화면에 보여 줄 짧은 문장으로. 주소창 형태의 URL은 '?' 뒤(API 키가 들어 있음)를 지움."""
    host = ""
    req = getattr(e, "request", None)
    if req is not None and getattr(req, "url", None):
        host = req.url.split("/")[2] if "://" in req.url else ""
    where = f"{host} " if host else ""
    if isinstance(e, requests.exceptions.Timeout):
        return f"{where}서버 응답 시간 초과 — 잠시 후 다시 시도하세요."
    if isinstance(e, requests.exceptions.SSLError):
        return f"{where}보안 연결(SSL) 실패 — 백신·프록시 설정을 확인하세요."
    if isinstance(e, requests.exceptions.ConnectionError):
        return f"{where}서버에 연결하지 못했습니다 — 인터넷 연결을 확인하거나 잠시 후 다시 시도하세요."
    if isinstance(e, requests.exceptions.HTTPError) and e.response is not None:
        return f"{where}서버 오류 (HTTP {e.response.status_code})"
    return _URL_RE.sub(lambda m: m.group(0).split("?")[0], str(e))


class KakaoLocal:
    BASE = "https://dapi.kakao.com/v2/local"

    def __init__(self, rest_key):
        self.key = re.sub(r"\s+", "", rest_key)

    def _get(self, path, params):
        if not self.key:
            raise ApiError("카카오 REST API 키가 설정되지 않았습니다.")
        r = requests.get(
            self.BASE + path, params=params, timeout=TIMEOUT,
            headers={"Authorization": f"KakaoAK {self.key}"},
        )
        if r.status_code != 200:
            try:
                msg = r.json().get("message") or r.text
            except ValueError:
                msg = r.text
            raise ApiError(f"카카오 API 오류 {r.status_code}: {msg}")
        return r.json()

    def search_address(self, query, size=10):
        return self._get("/search/address.json",
                         {"query": query, "size": size})["documents"]

    def search_keyword(self, query, size=15, **extra):
        return self._get("/search/keyword.json",
                         dict({"query": query, "size": size}, **extra))["documents"]

    def nearby_mountains(self, lat, lon, radius=10000, limit=6):
        """주변 산(정상 위치 기준)을 가까운 순으로: [(이름, 거리 m), ...]"""
        found = {}
        for q in ("산", "봉"):
            for page in (1, 2, 3):
                docs = self.search_keyword(q, x=lon, y=lat, radius=radius,
                                           sort="distance", page=page)
                for d in docs:
                    cats = [c.strip() for c in d.get("category_name", "").split(">")]
                    if "산" in cats or "봉우리" in cats:
                        name = d.get("place_name", "").strip()
                        dist = int(d.get("distance") or 0)
                        if name and (name not in found or dist < found[name]):
                            found[name] = dist
                if len(docs) < 15:
                    break
        return sorted(found.items(), key=lambda kv: kv[1])[:limit]

    def coord2address(self, lat, lon):
        docs = self._get("/geo/coord2address.json",
                         {"x": lon, "y": lat})["documents"]
        return docs[0] if docs else None


class JusoEnglish:
    """행정안전부 영문주소 검색 API."""
    URL = "https://business.juso.go.kr/addrlink/addrEngApi.do"

    def __init__(self, key):
        self.key = re.sub(r"\s+", "", key)

    def search(self, keyword, count=5):
        kw = re.sub(r"[%=><\[\]]", " ", keyword).strip()
        params = {"confmKey": self.key, "currentPage": 1, "countPerPage": count,
                  "keyword": kw, "resultType": "json"}
        for attempt in (1, 2):           # 연결 실패·시간 초과는 0.7초 쉬고 한 번 더
            try:
                r = requests.get(self.URL, timeout=TIMEOUT, params=params)
                break
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
                if attempt == 2:
                    raise
                time.sleep(0.7)
        r.raise_for_status()
        res = r.json().get("results", {})
        common = res.get("common", {})
        if str(common.get("errorCode", "0")) != "0":
            raise ApiError(f"영문주소 API 오류 {common.get('errorCode')}: "
                           f"{common.get('errorMessage')}")
        return res.get("juso") or []


# 주소 끝의 번지 ( '산 12-3', '123', '45-6' )
_LOT_RE = re.compile(r"\s+(산\s*)?(\d+)(?:-(\d+))?\s*$")


def _lot_matches(query, item):
    """검색어의 번지와 결과의 번지가 같은지 확인 (필드가 없으면 통과)."""
    m = _LOT_RE.search(query)
    if not m or "lnbrMnnm" not in item:
        return True
    is_san, main, sub = bool(m.group(1)), m.group(2), m.group(3) or "0"
    try:
        same_main = int(item.get("lnbrMnnm") or -1) == int(main)
        same_sub = int(item.get("lnbrSlno") or 0) == int(sub)
    except ValueError:
        return True
    same_san = str(item.get("mtYn", "0")) == ("1" if is_san else "0")
    return same_main and same_sub and same_san


def _region_from_item(item, dropped=()):
    """영문주소 결과 → 행정구역 영문 (광역 → 세부 순)."""
    keys = ("siNm", "sggNm", "emdNm", "liNm")
    if any(item.get(k) for k in keys):
        p = {k: (item.get(k) or "").strip() for k in keys}
        if any(t.endswith(("시", "군", "구")) for t in dropped):
            p["sggNm"] = p["emdNm"] = p["liNm"] = ""
        if any(t.endswith(("읍", "면", "동", "가")) for t in dropped):
            p["emdNm"] = p["liNm"] = ""
        if any(t.endswith("리") for t in dropped):
            p["liNm"] = ""
        return ", ".join(p[k] for k in keys if p[k])

    # 필드가 없으면 영문 지번주소 문자열을 분해 (세부 → 광역 순으로 나옴)
    s = re.sub(r"^\s*(San\s*)?\d+(-\d+)?\s*,?\s*", "", item.get("jibunAddr", ""))
    parts = [x.strip() for x in s.split(",") if x.strip()]
    parts.reverse()
    if dropped:
        parts = parts[: max(1, len(parts) - len(dropped))]
    return ", ".join(parts)


# 라벨용 광역 단위 축약 (도 → "OO Prov.", 특별·광역시 → 도시명)
_TOP_LEVEL = [
    (r"jeonnam-?gwangju", "Jeonnam-Gwangju"),     # 2026.7.1 통합 → _split_merged에서 옛 단위로 나눔
    (r"gyeonggi", "Gyeonggi Prov."),
    (r"gangwon", "Gangwon Prov."),
    (r"chungcheongbuk|chungbuk", "Chungbuk Prov."),
    (r"chungcheongnam|chungnam", "Chungnam Prov."),
    (r"jeollabuk|jeonbuk", "Jeonbuk Prov."),
    (r"jeollanam|jeonnam", "Jeonnam Prov."),
    (r"gyeongsangbuk|gyeongbuk", "Gyeongbuk Prov."),
    (r"gyeongsangnam|gyeongnam", "Gyeongnam Prov."),
    (r"jeju", "Jeju Prov."),
    (r"seoul", "Seoul"), (r"busan", "Busan"), (r"daegu", "Daegu"),
    (r"incheon", "Incheon"), (r"gwangju", "Gwangju"), (r"daejeon", "Daejeon"),
    (r"ulsan", "Ulsan"), (r"sejong", "Sejong"),
]


# 통합특별시 → 옛 광역 단위로 나눠 표기 (라벨·문헌과 이어지도록)
# (통합 이름, 옛 특별·광역시, 그 시에 속했던 자치구[영문·한글], 나머지 지역의 옛 도)
_MERGED = [
    ("Jeonnam-Gwangju", "Gwangju", "광주",
     {"dong-gu", "seo-gu", "nam-gu", "buk-gu", "gwangsan-gu", "동구", "서구", "남구", "북구", "광산구"},
     "Jeonnam Prov."),
]


_OLD_PROV_FULL = {"Jeonnam Prov.": "Jeollanam-do"}   # 통합 전 영문 도 이름 (PROV_FULL용)


def _split_merged(top, sgg):
    """통합특별시면 시·군·구(sgg)를 보고 옛 단위로: 'Jeonnam-Gwangju' + 'Seo-gu' → 'Gwangju'."""
    for name, city, _ko, gus, prov in _MERGED:
        if top == name:
            return city if (sgg or "").strip().lower() in gus else prov
    return top


def _abbrev_top(name):
    low = name.lower()
    for pat, label in _TOP_LEVEL:
        if re.match(pat, low):
            return label
    return name


_CHO = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"]
_JUNG = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we",
         "wi", "yu", "eu", "ui", "i"]
# 받침 → (대표음 종류, 받침으로 읽을 때, 뒤 모음으로 넘어갈 때)
_JONG = [None, ("K", "k", "g"), ("K", "k", "kk"), ("K", "k", "g"), ("N", "n", "n"), ("N", "n", "j"),
         ("N", "n", "n"), ("T", "t", "d"), ("L", "l", "r"), ("K", "k", "g"), ("M", "m", "m"),
         ("L", "l", "b"), ("L", "l", "s"), ("L", "l", "t"), ("P", "p", "p"), ("L", "l", "r"),
         ("M", "m", "m"), ("P", "p", "b"), ("P", "p", "s"), ("T", "t", "s"), ("T", "t", "ss"),
         ("NG", "ng", "ng"), ("T", "t", "j"), ("T", "t", "ch"), ("K", "k", "k"), ("T", "t", "t"),
         ("P", "p", "p"), ("T", "t", "")]
_NASAL = {"K": "ng", "T": "n", "P": "m", "N": "n", "M": "m", "NG": "ng", "L": "l"}


def romanize(word):
    """한글 지명 → 로마자 (예: 속리산 → Songnisan, 한라산 → Hallasan, 청량산 → Cheongnyangsan)."""
    syl = []
    for ch in word:
        c = ord(ch) - 0xAC00
        if 0 <= c < 11172:
            syl.append([_CHO[c // 588], _JUNG[(c % 588) // 28], _JONG[c % 28], c // 588])
        else:
            syl.append([None, ch, None, None])
    out = []
    for i, (cho, jung, jong, _) in enumerate(syl):
        if cho is None:                     # 한글이 아닌 글자
            out.append(jung)
            continue
        nxt = syl[i + 1] if i + 1 < len(syl) and syl[i + 1][0] is not None else None
        fin = jong[1] if jong else ""
        if jong and nxt:
            kind, n_idx = jong[0], nxt[3]
            if n_idx == 11:                 # 다음 글자가 ㅇ(모음 시작) → 연음
                fin = "ng" if kind == "NG" else ""
                if kind != "NG":
                    nxt[0] = jong[2]
            elif n_idx in (2, 6):           # 다음이 ㄴ·ㅁ → 비음화 (국망 → 궁망)
                fin = _NASAL[kind]
                if kind == "L" and n_idx == 2:
                    nxt[0] = "l"            # ㄹ+ㄴ → ㄹㄹ (설날 → 설랄)
            elif n_idx == 5:                # 다음이 ㄹ
                if kind == "N":
                    fin, nxt[0] = "l", "l"  # 한라 → 할라
                elif kind == "L":
                    fin, nxt[0] = "l", "l"
                else:
                    fin, nxt[0] = _NASAL[kind], "n"   # 속리 → 송니, 청량 → 청냥
        out.append(cho + jung + fin)
    r = "".join(out)
    return r[:1].upper() + r[1:]


def mountain_en(name_ko):
    """카카오 장소 이름 → 라벨용 영문 (속리산 → Mt. Songnisan, 천왕봉 → Cheonwangbong Peak)."""
    words = name_ko.split()
    if len(words) == 1 and words[0].endswith("산"):
        return f"Mt. {romanize(words[0])}"
    en = " ".join(romanize(w) for w in words)
    return f"{en} Peak" if words and words[-1].endswith("봉") else en


_PAREN_TAIL_RE = re.compile(r"\s*\([^)]*\)\s*$")                # 주소 끝의 (참고항목)
_LEAD_NUM_RE = re.compile(r"^((?:San\s+)?\d+(?:-\d+)?)\s+(?=[A-Za-z])")
_ZIP_COUNTRY_RE = re.compile(r"\d{5}|(Republic of )?Korea", re.I)
_EN_NUM_RE = re.compile(r"(San\s+)?\d+(-\d+)?")
_KO_NUM_RE = re.compile(r"\d+(-\d+)?|산")


def order_en(addr, descending):
    """공식 영문 주소(작은 단위 → 큰 단위)를 화면 표시용으로 정렬.
    descending: '1, Chungdae-ro, Seowon-gu, Cheongju-si, Chungcheongbuk-do'
              → 'Chungcheongbuk-do, Cheongju-si, Seowon-gu, Chungdae-ro 1'"""
    if not addr or not descending:
        return addr
    parts = _split_csv(_LEAD_NUM_RE.sub(r"\1, ", addr.strip()))
    if len(parts) >= 2 and _EN_NUM_RE.fullmatch(parts[0]):
        num = parts.pop(0)
        parts[0] = f"{parts[0]} {num}"
    return ", ".join(reversed(parts))


def order_region(region_large_to_small, descending):
    """영문 행정구역(광역 → 세부로 저장)을 표시 순서에 맞춤."""
    if not region_large_to_small or descending:
        return region_large_to_small
    return ", ".join(reversed([x.strip() for x in region_large_to_small.split(",") if x.strip()]))


_METRO = {"Seoul", "Busan", "Daegu", "Incheon", "Gwangju", "Daejeon", "Ulsan", "Sejong"}


def _split_csv(text):
    return [x.strip() for x in text.split(",") if x.strip()]


def _label_parts(road_en, jibun_en, region_en):
    """라벨용 주소 조각 → (광역 단위 축약, 나머지[작은 단위부터])."""
    return _label_parts_full(road_en, jibun_en, region_en)[1:]


def _label_parts_full(road_en, jibun_en, region_en):
    """라벨용 주소 조각 → (영문 광역 이름 원문, 광역 단위 축약, 나머지[작은 단위부터]).
    도로명 → 지번 → 행정구역 순으로 있는 것을 사용."""
    src = (road_en or jibun_en or "").strip()
    if src:
        src = _PAREN_TAIL_RE.sub("", src)
        src = _LEAD_NUM_RE.sub(r"\1, ", src)
        parts = _split_csv(src)
        while parts and _ZIP_COUNTRY_RE.fullmatch(parts[-1]):
            parts.pop()                                          # 우편번호·국가명 제거
        if not parts:
            return "", "", []
        rest = parts[:-1]
        return parts[-1], _split_merged(_abbrev_top(parts[-1]), rest[-1] if rest else ""), rest
    if region_en.strip():
        parts = _split_csv(region_en)
        top = _split_merged(_abbrev_top(parts[0]), parts[1] if len(parts) > 1 else "")
        return parts[0], top, list(reversed(parts[1:]))           # 광역 → 세부를 뒤집음
    return "", "", []


def _descend(rest):
    """작은 단위부터인 조각을 큰 단위부터로 (번지·건물번호는 도로명/리 뒤에 붙임)."""
    parts = list(reversed(rest))
    if len(parts) >= 2 and _EN_NUM_RE.fullmatch(parts[-1]):
        num = parts.pop()
        parts[-1] = f"{parts[-1]} {num}"
    return parts


# ───────────────────────── 라벨 형식 (템플릿) ─────────────────────────
LABEL_DEFAULT_TEMPLATE = "Korea: [{PROV} Prov. ][{MTN}, ]{en_road}, {DMS}, {ELEV}"
LABEL_TEMPLATE_VERSION = 6   # 저장된 형식이 이보다 오래되면 migrate_label_template로 고침

# 도 약칭 코드 (국내 곤충 분류 논문에서 흔히 쓰는 두 글자)
PROV_CODES = {"Gyeonggi": "GG", "Gangwon": "GW", "Chungbuk": "CB", "Chungnam": "CN",
              "Jeonbuk": "JB", "Jeonnam": "JN", "Gyeongbuk": "GB", "Gyeongnam": "GN", "Jeju": "JJ"}

# (표기, 설명, 예시) — 대소문자를 구분합니다
LABEL_FIELDS = [
    ("{PROV}", "도 약칭 (특별·광역시이면 비어 있음)", "Chungbuk"),
    ("{PROV_FULL}", "도 전체 이름 (특별·광역시이면 비어 있음)", "Chungcheongbuk-do"),
    ("{PROV_code}", "도 약칭 코드", "CB (경기 GG, 강원 GW, 충남 CN, 전북 JB, 전남 JN, 경북 GB, 경남 GN, 제주 JJ)"),
    ("{MCITY}", "특별·광역시 (도이면 비어 있음)", "(충북대는 빈칸) / 서울이면 Seoul"),
    ("{en_road}", "영문 도로명주소 · 작은 지역부터 (없으면 지번)", "1, Chungdae-ro, Seowon-gu, Cheongju-si"),
    ("{en_ROAD}", "영문 도로명주소 · 큰 지역부터 (없으면 지번)", "Cheongju-si, Seowon-gu, Chungdae-ro 1"),
    ("{en_jibun}", "영문 지번주소 · 작은 지역부터", "12, Gaesin-dong, Seowon-gu, Cheongju-si"),
    ("{en_JIBUN}", "영문 지번주소 · 큰 지역부터", "Cheongju-si, Seowon-gu, Gaesin-dong 12"),
    ("{kr_road}", "한글 도로명주소 · 작은 지역부터 (없으면 지번)", "충대로 1, 서원구, 청주시"),
    ("{kr_ROAD}", "한글 도로명주소 · 큰 지역부터 (없으면 지번)", "청주시 서원구 충대로 1"),
    ("{kr_jibun}", "한글 지번주소 · 작은 지역부터", "개신동 12, 서원구, 청주시"),
    ("{kr_JIBUN}", "한글 지번주소 · 큰 지역부터", "청주시 서원구 개신동 12"),
    ("{MTN}", "가까운 산에서 고른 산 이름 ('산 이름 포함'을 끄면 비어 있음)", "Mt. Guryongsan"),
    ("{KO}", "한글 주소 (도로명, 없으면 지번)", "충청북도 청주시 서원구 충대로 1"),
    ("{DMS}", "좌표 · 도분초", "36°37'32.2\"N 127°27'21.3\"E"),
    ("{DD}", "좌표 · 십진수", "36.625602, 127.455906"),
    ("{DDM}", "좌표 · 도 + 십진 분", "36°37.536'N 127°27.354'E"),
    ("{LAT}", "위도 (십진수)", "36.625602"),
    ("{LON}", "경도 (십진수)", "127.455906"),
    ("{ELEV}", "고도 (단위 포함)", "71 m"),
    ("{ELEV_NUM}", "고도 숫자만", "71"),
]
_LABEL_KEYS = {f[0][1:-1] for f in LABEL_FIELDS}


def label_unknown(template):
    """형식에 쓴 {…} 중 알 수 없는 항목 목록."""
    return [m for m in _ITEM.findall(template) if m not in _LABEL_KEYS]


_ITEM = re.compile(r"\{([^{}]*)\}")
_GROUP_RE = re.compile(r"\[([^\[\]]*)\]")
_SEP_RE = re.compile(r"(\s*[,;]\s*)")
_SPACES_RE = re.compile(r"[ \t]{2,}")


def _items(text):
    return [k for k in _ITEM.findall(text) if k in _LABEL_KEYS]


def fill_label(template, values):
    """형식의 {항목}을 값으로 채움. 모르는 {항목}은 그대로 둠 (미리보기에서 바로 보이도록).
    - [ … ] : 안의 항목 중 하나라도 비면 괄호 안 전체를 뺌 (항목이 없는 [ ]는 글자 그대로)
    - 쉼표·세미콜론으로 나뉜 한 칸의 항목이 모두 비면 그 칸을 구분자와 함께 뺌"""
    def group(m):
        ks = _items(m.group(1))
        if not ks:
            return m.group(0)
        return m.group(1) if all(values.get(k) for k in ks) else ""
    t = _GROUP_RE.sub(group, template)
    pieces = _SEP_RE.split(t)
    segs, seps = pieces[0::2], pieces[1::2]
    out, started = "", False
    for i, seg in enumerate(segs):
        ks = _items(seg)
        if ks and not any(values.get(k) for k in ks):
            continue                                   # 빈 칸은 구분자와 함께 뺌
        if started:
            out += seps[i - 1]
        out += seg
        started = True
    out = _ITEM.sub(lambda m: values.get(m.group(1), "") if m.group(1) in _LABEL_KEYS else m.group(0), out)
    return _SPACES_RE.sub(" ", out).strip()


def _ko_parts(road, jibun):
    """한글 주소 → (광역 단위, 나머지[큰 단위부터]). 번지·건물번호는 앞 조각에 붙임.
    '충북 보은군 속리산면 사내리 산 1' → ('충북', ['보은군', '속리산면', '사내리 산 1'])"""
    src = _PAREN_TAIL_RE.sub("", (road or jibun or "").strip())
    toks = src.split()
    if not toks:
        return "", []
    top, out = toks[0], []
    for t in toks[1:]:
        if out and (_KO_NUM_RE.fullmatch(t) or out[-1].endswith(" 산") or out[-1] == "산"):
            out[-1] = f"{out[-1]} {t}"          # 번지·'산 1'·건물번호는 앞 조각에 붙임
        else:
            out.append(t)
    return top, out


def label_values(pt, mountain="", use_mcity=False):
    """선택 지점 정보(pt) → 라벨 형식에 넣을 값들.
    use_mcity: 형식에 {MCITY}가 있으면 True — 특별·광역시를 {MCITY} 자리에 두고 주소에서 뺌.
    없으면 특별·광역시는 주소 항목의 소문자판(작은 지역부터) 맨 끝 / 대문자판 맨 앞에 들어감."""
    road_en, jibun_en, region_en = pt.get("road_en", ""), pt.get("jibun_en", ""), pt.get("region_en", "")
    raw_top, top, rest = _label_parts_full(road_en, jibun_en, region_en)
    metro = top in _METRO
    prov = "" if metro else re.sub(r"\s*Prov\.$", "", top)
    if metro or not top:
        prov_full = ""
    elif _abbrev_top(raw_top) == top:
        prov_full = raw_top                     # 주소에 적힌 그대로 (Chungcheongbuk-do 등)
    else:
        prov_full = _OLD_PROV_FULL.get(top, raw_top)   # 통합특별시의 옛 도 지역
    v = {"PROV": prov, "PROV_FULL": prov_full, "PROV_code": PROV_CODES.get(prov, ""),
         "MCITY": top if metro else ""}

    def en_items(t, r):
        if not t:
            return "", ""
        city = [t] if (t in _METRO and not use_mcity) else []
        return ", ".join(r + city), ", ".join(city + _descend(r))

    def kr_items(ko_road, ko_jibun, t):
        ktop, krest = _ko_parts(ko_road, ko_jibun)
        for _name, mcity, ko_city, gus, _prov in _MERGED:
            if t == mcity and krest and krest[0] in gus:
                ktop = ko_city                                     # 전남광주통합특별시 서구 → 광주
        kcity = [ktop] if (ktop and t in _METRO and not use_mcity) else []
        return (", ".join(list(reversed(krest)) + kcity),          # 작은 지역부터 (쉼표)
                " ".join(kcity + krest))                           # 큰 지역부터 (한국식 띄어쓰기)

    # 도로명 항목: 도로명주소, 없으면 지번 / 지번 항목: 지번주소
    jtop, jrest = _label_parts("", jibun_en, region_en)
    v["en_road"], v["en_ROAD"] = en_items(top, rest)
    v["en_jibun"], v["en_JIBUN"] = en_items(jtop, jrest)
    v["kr_road"], v["kr_ROAD"] = kr_items(pt.get("road", ""), pt.get("jibun", ""), top)
    v["kr_jibun"], v["kr_JIBUN"] = kr_items("", pt.get("jibun", ""), jtop)
    v["MTN"] = mountain
    v["KO"] = pt.get("road") or pt.get("jibun") or ""
    lat, lon = pt.get("lat"), pt.get("lon")
    if lat is not None and lon is not None:
        v["DMS"] = f"{to_dms(lat, True)} {to_dms(lon, False)}"
        v["DD"] = f"{lat:.6f}, {lon:.6f}"
        v["DDM"] = f"{to_ddm(lat, True)} {to_ddm(lon, False)}"
        v["LAT"], v["LON"] = f"{lat:.6f}", f"{lon:.6f}"
    if pt.get("elev") is not None:
        v["ELEV_NUM"] = f"{pt['elev']:.0f}"
        v["ELEV"] = v["ELEV_NUM"] + " m"
    return v


def migrate_label_template(tpl, from_v=0):
    """시험판에서 저장한 형식을 지금 항목으로 고침.
    v0~2: {LOC}/{loc}, 'Gyeongbuk Prov.'를 내던 {PROV} / v3: {kr_loc}가 영문 큰 지역부터였음
    v4: {…_road}·{…_jibun}·{kr_loc}·{kr_LOC}·{ROAD}·{JIBUN} → 도로명/지번 항목으로."""
    if from_v < 3:
        tpl = tpl.replace("{PROV} {en_loc}", "[{PROV} Prov. ]{en_loc}")
        tpl = tpl.replace("{PROV}, {kr_loc}", "[{PROV} Prov., ]{kr_loc}")
        tpl = re.sub(r"\{PROV\}(?! Prov\.)", "[{PROV} Prov.]", tpl)
        tpl = tpl.replace("{loc}", "[{PROV} Prov. ]{en_loc}").replace("{LOC}", "[{PROV} Prov., ]{kr_loc}")
    if from_v < 4:
        tpl = tpl.replace("{kr_loc}", "{en_LOC}")
    if from_v < 5:    # 주소 항목을 도로명 / 지번으로 나눔
        for old, new in (("{en_loc}", "{en_road}"), ("{en_LOC}", "{en_ROAD}"), ("{kr_loc}", "{kr_road}"),
                         ("{kr_LOC}", "{kr_ROAD}"), ("{ROAD}", "{en_road}"), ("{JIBUN}", "{en_jibun}")):
            tpl = tpl.replace(old, new)
    return tpl


def template_from_old_options(tpl, opts):
    """1.3.x의 '지번 주소 우선' 체크 설정을 형식에 옮김 (1.4에서 체크박스 대신 지번 항목으로).
    '산 이름 포함'을 켜 두었는데 형식에 {MTN}이 없으면 [{MTN}, ]를 넣음."""
    if opts.get("label_jibun_first"):
        tpl = tpl.replace("{en_road}", "{en_jibun}").replace("{en_ROAD}", "{en_JIBUN}")
    if opts.get("label_mountain") and "{MTN}" not in tpl:
        tpl = re.sub(r"\{(en_road|en_ROAD|en_jibun|en_JIBUN)\}", r"[{MTN}, ]{\1}", tpl, count=1)
    return tpl


def label_fields_html():
    rows = "".join(
        f"<tr><td><b><code>{html.escape(k)}</code></b></td><td>{html.escape(d)}</td>"
        f"<td style='color:#666'>{html.escape(e)}</td></tr>" for k, d, e in LABEL_FIELDS)
    return (
        "<h3>라벨 형식에 쓸 수 있는 항목</h3>"
        "<p>형식 칸에 글자와 항목을 섞어 쓰면, 항목 자리에 선택한 지점의 값이 들어갑니다.<br>"
        "예: <code>South Korea, {PROV_code}{MCITY}, {en_ROAD}, {DMS}, alt. {ELEV}</code><br>"
        "→ South Korea, CB, Cheongju-si, Seowon-gu, Chungdae-ro 1, 36°37'32.2\"N 127°27'21.3\"E, alt. 71 m<br>"
        "<span style='color:#666'>표의 예시는 충북대학교 자연대5호관(충청북도 청주시 서원구 충대로 1) 기준입니다.</span></p>"
        "<table cellspacing='0' cellpadding='4' border='1' style='border-collapse:collapse'>"
        "<tr><th>항목</th><th>내용</th><th>예시</th></tr>" + rows + "</table>"
        "<ul>"
        "<li>대소문자를 구분합니다. 주소는 소문자 <code>loc</code>가 작은 지역부터, 대문자 <code>LOC</code>가 큰 지역부터입니다.</li>"
        "<li><b>[ ] 괄호</b>: 안의 항목이 비면 괄호 안 글자까지 함께 빠집니다. "
        "<code>[{PROV} Prov. ]</code>는 도일 때만 'Gyeongbuk Prov. '가 되고 광역시면 통째로 빠집니다.</li>"
        "<li>쉼표·세미콜론 사이 한 칸의 항목이 모두 비면 그 칸이 쉼표와 함께 빠집니다. "
        "예: <code>…, alt. {ELEV}, …</code>는 고도가 없으면 'alt.'까지 빠집니다.</li>"
        "<li><b>특별·광역시</b>: 형식에 <code>{MCITY}</code>가 있으면 도시명이 그 자리에 들어가고 주소에서는 빠집니다. "
        "<code>{MCITY}</code>가 없으면 지금까지처럼 소문자 항목(<code>{en_road}</code> 등)은 맨 끝, "
        "대문자 항목(<code>{en_ROAD}</code> 등)은 맨 앞에 도시명이 붙습니다.<br>"
        "예: 기본 형식 <code>Korea: [{PROV} Prov. ]{en_road}</code> → "
        "Korea: Chungbuk Prov. 1, Chungdae-ro, Seowon-gu, Cheongju-si / Korea: 161, Sajik-ro, Jongno-gu, Seoul</li>"
        "<li><b>도로명 항목</b>(<code>_road</code>·<code>_ROAD</code>)은 도로명주소가 없으면 지번주소를 씁니다. "
        "지번으로 쓰려면 <code>_jibun</code>·<code>_JIBUN</code> 항목을 쓰세요.</li>"
        "<li><b>산 이름</b>은 <code>{MTN}</code> 자리에 들어가고, <b>산 이름 포함</b>을 끄거나 근처에 산이 없으면 비어 있습니다. "
        "기본 형식처럼 <code>[{MTN}, ]</code>로 감싸 두면 비었을 때 쉼표까지 깔끔하게 빠집니다.</li>"
        "<li>날짜·채집자처럼 프로그램이 모르는 내용은 글자로 적어 두면 그대로 복사됩니다.</li>"
        "</ul>")


# 카카오 한글 주소의 첫 낱말(광역 단위) → (공식 이름, 라벨용 광역 단위)
# 카카오는 '광주 북구 …'처럼 줄여 쓰는데, 영문주소 검색에서 '광주'가 다른 지역과 섞이지 않도록
# 공식 이름으로 바꿔 검색하고, 결과의 광역 단위가 맞는지 확인한다.
_KO_TOP = [
    (r"서울", "서울특별시", "Seoul"), (r"부산", "부산광역시", "Busan"), (r"대구", "대구광역시", "Daegu"),
    (r"인천", "인천광역시", "Incheon"), (r"전남광주", "전남광주통합특별시", "Jeonnam-Gwangju"),
    (r"광주(광역시)?$", "광주광역시", "Gwangju"),
    (r"대전", "대전광역시", "Daejeon"), (r"울산", "울산광역시", "Ulsan"), (r"세종", "세종특별자치시", "Sejong"),
    (r"경기", "경기도", "Gyeonggi Prov."), (r"강원", "강원특별자치도", "Gangwon Prov."),
    (r"충북|충청북", "충청북도", "Chungbuk Prov."), (r"충남|충청남", "충청남도", "Chungnam Prov."),
    (r"전북|전라북", "전북특별자치도", "Jeonbuk Prov."), (r"전남|전라남", "전라남도", "Jeonnam Prov."),
    (r"경북|경상북", "경상북도", "Gyeongbuk Prov."), (r"경남|경상남", "경상남도", "Gyeongnam Prov."),
    (r"제주", "제주특별자치도", "Jeju Prov."),
]


def _ko_top(addr):
    """'광주 북구 용봉동 1' → ('광주', '광주광역시', 'Gwangju'), 모르면 None."""
    toks = (addr or "").split()
    if not toks:
        return None
    for pat, full, label in _KO_TOP:
        if re.match(pat, toks[0]):
            return toks[0], full, label
    return None


def _item_top(item):
    """영문주소 결과의 광역 단위 (라벨용 축약), 알 수 없으면 ''."""
    sn = (item.get("siNm") or "").strip()
    if not sn:
        parts = [x.strip() for x in (item.get("roadAddr") or item.get("jibunAddr") or "").split(",")
                 if x.strip()]
        sn = parts[-1] if parts else ""
    return _abbrev_top(sn) if sn else ""


def _same_top(found, expected):
    """광역 단위가 같은지 (통합특별시와 옛 시·도는 같은 것으로 봄)."""
    if not found or found == expected:
        return True
    for name, city, _ko, _gus, prov in _MERGED:      # 통합특별시 ↔ 옛 시·도 (옛 시 ↔ 옛 도는 다름)
        if {found, expected} in ({name, city}, {name, prov}):
            return True
    return False


def english_lookup(juso, road, jibun):
    out = {"road_en": "", "jibun_en": "", "region_en": "", "note": ""}
    if juso is None or not juso.key:
        out["note"] = "영문주소 API 키 미설정"
        return out
    top = _ko_top(road) or _ko_top(jibun)

    def search(q, n):
        """광역 단위를 공식 이름으로 바꿔 먼저 검색하고, 광역 단위가 다른 결과는 버림."""
        queries = [q]
        if top:
            first = q.split()[0] if q.split() else ""
            if first == top[0] and first != top[1]:
                queries.insert(0, top[1] + q[len(first):])
        for qq in queries:
            items = juso.search(qq, n)
            if top:
                items = [it for it in items if _same_top(_item_top(it), top[2])]
            if items:
                return items
        return []

    # 1) 정확한 건물 주소 일치
    for q in (road, jibun):
        if not q:
            continue
        if q is jibun and not _LOT_RE.search(q):
            continue  # 번지가 없는 지역명은 2) 단계로
        for it in search(q, 5):
            if q is road or _lot_matches(q, it):
                out["road_en"] = it.get("roadAddr", "")
                out["jibun_en"] = it.get("jibunAddr", "")
                out["region_en"] = _region_from_item(it)
                return out

    # 2) 건물 주소가 없는 지점 → 행정구역만 영문 표기
    base = jibun or road
    if not base:
        out["note"] = "주소 정보 없음"
        return out
    tokens = _LOT_RE.sub("", base).split()
    for drop in range(0, 3):
        if len(tokens) - drop < 2:
            break
        q = " ".join(tokens[: len(tokens) - drop])
        items = search(q, 5)[:1]
        if items:
            dropped = tokens[len(tokens) - drop:]
            out["region_en"] = _region_from_item(items[0], dropped)
            lot = _LOT_RE.search(base) if base is jibun else None
            if lot and drop == 0 and out["region_en"]:
                # 산 128-1 → "San 128-1, Jeokmok-ri, Buk-myeon, Gapyeong-gun, Gyeonggi-do"
                num = lot.group(2) + (f"-{lot.group(3)}" if lot.group(3) else "")
                if lot.group(1):
                    num = "San " + num
                small_to_large = ", ".join(reversed(out["region_en"].split(", ")))
                out["jibun_en"] = f"{num}, {small_to_large}"
                out["note"] = ("건물이 없는 지번이라 공식 영문주소 DB에 없음 → "
                               "번지 + 영문 행정구역을 조합해 표기")
            else:
                out["note"] = "일치하는 건물 주소 없음 → 행정구역만 영문 표기"
            return out
    out["note"] = "영문 주소 검색 결과 없음"
    return out


def diagnose_sdk(js_key):
    """지도와 같은 조건(Referer: http://localhost/)으로 SDK를 요청해 카카오의 실제 응답을 확인."""
    url = "https://dapi.kakao.com/v2/maps/sdk.js"
    params = {"appkey": js_key, "autoload": "false"}
    r = requests.get(url, params=params, timeout=TIMEOUT,
                     headers={"Referer": "http://localhost/"})
    body = r.text.strip().replace("\n", " ")
    lines = [f"HTTP {r.status_code}"]
    if r.status_code != 200:
        lines.append("응답: " + body[:400])
    low = body.lower()
    if r.status_code == 200:
        lines.append("→ 카카오는 SDK를 정상적으로 내려줍니다. 백신·방화벽·회사망이 "
                     "프로그램의 dapi.kakao.com / *.daumcdn.net / *.kakaocdn.net "
                     "접속을 막는지 확인하세요.")
    elif "domain" in low or "referer" in low or "mismatch" in low:
        lines.append("→ 도메인 불일치. 같은 앱의 [앱 키 > JavaScript 키 > JavaScript SDK 도메인]에 "
                     "http://localhost 가 정확히(끝 슬래시·포트 없이) 있는지, 다른 앱에 등록하지 "
                     "않았는지 확인하세요. 등록 직후라면 몇 분 뒤 다시 시도하세요.")
    elif "disabled" in low or "open_map" in low:
        lines.append("→ 이 앱의 [카카오맵] 사용 설정이 꺼져 있습니다.")
    elif r.status_code == 401:
        lines.append("→ 키 인증 실패. JavaScript 키 자리에 REST API 키를 넣지 않았는지 확인하세요.")
    elif r.status_code == 503:
        lines.append("→ 이 앱이 계정의 '추가 앱'이면 카카오맵 호출 권한 심사가 필요할 수 있습니다. "
                     "카카오맵을 처음 켠 앱의 키를 쓰거나 데브톡에 문의하세요.")
    return "\n".join(lines)


# ──────────────────────────────────────────────────────────────
# 환경부 환경공간정보서비스(EGIS) WMS — 토지피복지도 · 국립공원 정밀식생도
# ──────────────────────────────────────────────────────────────
EGIS_WMS = "https://api.mcee.go.kr/geoserver/wms"
EGIS_LANDCOVER = "EGIS:lv2_2025y"                  # 토지피복 중분류 [2025] 전국
EGIS_NP_VEG = "EGIS:nlprk_dtl_vgt_map_lclas"       # [국립공원] 정밀식생도
EGIS_LEGEND = ("https://api.mcee.go.kr/geoserver/ows?service=WMS&version=1.3.0"
               "&request=GetLegendGraphic&format=image%2Fpng&width=20&height=20&layer=")

# 토지피복 중분류 코드표 (응답에 이름이 없을 때 대비)
LANDCOVER_L2 = {
    "110": "주거지역", "120": "공업지역", "130": "상업지역", "140": "문화·체육·휴양지역",
    "150": "교통지역", "160": "공공시설지역", "210": "논", "220": "밭", "230": "시설재배지",
    "240": "과수원", "250": "기타재배지", "310": "활엽수림", "320": "침엽수림",
    "330": "혼효림", "410": "자연초지", "420": "인공초지", "510": "내륙습지",
    "520": "연안습지", "610": "자연나지", "620": "인공나지", "710": "내륙수", "720": "해양수",
}


def _egis_feature_props(layer, lat, lon):
    """한 지점의 WMS GetFeatureInfo → 첫 피처의 속성(dict) 또는 None."""
    d = 0.0005  # 약 50 m 창, 101 px → 픽셀당 약 1 m
    r = requests.get(EGIS_WMS, timeout=TIMEOUT, params={
        "SERVICE": "WMS", "VERSION": "1.1.1", "REQUEST": "GetFeatureInfo",
        "LAYERS": layer, "QUERY_LAYERS": layer, "STYLES": "",
        "SRS": "EPSG:4326", "BBOX": f"{lon - d},{lat - d},{lon + d},{lat + d}",
        "WIDTH": 101, "HEIGHT": 101, "X": 50, "Y": 50,
        "INFO_FORMAT": "application/json", "FEATURE_COUNT": 1,
    })
    r.raise_for_status()
    feats = r.json().get("features") or []
    return feats[0].get("properties") or {} if feats else None


def _pick_name(props, prefer=()):
    """속성에서 분류 이름으로 보이는 값을 고름 (스키마를 몰라도 동작하도록)."""
    low = {k.lower(): v for k, v in props.items()}
    for k in prefer:
        v = low.get(k.lower())
        if v not in (None, ""):
            return str(v).strip()
    for k, v in props.items():
        if v not in (None, "") and re.search(r"(nm|name|명)$", k, re.I):
            return str(v).strip()
    for v in props.values():
        if isinstance(v, str) and re.search(r"[가-힣]", v):
            return v.strip()
    return None


def _raw(props):
    return ", ".join(f"{k}={v}" for k, v in list(props.items())[:6])


def get_ecology(lat, lon):
    """{'landcover': '활엽수림', 'npveg': '...'} — 실패한 항목은 안내 문구."""
    out = {}
    try:
        p = _egis_feature_props(EGIS_LANDCOVER, lat, lon)
        if p is None:
            out["landcover"] = "자료 없음"
        else:
            name = _pick_name(p, ("L2_NAME", "L2_NM", "LCM_L2_NM"))
            if not name:
                code = next((str(v) for k, v in p.items()
                             if re.search(r"l2_?c(ode|d)", k, re.I)), "")
                name = LANDCOVER_L2.get(code[:3])
            out["landcover"] = (f"{name}  (환경부 토지피복 중분류 2025)" if name
                                else f"분류 이름을 찾지 못함: {_raw(p)}")
    except Exception as e:  # noqa: BLE001
        out["landcover"] = f"조회 실패 ({e.__class__.__name__})"
    try:
        p = _egis_feature_props(EGIS_NP_VEG, lat, lon)
        if p is None:
            out["npveg"] = "국립공원 정밀식생도 범위 밖"
        else:
            name = _pick_name(p)
            out["npveg"] = name if name else f"이름을 찾지 못함: {_raw(p)}"
    except Exception as e:  # noqa: BLE001
        out["npveg"] = f"조회 실패 ({e.__class__.__name__})"
    return out


def get_elevation(lat, lon):
    """(고도 m, 출처) 반환."""
    errors = []
    try:
        r = requests.get("https://api.open-meteo.com/v1/elevation",
                         params={"latitude": lat, "longitude": lon},
                         timeout=TIMEOUT)
        r.raise_for_status()
        v = r.json()["elevation"][0]
        if v is not None:
            return float(v), "Copernicus DEM GLO-90 (Open-Meteo)"
    except Exception as e:  # noqa: BLE001
        errors.append(f"Open-Meteo: {net_error_text(e)}")
    try:
        r = requests.get("https://api.opentopodata.org/v1/srtm30m",
                         params={"locations": f"{lat},{lon}"}, timeout=TIMEOUT)
        r.raise_for_status()
        v = r.json()["results"][0]["elevation"]
        if v is not None:
            return float(v), "SRTM 30 m (OpenTopoData)"
    except Exception as e:  # noqa: BLE001
        errors.append(f"OpenTopoData: {net_error_text(e)}")
    raise ApiError("고도 조회 실패 — " + " / ".join(errors))


# ──────────────────────────────────────────────────────────────
# 지도 HTML (카카오맵 JavaScript SDK)
# ──────────────────────────────────────────────────────────────
MAP_HTML = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
 html,body{margin:0;padding:0;width:100%;height:100%;font-family:sans-serif}
 body{overflow:hidden;position:relative}
 #map{position:absolute;left:0;top:0;width:100%;height:100%}
 #rv{position:absolute;left:0;top:0;width:100%;height:100%;display:none;background:#222}
 body.rvmode #rv{display:block}
 body.rvmode #map{left:10px;top:auto;bottom:10px;width:32%;height:34%;min-width:240px;min-height:180px;
   z-index:6;border:2px solid #fff;border-radius:4px;box-shadow:0 2px 12px rgba(0,0,0,.55)}
 #rvbar{position:absolute;left:8px;top:8px;z-index:3;display:flex;gap:6px}
 #rvbar div{padding:5px 10px;font-size:12px;border-radius:4px;background:rgba(0,0,0,.6);color:#fff;
   cursor:pointer;display:none}
 #rvbar div:hover{background:rgba(0,0,0,.82)}
 .walker{position:relative;width:60px;height:60px;pointer-events:none}
 .walker .cone{position:absolute;left:0;top:0;width:60px;height:60px;border-radius:50%;
   background:conic-gradient(from -32deg, rgba(58,123,213,.5) 0 64deg, rgba(0,0,0,0) 64deg)}
 .walker .dot{position:absolute;left:22px;top:22px;width:12px;height:12px;border-radius:50%;
   background:#3a7bd5;border:2px solid #fff;box-shadow:0 0 3px rgba(0,0,0,.6)}
 #rvpano{position:absolute;left:0;top:0;width:100%;height:100%}
 #rvwarn{position:absolute;left:8px;top:44px;z-index:3;padding:4px 9px;font-size:12px;border-radius:4px;
         background:rgba(160,60,0,.85);color:#fff;display:none}
 #rvmsg{position:absolute;left:0;top:0;width:100%;height:100%;display:flex;align-items:center;
        justify-content:center;color:#ddd;font-size:14px;text-align:center;z-index:2;
        background:#2a2a2a;white-space:pre-line}
 #msg{position:absolute;top:0;left:0;right:0;z-index:10;display:none;padding:14px;
      background:#fff3cd;color:#664d03;white-space:pre-line;font-size:13px}
 /* ── 이스터에그: 운석 ── */
 #fx{position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:30;overflow:hidden}
 #catch{position:absolute;left:0;top:0;width:100%;height:100%;z-index:31;cursor:none;
        background:rgba(120,0,0,.06)}
 .reticle{position:absolute;width:64px;height:64px;margin:-32px 0 0 -32px;z-index:32;pointer-events:none}
 .reticle svg{animation:spin 3s linear infinite}
 @keyframes spin{to{transform:rotate(360deg)}}
 .meteor{position:absolute;width:30px;height:30px;margin:-15px 0 0 -15px;border-radius:50%;
   background:radial-gradient(circle,#fff 0,#ffe9a8 30%,#ff8a00 60%,rgba(255,60,0,0) 72%);
   box-shadow:0 0 24px 8px rgba(255,140,0,.75)}
 .tail{position:absolute;height:14px;margin-top:-7px;transform-origin:0 50%;border-radius:7px;
   background:linear-gradient(90deg,rgba(255,200,80,.95),rgba(255,90,0,.5) 40%,rgba(255,60,0,0))}
 .boom{position:absolute;width:40px;height:40px;margin:-20px 0 0 -20px;border-radius:50%;
   background:radial-gradient(circle,#fff 0,#ffd26e 25%,#ff6a00 55%,rgba(255,40,0,0) 72%)}
 .ring{position:absolute;width:40px;height:40px;margin:-23px 0 0 -23px;border-radius:50%;
   border:3px solid rgba(255,255,255,.9)}
 .flash{position:absolute;left:0;top:0;width:100%;height:100%;background:#fff}
</style></head>
<body>
<div id="map"></div>
<div id="rv"><div id="rvpano"></div><div id="rvmsg"></div>
  <div id="rvbar">
    <div id="rvpick" title="지금 보고 있는 로드뷰 위치를 선택 지점으로 조회합니다">📍 이 위치 조회</div>
    <div id="rvclose" title="로드뷰를 닫고 지도로 돌아갑니다">✕ 로드뷰 닫기</div>
    <div id="rvlink" title="카카오맵 웹페이지에서 이 위치의 로드뷰를 엽니다">브라우저에서 보기 ↗</div>
  </div>
  <div id="rvwarn">이 PC에서는 3D 가속을 쓸 수 없어 로드뷰가 깨져 보일 수 있습니다 → '브라우저에서 보기'를 이용하세요</div></div>
<div id="msg"></div><div id="fx"></div>
<script>
var map=null, marker=null, pending=null, overlays={};
function setBaseMap(t){
  if(!map){return;}
  map.setMapTypeId(kakao.maps.MapTypeId[t]);
  for(var k in overlays){                      // 기본 지도를 바꿔도 겹친 레이어 유지
    var id=kakao.maps.MapTypeId[k];
    map.removeOverlayMapTypeId(id); map.addOverlayMapTypeId(id);
  }
}
function setOverlay(t,on){
  if(!map){return;}
  var id=kakao.maps.MapTypeId[t];
  if(on && !overlays[t]){map.addOverlayMapTypeId(id); overlays[t]=true;}
  if(!on && overlays[t]){map.removeOverlayMapTypeId(id); delete overlays[t];}
  if(t==='ROADVIEW'){setRoadview(on);}
}
/* ── 로드뷰: 켜면 지도 아래에 패널, 고른 지점 근처의 로드뷰를 표시 ── */
var rv=null, rvClient=null, rvOn=false, RV_RADIUS=100, rvPos=null;
var HAS_WEBGL=(function(){try{var c=document.createElement('canvas');
  return !!(c.getContext('webgl')||c.getContext('experimental-webgl'));}catch(e){return false;}})();
console.log('WEBGL:'+HAS_WEBGL);
function rvRelayout(){ if(rv){rv.relayout();} }
window.addEventListener('resize',function(){
  if(!map){return;} var c=map.getCenter(); map.relayout(); map.setCenter(c); rvRelayout();
});
function rvMsg(t){var m=document.getElementById('rvmsg'); m.textContent=t; m.style.display=t?'flex':'none';}
function rvButtons(show){
  ['rvpick','rvlink'].forEach(function(id){document.getElementById(id).style.display=show?'block':'none';});
  document.getElementById('rvclose').style.display=rvOn?'block':'none';
}
var walker=null, walkerEl=null;
function updateWalker(pos){
  if(!walkerEl){
    walkerEl=document.createElement('div'); walkerEl.className='walker';
    walkerEl.innerHTML='<div class="cone"></div><div class="dot"></div>';
    walker=new kakao.maps.CustomOverlay({content:walkerEl, position:pos, xAnchor:0.5, yAnchor:0.5, zIndex:4});
  }
  walker.setPosition(pos); walker.setMap(map);
}
function setRoadview(on){
  if(rvOn===on){return;}
  rvOn=on;
  var c=(marker && marker.getMap()) ? marker.getPosition() : map.getCenter();
  document.body.classList.toggle('rvmode', on);
  map.relayout(); map.setCenter(c);
  if(!on){ if(walker){walker.setMap(null);} return; }
  if(!rv){
    rv=new kakao.maps.Roadview(document.getElementById('rvpano'));
    rvClient=new kakao.maps.RoadviewClient();
    // 로드뷰 안에서 이동하면 미니맵의 파란 점(현재 위치)과 시선 방향이 따라감
    kakao.maps.event.addListener(rv,'position_changed',function(){
      var p=rv.getPosition(); rvPos=p; updateWalker(p); map.setCenter(p);
    });
    kakao.maps.event.addListener(rv,'viewpoint_changed',function(){
      if(walkerEl){walkerEl.firstChild.style.transform='rotate('+rv.getViewpoint().pan+'deg)';}
    });
  }
  rvRelayout(); setTimeout(rvRelayout,80); setTimeout(rvRelayout,400);   // 화면이 바뀐 뒤 크기 재계산
  document.getElementById('rvwarn').style.display=HAS_WEBGL?'none':'block';
  rvButtons(false);
  if(marker && marker.getMap()){showRoadviewAt(marker.getPosition());}
  else{rvMsg('왼쪽 아래 지도에서 지점을 고르면\n가까운 로드뷰가 여기에 표시됩니다.');}
}
function showRoadviewAt(ll){
  if(!rvOn || !rvClient){return;}
  rvClient.getNearestPanoId(ll, RV_RADIUS, function(id){
    if(id===null){
      rvMsg('이 지점 '+RV_RADIUS+' m 안에는 로드뷰가 없습니다.\n왼쪽 아래 지도에서 도로 근처를 클릭해 보세요.');
      rvButtons(false); if(walker){walker.setMap(null);} return;
    }
    rvMsg(''); rv.setPanoId(id, ll); rvButtons(true);
  });
}
document.addEventListener('click',function(e){
  var id=e.target && e.target.id;
  if(id==='rvlink' && rvPos){
    console.log('OPENURL:https://map.kakao.com/link/roadview/'+rvPos.getLat()+','+rvPos.getLng());
  }else if(id==='rvpick' && rvPos){
    marker.setPosition(rvPos); marker.setMap(map);
    console.log('RVPICK:'+rvPos.getLat()+','+rvPos.getLng());
  }else if(id==='rvclose'){
    console.log('RVCLOSE');
  }
});
function showMsg(t){var m=document.getElementById('msg');m.textContent=t;m.style.display='block';}
function clearPoint(){ if(marker){marker.setMap(null);} pending=null; clearCraters(); }
function setPoint(lat,lon,level){
  if(!map){pending=[lat,lon,level];return;}
  var p=new kakao.maps.LatLng(lat,lon);
  marker.setPosition(p); marker.setMap(map);
  if(level){map.setLevel(level);}
  map.setCenter(p);
  showRoadviewAt(p);
}
// 카카오 지도 타일 격자: EPSG:5181, 원점(-30000,-60000), 레벨 z의 해상도 2^(z-3) m/px
var EGIS_WMS='__EGIS_WMS__';
var TILE_Y_UP=true;   // 겹친 지도가 위아래로 어긋나면 false 로
function egisTileset(layer, opacity){
  return new kakao.maps.Tileset({width:256, height:256, getTile:function(x,y,z){
    var size=256*Math.pow(2,z-3);
    var minx=-30000+x*size;
    var miny=TILE_Y_UP ? -60000+y*size : 988576-(y+1)*size;
    var img=document.createElement('img');
    img.src=EGIS_WMS+'?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap&STYLES=&FORMAT=image/png'+
      '&TRANSPARENT=true&SRS=EPSG:5181&WIDTH=256&HEIGHT=256&LAYERS='+encodeURIComponent(layer)+
      '&BBOX='+[minx,miny,minx+size,miny+size].join(',');
    img.style.width='256px'; img.style.height='256px'; img.style.opacity=opacity;
    img.onerror=function(){this.style.visibility='hidden';};
    return img;
  }});
}
function init(){
  kakao.maps.Tileset.add('EGIS_LC', egisTileset('__EGIS_LC__', 0.55));
  kakao.maps.Tileset.add('EGIS_NPVEG', egisTileset('__EGIS_NPVEG__', 0.6));
  map=new kakao.maps.Map(document.getElementById('map'),
        {center:new kakao.maps.LatLng(36.3,127.8),level:12});
  map.addControl(new kakao.maps.ZoomControl(),kakao.maps.ControlPosition.RIGHT);
  marker=new kakao.maps.Marker();
  kakao.maps.event.addListener(map,'click',function(e){
    var ll=e.latLng; marker.setPosition(ll); marker.setMap(map);
    showRoadviewAt(ll);
    console.log('PICK:'+ll.getLat()+','+ll.getLng());
  });
  kakao.maps.event.addListener(map,'zoom_changed',function(){
    console.log('ZOOM:'+map.getLevel());
  });
  console.log('READY');
  console.log('ZOOM:'+map.getLevel());
  if(pending){setPoint.apply(null,pending);pending=null;}
}
(function(){
  var key='__JSKEY__';
  if(!key){showMsg('카카오 JavaScript 키가 없어 지도를 표시할 수 없습니다.\n오른쪽 위 [API 키] 버튼에서 키를 입력하세요. (발급 방법도 거기서 볼 수 있습니다)');return;}
  var s=document.createElement('script');
  s.src='https://dapi.kakao.com/v2/maps/sdk.js?appkey='+key+'&autoload=false';
  s.onload=function(){
    try{kakao.maps.load(init);}
    catch(e){showMsg('지도 초기화 실패: '+e);console.log('ERR:'+e);}
  };
  s.onerror=function(){
    showMsg('지도를 불러오지 못했습니다.\n'+
      '오른쪽 위 [API 키] → [연결 테스트]로 JavaScript 키와 도메인(http://localhost) 등록을 확인하세요.\n'+
      '키가 정상이면 인터넷 연결이나 백신·방화벽 설정을 확인하세요.');
    console.log('ERR:SDK load failed');
  };
  document.head.appendChild(s);
})();
</script>
<script>
/* ── 이스터에그: 초기화 10연타 → 조준 모드 → 클릭한 곳에 운석 ── */
var craters=[], catcher=null, reticle=null;
function clearCraters(){ for(var i=0;i<craters.length;i++){craters[i].setMap(null);} craters=[]; }
function stopMeteorMode(){
  if(catcher){catcher.remove(); catcher=null;}
  if(reticle){reticle.remove(); reticle=null;}
}
function startMeteorMode(){
  if(!map || catcher){return;}
  var fx=document.getElementById('fx');
  catcher=document.createElement('div'); catcher.id='catch';
  var R=document.getElementById('map').getBoundingClientRect();
  catcher.style.left=R.left+'px'; catcher.style.top=R.top+'px';
  catcher.style.width=R.width+'px'; catcher.style.height=R.height+'px';
  reticle=document.createElement('div'); reticle.className='reticle';
  reticle.innerHTML='<svg width="64" height="64" viewBox="0 0 64 64">'+
    '<circle cx="32" cy="32" r="22" fill="none" stroke="#ff2a2a" stroke-width="2.5"/>'+
    '<circle cx="32" cy="32" r="3" fill="#ff2a2a"/>'+
    '<path d="M32 2v14M32 48v14M2 32h14M48 32h14" stroke="#ff2a2a" stroke-width="2.5"/></svg>';
  reticle.style.left='-100px'; reticle.style.top='-100px';
  document.body.appendChild(catcher); document.body.appendChild(reticle);
  catcher.addEventListener('mousemove',function(e){
    reticle.style.left=e.clientX+'px'; reticle.style.top=e.clientY+'px';
  });
  catcher.addEventListener('contextmenu',function(e){e.preventDefault(); stopMeteorMode();});
  catcher.addEventListener('click',function(e){
    var x=e.clientX, y=e.clientY; stopMeteorMode(); dropMeteor(x,y);
  });
}
document.addEventListener('keydown',function(e){ if(e.key==='Escape'){stopMeteorMode();} });

function dropMeteor(x,y){
  var fx=document.getElementById('fx');
  var W=fx.clientWidth, H=fx.clientHeight;
  var sx=x+W*0.55, sy=y-H*0.75;                       // 오른쪽 위에서 날아옴
  var ang=Math.atan2(sy-y, sx-x)*180/Math.PI;
  var m=document.createElement('div'); m.className='meteor';
  var t=document.createElement('div'); t.className='tail';
  t.style.width='170px'; t.style.transform='rotate('+ang+'deg)';
  t.style.left='15px'; t.style.top='15px';
  m.appendChild(t); fx.appendChild(m);
  var fly=m.animate([{transform:'translate('+sx+'px,'+sy+'px) scale(.5)'},
                     {transform:'translate('+x+'px,'+y+'px) scale(1.1)'}],
                    {duration:800, easing:'cubic-bezier(.5,0,1,1)', fill:'forwards'});
  m.style.left='0px'; m.style.top='0px';
  fly.onfinish=function(){ m.remove(); impact(x,y); };
}

var CRATER_RADIUS_M=2000;   // 크레이터 반경 (m) — 지도 축척에 맞춰 커지고 작아짐
// 반투명 원을 여러 겹 쌓아 그라데이션처럼 보이게 함: 분출물(바깥) → 밝은 테두리 → 어두운 안쪽
var CRATER_RINGS=(function(){
  var r=[], i;
  for(i=0;i<8;i++){ r.push([2.1-i*0.13,'#8f6e47',0.07]); }        // 분출물: 테두리 쪽으로 짙어짐
  r.push([1.0,'#d2b68a',0.9]);                                    // 테두리(밝은 둔덕)
  r.push([0.94,'#7a5634',0.9]);                                   // 안쪽 사면 시작
  for(i=0;i<10;i++){ r.push([0.9-i*0.085,'#24170c',0.17]); }      // 중심으로 갈수록 어두움
  return r;
})();
function craterPx(){                          // 현재 확대 수준에서 크레이터 반경(px)
  return CRATER_RADIUS_M/Math.pow(2,map.getLevel()-3);
}
function clamp(v,a,b){return Math.max(a,Math.min(b,v));}
function impact(x,y){
  var rpx=craterPx();
  var fx=document.getElementById('fx');
  var flash=document.createElement('div'); flash.className='flash'; fx.appendChild(flash);
  flash.animate([{opacity:.85},{opacity:0}],{duration:450,fill:'forwards'}).onfinish=function(){flash.remove();};
  var b=document.createElement('div'); b.className='boom';
  b.style.left=x+'px'; b.style.top=y+'px'; fx.appendChild(b);
  var bs=clamp(2.6*rpx/40,3,60);                // 불덩이도 크레이터 크기에 맞춤
  b.animate([{transform:'scale(.3)',opacity:1},{transform:'scale('+bs+')',opacity:0}],
            {duration:900,easing:'ease-out',fill:'forwards'}).onfinish=function(){b.remove();};
  for(var i=0;i<3;i++){
    (function(i){
      var r=document.createElement('div'); r.className='ring';
      r.style.left=x+'px'; r.style.top=y+'px'; fx.appendChild(r);
      var rs=clamp(2*rpx*(1.6+0.6*i)/46,4,90);
      r.animate([{transform:'scale(.2)',opacity:1},{transform:'scale('+rs+')',opacity:0}],
                {duration:1100+i*250,delay:i*120,easing:'ease-out',fill:'both'})
        .onfinish=function(){r.remove();};
    })(i);
  }
  document.getElementById('map').animate(
    [{transform:'translate(0,0)'},{transform:'translate(-9px,6px)'},{transform:'translate(8px,-7px)'},
     {transform:'translate(-6px,-5px)'},{transform:'translate(5px,6px)'},{transform:'translate(0,0)'}],
    {duration:500});
  try{
    var R=document.getElementById('map').getBoundingClientRect();
    var ll=map.getProjection().coordsFromContainerPoint(new kakao.maps.Point(x-R.left,y-R.top));
    setTimeout(function(){
      for(var i=0;i<CRATER_RINGS.length;i++){
        var g=CRATER_RINGS[i];
        var c=new kakao.maps.Circle({center:ll, radius:CRATER_RADIUS_M*g[0],
          strokeWeight:0, strokeOpacity:0, fillColor:g[1], fillOpacity:g[2]});
        c.setMap(map); craters.push(c);
      }
    }, 250);
    console.log('METEOR:'+ll.getLat()+','+ll.getLng());
  }catch(err){}
}

</script></body></html>
"""


class MapPage(QWebEnginePage):
    """JS의 console.log 를 파이썬으로 받아오는 통로."""
    message = Signal(str)

    def javaScriptConsoleMessage(self, level, msg, line, source):  # noqa: N802
        self.message.emit(msg)


# ──────────────────────────────────────────────────────────────
# GUI
# ──────────────────────────────────────────────────────────────
class Bridge(QObject):
    """작업 스레드 → GUI 스레드 결과 전달."""
    done = Signal(str, int, object)   # kind, request id, payload
    failed = Signal(str, int, str)


def run_async(bridge, kind, rid, fn, *args):
    def target():
        try:
            bridge.done.emit(kind, rid, fn(*args))
        except Exception as e:  # noqa: BLE001
            bridge.failed.emit(kind, rid, net_error_text(e))
    threading.Thread(target=target, daemon=True).start()


def show_html_dialog(parent, title, html_text, size, links=False):
    """HTML 안내 창 (닫으면 바로 정리 — 남겨 두면 종료할 때 메모리 오류가 날 수 있음)."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.resize(*size)
    tb = QTextBrowser(dlg)
    tb.setOpenExternalLinks(links)
    tb.setHtml(html_text)
    btns = QDialogButtonBox(QDialogButtonBox.Close)
    btns.button(QDialogButtonBox.Close).setText("닫기")
    btns.rejected.connect(dlg.reject)
    lay = QVBoxLayout(dlg)
    lay.addWidget(tb)
    lay.addWidget(btns)
    dlg.exec()
    dlg.deleteLater()


def show_key_guide(parent):
    show_html_dialog(parent, "API 키 발급 방법", KEY_GUIDE_HTML, (620, 680), links=True)


def test_keys(keys):
    """각 키를 실제로 한 번 호출해 보고 {키 이름: (성공 여부, 설명)} 반환."""
    out = {}
    rest = keys.get("kakao_rest_key", "")
    if rest:
        try:
            KakaoLocal(rest).coord2address(37.5665, 126.9780)
            out["kakao_rest_key"] = (True, "정상")
        except Exception as e:  # noqa: BLE001
            out["kakao_rest_key"] = (False, net_error_text(e)[:160])
    else:
        out["kakao_rest_key"] = (False, "비어 있음 (필수)")
    js = re.sub(r"[^0-9A-Za-z]", "", keys.get("kakao_js_key", ""))
    if js:
        try:
            msg = diagnose_sdk(js)
            ok = msg.startswith("HTTP 200")
            out["kakao_js_key"] = (ok, "정상" if ok else msg.replace("\n", " ")[:220])
        except Exception as e:  # noqa: BLE001
            out["kakao_js_key"] = (False, f"접속 실패: {net_error_text(e)}"[:160])
    else:
        out["kakao_js_key"] = (False, "비어 있음 (필수)")
    juso = keys.get("juso_eng_key", "")
    if juso:
        try:
            JusoEnglish(juso).search("세종대로 175", 1)
            out["juso_eng_key"] = (True, "정상")
        except Exception as e:  # noqa: BLE001
            out["juso_eng_key"] = (False, net_error_text(e)[:160])
    else:
        out["juso_eng_key"] = (None, "비어 있음 (선택 — 영문 주소를 쓰지 않으면 괜찮음)")
    return out


class SettingsDialog(QDialog):
    LABELS = [("kakao_rest_key", "카카오 REST API 키"),
              ("kakao_js_key", "카카오 JavaScript 키"),
              ("juso_eng_key", "영문주소 API 승인키 (선택)")]

    def __init__(self, keys, parent=None, first_run=False):
        super().__init__(parent)
        self.setWindowTitle("API 키")
        self.setMinimumWidth(620)
        lay = QVBoxLayout(self)
        if first_run:
            intro = QLabel("처음 실행하셨네요. K-Pg를 쓰려면 카카오 API 키가 필요합니다.\n"
                           "[발급 방법 보기]를 따라 키를 발급받아 아래에 붙여 넣어 주세요.")
            intro.setStyleSheet("font-weight:bold")
            lay.addWidget(intro)
        form = QFormLayout()
        self.inputs, self.status = {}, {}
        for key, label in self.LABELS:
            e = QLineEdit(keys.get(key, ""))
            e.setPlaceholderText("여기에 붙여 넣기")
            st = QLabel("")
            st.setWordWrap(True)
            box = QVBoxLayout()
            box.setSpacing(2)
            box.addWidget(e)
            box.addWidget(st)
            form.addRow(label, box)
            self.inputs[key], self.status[key] = e, st
        lay.addLayout(form)
        row = QHBoxLayout()
        b_guide = QPushButton("발급 방법 보기")
        b_guide.clicked.connect(lambda: show_key_guide(self))
        b_test = QPushButton("연결 테스트")
        b_test.clicked.connect(self.run_test)
        row.addWidget(b_guide)
        row.addWidget(b_test)
        row.addStretch(1)
        lay.addLayout(row)
        where = QLabel(f"저장 위치: {user_keys_path()}")
        where.setStyleSheet("color:#777")
        where.setWordWrap(True)
        lay.addWidget(where)
        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Save).setText("저장")
        btns.button(QDialogButtonBox.Cancel).setText("취소")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def values(self):
        return {k: re.sub(r"\s+", "", e.text()) for k, e in self.inputs.items()}

    def run_test(self):
        for st in self.status.values():
            st.setText("확인 중…")
            st.setStyleSheet("color:#777")
        QApplication.processEvents()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            res = test_keys(self.values())
        finally:
            QApplication.restoreOverrideCursor()
        for k, (ok, msg) in res.items():
            mark = "✓ " if ok else ("– " if ok is None else "✗ ")
            self.status[k].setText(mark + msg)
            self.status[k].setStyleSheet(
                "color:#1b7f3b" if ok else ("color:#777" if ok is None else "color:#b3261e"))


FIELDS = [
    ("name", "검색어 / 장소"),
    ("road", "도로명주소"),
    ("jibun", "지번주소"),
    ("road_en", "영문 도로명주소"),
    ("jibun_en", "영문 지번주소"),
    ("region_en", "영문 행정구역"),
    ("dms", "좌표 (DMS)"),
    ("dd", "좌표 (DD)"),
    ("ddm", "좌표 (DDM)"),
    ("elev", "고도"),
    ("landcover", "토지피복"),
    ("npveg", "국립공원 식생"),
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} · {APP_FULL_NAME}")
        self.resize(1400, 860)
        self.cfg = load_config()
        self.bridge = Bridge()
        self.bridge.done.connect(self.on_done)
        self.bridge.failed.connect(self.on_failed)
        self.search_id = 0
        self.point_id = 0
        self.cur = {}

        # ── 검색줄
        self.query = QLineEdit()
        self.query.setPlaceholderText(
            "주소·장소명 또는 좌표 (예: 청주시 서원구 충대로 1 / 충북대 / "
            "36.626, 127.456 / 36°37'32\"N 127°27'21\"E)")
        self.query.returnPressed.connect(self.do_search)
        self.store = HistoryStore()
        self.query_model = QStringListModel(self.store.data["queries"])
        completer = QCompleter(self.query_model, self)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        self.query.setCompleter(completer)
        btn_search = QPushButton("검색")
        btn_search.clicked.connect(self.do_search)
        btn_clear = QPushButton("초기화")
        btn_clear.setToolTip("검색어·검색 결과·선택 지점 정보·지도 표시를 지웁니다")
        btn_clear.clicked.connect(self.clear_all)
        # 남은 횟수가 붙어도 버튼 폭이 흔들리지 않게 고정
        btn_clear.setMinimumWidth(btn_clear.fontMetrics().horizontalAdvance("초기화 (10)") + 24)
        self.btn_clear = btn_clear
        self._egg_timer = QTimer(self)            # 연타가 끊기면 버튼 글자 원래대로
        self._egg_timer.setSingleShot(True)
        self._egg_timer.timeout.connect(lambda: self.btn_clear.setText("초기화"))
        btn_set = QPushButton("API 키")
        btn_set.setToolTip("카카오·영문주소 API 키 입력, 발급 방법 안내, 연결 테스트")
        btn_set.clicked.connect(lambda: self.open_settings())
        top = QHBoxLayout()
        top.addWidget(self.query, 1)
        top.addWidget(btn_search)
        top.addWidget(btn_clear)
        top.addWidget(btn_set)

        # ── 결과 목록
        self.results = QListWidget()
        self.results.currentItemChanged.connect(self.on_result_selected)
        self.recent_list = QListWidget()
        self.fav_list = QListWidget()
        for lst, kind in ((self.recent_list, "recent"), (self.fav_list, "favorites")):
            lst.itemClicked.connect(self.on_saved_clicked)
            lst.setContextMenuPolicy(Qt.CustomContextMenu)
            lst.customContextMenuRequested.connect(
                lambda pos, l=lst, k=kind: self.saved_menu(l, k, pos))
        self.list_tabs = QTabWidget()
        self.list_tabs.addTab(self.results, "검색 결과")
        self.list_tabs.addTab(self.recent_list, "최근 기록")
        self.list_tabs.addTab(self.fav_list, "★ 즐겨찾기")
        res_box = QGroupBox("지도를 클릭해도 그 지점을 조회합니다 · 기록/즐겨찾기는 우클릭으로 관리")
        QVBoxLayout(res_box).addWidget(self.list_tabs)
        self.refresh_saved_lists()

        # ── 정보 패널
        info_box = QGroupBox("선택 지점 정보")
        grid = QGridLayout(info_box)
        self.edits = {}
        row = -1
        for key, label in FIELDS:
            row += 1
            e = QLineEdit()
            e.setReadOnly(True)
            b = QPushButton("복사")
            b.setFixedWidth(52)
            b.clicked.connect(lambda _=False, w=e: self.copy(w.text()))
            grid.addWidget(QLabel(label), row, 0)
            grid.addWidget(e, row, 1)
            grid.addWidget(b, row, 2)
            self.edits[key] = e
            if key == "region_en":
                row += 1
                self.mtn = QComboBox()
                self.mtn.setToolTip("고른 지점에서 10 km 안의 산 (정상까지 거리순). 다른 산을 고를 수 있습니다.")
                bm = QPushButton("복사")
                bm.setFixedWidth(52)
                bm.clicked.connect(lambda: self.copy(self.mountain_text()))
                grid.addWidget(QLabel("가까운 산"), row, 0)
                grid.addWidget(self.mtn, row, 1)
                grid.addWidget(bm, row, 2)
        n_rows = row + 1
        self.note = QLabel("")
        self.note.setStyleSheet("color:#8a6d3b")
        self.note.setWordWrap(True)
        grid.addWidget(self.note, n_rows, 0, 1, 3)
        b_all = QPushButton("전체 복사")
        b_all.clicked.connect(self.copy_all)
        b_label = QPushButton("라벨용 한 줄 복사")
        b_label.clicked.connect(self.copy_label)
        hb = QHBoxLayout()
        b_fav = QPushButton("★ 즐겨찾기 추가")
        b_fav.clicked.connect(self.add_current_favorite)
        lab = QLabel("옵션:")
        lab.setStyleSheet("color:#666")
        hb.addWidget(lab)
        self.label_desc = QCheckBox("영문 주소 큰 단위부터")
        self.label_desc.setToolTip(
            "선택 지점 정보의 영문 주소 칸을 큰 단위부터 표시\n"
            "라벨의 주소 순서는 라벨 형식의 소문자 항목(작은 지역부터, 예: {en_road}) / 대문자 항목(큰 지역부터, 예: {en_ROAD})으로 정합니다.")
        self.label_desc.setChecked(bool(self.store.data["options"].get("label_desc", False)))
        self.label_desc.toggled.connect(self._save_label_order)
        hb.addWidget(self.label_desc)
        self.label_mtn = QCheckBox("산 이름 포함")
        self.label_mtn.setToolTip(
            "라벨 형식의 {MTN}에 '가까운 산'에서 고른 산 이름을 넣음\n"
            "해제하면 {MTN}이 비어, [{MTN}, ]처럼 괄호로 감싼 부분은 쉼표까지 통째로 빠집니다.")
        self.label_mtn.setChecked(bool(self.store.data["options"].get("label_mountain", False)))
        self.label_mtn.toggled.connect(self._save_mountain_opt)
        hb.addWidget(self.label_mtn)
        hb.addStretch(1)
        grid.addLayout(hb, n_rows + 1, 0, 1, 3)
        self.label_desc.toggled.connect(self.update_label_preview)
        self.label_mtn.toggled.connect(self.update_label_preview)
        self.mtn.currentIndexChanged.connect(self.update_label_preview)

        # 라벨 형식 (1.4): {항목}을 섞어 자유롭게
        opts = self.store.data["options"]
        tpl = opts.get("label_template") or ""
        if tpl and opts.get("label_template_v", 0) < LABEL_TEMPLATE_VERSION:
            tpl = template_from_old_options(migrate_label_template(tpl, opts.get("label_template_v", 0)),
                                            opts)
        if not tpl:   # 처음 쓰면 1.3.x의 라벨 체크 설정(큰 단위부터·지번 우선·산 이름)에 맞춰 시작
            tpl = ("Korea: [{PROV} Prov., ][{MTN}, ]{en_ROAD}, {DMS}, {ELEV}" if opts.get("label_desc")
                   else LABEL_DEFAULT_TEMPLATE)
            tpl = template_from_old_options(tpl, opts)
        hb_t = QHBoxLayout()
        lab_t = QLabel("라벨 형식:")
        lab_t.setStyleSheet("color:#666")
        self.label_tpl = QLineEdit(tpl)
        self.label_tpl.setToolTip("{PROV} {PROV_FULL} {PROV_code} {MCITY} {en_road} {en_JIBUN} {kr_ROAD} {MTN} {DMS} {ELEV} … 를 글자와 섞어 씁니다.\n"
                                  "[ ] 안에 쓴 글자는 안의 항목이 비면 함께 빠집니다. 예: [{PROV} Prov. ]\n"
                                  "쓸 수 있는 항목은 오른쪽 '항목 보기'에서 확인하세요.")
        self._tpl_timer = QTimer(self)
        self._tpl_timer.setSingleShot(True)
        self._tpl_timer.timeout.connect(self._write_label_template)
        self.label_tpl.textChanged.connect(self._save_label_template)
        b_fields = QPushButton("항목 보기")
        b_fields.clicked.connect(self.show_label_fields)
        self.b_tpl_reset = b_tpl_reset = QPushButton("기본값")
        b_tpl_reset.clicked.connect(lambda: self.label_tpl.setText(self.label_default()))
        self._update_reset_tooltip()
        hb_t.addWidget(lab_t)
        hb_t.addWidget(self.label_tpl, 1)
        hb_t.addWidget(b_fields)
        hb_t.addWidget(b_tpl_reset)
        grid.addLayout(hb_t, n_rows + 2, 0, 1, 3)
        self.label_preview = QLabel("")
        self.label_preview.setWordWrap(True)
        self.label_preview.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.label_preview.setMinimumHeight(self.label_preview.fontMetrics().lineSpacing() * 2 + 6)
        grid.addWidget(self.label_preview, n_rows + 3, 0, 1, 3)
        if hasattr(self, "cur"):
            self.update_label_preview()

        hb2 = QHBoxLayout()            # 버튼은 옵션 아래 줄에
        hb2.addWidget(b_fav)
        hb2.addStretch(1)
        hb2.addWidget(b_label)
        hb2.addWidget(b_all)
        grid.addLayout(hb2, n_rows + 4, 0, 1, 3)

        # 위: [검색 결과 | 지도 레이어], 아래: 선택 지점 정보
        top_row = QWidget()
        tr = QHBoxLayout(top_row)
        tr.setContentsMargins(0, 0, 0, 0)
        tr.addWidget(res_box, 1)
        tr.addWidget(self.build_layer_panel())

        left = QSplitter(Qt.Vertical)
        left.addWidget(top_row)
        left.addWidget(info_box)
        left.setSizes([300, 520])

        # ── 지도
        self.view = QWebEngineView()
        self.page = MapPage(self.view)
        self.page.message.connect(self.on_js_message)
        st = self.page.settings()
        st.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
        st.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, True)
        self.view.setPage(self.page)
        self.load_map()

        split = QSplitter(Qt.Horizontal)
        split.addWidget(left)
        split.addWidget(self.view)
        split.setSizes([560, 840])

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.addLayout(top)
        lay.addWidget(split, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage("준비됨")
        if CREATOR_NAME or CREATOR_EMAIL:
            info = (f"<a href='patchnotes' style='color:#666'>v{APP_VERSION}</a>"
                    f"  ·  제작: {html.escape(CREATOR_NAME)}")
            if CREATOR_EMAIL:
                e = html.escape(CREATOR_EMAIL)
                info += f"  ·  <a href='mailto:{e}'>{e}</a>"
            credit = QLabel(info)
            credit.setTextFormat(Qt.RichText)
            credit.setOpenExternalLinks(False)
            credit.linkActivated.connect(self.on_credit_link)
            credit.setToolTip("버전을 누르면 패치노트가 열립니다")
            credit.setStyleSheet("color:#666; padding-right:6px")
            self.statusBar().addPermanentWidget(credit)

        if not self.cfg.get("kakao_rest_key") or not self.cfg.get("kakao_js_key"):
            QTimer.singleShot(400, lambda: self.open_settings(first_run=True))

    # ── 지도
    def load_map(self):
        key = re.sub(r"[^0-9A-Za-z]", "", self.cfg.get("kakao_js_key", ""))
        html = (MAP_HTML.replace("__JSKEY__", key).replace("__EGIS_WMS__", EGIS_WMS)
                .replace("__EGIS_LC__", EGIS_LANDCOVER).replace("__EGIS_NPVEG__", EGIS_NP_VEG))
        # baseUrl 을 http://localhost 로 → 카카오에 등록한 SDK 도메인과 일치
        self.view.setHtml(html, QUrl("http://localhost/"))

    # ── 지도 레이어 (1.1)
    BASE_MAPS = [("ROADMAP", "일반 지도", ""),
                 ("SKYVIEW", "스카이뷰", "위성 사진"),
                 ("HYBRID", "하이브리드", "위성 사진 + 도로·지명")]
    OVERLAYS = [
        ("TERRAIN", "지형·등고선", "음영 기복과 등고선 (충분히 확대해야 등고선이 보임)"),
        ("USE_DISTRICT", "지적편집도", "필지 경계·용도지역"),
        ("ROADVIEW", "로드뷰", "로드뷰 도로(파란 선)를 표시하고, 고른 지점 100 m 안의 로드뷰를 크게 보여줍니다 "
                               "(지도는 왼쪽 아래 작은 창으로)"),
        ("EGIS_LC", "토지피복 2025", "환경부 토지피복지도 중분류 2025 — 침엽수림·활엽수림·혼효림 등"),
        ("EGIS_NPVEG", "국립공원 식생도", "국립공원 정밀식생도 — 국립공원 구역에서만 표시"),
    ]

    def build_layer_panel(self):
        """검색 결과 오른쪽에 붙는 간결한 레이어 패널."""
        box = QGroupBox("지도 레이어")
        lay = QVBoxLayout(box)
        lay.setSpacing(3)

        lay.addWidget(QLabel("<b>기본 지도</b>"))
        self.base_group = QButtonGroup(self)
        self.base_buttons = {}
        for key, label, tip in self.BASE_MAPS:
            rb = QRadioButton(label)
            rb.setToolTip(tip)
            lay.addWidget(rb)
            self.base_group.addButton(rb)
            self.base_buttons[key] = rb
            rb.toggled.connect(lambda on, k=key: on and self.run_js(f"setBaseMap('{k}')"))
        self.base_buttons["ROADMAP"].setChecked(True)

        lay.addSpacing(6)
        lay.addWidget(QLabel("<b>겹쳐 보기</b>"))
        self.overlay_checks = {}
        for key, label, tip in self.OVERLAYS:
            cb = QCheckBox(label)
            cb.setToolTip(tip)
            lay.addWidget(cb)
            self.overlay_checks[key] = cb
            cb.toggled.connect(
                lambda on, k=key: self.run_js(f"setOverlay('{k}',{'true' if on else 'false'})"))

        lay.addStretch(1)
        self.zoom_label = QLabel("확대 수준: -")
        self.zoom_label.setToolTip("숫자가 작을수록 확대. 등고선은 충분히 확대해야 나타납니다.")
        self.zoom_label.setStyleSheet("color:#666")
        lay.addWidget(self.zoom_label)
        btn_legend = QPushButton("범례 (환경부)")
        btn_legend.setToolTip("토지피복·국립공원 식생도 색상 범례")
        btn_legend.clicked.connect(self.show_legend)
        lay.addWidget(btn_legend)
        btn_reset = QPushButton("모두 끄기")
        btn_reset.clicked.connect(self.reset_layers)
        lay.addWidget(btn_reset)
        box.setFixedWidth(150)
        return box

    def show_legend(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("범례 — 환경부 환경공간정보서비스")
        dlg.resize(380, 640)
        view = QWebEngineView(dlg)
        view.setHtml(
            "<html><body style='font-family:sans-serif;font-size:13px'>"
            "<b>토지피복 중분류 2025</b><br>"
            f"<img src='{EGIS_LEGEND}{EGIS_LANDCOVER}'><br><br>"
            "<b>국립공원 정밀식생도</b><br>"
            f"<img src='{EGIS_LEGEND}{EGIS_NP_VEG}'><br><br>"
            "<span style='color:#777'>출처: 환경부 환경공간정보서비스(EGIS)</span>"
            "</body></html>", QUrl("http://localhost/"))
        QVBoxLayout(dlg).addWidget(view)
        dlg.setAttribute(Qt.WA_DeleteOnClose)
        dlg.show()

    def reset_layers(self):
        for cb in self.overlay_checks.values():
            cb.setChecked(False)
        self.base_buttons["ROADMAP"].setChecked(True)

    def apply_layers(self):
        """지도가 (다시) 로드됐을 때 현재 탭 설정을 지도에 적용."""
        for key, rb in self.base_buttons.items():
            if rb.isChecked():
                self.run_js(f"setBaseMap('{key}')")
        for key, cb in self.overlay_checks.items():
            if cb.isChecked():
                self.run_js(f"setOverlay('{key}',true)")

    def run_js(self, code):
        page = getattr(self, "page", None)
        if page is not None:      # 지도가 만들어지기 전 호출은 무시 (READY 때 apply_layers로 적용)
            page.runJavaScript(code)

    def on_js_message(self, msg):
        if msg.startswith("PICK:"):
            lat, lon = map(float, msg[5:].split(","))
            self.select_point(lat, lon, name="지도 클릭 지점", move_map=False)
        elif msg.startswith("ERR:"):
            self.statusBar().showMessage("지도 오류: " + msg[4:] + " — 원인 진단 중…", 10000)
            key = re.sub(r"[^0-9A-Za-z]", "", self.cfg.get("kakao_js_key", ""))
            own = load_user_keys().get("kakao_js_key")   # 사용자 자신의 키일 때는 항상 진단
            if key and (DEV_MODE or own):
                run_async(self.bridge, "diag", 0, diagnose_sdk, key)
        elif msg == "READY":
            self.statusBar().showMessage("지도 로드 완료", 3000)
            self.apply_layers()
        elif msg.startswith("RVPICK:"):
            lat, lon = map(float, msg[7:].split(","))
            self.select_point(lat, lon, name="로드뷰 지점", move_map=False)
        elif msg == "RVCLOSE":
            self.overlay_checks["ROADVIEW"].setChecked(False)
        elif msg.startswith("OPENURL:https://map.kakao.com/"):
            QDesktopServices.openUrl(QUrl(msg[8:]))
        elif msg.startswith("WEBGL:"):
            self.webgl = msg[6:] == "true"
        elif msg.startswith("METEOR:"):
            pass   # 이스터에그 충돌 지점 (조회·기록하지 않음)
        elif msg.startswith("ZOOM:"):
            self.zoom_label.setText(f"확대 수준: {msg[5:]}")

    # ── 설정
    def open_settings(self, first_run=False):
        dlg = SettingsDialog(load_user_keys(), self, first_run=first_run)
        ok = dlg.exec() == QDialog.Accepted
        values = dlg.values()
        dlg.deleteLater()     # 닫힌 창을 바로 정리 (남겨 두면 종료할 때 메모리 오류가 날 수 있음)
        if ok:
            old_js = self.cfg.get("kakao_js_key")
            try:
                save_user_keys(values)
            except OSError as e:
                QMessageBox.warning(self, "저장 실패", f"API 키를 저장하지 못했습니다:\n{e}")
            self.cfg = load_config()
            if self.cfg.get("kakao_js_key") != old_js:
                self.load_map()
            self.statusBar().showMessage("API 키를 저장했습니다.", 3000)

    # ── 검색
    def do_search(self):
        q = self.query.text().strip()
        if not q:
            return
        self.results.clear()
        self.list_tabs.setCurrentIndex(0)
        self.store.add_query(q)
        self.query_model.setStringList(self.store.data["queries"])
        coords = parse_coords(q)
        if coords:
            lat, lon = coords
            item = QListWidgetItem(f"[좌표] {lat:.6f}, {lon:.6f}")
            item.setData(Qt.UserRole, {"lat": lat, "lon": lon, "name": q,
                                       "road": None, "jibun": None, "level": 4})
            self.results.addItem(item)
            self.results.setCurrentItem(item)
            return
        self.search_id += 1
        self.statusBar().showMessage(f"'{q}' 검색 중…")
        kakao = KakaoLocal(self.cfg.get("kakao_rest_key", ""))
        run_async(self.bridge, "search", self.search_id, self._search_job, kakao, q)

    @staticmethod
    def _search_job(kakao, q):
        out = []
        for d in kakao.search_address(q):
            addr, road = d.get("address"), d.get("road_address")
            out.append({
                "label": f"[주소] {d.get('address_name', '')}",
                "lat": float(d["y"]), "lon": float(d["x"]),
                "name": d.get("address_name", q),
                "jibun": addr.get("address_name") if addr else None,
                "road": road.get("address_name") if road else None,
                "level": 3 if d.get("address_type") != "REGION" else 6,
            })
        try:
            kw = kakao.search_keyword(q)
        except ApiError:
            kw = []
        for d in kw:
            out.append({
                "label": f"[장소] {d.get('place_name', '')} — {d.get('address_name', '')}",
                "lat": float(d["y"]), "lon": float(d["x"]),
                "name": d.get("place_name", q),
                "jibun": None, "road": None,  # 좌표로 다시 역지오코딩
                "level": 4,
            })
        return out

    # ── 초기화 / 기록 / 즐겨찾기 (1.1)
    def clear_all(self):
        self.search_id += 1      # 진행 중인 검색 결과 무시
        self.point_id += 1       # 진행 중인 주소·고도 조회 무시
        self.query.clear()
        self.results.clear()
        for e in self.edits.values():
            e.clear()
        self.mtn.clear()
        self.note.setText("")
        self.cur = {}
        self.update_label_preview()
        self.run_js("clearPoint()")
        self.list_tabs.setCurrentIndex(0)
        self.statusBar().showMessage("초기화했습니다.", 2000)
        self.query.setFocus()
        # 이스터에그: 1.5초 안에 이어서 10번 누르면 조준 모드
        now = time.monotonic()
        last = getattr(self, "_clear_last", 0.0)
        self._clear_count = getattr(self, "_clear_count", 0) + 1 if now - last <= 1.5 else 1
        self._clear_last = now
        if self._clear_count >= 10:
            self._clear_count = 0
            self._egg_timer.stop()
            self.btn_clear.setText("초기화")
            self.run_js("startMeteorMode()")
            self.view.setFocus()
            self.statusBar().clearMessage()
        else:
            self.btn_clear.setText(f"초기화 ({10 - self._clear_count})")
            self._egg_timer.start(1500)

    def _cur_point(self):
        c = self.cur
        return {"name": c.get("name", ""), "lat": c["lat"], "lon": c["lon"],
                "road": c.get("road", ""), "jibun": c.get("jibun", "")}

    @staticmethod
    def _point_label(pt):
        addr = pt.get("road") or pt.get("jibun") or f"{pt['lat']:.5f}, {pt['lon']:.5f}"
        name = pt.get("name") or ""
        return f"{name} — {addr}" if name and name != addr else addr

    def refresh_saved_lists(self):
        for lst, key in ((self.recent_list, "recent"), (self.fav_list, "favorites")):
            lst.clear()
            for i, pt in enumerate(self.store.data[key]):
                it = QListWidgetItem(self._point_label(pt))
                it.setData(Qt.UserRole, i)
                it.setToolTip(f"{pt['lat']:.6f}, {pt['lon']:.6f}")
                lst.addItem(it)

    def on_saved_clicked(self, item):
        key = "recent" if item.listWidget() is self.recent_list else "favorites"
        pt = self.store.data[key][item.data(Qt.UserRole)]
        self.select_point(pt["lat"], pt["lon"], name=pt.get("name", ""),
                          road=pt.get("road") or None, jibun=pt.get("jibun") or None,
                          level=4)

    def add_current_favorite(self):
        if not self.cur or not self.cur.get("done"):
            self.statusBar().showMessage("주소 조회가 끝난 뒤에 추가할 수 있습니다.", 3000)
            return
        if self.store.add_favorite(self._cur_point()):
            self.refresh_saved_lists()
            self.statusBar().showMessage("즐겨찾기에 추가했습니다.", 2000)
        else:
            self.statusBar().showMessage("이미 즐겨찾기에 있는 지점입니다.", 2000)

    def saved_menu(self, lst, key, pos):
        item = lst.itemAt(pos)
        menu = QMenu(self)
        if item:
            idx = item.data(Qt.UserRole)
            pt = self.store.data[key][idx]
            if key == "recent":
                menu.addAction("즐겨찾기에 추가", lambda: (
                    self.store.add_favorite(dict(pt)), self.refresh_saved_lists()))
            else:
                menu.addAction("이름 바꾸기", lambda: self.rename_favorite(idx))
            menu.addAction("삭제", lambda: self.delete_saved(key, idx))
            menu.addSeparator()
        if self.store.data[key]:
            menu.addAction("전체 삭제", lambda: self.delete_saved(key, None))
        if not menu.isEmpty():
            menu.exec(lst.mapToGlobal(pos))

    def rename_favorite(self, idx):
        pt = self.store.data["favorites"][idx]
        text, ok = QInputDialog.getText(self, "이름 바꾸기", "즐겨찾기 이름:",
                                        text=pt.get("name", ""))
        if ok:
            pt["name"] = text.strip()
            self.store.save()
            self.refresh_saved_lists()

    def delete_saved(self, key, idx):
        if idx is None:
            label = "최근 기록" if key == "recent" else "즐겨찾기"
            if QMessageBox.question(self, "전체 삭제", f"{label}을 모두 지울까요?") \
                    != QMessageBox.Yes:
                return
            self.store.data[key] = []
        else:
            del self.store.data[key][idx]
        self.store.save()
        self.refresh_saved_lists()

    def on_result_selected(self, item, _prev=None):
        if not item:
            return
        d = item.data(Qt.UserRole)
        self.select_point(d["lat"], d["lon"], name=d["name"], road=d["road"],
                          jibun=d["jibun"], level=d["level"])

    # ── 지점 조회
    def select_point(self, lat, lon, name="", road=None, jibun=None,
                     move_map=True, level=None):
        self.point_id += 1
        rid = self.point_id
        self.cur = {"lat": lat, "lon": lon, "elev": None, "name": name,
                    "road": "", "jibun": "", "done": False}
        self.edits["name"].setText(name)
        for k in ("road", "jibun", "road_en", "jibun_en", "region_en", "elev",
                  "landcover", "npveg"):
            self.edits[k].setText("조회 중…")
        self.edits["dd"].setText(f"{lat:.6f}, {lon:.6f}")
        self.edits["dms"].setText(f"{to_dms(lat, True)} {to_dms(lon, False)}")
        self.edits["ddm"].setText(f"{to_ddm(lat, True)} {to_ddm(lon, False)}")
        self.note.setText("")
        self.update_label_preview()
        if move_map:
            self.run_js(f"setPoint({lat},{lon},{level or 'null'})")

        kakao = KakaoLocal(self.cfg.get("kakao_rest_key", ""))
        juso_key = self.cfg.get("juso_eng_key", "")
        juso = JusoEnglish(juso_key) if juso_key else None
        run_async(self.bridge, "addr", rid, self._addr_job,
                  kakao, juso, lat, lon, road, jibun)
        run_async(self.bridge, "elev", rid, get_elevation, lat, lon)
        run_async(self.bridge, "eco", rid, get_ecology, lat, lon)
        self.mtn.clear()
        self.mtn.addItem("조회 중…", "")
        run_async(self.bridge, "mtn", rid, kakao.nearby_mountains, lat, lon)

    @staticmethod
    def _addr_job(kakao, juso, lat, lon, road, jibun):
        if road is None and jibun is None:
            doc = kakao.coord2address(lat, lon)
            if doc:
                if doc.get("road_address"):
                    road = doc["road_address"].get("address_name")
                if doc.get("address"):
                    jibun = doc["address"].get("address_name")
        res = {"road": road or "", "jibun": jibun or ""}
        try:
            res.update(english_lookup(juso, road, jibun))
        except Exception as e:  # noqa: BLE001
            res.update({"road_en": "", "jibun_en": "", "region_en": "",
                        "note": f"영문주소 조회 실패: {net_error_text(e)}"})
        return res

    # ── 결과 수신
    def on_done(self, kind, rid, payload):
        if kind == "search":
            if rid != self.search_id:
                return
            for d in payload:
                it = QListWidgetItem(d["label"])
                it.setData(Qt.UserRole, d)
                self.results.addItem(it)
            self.statusBar().showMessage(f"검색 결과 {len(payload)}건", 5000)
            if payload:
                self.results.setCurrentRow(0)
            return
        if kind == "diag":
            QMessageBox.warning(self, "카카오맵 SDK 진단", payload)
            return
        if rid != self.point_id:
            return  # 이미 다른 지점을 선택함
        if kind == "addr":
            for k in ("road", "jibun"):
                self.edits[k].setText(payload.get(k, ""))
            self.note.setText(payload.get("note", ""))
            self.cur.update(road=payload.get("road", ""), jibun=payload.get("jibun", ""),
                            road_en=payload.get("road_en", ""), jibun_en=payload.get("jibun_en", ""),
                            region_en=payload.get("region_en", ""), done=True)
            self.render_en()
            self.update_label_preview()
            self.store.add_recent(self._cur_point())
            self.refresh_saved_lists()
        elif kind == "elev":
            v, src = payload
            self.cur["elev"] = v
            self.edits["elev"].setText(f"{v:.0f} m   ({src})")
            self.update_label_preview()
        elif kind == "eco":
            self.edits["landcover"].setText(payload.get("landcover", ""))
            self.edits["npveg"].setText(payload.get("npveg", ""))
        elif kind == "mtn":
            self.mtn.clear()
            for name, dist in payload:
                en = mountain_en(name)
                self.mtn.addItem(f"{en}   ({name} · 정상까지 {dist / 1000:.1f} km)", en)
            if not payload:
                self.mtn.addItem("10 km 안에 등록된 산 없음", "")

    def on_failed(self, kind, rid, msg):
        if kind == "diag":
            QMessageBox.warning(self, "카카오맵 SDK 진단",
                                f"dapi.kakao.com 에 접속하지 못했습니다:\n{msg}\n"
                                "→ 백신·방화벽·프록시 설정을 확인하세요.")
            return
        if kind == "search":
            if rid == self.search_id:
                self.statusBar().showMessage(msg, 15000)
                QMessageBox.warning(self, "검색 실패", msg)
            return
        if rid != self.point_id:
            return
        if kind == "addr":
            for k in ("road", "jibun", "road_en", "jibun_en", "region_en"):
                self.edits[k].setText("")
            self.note.setText(msg)
        elif kind == "elev":
            self.edits["elev"].setText("조회 실패")
        elif kind == "eco":
            self.edits["landcover"].setText("조회 실패")
            self.edits["npveg"].setText("조회 실패")
        elif kind == "mtn":
            self.mtn.clear()
            self.mtn.addItem("조회 실패", "")
        self.statusBar().showMessage(msg, 15000)

    # ── 복사
    def copy(self, text):
        QGuiApplication.clipboard().setText(text)
        self.statusBar().showMessage("클립보드에 복사했습니다.", 2000)

    def mountain_text(self):
        return self.mtn.currentData() or ""

    def copy_all(self):
        lines = []
        for k, label in FIELDS:
            lines.append(f"{label}: {self.edits[k].text()}")
            if k == "region_en":
                lines.append(f"가까운 산: {self.mountain_text()}")
        self.copy("\n".join(lines))

    def on_credit_link(self, href):
        if href == "patchnotes":
            self.show_patch_notes()
        else:
            QDesktopServices.openUrl(QUrl(href))

    def show_patch_notes(self):
        show_html_dialog(self, f"{APP_NAME} 패치노트", patch_notes_html(), (480, 520))

    def _set_option(self, key, value):
        self.store.data["options"][key] = value
        self.store.save()

    def _save_label_order(self, on):
        self._set_option("label_desc", bool(on))
        self.render_en()

    def _save_mountain_opt(self, on):
        self._set_option("label_mountain", bool(on))

    def render_en(self):
        """영문 주소 3칸을 '큰 단위부터' 설정에 맞춰 다시 표시 (원본은 self.cur 에 보관)."""
        if not self.cur.get("done"):
            return
        desc = self.label_desc.isChecked()
        self.edits["road_en"].setText(order_en(self.cur.get("road_en", ""), desc))
        self.edits["jibun_en"].setText(order_en(self.cur.get("jibun_en", ""), desc))
        self.edits["region_en"].setText(order_region(self.cur.get("region_en", ""), desc))

    def current_label(self):
        """지금 지점과 라벨 형식으로 만든 한 줄 (지점이 없으면 '')."""
        if not self.cur:
            return ""
        tpl = self.label_tpl.text() or LABEL_DEFAULT_TEMPLATE
        mountain = self.mountain_text() if self.label_mtn.isChecked() else ""
        vals = label_values(self.cur, mountain=mountain, use_mcity="{MCITY}" in tpl)
        return fill_label(tpl, vals)

    def update_label_preview(self, *_):
        if not hasattr(self, "label_preview"):
            return
        bad = label_unknown(self.label_tpl.text())
        warn = ""
        if bad:
            warn = ("<span style='color:#c0392b'>알 수 없는 항목: "
                    + html.escape(", ".join("{" + b + "}" for b in bad)) + "</span><br>")
        if not self.cur:
            body = "<span style='color:#999'>지점을 고르면 라벨 미리보기가 여기에 나옵니다.</span>"
        else:
            body = ("<span style='color:#666'>미리보기:</span> "
                    + html.escape(self.current_label()))
            if not self.cur.get("done"):
                body += " <span style='color:#999'>(주소 조회 중…)</span>"
        self.label_preview.setText(warn + body)

    def _save_label_template(self, _text=None):
        """형식 칸을 고치면 미리보기는 바로, 파일 저장은 입력이 0.5초 멈춘 뒤 한 번만."""
        self.update_label_preview()
        self._tpl_timer.start(500)

    def _write_label_template(self):
        self._tpl_timer.stop()
        opts = self.store.data["options"]
        if opts.get("label_template") == self.label_tpl.text():
            return
        opts["label_template"] = self.label_tpl.text()
        opts["label_template_v"] = LABEL_TEMPLATE_VERSION
        self.store.save()

    def closeEvent(self, event):  # noqa: N802 (Qt 이름)
        self._write_label_template()      # 저장 대기 중인 라벨 형식을 마저 저장
        super().closeEvent(event)

    def label_default(self):
        """'기본값' 버튼이 넣는 형식 (항목 보기 창에서 바꿀 수 있음)."""
        return self.store.data["options"].get("label_default_template") or LABEL_DEFAULT_TEMPLATE

    def _update_reset_tooltip(self):
        self.b_tpl_reset.setToolTip(f"기본 형식으로 되돌림: {self.label_default()}\n"
                                    "(기본값은 '항목 보기' 창 아래쪽에서 바꿀 수 있습니다)")

    def show_label_fields(self):
        """항목 목록 + 기본값 고치기."""
        dlg = QDialog(self)
        dlg.setWindowTitle("라벨 형식 항목")
        dlg.resize(720, 640)
        tb = QTextBrowser(dlg)
        tb.setHtml(label_fields_html())

        box = QGroupBox("기본값 — 라벨 형식 옆 [기본값] 버튼을 누르면 이 형식이 들어갑니다", dlg)
        ed = QLineEdit(self.label_default())
        warn = QLabel("")
        warn.setStyleSheet("color:#c0392b")

        def check(text):
            bad = label_unknown(text)
            warn.setText("알 수 없는 항목: " + ", ".join("{" + b + "}" for b in bad) if bad else "")
        ed.textChanged.connect(check)
        check(ed.text())
        b_cur = QPushButton("지금 형식 넣기")
        b_cur.setToolTip("라벨 형식 칸에 지금 쓴 형식을 가져옴")
        b_cur.clicked.connect(lambda: ed.setText(self.label_tpl.text()))
        b_org = QPushButton("처음 값으로")
        b_org.setToolTip(f"프로그램 기본 형식: {LABEL_DEFAULT_TEMPLATE}")
        b_org.clicked.connect(lambda: ed.setText(LABEL_DEFAULT_TEMPLATE))
        row = QHBoxLayout()
        row.addWidget(ed, 1)
        row.addWidget(b_cur)
        row.addWidget(b_org)
        bl = QVBoxLayout(box)
        bl.addLayout(row)
        bl.addWidget(warn)

        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Close)
        btns.button(QDialogButtonBox.Save).setText("기본값 저장")
        btns.button(QDialogButtonBox.Close).setText("닫기")
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay = QVBoxLayout(dlg)
        lay.addWidget(tb, 1)
        lay.addWidget(box)
        lay.addWidget(btns)
        saved = dlg.exec() == QDialog.Accepted
        new_default = ed.text().strip()
        dlg.deleteLater()        # 닫힌 창은 바로 정리 (종료할 때 메모리 오류 방지)
        if saved:
            if not new_default or new_default == LABEL_DEFAULT_TEMPLATE:
                new_default = ""                     # 프로그램 기본 형식을 그대로 씀
            self._set_option("label_default_template", new_default)
            self._update_reset_tooltip()
            self.statusBar().showMessage(f"기본값을 저장했습니다: {self.label_default()}", 4000)

    def copy_label(self):
        if not self.cur:
            return
        self.copy(self.current_label())

def main():
    # 로드뷰(3D 파노라마)가 제대로 그려지도록 내장 브라우저의 GPU 가속을 최대한 켬
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    for f in ("--ignore-gpu-blocklist", "--enable-gpu-rasterization"):
        if f not in flags:
            flags += " " + f
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = flags.strip()
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    icon = resource_path(ICON_FILE)
    if os.path.exists(icon):          # 아이콘 파일이 없으면 기본 아이콘 그대로
        app.setWindowIcon(QIcon(icon))
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
