# GALPI_LANDING 작업 규칙

- 현재 구현과 최신 사용자 지시를 우선한다. 작업 전에 관련 소스와 에셋을 확인하고, 요청받은 범위만 수정한다.
- 사용자 변경과 기존 동작을 보존한다. 디자인, 문구, 레이아웃, 기능, 모션, 에셋을 임의로 바꾸거나 되돌리지 않는다.
- [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md)는 현재 구현과 참고 자료를 파악하는 데 사용한다. [PROJECT_CONTEXT_TEMPLATE.md](PROJECT_CONTEXT_TEMPLATE.md)는 원본으로 보존한다.
- 화면 변경은 관련 `preview/` 원본에 적용한다. 변경 시 프로젝트 루트에서 `python preview/build-standalone.py`로 Chrome용 단일 HTML도 갱신하고, 영향을 받은 동작을 확인한다.
