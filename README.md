# K-SHIP

K조선 대회 팀원 공유용 깃허브

## KSHIP 해커톤 MVP

수정 가능한 전체 소스는 [KSHIP](KSHIP/) 폴더에 있습니다. 소스, 샘플 데이터, 테스트, 설계 문서, 시연 결과와 화면 캡처를 함께 제공합니다.

- [실행 방법과 기능 설명](KSHIP/README.md)
- [팀원 개발·수정 안내](KSHIP/CONTRIBUTING.md)
- [구조와 파이프라인](KSHIP/docs/ARCHITECTURE.md)
- [시연 안내](KSHIP/docs/DEMO_SCRIPT.md)
- [검증 기록](KSHIP/reports/VALIDATION.md)
- [확인된 버그와 구현 제한](KSHIP/docs/KNOWN_ISSUES.md)
- [전체 프로젝트 ZIP](KSHIP-MVP.zip)

```bash
git clone https://github.com/Minje0420/K-SHIP.git
cd K-SHIP/KSHIP
uv sync --frozen --extra dev
uv run --frozen streamlit run kship/ui/app.py --server.address 127.0.0.1
```

기본 offline 모드는 API 키 없이 실행됩니다. Python 3.11–3.13과 uv가 필요합니다. 브라우저에서 `http://127.0.0.1:8501`을 엽니다.

현재 DN100 ↔ NPS4 매핑 근거 연결 문제는 미해결이며 KNOWN_ISSUES에 재현 조건과 관련 코드를 기록했습니다.

이 저장소는 비공개입니다. 팀원이 저장소에 직접 변경을 올리려면 소유자에게 접근·쓰기 권한을 받아야 합니다. 받은 뒤 별도 브랜치에서 작업하고 Pull Request로 공유하세요.
