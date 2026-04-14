# ThanhNien NLP — Hệ thống Phát hiện Hallucination

Công cụ tự động phát hiện lỗi ảo giác (hallucination) trong tóm tắt bài báo tiếng Việt.  
Bao gồm: tạo dataset → review & duyệt → train model → kiểm tra bài báo mới.

---

## Yêu cầu hệ thống

| Thành phần | Phiên bản |
|------------|-----------|
| Python | 3.10 hoặc 3.11 |
| Node.js | 18+ |
| npm | 9+ |
| RAM | 8 GB (16 GB nếu train) |
| GPU | Không bắt buộc để dùng; **cần GPU** để train model |

---

## Cài đặt

### Bước 1 — Giải nén project

Giải nén file zip, ví dụ ra thư mục:
```
D:\Projects\thanhnien-nlp\
```

Cấu trúc thư mục sau khi giải nén:
```
thanhnien-nlp/
├── backend/
├── frontend/
├── data/
├── requirements.txt
├── .env.example
└── README.md
```

---

### Bước 2 — Tạo file `.env`

Sao chép file mẫu:
```bash
# Windows (Command Prompt)
copy .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```

Mở file `.env` bằng Notepad và điền API key:
```
GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

> Lấy API key **miễn phí** tại: https://console.groq.com/keys  
> Đăng ký tài khoản → vào Keys → Create API Key → copy vào đây.

---

### Bước 3 — Cài backend (Python)

Mở **Command Prompt** hoặc **PowerShell**, chạy từ thư mục gốc `thanhnien-nlp\`:

```bash
# Tạo môi trường ảo
python -m venv venv

# Kích hoạt môi trường ảo
venv\Scripts\activate

# Cài thư viện
pip install -r requirements.txt
```

> Lần đầu cài sẽ mất vài phút do tải thư viện.

---

### Bước 4 — Cài frontend (Node.js)

Mở thêm một cửa sổ **Command Prompt** khác:

```bash
cd frontend
npm install
```

---

## Chạy ứng dụng

Cần **2 cửa sổ terminal** chạy song song, **cả hai đều từ thư mục gốc `thanhnien-nlp\`**.

### Terminal 1 — Backend

```bash
# Kích hoạt môi trường ảo (nếu chưa)
venv\Scripts\activate

# Chạy backend
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Khi thấy dòng này là backend sẵn sàng:
```
INFO:     Application startup complete.
```

### Terminal 2 — Frontend

```bash
cd frontend
npm run dev
```

Mở trình duyệt tại: **http://localhost:5173**

---

## Hướng dẫn sử dụng

Giao diện có 3 tab chính:

### Tab Dataset — Xây dựng dữ liệu training

Đây là bước đầu tiên. Cần tạo đủ dữ liệu trước khi train model.

**1. Thêm bài báo:**
- Bấm **+ Thêm bài báo**
- Chọn **Từng bài**: paste nội dung bài báo (300–1000 từ) → **Tiếp theo**
- Hoặc chọn **Cả folder**: chọn folder chứa file `.txt` → **Tiếp theo**
- Xem danh sách bài đã chọn, bỏ tick những bài không muốn xử lý
- Bấm **Xử lý N bài** → pipeline chạy ngầm (không cần chờ)

**2. Theo dõi tiến trình:**
- Job card ở góc trái hiện tiến độ: `Đang xử lý bài 2/10… 20%`
- Tự động cập nhật, có thể làm việc khác trong lúc chờ

**3. Review hallucination:**
- Chọn bài trong danh sách bên trái
- Với mỗi loại hallucination (Entity, Predicate, Circumstance, Co-reference, Discourse Link):
  - Bấm **✓ Duyệt** — hallucination này hợp lệ, dùng để train
  - Bấm **✗ Bỏ** — hallucination này không tốt, bỏ qua
- Hoặc bấm **Duyệt tất cả** / **Từ chối tất cả** để xử lý nhanh toàn bộ

> **Lưu ý:** Nếu bài hiện banner cam *"Không có dữ liệu hallucination"*, bấm **Tái tạo** để chạy lại pipeline cho bài đó.

