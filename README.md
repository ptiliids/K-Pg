# K-Pg · Korea – Point georeferencer

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24716818.svg)](https://doi.org/10.5281/zenodo.24716818)

> **English summary**
> K-Pg is a desktop tool for taxonomists who need to georeference collecting localities in South Korea and write specimen labels. It finds addresses and coordinates (DMS/DD) on Kakao Map, looks up elevation and the nearest mountain, and produces English addresses and ready-to-paste label lines. It was developed as an alternative because access to coordinate (GPS) information in Google Maps and Google Earth is restricted for South Korea.
>
> The program and this documentation are in Korean only. K-Pg is meant for use in Korea: it relies on Korean services (Kakao Map API and the Korean road-name address API), whose key registration is in Korean and may require Korean identity verification, and it only covers locations in South Korea.

카카오맵으로 한국의 채집지 주소·좌표를 찾고, 표본 라벨에 바로 쓸 수 있는 형식으로 정리해 주는 프로그램입니다.

K-Pg는 **분류학 연구를 위한 채집지 좌표 정보와 표본 레이블 작성에 특화된 도구**입니다. 표본 레이블과 논문의 검토 표본(Material examined) 항목에 들어가는 채집지 정보에 맞춰 만들었습니다.

- 채집지의 영문 주소를 정리합니다(산 지번과 건물이 없는 산지 포함).
- 도분초(DMS) 좌표, 고도, 가까운 산 이름을 함께 보여줍니다.
- 이 정보를 연구실 레이블 형식의 한 줄로 바로 복사할 수 있습니다.
- 채집지 서술에 좌표를 붙이는 georeferencing 작업에 그대로 쓸 수 있습니다.

한국 지역에서는 구글 지도와 구글 어스의 좌표(GPS) 정보 접근이 제한되어, 채집지 좌표를 확인하던 기존 방식을 쓰기 어려워졌습니다. K-Pg는 이를 대신할 도구로 개발되었습니다.

### 주요 기능

- 주소·장소명·좌표(DD / 도분초) 검색, 지도 클릭으로 지점 조회
- 도로명·지번 주소, 영문 주소(산 지번 포함), 영문 행정구역, 가까운 산(Mt. ○○san)
- 좌표 DMS·DD·DDM, 고도, 환경부 토지피복·국립공원 식생
- 라벨용 한 줄 복사 (예: `Korea: Chungbuk Prov. 1, Chungdae-ro, Seowon-gu, Cheongju-si, 36°37'32.2"N 127°27'21.3"E, 71 m`)
  - **라벨 형식**을 직접 정할 수 있음 (1.4): `{PROV}` `{MCITY}` `{en_road}` `{kr_JIBUN}` `{MTN}` `{DMS}` `{ELEV}` 등 21개 항목과 글자를 섞어 씀
  - 예: `South Korea, {PROV_code}{MCITY}, {en_ROAD}, {DMS}, alt. {ELEV}` → `South Korea, CB, Cheongju-si, Seowon-gu, Chungdae-ro 1, 36°37'32.2"N 127°27'21.3"E, alt. 71 m`
  - 전체 항목과 예시는 프로그램의 **[항목 보기]**에서 확인
- 지도 레이어(스카이뷰·지형·등고선·지적편집도·로드뷰), 최근 기록·즐겨찾기

---

## 시작하기 전에: API 키 발급 (처음 한 번, 약 10분)

K-Pg는 지도와 주소 검색에 **카카오맵 API**를 씁니다. 각자 무료로 키를 발급받아 프로그램의 **[API 키]** 버튼에 넣으면 됩니다.

### 1. 카카오 API 키 (필수)

1. [developers.kakao.com](https://developers.kakao.com)에 카카오 계정으로 로그인합니다.
2. 위쪽 메뉴 **[앱]** → **[앱 생성]**을 누르고 앱 이름(예: K-Pg), 회사명(개인은 본인 이름), 카테고리를 넣어 만듭니다.
3. 만든 앱에서 **[카카오맵] → [사용 설정]**의 상태를 **ON**으로 바꿉니다.
4. **[앱] → [플랫폼 키]**에서 **REST API 키**와 **JavaScript 키**를 복사합니다.
5. **[플랫폼 키] → [JavaScript 키] → [JavaScript SDK 도메인]**에 `http://localhost`를 추가하고 저장합니다. 이 설정이 없으면 지도가 뜨지 않습니다.

> **참고**
> - 카카오맵 무료 사용량은 **내 계정에서 카카오맵을 처음 켠 앱**에만 주어집니다. 앱 정보에 **[카카오맵 무료 쿼터]** 표시가 있는지 확인하세요. 예전에 다른 앱에서 카카오맵을 켠 적이 있다면 그 앱의 키를 쓰는 것이 가장 쉽습니다.
> - REST API 키의 **허용 IP**는 설정하지 마세요. 설정하면 검색이 막힐 수 있습니다.
> - 사용량은 앱의 **[통계] → [쿼터]**에서 볼 수 있습니다.

### 2. 영문주소 API 키 (선택: 영문 주소가 필요할 때)

1. [business.juso.go.kr](https://business.juso.go.kr)에서 **API 신청**을 누르고, API 종류는 **영문주소**, 유형은 **검색 API**를 고릅니다.
2. 신청서는 이렇게 채웁니다.
   - 신청기관 유형: **민간기관**
   - 업체명: 소속 또는 본인 이름
   - 시스템 명: 예) K-Pg
   - URL: `localhost`
   - 서비스망: **인터넷 망**
3. 서비스 용도를 고릅니다.
   - **운영**: 본인인증이 필요하지만 오래 쓸 수 있습니다.
   - **개발**: 바로 발급되지만 사용 기간이 짧습니다.
4. 발급된 **승인키**를 복사합니다. 일반 "도로명주소" 키가 아니라 **영문주소** 키여야 합니다.

### 3. 프로그램에 넣기

1. K-Pg 오른쪽 위 **[API 키]**를 누르고 키를 붙여 넣습니다. 처음 실행하면 이 창이 자동으로 열립니다.
2. **[연결 테스트]**로 키가 ✓로 표시되는지 확인한 뒤 **[저장]**합니다.

키는 각자 컴퓨터의 사용자 폴더에만 저장되며, 다른 곳으로 보내지지 않습니다.

- Windows: `%APPDATA%\K-Pg\keys.json`
- macOS: `~/Library/Application Support/K-Pg/keys.json`

### 잘 안 될 때

| 증상 | 확인할 것 |
|---|---|
| 지도가 안 뜸 | JavaScript 키가 맞는지, JavaScript SDK 도메인에 `http://localhost`가 있는지, 카카오맵 사용 설정이 ON인지. 등록 직후라면 몇 분 뒤 다시 실행 |
| 검색이 안 됨 | REST API 키를 JavaScript 키 칸과 바꿔 넣지 않았는지 |
| 영문주소 `E0001` 오류 | 영문주소용 승인키인지, 복사할 때 글자가 빠지지 않았는지 |
| 로드뷰가 깨져 보임 | 로드뷰 왼쪽 위 **[브라우저에서 보기]** 이용 |

---

## 설치·실행

### 실행 파일로 쓰기
[Releases](https://github.com/ptiliids/K-Pg/releases)에서 운영체제에 맞는 파일을 받습니다.
- Windows: `K-Pg.exe`를 받아 바로 실행 (설치 불필요)
- macOS (Apple Silicon, M1 이상): macOS용 압축 파일을 풀어 `K-Pg.app` 실행 (인텔 맥은 지원하지 않습니다)
  - 처음 열 때 "확인되지 않은 개발자" 경고가 뜨면 앱을 **우클릭 → 열기**로 엽니다.
  - "손상되었기 때문에 열 수 없습니다"가 뜨면 터미널에서 `xattr -cr /Applications/K-Pg.app`을 실행합니다.

### 소스로 실행
```bash
pip install -r requirements.txt
python kpg.py
```

### 직접 빌드
- Windows: `build_windows.bat` 실행 → `dist\K-Pg\K-Pg.exe` (폴더형, 실행이 빠름)
  - exe 파일 하나로 만들려면 `build_windows_onefile.bat` 실행 → `dist\K-Pg.exe` (실행할 때마다 몇 초 더 걸림)
  - 설치 파일이 필요하면 `installer/KPg_setup.iss`를 [Inno Setup](https://jrsoftware.org/isinfo.php)으로 컴파일합니다.
- macOS: 맥에서 `bash build_mac.sh` 실행 → `dist/K-Pg.app`
  - 애플 실리콘 맥에서 빌드한 앱은 인텔 맥에서 실행되지 않습니다.

### 저장소 구성
| 파일 | 내용 |
|---|---|
| `kpg.py` | 프로그램 본체 (한 파일) |
| `requirements.txt` | 필요한 파이썬 패키지 |
| `app.ico`, `app_1024.png` | 아이콘 (Windows / macOS) |
| `build_windows.bat`, `build_windows_onefile.bat`, `build_mac.sh` | 실행 파일 빌드 (Windows 폴더형 / Windows 파일 하나 / macOS) |
| `installer/KPg_setup.iss` | Windows 설치 파일 스크립트 (Inno Setup) |
| `CHANGELOG.md` | 버전별 변경 기록 (프로그램 오른쪽 아래 버전을 눌러도 볼 수 있음) |
| `CITATION.cff` | 인용 정보 |

API 키는 저장소에 들어 있지 않습니다. 각자 발급받은 키는 사용자 폴더에만 저장되며, `config.json`과 `keys.json`은 `.gitignore`로 올라가지 않게 막아 두었습니다.

---

## 인용

연구에 K-Pg를 사용하셨다면 반드시 인용하실 필요는 없지만, 가능하면 아래와 같이 인용해 주시면 감사하겠습니다.

> Jang, T. (2026) K-Pg: Korea – Point georeferencer [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.24716818

위 DOI는 모든 버전을 가리키며 항상 최신 버전으로 연결됩니다. 사용한 버전을 정확히 밝히고 싶다면 [Zenodo 페이지](https://doi.org/10.5281/zenodo.24716818)에서 해당 버전의 DOI를 확인해 주세요.

GitHub 저장소 오른쪽의 **Cite this repository**에서 BibTeX·APA 형식으로도 받을 수 있습니다.

---

## 사용한 데이터·서비스

- 지도·주소·장소 검색: 카카오맵 API
- 영문 주소: 행정안전부 도로명주소 영문주소 API
- 고도: Open-Meteo (Copernicus DEM GLO-90), OpenTopoData (SRTM 30 m)
- 토지피복지도·국립공원 정밀식생도: 환경부 환경공간정보서비스(EGIS)

---

## 관련 프로그램

- [P-Tr · Points to Range](https://github.com/ptiliids/P-Tr) ([doi:10.5281/zenodo.24707600](https://doi.org/10.5281/zenodo.24707600)): 좌표로 종 분포 지도를 그리는 프로그램. K-Pg로 확인한 채집지 좌표로 분포 지도를 그릴 수 있습니다.

## 감사의 말

macOS(Apple Silicon)용 앱 빌드와 테스트를 도와준 [최연재 박사님](https://github.com/Yeon-Jay)께 감사드립니다.

*Thanks to [Dr. Yeon-Jae Choi](https://github.com/Yeon-Jay) for building and testing the macOS (Apple Silicon) version.*

## 만든 사람·라이선스

- 제작: Taeyoung Jang (ptiliids@gmail.com)
- 코드 작성: Claude Opus 5.5 (Anthropic)와 함께 작성했습니다.
- 라이선스: [MIT](LICENSE)
