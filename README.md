# AI Transcribe Desktop 1.2.0

Chuyển giọng nói trong tệp âm thanh và video thành văn bản, chạy hoàn toàn trên máy tính của bạn.

## ⬇️ Tải về

**[Tải bộ cài cho Windows 10/11 (64-bit), khoảng 1,6 GB](https://github.com/thanhliemcnttedu-cpu/pmchuyenvideoamthanhsangtext/releases/latest/download/AI-Transcribe-Desktop-1.2.0-setup.exe)** · [Xem tất cả phiên bản](https://github.com/thanhliemcnttedu-cpu/pmchuyenvideoamthanhsangtext/releases)
link dự phòng: https://github.com/thanhliemcnttedu-cpu/pmchuyenvideoamthanhsangtext/releases/latest/download/AI-Transcribe-Desktop-1.2.0-setup.exe
## Cài đặt

1. Mở tệp `AI-Transcribe-Desktop-1.2.0-setup.exe` vừa tải.
2. Bộ cài chưa được ký số, nên Windows SmartScreen có thể hiện "Windows protected your PC": chọn **More info** → **Run anyway**.
3. Làm theo các bước trên màn hình. Mô hình Turbo đi kèm nên dùng được ngay không cần Internet; không yêu cầu quyền quản trị. Gỡ trong "Apps & features".

Muốn kiểm tra tệp tải về còn nguyên vẹn, chạy lệnh sau trong PowerShell rồi so với mã bên dưới:

```powershell
Get-FileHash .\AI-Transcribe-Desktop-1.2.0-setup.exe -Algorithm SHA256
```

`A9C5F6C2B07CFBB49421C85E7AFF99C2AA7630CF447E90090D45B9E9EF1BD67A`

## Chạy phần mềm

- **Bản đã đóng gói:** mở `dist\AI Transcribe Desktop\AI Transcribe Desktop.exe`. Khi chuyển sang máy khác, chép cả thư mục `AI Transcribe Desktop`.
- **Từ mã nguồn:** bấm đúp `Chay phan mem.bat` (cần Python 3.10 trở lên). Không cần cài FFmpeg.

Mô hình không đi kèm được tải từ Internet ở lần đầu dùng. Sau đó chạy ngoại tuyến.

## Cách dùng

1. Kéo thả tệp hoặc cả thư mục vào cửa sổ, hoặc dùng "Chọn tệp..." / "Chọn thư mục...".
2. Chọn mô hình, ngôn ngữ, định dạng (`.txt`, `.docx`, `.srt`) và nơi lưu.
3. Nhấn **BẮT ĐẦU CHUYỂN ĐỔI**.
4. Trên thẻ tệp đã xong: sao chép, xem trước và sửa, tải xuống, mở thư mục, chuyển lại.
5. Nhấn **Làm mới** để xóa danh sách và đưa tệp khác vào (tệp trên máy được giữ nguyên).

### Thu âm trực tiếp (Windows)

Nhấn **Thu âm trực tiếp** → **Bắt đầu thu âm** → **Dừng thu âm** → **Xác nhận & chuyển thành văn bản**. Có thể tạm dừng, nghe lại, thu lại. Bản ghi WAV (khoảng 115 MB mỗi giờ) lưu tại `Documents\AI Transcribe\Ghi am`. Xong, phần mềm tự mở cửa sổ xem văn bản. Chữ được tạo sau khi dừng thu, không hiện trong lúc đang nói.

### Thể thức văn bản

Khi bật "Tự động định dạng": thêm dấu câu, viết hoa, chia đoạn, tách lời thưa gửi thành dòng riêng và sửa một danh sách ngắn lỗi hay gặp (`VI_COMMON_FIXES` trong `formatter.py`). Tệp Word: A4, Times New Roman 14, lề trái 3 cm, ba lề còn lại 2 cm, căn đều, thụt đầu dòng, số trang từ trang 2. Tiêu đề sửa được trong cửa sổ xem trước hoặc Cài đặt; dòng nguồn và thời lượng mặc định không ghi.

### Rà lỗi chính tả

Máy nhận dạng không đúng tuyệt đối, nhất là tên riêng. Để sửa nhanh:

- Trong cửa sổ xem trước, từ **tô vàng** là chỗ mô hình nghe chưa chắc. Từ không tô vàng vẫn có thể sai.
- **Nghe đoạn này** phát lại âm thanh quanh con trỏ.
- **Sửa & ghi nhớ** sửa mọi chỗ và tự áp dụng cho các lần sau.
- Trong **Cài đặt**, nhập trước tên riêng, thuật ngữ của chủ đề.

Kết quả mặc định nằm cùng thư mục với tệp gốc, trùng tên tệp. Nếu tên đã tồn tại, phần mềm thêm `(1)`, `(2)` thay vì ghi đè.

Phím tắt: `Ctrl+O` chọn tệp, `Ctrl+Shift+O` chọn thư mục, `Ctrl+Enter` bắt đầu, `Ctrl+R` thu âm, `Ctrl+N` làm mới.

## Chọn mô hình

| Mô hình | RAM tối thiểu | Tải về | Ghi chú |
|---|---|---|---|
| Tiny / Base | 2–3 GB | 75–145 MB | Nhanh, kém chính xác |
| Small | 4 GB | 485 MB | Nhẹ, cho máy yếu |
| Medium | 8 GB | 1,5 GB | Tốt hơn cho tiếng Việt giọng khó, chậm hơn |
| Turbo | 6 GB | 1,6 GB | Mặc định, đi kèm bộ cài |
| Large | 12 GB | 3,1 GB | Chính xác nhất, rất chậm nếu không có GPU NVIDIA |

## Khác biệt so với đặc tả

| Đặc tả | Đã làm | Lý do |
|---|---|---|
| openai-whisper + ffmpeg-python | faster-whisper + PyAV | Cùng mô hình Whisper, nhanh hơn trên CPU, không phải cài FFmpeg |
| spaCy để hậu kỳ | Bộ quy tắc riêng (`aitranscribe/formatter.py`) | Ngắt đoạn theo khoảng dừng và từ khóa; không phải tải thêm mô hình |
| Ngắt đoạn theo ngữ nghĩa | Theo khoảng dừng, từ khóa chuyển ý, độ dài đoạn | Chưa phân tích ngữ nghĩa |
| Chuyển Light/Dark (tùy chọn) | Chưa làm | Ngoài phạm vi bản đầu |

## Phát triển

```powershell
.venv\Scripts\python.exe -m unittest discover tests
```

- `aitranscribe/engine.py` nhận dạng giọng nói · `formatter.py` định dạng · `exporter.py` xuất tệp
- `aitranscribe/worker.py` luồng nền · `aitranscribe/ui/` giao diện
- `Dong goi.bat` đóng gói và tạo bộ cài (cần Inno Setup 6). Đổi số phiên bản ở `aitranscribe/__init__.py`. Trên macOS/Linux chạy `python tools/make_icons.py` rồi `pyinstaller AITranscribe.spec` ngay trên hệ điều hành đó.
- Thông tin liên hệ trong hộp "Giới thiệu": điền ở `aitranscribe/config.py`.
- Dòng lệnh (từ mã nguồn): `python main.py --transcribe tep.mp3`

Mô hình và nhật ký lỗi nằm tại `%LOCALAPPDATA%\AITranscribe`.

## Giấy phép

Phát hành theo [GNU GPL phiên bản 3](LICENSE), không kèm bảo hành. Thư viện và mô hình đi kèm: xem [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
