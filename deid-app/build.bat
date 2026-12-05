@echo off
chcp 65001 >nul
rem 의무기록 비식별 도우미 - 윈도우 PC에서 직접 빌드 (Python 3.12 필요)
cd /d %~dp0
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
python tests\smoke_test.py || goto :err
python -m PyInstaller --noconfirm --clean --windowed --onedir ^
  --name "의무기록비식별도우미" --icon assets\icon.ico --add-data "assets;assets" ^
  --collect-all winrt --hidden-import win32com.client --hidden-import pythoncom ^
  --exclude-module tkinter --exclude-module matplotlib ^
  main.py || goto :err
powershell -NoProfile -Command "Compress-Archive -Force -Path 'dist\의무기록비식별도우미' -DestinationPath 'dist\의무기록 비식별 도우미.zip'"
echo.
echo 완료: dist\의무기록 비식별 도우미.zip
pause
exit /b 0
:err
echo 빌드 중 오류가 났습니다.
pause
exit /b 1
