# 말로 쓰는 키보드 PC

윈도우에서 단축키를 누르고 말하면, 지금 커서가 있는 자리에 글자가 들어가는 프로그램입니다.
음성 인식은 PC 안에서만 이루어지고(오프라인) 음성은 저장하지 않습니다.

- 켜고 끄기 단축키(기본 Ctrl+Alt+Space), 누르는 동안만 듣기 단축키(기본 Ctrl+Alt+Z)
- 자주 쓰는 문구 버튼, 용어 교정 사전, 말로 문장부호·줄바꿈
- 인식 방식: 정확(Whisper turbo) / 빠름(Whisper small)

`voice-typing-pc` 브랜치에 올리면 GitHub Actions(윈도우)가 실행 파일을 만들어 Releases에 zip으로 올립니다.
인식 모델은 빌드할 때 k2-fsa/sherpa-onnx 공식 릴리스에서 받아 넣습니다.

개발자 노상엽
