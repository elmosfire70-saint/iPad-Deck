# 2026-12-14 부팅 시 USB 복구

- 로그인 시 시작한 Deck이 최초 연결을 기다리면서 Apple의 USB 목록이 31회 연속 비어 있고(약 15초) Windows에는 등록된 iPad가 있을 때만 복구 작업을 한 번 요청한다. Apple 서비스 접속 오류는 연속 횟수를 초기화한다. 정상 연결 이후에는 기존 재연결 경로를 사용한다.
- 이 PC에서 PnPUtil 장치 재시작은 AppleMobileDeviceProcess가 제거를 막아 결과 3010을 반환했다. 사용자 승인 후 이 iPad의 현재 포트만 재연결하도록 교체했다. 허브 전체와 Apple 서비스는 재시작하지 않고 페어링을 유지한다.
- 설치 시 대상 iPad 한 대를 연결한 상태에서 관리자 PowerShell 7로 프로젝트의 `.\register-usb-recovery.ps1`을 실행한다. `iPad Deck USB Recovery` 작업은 등록한 장치 ID와 Program Files의 실행 파일을 사용한다. 별도 시간 트리거는 없다.
- 실기기에서 포트 재연결 시 출력 버퍼를 생략하면 오류 122가 발생했다. 8바이트 입출력 버퍼 적용 후 작업 결과 0, Windows 장치 재인식 14:33:08.594, Deck 연결 해제 감지 14:33:08.678, Safari 초기화 응답 14:33:09.614를 확인했다. 기존 연결에서 복구 작업을 직접 호출한 시험이며 실제 재부팅 시간은 측정하지 않았다.

# 2026-12-14 가로 화면

사진에서 마지막 줄 테두리가 잘린다. 기존 버튼 높이는 27vh이며 위아래 여백은 화면 너비 기준이다. 편집기 배치와 사용자 설정은 유지한다.

실기기 1024×681에서 마지막 버튼 하단은 수정 전 709.77px, 수정 후 663.73px였다. innerHeight에서 버튼 영역의 시작 위치와 여백을 빼고 세 줄에 배분했다. 15개 버튼이 세 줄로 표시되고 아래에 17.27px가 남았다.

# 2026-12-14 PC 편집기

- PC에서 실제 동작 대신 배치를 미리 보고 저장 시점에만 USB로 화면을 교체한다. 앱 경로와 URL은 PC에 유지한다. 기존 파일을 자동 변환하지 않는다.
- 설치된 Windows WebView2에서 로컬 편집 화면을 실행한다. 버튼은 메뉴당 15칸으로 제한하고 화면 조절은 전용 화면으로 유지한다.
- 바탕화면의 iPad Deck 편집기.lnk가 가상환경 pythonw.exe로 editor.py를 실행한다. 웹 메뉴에서 빈칸을 선택하고 이름과 URL을 입력한 뒤 Ctrl+S로 저장한다. 편집기에서 버튼 클릭은 선택만 한다.
- 설정 백업은 현재 편집 상태를 JSON으로 내보낸다. 복원은 미리보기만 바꾸며 저장해야 적용된다. 기존 파일 내용이 다른 곳에서 바뀌면 덮어쓰지 않는다.
- 실제 WebView2 창에서 임시 설정으로 배치 이동, 유튜브 URL, 메뉴 생성·수정·삭제, 저장과 백업 복원, 키 입력을 검증했다. 파일 선택 결과는 모의 경로를 사용했다. 실제 iPad에서는 원래 설정 파일의 내용 변경 없이 수정 시각으로 갱신을 유발해 14:11:04에 layout updated 응답을 확인했다.

# 2026-12-14 부팅 후 USB 대기

- Windows에서 Apple iPad와 USB 드라이버가 정상이어도 Apple 서비스의 ListDevices가 빈 배열이면 Safari에 접근할 수 없다. 로그인 시 자동 실행된 프로세스가 이미 대기하므로 바로가기를 다시 실행해도 별도 창이 뜨지 않는다.
- iPad 잠금을 풀고 케이블 재연결을 안내한 뒤 ListDevices에서 USB 1대를 확인했다. 기존 프로세스가 13:56:25에 Safari 초기화 응답을 받았다. 프로그램이 장치를 감지한 시점부터 2.61초가 걸렸다. 부팅 시 인식 누락의 원인은 미확정이다.

# 2026-12-13 조사 기록

## 컨트롤러 실행

- 이전 92초는 케이블 분리부터의 경과 시간이다. 재감지 시각이 없으므로 새 측정값과 직접 비교할 수 없다. 기존에는 3초씩 기다리고 Safari 프로세스 목록을 순차 조회했다.

- Windows 키 입력에는 로그인한 데스크톱이 필요하므로 현재 사용자의 시작프로그램 바로가기로 등록한다. 재연결하면 입력 대기열을 새로 만들고 이전 입력을 재생하지 않는다.

