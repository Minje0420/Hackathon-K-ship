# 팀원 개발 안내

이 폴더에는 수정 가능한 Python 소스, 샘플 데이터, 테스트, 설계 문서와 시연 결과가 들어 있습니다.

## 내려받고 실행하기

```bash
git clone https://github.com/Minje0420/K-SHIP.git
cd K-SHIP/KSHIP
uv sync --frozen --extra dev
uv run --frozen streamlit run kship/ui/app.py --server.address 127.0.0.1
```

Python 3.11–3.13 및 uv가 필요합니다. 기본 offline 모드는 API 키 없이 실행됩니다. 다른 설치 방법과 API 연결은 [README](README.md)를 참고하세요.

## 수정 위치

| 수정 대상 | 위치 |
|---|---|
| 화면 | `kship/ui/app.py` |
| API | `kship/api/` |
| 처리 순서·병렬 분기 | `kship/graph/` |
| 단위·매핑·절차 비교 | `kship/rules/` |
| 검색 | `kship/retrieval/` |
| 입력·출력 구조 | `kship/models/` |
| 샘플·근거 카드 | `data/` |
| 검증 | `tests/` |
| 설계·시연 안내 | `docs/` |
| 이전 실행 결과·화면 캡처 | `reports/` |

## 변경 공유하기

저장소 쓰기 권한이 있는 팀원은 작업 브랜치를 만들어 수정한 뒤 Pull Request를 올립니다.

```bash
git switch -c feature/my-change
# 코드 수정 후 관련 테스트 실행
uv run --frozen --extra dev python -m pytest -q
git add .
git commit -m "Describe the change"
git push -u origin feature/my-change
```

이 저장소는 비공개입니다. 접근·쓰기 권한은 저장소 소유자가 Settings → Collaborators에서 팀원의 GitHub 계정을 초대하여 부여합니다. 소스를 올리는 것만으로 모든 사람에게 쓰기 권한이 생기지는 않습니다.

`.env`, API 키, `.venv`, 캐시, 로컬 실행 DB는 커밋하지 않습니다. 설정 예시는 `.env.example`을 사용합니다. `reports/`의 테스트 결과는 이전 검증 기록이며 이후 변경의 성공을 보장하지 않습니다. 작업 전 [확인된 문제](docs/KNOWN_ISSUES.md)를 확인하세요.
