@echo off
call "C:\Program Files\Microsoft SDKs\Windows\v7.1\Bin\SetEnv.cmd" /x64 /Release >nul 2>&1
set HERE=%~dp0
set ROOT=%HERE%..\..\..
if not exist "%HERE%out" mkdir "%HERE%out"
cl /nologo /c /W3 /O2 /MD /EHsc /DBOOST_ALL_NO_LIB /DUNICODE /D_UNICODE /wd4482 /DKMM_LEKTOR_COUNT_OFF=8 /DKMM_LEKTOR_STUFF_OFF=16 /I"%ROOT%\tools\cpp\compat" /I"%ROOT%\tools\cpp\deps\boost_1_60_0" /I"%ROOT%\tools\ref\KenshiLib\Include" /Fo"%HERE%out\verify.obj" "%HERE%src\verify_headers.cpp"