- 현재 사용자 시작프로그램의 iPad Deck.lnk가 로그인 시 가상환경 pythonw.exe로 deck.py를 실행한다. 수동 실행은 Win+R에서 shell:startup을 열고 같은 바로가기를 실행한다. 실행 중에는 중복 시작을 무시한다.
- iPad 잠금을 풀고 설정 → Safari → 고급 → 웹 속성을 켠다. Lightning USB로 연결하고 Safari 주소창에 about:blank를 직접 입력해 이동한다. 해당 주소의 탭은 하나만 유지한다. 케이블 재연결 뒤 기존 탭을 열어 두면 자동으로 홈 화면을 다시 표시한다. 빈 탭을 닫았다면 같은 주소를 다시 연다.
- deck-status.log는 마지막 상태를 보여 준다. 이전 버전은 18:58:59 분리, 18:59:02 장치 없음, 18:59:46 시간 초과, 19:00:31 같은 프로세스 연결 복구였다. 실제 Windows 재로그인 시험은 하지 않았다.

## USB 재연결 시간

- 연결 알림이 이미 연결된 장치를 늦게 보고해 USB 목록을 직접 조회한다. 미연결 시 0.5초 간격, 초기화 시도당 6초 제한, Safari 목록 일괄 요청을 적용했다.
- 즉시 접속 버전은 최초 시작 시 감지 후 0.45초, 케이블 재연결 시 19:11:02 감지 후 19:11:59.973 복구로 57.08초가 걸렸다. 이때 별도의 ReadBUID와 ListDevices 요청도 10초 내 응답하지 않았다.
- 새로 꽂은 경우에만 2초 후 초기화를 시도하는 버전을 실행했다. USB 0대라 실측 보류다. USB connected 괄호 안은 장치 감지부터 Safari 화면 초기화 응답까지의 초 단위 시간이다.
- buttons.json에서 각 항목은 표시명, 아이콘, 종류, 대상 순서다. keys 예시는 CTRL+SHIFT+S다. 변경 후 재실행한다. 앱 전환은 Alt+Tab 방식이다. USB로는 등록된 번호와 조절값만 받는다.
- 화면 조절은 단일 모니터용이다. 슬라이더에서 손을 떼면 적용된다. 감마는 0.75~1.35배, 초기화는 실행 시점의 값이다. 종료 시 자동 복원하지 않으므로 필요하면 종료 전에 초기화한다.
- 실기기에서 밝기 67, 68과 감마 1.05, 1.10 적용 후 각각 66과 1.00 복원까지 확인했다. 일반 버튼의 앱 실행과 키 입력은 모의 테스트했다.

## iPad 일반 버튼 실측

- 기존 Windows 미디어 세션은 이전·다음 이동을 지원하지 않아 별도 테스트 재생 목록으로 검증한다. 클립보드 검증에는 임시 문구만 사용한다.
- Windows MediaPlayer 무음 목록과 USB 로그를 대조했다. 18:54:42 이전 곡(3→2), 18:54:48 다음 곡(2→3), 18:54:51 Paused, 18:54:54 Playing을 확인했다. 실제 음향과 개별 외부 앱의 호환성은 검증 대상이 아니다.
- Windows Forms의 선택된 임시 문자열이 복사 후 클립보드, 붙여넣기 후 별도 입력 칸에서 정확히 일치했다. 기존 클립보드 복원 호출도 성공했다.

- 기존 연결이 Deck closed로 종료되어 재실행했다. 이번 세션의 수신 로그는 deck-live.log, 오류 로그는 deck-live-error.log이며 인코딩은 CP949다.
- 창 전환 수신 구간에 전면 창이 변경됐다. 기본 출력 장치의 GetMute는 18:41:56에 1, 18:42:01에 원래 값 0으로 돌아왔다.
- 18:43:44 계산기 입력 후 18:43:45 CalculatorApp 시작과 전면 표시를 확인했다. 18:44:07 설정 입력 후 18:44:08 기존 설정 창이 전면으로 전환됐다. 재생 및 곡 이동과 편집 단축키는 이번 검증에서 제외했다.

LS32FG51x 단일 화면에서 DDC 밝기 66 → 67 → 66, 상대 감마 1.00 → 1.05 → 1.00을 실측했다. 감마 중간값 32896 → 33924, 복원 후 768개 값 모두 일치했다. 감마는 물리적 패널 감마가 아닌 Windows 곡선 보정이다.

사용자가 5×3 가로 화면과 기능 5종, PC 모니터 밝기와 감마 전용 페이지를 승인했다. 초기화 기준은 프로그램 실행 시점으로 잡는다. 터치 누락 방지를 위해 누적 횟수 대신 입력 목록을 사용한다.

- Get-PnpDevice -PresentOnly에서 Apple iPad와 관련 USB 항목 2개 모두 OK. AppleMobileDeviceProcess 응답 및 usbmux ListDevices의 USB 연결 1개 확인. 페어링과 Safari 탭은 조회하지 않았다.

