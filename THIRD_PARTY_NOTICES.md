# Thành phần bên thứ ba

AI Transcribe Desktop được phát hành theo GNU GPL phiên bản 3 (tệp `LICENSE`). Bản cài đặt đóng gói kèm các thành phần dưới đây; mỗi thành phần giữ giấy phép và bản quyền của tác giả.

| Thành phần | Phiên bản | Giấy phép | Mã nguồn |
|---|---|---|---|
| Python | 3.13 | PSF License | https://github.com/python/cpython |
| PySide6 Essentials, shiboken6, Qt 6 | 6.12.1 | LGPL-3.0 / GPL-3.0 | https://code.qt.io/cgit/pyside/pyside-setup.git · https://download.qt.io/official_releases/qt/ |
| FFmpeg (đi cùng PyAV) | 8.1.3 | GPL (bản dựng có x264, x265) | https://github.com/FFmpeg/FFmpeg |
| x264 | core 165 | GPL-2.0-or-later | https://code.videolan.org/videolan/x264 |
| x265 | đi cùng PyAV 18.1.1 | GPL-2.0-or-later | https://bitbucket.org/multicoreware/x265_git |
| Các thư viện phụ của FFmpeg (dav1d, SVT-AV1, libvpx, libopus, libwebp, libvmaf, libvpl, libiconv, zlib...) | đi cùng PyAV 18.1.1 | Giấy phép riêng của từng dự án | Kịch bản dựng và địa chỉ mã nguồn: https://github.com/PyAV-Org/pyav-ffmpeg |
| PyAV | 18.1.1 | BSD-3-Clause | https://github.com/PyAV-Org/PyAV |
| faster-whisper (kèm Silero VAD, MIT) | 1.2.1 | MIT | https://github.com/SYSTRAN/faster-whisper |
| CTranslate2 | 4.9.1 | MIT | https://github.com/OpenNMT/CTranslate2 |
| ONNX Runtime | 1.32.0 | MIT | https://github.com/microsoft/onnxruntime |
| tokenizers | 0.23.3 | Apache-2.0 | https://github.com/huggingface/tokenizers |
| huggingface_hub, hf_xet | 2.6.0, 1.8.0 | Apache-2.0 | https://github.com/huggingface |
| NumPy | 2.5.5 | BSD-3-Clause và giấy phép kèm theo | https://github.com/numpy/numpy |
| python-docx | 1.2.0 | MIT | https://github.com/python-openxml/python-docx |
| lxml | 6.2.1 | BSD-3-Clause | https://github.com/lxml/lxml |
| tqdm | 4.70.1 | MPL-2.0 và MIT | https://github.com/tqdm/tqdm |
| PyYAML | 6.0.4 | MIT | https://github.com/yaml/pyyaml |
| PyInstaller (trình khởi động) | 6.22.3 | GPL-2.0-or-later kèm ngoại lệ | https://github.com/pyinstaller/pyinstaller |
| Mô hình Whisper large-v3-turbo (OpenAI), bản chuyển đổi CTranslate2 | | MIT | https://github.com/openai/whisper · https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo |
| Phông chữ Be Vietnam Pro | | SIL Open Font License 1.1 (`assets/fonts/OFL.txt`) | https://github.com/bettergui/BeVietnamPro |