**4. Build SFT Dataset:**
- Sau khi duyệt đủ bài (khuyến nghị ít nhất 20–50 bài)
- Bấm **Build SFT (N bài approved)** ở góc dưới trái
- Kết quả hiện số lượng mẫu: `Train X · Valid Y · Test Z`
- File JSONL được lưu tại `data\processed\sft_dataset\`

---

### Tab Training — Huấn luyện model

> Yêu cầu: đã Build SFT Dataset ở bước trên + có GPU.

1. Bấm **Bắt đầu Training**
2. Theo dõi log real-time trong ô đen (cập nhật mỗi 3 giây)
3. Training xong log hiện: `Model saved to: .../checkpoints/final`
4. Có thể train lại nhiều lần — tab Model Check tự dùng model mới nhất

**Thông số training mặc định:**
- Model base: `Qwen/Qwen2.5-1.5B-Instruct` (tải tự động từ HuggingFace lần đầu)
- Epochs: 3
- Learning rate: 2e-5

---

### Tab Model Check — Kiểm tra bài báo

Dùng model đã train để phát hiện hallucination trong tóm tắt.

1. Paste **bài báo gốc** vào ô trên
2. Paste **bản tóm tắt** vào ô dưới  
   — hoặc bấm **Tự tóm tắt bằng Groq** để tạo tóm tắt tự động
3. Bấm **Kiểm tra với Model**
4. Xem kết quả:
   - **Verdict**: ✓ Không phát hiện hallucination / ✗ Phát hiện hallucination
   - **Tỉ lệ hỗ trợ**: % câu trong tóm tắt được xác nhận bởi bài báo
   - **Chi tiết lỗi**: loại lỗi, vị trí, giải thích, gợi ý sửa (nếu phát hiện lỗi)

> Badge trên cùng hiện tên checkpoint và thời gian train — luôn dùng model mới nhất.

---

## Xử lý lỗi thường gặp

### `ModuleNotFoundError: No module named 'backend'`
```
Nguyên nhân: Chạy uvicorn từ trong thư mục backend/ thay vì thư mục gốc.
Sửa: cd về thanhnien-nlp\ rồi chạy lại lệnh uvicorn.
```

### `connect ECONNREFUSED` (frontend không kết nối được backend)
```
Nguyên nhân: Backend chưa chạy, hoặc chạy sai host.
Sửa: Đảm bảo dùng --host 127.0.0.1 (không phải 0.0.0.0 hay localhost).
```

### `401 Unauthorized` hoặc `Invalid API Key`
```
Nguyên nhân: GROQ_API_KEY trong file .env sai hoặc để trống.
Sửa: Kiểm tra lại file .env, đảm bảo key đúng định dạng gsk_xxx...
```

### Pipeline báo "Rate limit 429"
```
Không cần làm gì — hệ thống tự chờ và retry.
Nếu thường xuyên bị: giảm số bài xử lý cùng lúc.
```

### Bài báo bị bỏ qua (0 thành công)
```
Nguyên nhân: Bài báo quá ngắn hoặc quá dài (yêu cầu 300–1000 từ).
Sửa: Kiểm tra số từ trong ô upload (hiện badge màu vàng nếu ngoài range).
```

### Training báo `sft_train.jsonl is empty`
```
Nguyên nhân: Chưa Build SFT Dataset, hoặc Build nhưng không có hallucination được duyệt.
Sửa: Vào tab Dataset → chọn từng bài → Duyệt tất cả → Build SFT → Training lại.
```

### Model Check báo "Chưa có model"
```
Nguyên nhân: Chưa train model lần nào.
Sửa: Hoàn thành tab Dataset (có ít nhất vài bài approved) → Build SFT → Training.
```

---

## Cấu trúc thư mục

```
thanhnien-nlp/
├── backend/
│   ├── main.py                     # FastAPI — toàn bộ API endpoints
│   ├── config.py                   # Cấu hình model, path, API key
│   └── pipeline/
│       ├── article_loader.py       # Đọc & lọc bài báo
│       ├── summarizer.py           # Tóm tắt bằng Groq
│       ├── hallucination_gen.py    # Tạo 5 loại hallucination
│       ├── voter.py                # Đánh giá câu tóm tắt
│       ├── dataset_store.py        # Lưu/đọc JSON dataset
│       ├── dataset_builder.py      # Build SFT JSONL
│       ├── model_checker.py        # Inference model đã train
│       └── groq_utils.py           # Xử lý rate limit Groq
├── frontend/
│   └── src/
│       ├── App.jsx
│       ├── api/client.js
│       └── components/
│           ├── ModelCheckPanel.jsx
│           ├── DatasetPanel.jsx
│           └── TrainingPanel.jsx
├── data/
│   └── processed/
│       ├── hallucinations/         # JSON dataset (mỗi bài 1 file)
│       ├── sft_dataset/            # sft_train/valid/test.jsonl
│       └── checkpoints/            # Model sau khi train
│           └── final/              # Checkpoint mới nhất
├── requirements.txt
├── .env.example
└── README.md
```

---

## Tùy chỉnh model (nâng cao)

Mở `backend/config.py` để thay đổi:

```python
# Model tóm tắt & tạo hallucination (Groq free tier)
SUMMARIZE_MODEL    = "llama-3.1-8b-instant"   # 500k token/ngày
HALLUCINATION_MODEL = "llama-3.1-8b-instant"

# Model base để fine-tune (tải từ HuggingFace)
BASE_MODEL_FOR_TRAINING = "Qwen/Qwen2.5-1.5B-Instruct"
```

**Models Groq free tier khả dụng:**

| Model | Token/ngày |
|-------|-----------|
| `llama-3.1-8b-instant` | 500,000 |
| `meta-llama/llama-4-scout-17b-16e-instruct` | 500,000 |
| `llama-3.3-70b-versatile` | 100,000 |
| `qwen/qwen3-32b` | 100,000 |

---

## API Documentation

Swagger UI: **http://127.0.0.1:8000/docs** (khi backend đang chạy)