- 사용자 제공 이전 결과는 iPad3,4, iOS 10.3.3, 배터리 조회 GetProhibited다. 현재 측정과 구분한다.
- [iproxy](https://github.com/libimobiledevice/libusbmuxd#iproxy)는 PC에서 기기 쪽으로 연결한다. 이것만으로 Safari가 PC 웹 서버에 접근할 수는 없다.
- [iOS WebKit Debug Proxy](https://github.com/google/ios-webkit-debug-proxy)는 Windows와 Safari 탭 간 USB 디버깅을 지원한다. 오프라인 탭에 임시 버튼을 표시하고 PC가 누름 횟수를 읽는 방안은 실험 전 가설이다.
- [Apple 충전 안내](https://support.apple.com/en-gb/102612)에 따르면 켜진 컴퓨터의 USB 포트를 사용할 수 있다. 실제 잔량 증가 여부는 별도 측정한다.

## 사용자 결정과 후속 조사

- 현재 충전되지 않는다는 사용자 관찰에 따라 충전 검증은 보류한다. 로컬 Git과 Markdown으로 관리한다.
- 사용자가 웹 검사기라는 항목을 찾지 못했다. [Apple 구판 안내](https://developer.apple.com/library/archive/documentation/AppleApplications/Conceptual/Safari_Developer_Guide/GettingStarted/GettingStarted.html)는 iOS 6부터 지원한다고 명시한다. [한국어 설정 사례](https://romantech.net/1224)의 웹 속성 표기가 이 기기에도 쓰이는지는 미확인이다.
- 검사기를 쓸 수 없다면 iPad 앱이 포트를 열고 PC가 USB로 접속하는 방식을 검토한다. iOS 10 호환 앱의 서명과 설치가 선결 조건이다.

## 웹 속성 확인

- 사용자가 ‘웹 속성’이 켜져 있다고 확인했다. 비탈옥 Safari 경로를 먼저 검증한다.
- usbmux ListDevices에서 USB 1대, lockdown GetValue에서 iPad3,4와 10.3.3을 재확인했다. 세션 인증 없이 com.apple.webinspector의 WebKitDeveloperExtrasEnabled를 조회하자 GetProhibited가 반환됐다. 이 응답으로 활성화 여부를 판정할 수 없다. 검사기 서비스 연결과 터치 수신은 미검증이다.

## 검사기 연결 준비

- 초기 설정 및 테스트 버튼 실험이 승인됐다. 진단 도구는 프로젝트 전용 가상환경에 격리한다.

- 사용자가 Safari 빈 탭을 열었고 Matt Pocock 기본 분류 라벨 5개를 선택했다.
- Windows 호스트에서 ios_webkit_debug_proxy, ideviceinfo, ios 명령을 찾지 못했다. iTunes AMDS64 폴더의 MobileDevice.dll을 Python ctypes로 로드할 때 WinError 5가 발생해 검사기 서비스 요청 전 중단했다. 기기에서 연결을 거부한 것으로 해석하지 않는다.

## USB 실험

- Python 3.11 가상환경과 pymobiledevice3 11.76.0으로 기존 페어링을 사용했다. USB 전용 연결에서 iPad3,4 10.3.3의 com.apple.webinspector가 응답했다. iOS 10의 WIRFinalMessageKey 메시지 안에서 Safari 앱 1개와 페이지 0개를 확인했다.
- Safari 주소창에서 about:blank로 직접 이동한 뒤 Windows에서 `.\.venv\Scripts\python.exe -u usb_test.py`를 실행한다. 정확히 하나의 빈 페이지가 필요하다. USB TEST 버튼을 세 번 누르면 PC에서 횟수를 출력하고 종료한다. 탭을 닫으면 버튼이 사라진다.
- Node 모의 DOM에서 중복 삽입 거부, 합성 터치 무시, 카운트 0~3을 확인했다. 실기기 버튼 표시 및 터치 수신은 아직 미확인이다.

- Safari 본체의 목록은 비었지만 WIRHostApplicationIdentifierKey로 연결된 웹 콘텐츠 프로세스에서 about:blank 1개를 찾았다. [iOS WebKit Debug Proxy 구현](https://github.com/google/ios-webkit-debug-proxy/blob/master/src/rpc.c)을 참고해 WIRAutomaticallyPause를 false로 지정한 뒤 실기기에서 산술 응답 2와 버튼 초기값 0을 USB로 수신했다.
- 실기기 USB 테스트에서 Windows가 누적값 0 → 1 → 3을 수신하고 종료 코드 0으로 끝났다. 0.4초 간격 조회로 2는 별도 관측되지 않았다. 개별 입력 순서나 지연 시간은 검증하지 않았다. 재실행 전 about:blank를 새로 열어야 한다.
