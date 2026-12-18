# Nhận diện thực thể y tế tiếng Việt (Vietnamese Medical NER)

[English](README.md) | **Tiếng Việt**

Hệ thống nhận diện thực thể có tên (NER) cho văn bản y tế tiếng Việt, kèm ứng dụng web để crawl bài viết, gán nhãn theo nhóm và duyệt nhãn.

![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)

## Mục lục

- [Tính năng](#tính-năng)
- [Các loại thực thể](#các-loại-thực-thể)
- [Kiến trúc](#kiến-trúc)
- [Cài đặt](#cài-đặt)
- [Cấu hình](#cấu-hình)
- [Sử dụng](#sử-dụng)
- [Huấn luyện PhoBERT](#huấn-luyện-phobert)
- [Kiểm thử](#kiểm-thử)
- [Triển khai](#triển-khai)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Xử lý sự cố](#xử-lý-sự-cố)
- [Hạn chế hiện tại](#hạn-chế-hiện-tại)

## Tính năng

- **NER kết hợp (ensemble):** model PhoBERT đã fine-tune, từ điển y khoa và luật regex cùng bỏ phiếu cho từng thực thể.
- **Đầu vào là văn bản hoặc URL:** dán văn bản, hoặc nhập link bài viết để hệ thống tự tải, làm sạch rồi phân tích.
- **Crawler:** tìm và crawl các trang sức khỏe tiếng Việt (Sức khỏe & Đời sống, Vinmec) vào PostgreSQL.
- **Pipeline xử lý:** tách câu, chuẩn hoá, loại câu trùng theo ngữ nghĩa và lọc chất lượng.
- **Quy trình gán nhãn:** admin giao bài cho chuyên gia, chuyên gia gán nhãn với gợi ý từ model, reviewer duyệt hoặc từ chối.
- **Huấn luyện có con người tham gia (human-in-the-loop):** dữ liệu đã gán nhãn được xuất ra định dạng BIO để fine-tune lại PhoBERT.

## Các loại thực thể

| Nhãn | Ý nghĩa | Ví dụ |
|---|---|---|
| `DISEASE` | Bệnh | viêm phổi, tiểu đường, ung thư gan |
| `SYMPTOM` | Triệu chứng | sốt cao, ho có đờm, đau đầu |
| `DRUG` | Thuốc | paracetamol, amoxicillin, insulin |
| `TREATMENT` | Phương pháp điều trị | phẫu thuật, hóa trị liệu, vật lý trị liệu |
| `BODY_PART` | Bộ phận / cơ quan | phổi, tim, gan |
| `TEST` | Xét nghiệm | chụp X-quang, xét nghiệm máu |
| `VALUE` | Chỉ số / giá trị | 39 độ C, 120/80 mmHg |
| `DATE` | Thời gian | 3 ngày, tháng 4/2026 |

Hai nhãn `VALUE` và `DATE` chỉ do model PhoBERT nhận diện; từ điển và luật chỉ phủ 6 nhãn đầu.

## Kiến trúc

```mermaid
flowchart LR
    UI["React 19 + Vite<br/>(frontend)"] -->|REST /api| API["FastAPI<br/>(backend)"]
    API --> ENS["NER ensemble"]
    ENS --> PB["PhoBERT<br/>trọng số 1.5"]
    ENS --> DI["Từ điển<br/>trọng số 1.0"]
    ENS --> RB["Luật regex<br/>trọng số 0.7"]
    API --> CR["Crawler<br/>httpx + trafilatura"]
    API --> PL["Pipeline<br/>tách câu · chuẩn hoá · khử trùng"]
    API --> DB[("PostgreSQL 16")]
    CR --> DB
    PL --> DB
```

**Cơ chế bỏ phiếu.** Mỗi bộ trích xuất trả về các đoạn văn bản kèm độ tin cậy. Các đoạn chồng lên nhau và cùng loại được gom thành một nhóm. Điểm của nhóm là trung bình có trọng số của các độ tin cậy (trọng số như sơ đồ trên), và nhóm nào dưới `0.4` thì bị loại. Trường `source` của kết quả cho biết những bộ nào cùng đồng ý, ví dụ `dictionary+rule_based`.

Nếu chưa có model trong `backend/models/phobert-medical/final_model`, backend ghi log `[PhoBERT] Model not found` và chỉ chạy bằng từ điển và luật.

**Công nghệ**

| Tầng | Công nghệ |
|---|---|
| Frontend | React 19, Vite 8, Axios, ESLint 10 |
| Backend | FastAPI, SQLAlchemy 2.1 (async), Alembic, Pydantic 2 |
| ML / NLP | PyTorch, Transformers 5, PhoBERT (`vinai/phobert-base`), underthesea, scikit-learn |
| Crawl | httpx, BeautifulSoup + lxml, trafilatura |
| Xác thực | JWT (PyJWT, HS256), bcrypt |
| Cơ sở dữ liệu | PostgreSQL 16 |
| Triển khai | Docker Compose, Nginx |

## Cài đặt

### Yêu cầu

- Python **3.12**
- Node.js **20.19+** (khuyên dùng 24)
- Docker (để chạy PostgreSQL), hoặc PostgreSQL 14+ cài sẵn trên máy
- Không bắt buộc: GPU NVIDIA nếu muốn train PhoBERT

### 1. Clone

```bash
git clone https://github.com/YaoMing-dev/AI_NLP.git
cd AI_NLP/medical-ner
```

### 2. Chạy PostgreSQL

```bash
docker compose up -d postgres
```

Lệnh này tạo database `medical_ner`, user `medical_user`, mật khẩu `change_me`, ở port `5432`. Nếu máy đã có PostgreSQL khác chiếm port 5432, xem phần [Xử lý sự cố](#xử-lý-sự-cố).

### 3. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp ../.env.example .env              # rồi sửa .env (xem phần Cấu hình)
alembic upgrade head                 # tạo schema
python scripts/seed_admin.py         # tạo admin / admin123: nhớ đổi mật khẩu sau lần đăng nhập đầu
uvicorn app.main:app --reload --port 8000
```

API chạy ở <http://localhost:8000>, tài liệu API tương tác ở <http://localhost:8000/docs>.

### 4. Dữ liệu mẫu (không bắt buộc)

File dump đầy đủ (`medical_ner_data.sql`, khoảng 570 MB, gồm 1.240 bài viết và 28.653 câu) không lưu trong git. Hãy nạp bằng script import. **Không** chạy thẳng `psql -f`: dump chỉ chứa dữ liệu và được xuất từ schema cũ, nên import trực tiếp sẽ khiến API trả lỗi HTTP 500.

```bash
# trong medical-ner/backend, đã kích hoạt venv, database còn trống
scripts/import_dump.sh duong/dan/toi/medical_ner_data.sql

# nếu dùng PostgreSQL cài trên máy thay cho container docker
PSQL="psql -h localhost -U medical_user -d medical_ner" scripts/import_dump.sh duong/dan/toi/medical_ner_data.sql
```

Script tự tạo schema, chuyển đổi dữ liệu cũ cho khớp và import tất cả trong một transaction.

### 5. Frontend

```bash
cd ../frontend
npm install
npm run dev
```

Mở <http://localhost:5173> rồi đăng nhập. Dev server tự chuyển các request `/api` sang `http://127.0.0.1:8000`.

### Chạy toàn bộ bằng Docker Compose (trên server)

`docker-compose.yml` là cấu hình production: Nginx phục vụ frontend qua HTTPS và chuyển `/api` sang backend. Trước lần chạy đầu tiên:

1. Thay `your-domain.example` trong `frontend/nginx.conf` bằng domain của bạn.
2. Cấp chứng chỉ Let's Encrypt trên máy chủ (`/etc/letsencrypt` được mount ở chế độ chỉ đọc).
3. Tạo `medical-ner/.env` chứa `SECRET_KEY=$(openssl rand -hex 32)`.

```bash
docker compose up -d --build
```

Container backend tự chạy `alembic upgrade head` khi khởi động. Khi phát triển trên máy local thì dùng các bước ở trên, vì Nginx sẽ không khởi động được nếu thiếu chứng chỉ.

## Cấu hình

File `backend/.env` luôn được đọc, dù bạn chạy lệnh từ thư mục nào.

| Biến | Bắt buộc | Mô tả |
|---|---|---|
| `DATABASE_URL` | có | ví dụ `postgresql+asyncpg://medical_user:change_me@localhost:5432/medical_ner` |
| `SECRET_KEY` | có | Dùng để ký token đăng nhập. Ở production phải là chuỗi ngẫu nhiên từ 32 ký tự trở lên, nếu không app sẽ từ chối khởi động. Tạo bằng `openssl rand -hex 32`. |
| `ENVIRONMENT` | không | `development` (mặc định) hoặc `production` |
| `DEBUG` | không | `true` / `false` |
| `ALLOWED_ORIGINS` | không | Danh sách origin cho CORS, dạng JSON; mặc định `http://localhost:3000` và `http://localhost:5173` |

Frontend: đặt `VITE_API_URL` khi API không chạy cùng origin với giao diện.

## Sử dụng

### Vai trò

| Vai trò | Quyền |
|---|---|
| `admin` | Dashboard, quản lý user, nhập bài viết và giao cho chuyên gia, crawl và chạy pipeline |
| `chuyen_gia` (chuyên gia) | Gán nhãn các bài được giao, có gợi ý từ model (trừ khi bật chế độ ẩn - blind mode) |
| `reviewer` | Duyệt hoặc từ chối bài gán nhãn đã nộp |

Một user có thể có nhiều vai trò. User mới mặc định là `chuyen_gia`. Admin đổi vai trò trong trang quản lý user. User cũng có thể xin quyền admin từ giao diện, và một admin hiện có sẽ duyệt hoặc từ chối.

### Quy trình gán nhãn

1. Admin nhập bài viết (hoặc crawl) rồi giao cho một hoặc nhiều chuyên gia.
2. Chuyên gia mở bài, chấp nhận hoặc sửa các thực thể được gợi ý, lưu nháp và nộp bài.
3. Reviewer duyệt hoặc từ chối. Bài đã được duyệt thì không sửa được nữa.
4. Xuất dữ liệu đã gán nhãn (`scripts/export_labeled_data.py`, hoặc nút xuất JSON/CSV của từng bài) để train.

### Tổng quan API

Mọi endpoint, trừ `/api/health` và `/api/auth/login`, đều cần header `Authorization: Bearer <token>`.

| Đường dẫn | Mục đích | Quyền |
|---|---|---|
| `POST /api/auth/login`, `GET /api/auth/me` | Đăng nhập, xem user hiện tại | công khai / user |
| `POST /api/ner/analyze-text`, `/analyze-url` | Chạy NER ensemble | user |
| `/api/labeling/*` | Bài viết, giao việc, bài nộp, duyệt | user, kiểm tra theo vai trò |
| `/api/feedback/*` | Hàng đợi chỉnh sửa và xuất dữ liệu | user / admin |
| `/api/role-requests/*` | Xin và duyệt quyền | user / admin |
| `/api/users/*`, `/api/admin/*` | Quản lý user, thống kê | admin |
| `/api/crawl/*`, `/api/pipeline/*` | Tác vụ crawl và xử lý | admin |

Ví dụ:

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl -s -X POST localhost:8000/api/ner/analyze-text \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"text":"Bệnh nhân bị viêm phổi, sốt cao và ho có đờm."}'
```

`analyze-text` nhận tối đa 100.000 ký tự. `analyze-url` chỉ tải các địa chỉ http(s) công khai; địa chỉ nội bộ, loopback và link-local đều bị từ chối, kể cả khi bị redirect tới.

## Huấn luyện PhoBERT

1. `vinai/phobert-base` là model **gated** (có hạn chế truy cập) trên Hugging Face. Vào trang model, chấp nhận điều khoản, rồi đăng nhập một lần:
   ```bash
   huggingface-cli login
   ```
2. Dữ liệu train nằm ở `backend/data/training/{train,val,test}.json` (nhãn BIO, 17 nhãn) và không được commit vào git. Script `scripts/train_from_new_data.py` tạo lại bộ dữ liệu này từ các file JSON đã gán nhãn.
3. Train (chạy trong `backend/`):
   ```bash
   python scripts/train_phobert.py          # 5 epoch, lr 2e-5, batch 16
   python scripts/evaluate_model.py         # precision / recall / F1 (seqeval) trên test.json
   ```
   Model được lưu vào `models/phobert-medical/final_model`. Khởi động lại API để nạp model.

**GPU.** `requirements.txt` cài torch bản CPU, đủ để chạy API. Muốn train bằng GPU thì cài torch bản CUDA trong một virtualenv riêng. Card RTX dòng 50 (sm_120) cần CUDA 12.8 trở lên:

```bash
python -m venv .venv-train && source .venv-train/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cu128
grep -v '^torch==' requirements.txt | pip install -r /dev/stdin accelerate
```

## Kiểm thử

```bash
cd medical-ner/backend
pytest                                            # unit test, không cần DB hay mạng
python tests/smoke_api.py --compare tests/baseline.json   # end-to-end, cần API đang chạy và đã import dump

cd ../frontend
npm run lint && npm run build
```

Unit test bao gồm: các bộ trích xuất, việc gán nhãn cho subword trong trainer, extractor PhoBERT (chạy trên một model PhoBERT tí hon dựng ngay trong test nên không phải tải gì), mã hoá mật khẩu, token, và bộ chặn URL nội bộ.

## Triển khai

`medical-ner/deploy.sh` đồng bộ project lên server Linux qua SSH rồi chạy Docker Compose trên đó:

```bash
./deploy.sh ~/.ssh/key.pem ubuntu@IP_SERVER
```

- Lần deploy đầu tiên, script tự sinh một `SECRET_KEY` ngẫu nhiên vào `.env` trên server và giữ nguyên ở các lần sau.
- Virtualenv local, các file `.env` và `docker-compose.override.yml` không bao giờ bị upload.
- Nếu máy local có model đã train thì model được upload. Model trên server không bao giờ bị xoá.

## Cấu trúc thư mục

```
medical-ner/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app, đăng ký router
│   │   ├── config.py          # cấu hình đọc từ backend/.env
│   │   ├── auth.py            # JWT, bcrypt, kiểm tra vai trò
│   │   ├── routers/           # auth, ner, labeling, feedback, users, admin, crawler, pipeline, role_requests
│   │   ├── models/            # model SQLAlchemy
│   │   ├── ml/                # ensemble.py, trainer.py, extractors/{phobert,dictionary,rule_based}.py
│   │   ├── crawler/           # tìm link, crawl, adapter cho từng trang (suckhoedoisong, vinmec)
│   │   ├── pipeline/          # tách câu, chuẩn hoá, khử trùng
│   │   └── utils/             # url_guard (chặn SSRF), logging, metrics
│   ├── alembic/               # migration database
│   ├── data/                  # dicts/, domain/, listsite/, sql/ (đặt dump ở đây, không commit)
│   ├── models/                # PhoBERT đã train (không commit)
│   ├── scripts/               # CLI: import_dump.sh, seed_admin, crawl, train, evaluate, export
│   └── tests/                 # bộ test pytest + smoke_api.py
├── frontend/
│   └── src/                   # App.jsx, components/, contexts/AuthContext, services/api.js
├── docker-compose.yml
└── deploy.sh
```

## Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Báo `password authentication failed` dù PostgreSQL chạy trong Docker | Máy đã có một PostgreSQL khác chiếm port 5432. Đổi port của container bằng file `docker-compose.override.yml` (không commit) với `ports: !override ["5433:5432"]`, rồi dùng `localhost:5433` trong `DATABASE_URL`. |
| API trả lỗi 500 sau khi import dump | Dump đã bị nạp bằng `psql -f`. Tạo lại database rồi dùng `scripts/import_dump.sh`. |
| Báo `You are trying to access a gated repo` | Chấp nhận điều khoản của `vinai/phobert-base` trên Hugging Face rồi chạy `huggingface-cli login`. Cả việc train lẫn bước khử trùng của `/api/pipeline/process` đều cần bước này. |
| Báo `sm_120 is not compatible with the current PyTorch installation` | Cài torch từ index `cu128` (xem [Huấn luyện PhoBERT](#huấn-luyện-phobert)). |
| `docker compose` báo `Set SECRET_KEY` | Tạo `medical-ner/.env` chứa `SECRET_KEY=<chuỗi ngẫu nhiên từ 32 ký tự>`. |

## Hạn chế hiện tại

- Các trang NER, Crawl và Pipeline có trong frontend nhưng chưa được gán cho vai trò nào, nên hiện chỉ dùng được qua API.
- Khi nhiều bộ trích xuất cùng đồng ý, độ tin cậy là *trung bình* có trọng số. Vì vậy kết quả đồng thuận có thể có điểm thấp hơn khi chỉ một mình từ điển tìm ra (ví dụ 0.88 thay vì 1.0).
- Repo chưa kèm model đã train. Khi chưa có model, kết quả chỉ đến từ từ điển và luật.
- `npm run lint` còn 20 cảnh báo khuyến nghị từ React Compiler.

## Giấy phép

Dự án chưa có file giấy phép (license). Khi chưa có, mọi quyền thuộc về tác giả.
