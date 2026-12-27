# Electron Desktop App — Local Multi-Agent AI

## Chạy thử ở chế độ phát triển (Dev mode)
```bash
cd desktop
npm install
npm run dev
```
Ứng dụng sẽ tự động:
1. Khởi chạy `frontend/` (Vite port `5173`).
2. Tìm Python `.venv` trong `ai-service/` và khởi chạy FastAPI sidecar trên `127.0.0.1:8000` (hoặc cổng trống).
3. Lưu SQLite cục bộ tại thư mục `userData` của Electron để không mất dữ liệu khi cập nhật app.
4. Tự động tắt sạch tiến trình Python khi đóng app.

## Bật Local AI thật (100% Offline)
1. Cài đặt **Ollama** (https://ollama.com) hoặc **LM Studio**.
2. Đặt biến môi trường trước khi chạy (hoặc trong `ai-service/.env`):
   ```env
   AI_USE_MOCK=false
   AI_FALLBACK_TO_MOCK=true
   OLLAMA_BASE_URL=http://127.0.0.1:11434
   ```
3. Đăng nhập app theo vai trò (`pm`, `developer`, `admin`, `viewer`) → mở **Local AI Hub** → cài đặt đúng gói model của vai trò mình.

> Nếu một agent chưa được cài model trên máy hiện tại, hệ thống vẫn hoạt động bình thường nhờ cơ chế fallback rule-based (`FALLBACK MOCK`).

## Đóng gói bộ cài Windows (`.exe`)
```bash
cd desktop
npm run dist:win
```
*Lưu ý: bộ cài không nhúng sẵn file model nhiều GB; người dùng tải chọn lọc theo role sau khi mở app.*
