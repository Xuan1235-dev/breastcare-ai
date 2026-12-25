# BreastCare AI • Hướng dẫn đọc mã nguồn và thuyết trình

Các đường dẫn tính từ thư mục gốc dự án. Mục 8 hướng dẫn khởi động và khôi phục các tệp cũ.

## 1. Nắm hệ thống từ một lần bấm nút

Khi bạn chọn **Mẫu lành tính** rồi bấm **Phân tích mẫu**, trình duyệt đã có 30 số mô tả đặc trưng nhân tế bào. Backend đưa 30 số vào bộ phân loại SVM đã huấn luyện. Khi bạn tiếp tục chọn **Hỏi trợ lý về ca này**, hệ thống dùng mã bản ghi vừa tạo để tìm lại dữ liệu và giải thích kết quả. Đây là hai yêu cầu riêng. Ollama mất kết nối thì phần dự đoán bằng SVM vẫn có thể chạy.

```mermaid
flowchart TD
  CSV["data/breast_cancer.csv"] --> Train["ml/train.py"]
  Train --> Model["best_model.joblib và metadata.json"]
  Train --> Reports["results/*.csv"]
  Browser["React trong trình duyệt"] -->|"/api trên Vercel"| Server["FastAPI trên Render"]
  CSV --> Server
  Server -->|Dự đoán| Model
  Server -->|So sánh| Reports
  Server -->|Đọc và lưu theo phiên| DB["SQLite hoặc PostgreSQL"]
  Server -->|Hỏi về ca đã lưu| Agent["breastcare_agent/api.py"]
  Agent --> Retrieval["Tra cứu corpus.json"]
  Agent -->|Khi bật hỏi đáp| Gateway["Cloudflare và ollama_gateway.py"]
  Gateway --> Ollama["Ollama trên laptop"]
```

Sơ đồ mô tả cách bản web công khai được thiết kế để hoạt động. Khi chạy cả backend và Ollama trên cùng máy, backend có thể gọi Ollama trực tiếp. Trạng thái kết nối thực tế phụ thuộc cấu hình từng lần chạy.

### Sáu chức năng nhìn từ giao diện

| Chức năng | File giao diện | Backend và dữ liệu được sử dụng |
|---|---|---|
| Tổng quan hệ thống | `frontend/Analytics.jsx` → `Overview` | `/api/info` trả thông số mô hình và kết quả test. `/api/dataset` trả thống kê toàn bộ WDBC. Biểu đồ phân bố nhãn không đếm các lượt người dùng dự đoán. |
| Dự đoán cá nhân | `frontend/src.jsx` → `predictSingle` | `POST /api/predict` nhận một mảng 30 số và trả kết quả kèm mã lịch sử. |
| Dự đoán hàng loạt | `frontend/src.jsx` → `chooseBatchFile`, `predictBatch`, `exportBatch` | Trình duyệt đọc CSV, gửi từ 1 đến 100 hàng tới `POST /api/predict-batch`, nhận kết quả từng hàng và tổng theo lớp. Người dùng có thể tải CSV về máy. |
| Lịch sử phiên | `frontend/src.jsx` → `refreshHistory`, `clearHistory` | `GET /api/history` lấy tối đa 50 lượt gần nhất theo yêu cầu của giao diện. `DELETE /api/history` xóa lịch sử của phiên hiện tại. |
| So sánh mô hình | `frontend/Analytics.jsx` → `Comparison`, `Matrix`, `Bar` | `GET /api/model-comparison` đọc hai CSV đã tính sẵn. Chọn tên mô hình chỉ đổi ma trận hiển thị. Bộ dự đoán vẫn là SVM RBF. |
| Khám phá dữ liệu | `frontend/Analytics.jsx` → `Distribution` | `GET /api/feature-distribution?feature=mean%20radius` chia miền giá trị thành 14 khoảng chung cho hai lớp, đếm số mẫu theo nhãn gốc và tính trung bình, trung vị. |

Trợ lý AI là bảng mở bên cạnh các chức năng chính. Giao diện hiện tại đã bỏ gửi kết quả qua email và Telegram. Khi dự đoán, trình duyệt vẫn gửi dữ liệu đến backend và backend vẫn lưu lịch sử.

## 2. Dữ liệu và huấn luyện

### Các file đầu vào và đầu ra

| File | Dùng để làm gì và hoạt động ra sao |
|---|---|
| `data/breast_cancer.csv` | Nguồn chính của project. Có 569 mẫu, 30 đặc trưng số và cột nhãn `malignant`. Trong file này, 0 là lành tính, 1 là ác tính. Có 357 mẫu lành và 212 mẫu ác. |
| `data/breastcare_template.csv` | File mẫu có tiêu đề 30 cột và một hàng minh họa. Nút tải mẫu trên web tự tạo CSV từ danh sách đặc trưng hiện hành, nên file tải xuống có thể chỉ có tiêu đề. |
| `data/train.csv` | 398 mẫu dùng để học và dò siêu tham số. Luồng `backend/agent.py` cũng dùng file này để tính giá trị tham chiếu. |
| `data/validation.csv` | 85 mẫu dùng chọn mô hình và ngưỡng. |
| `data/test.csv` | 86 mẫu đánh giá sau khi đã chốt mô hình và ngưỡng. Các bài kiểm thử dùng file này để đối chiếu kết quả. |
| `data/history.db` | SQLite mặc định khi không cấu hình `DATABASE_URL`. Chứa lịch sử dự đoán của ứng dụng chạy với cơ sở dữ liệu này. Không phải dữ liệu huấn luyện. Git bỏ qua file này. |
| `ml/__init__.py` | Đánh dấu thư mục mã học máy là package Python. |
| `ml/train.py` | Chương trình huấn luyện, chia dữ liệu, chọn mô hình, chọn ngưỡng, lưu mô hình và sinh báo cáo. Chạy lại sẽ ghi lại nhiều file trong data, models và results. |
| `models/best_model.joblib` | Pipeline được lưu sau huấn luyện. Bản này chứa bước chuẩn hóa và bộ phân loại SVM RBF. FastAPI nạp bằng joblib khi khởi động. |
| `models/metadata.json` | Tên mô hình, thứ tự 30 cột, lớp dương, ngưỡng, tham số tốt nhất, thông tin chia tập, chỉ số, phiên bản và quy tắc lựa chọn. Phải đi cùng đúng file joblib. |

### Cách đọc ml/train.py theo đúng thứ tự

1. **Đọc và kiểm tra.** Mã gọi `load_breast_cancer()` để lấy danh sách tên đặc trưng chuẩn. Dữ liệu thực tế được đọc từ CSV trong project. Mã kiểm tra tên cột, giá trị hữu hạn, nhãn và hàng đặc trưng trùng nhau.
2. **Chia dữ liệu.** Hai lần gọi `train_test_split` có phân tầng theo nhãn, với seed 42. Lần đầu tách 30% để chia tiếp thành validation và test. Ba file CSV chia tập là đầu ra của bước này.
3. **Học trên train.** Logistic Regression, SVM RBF và k-NN dùng StandardScaler trong pipeline. Random Forest dùng trực tiếp các đặc trưng. GridSearchCV dùng 5 phần phân tầng trên train để tìm cấu hình theo Recall. Mỗi lần chuẩn hóa chỉ học thông số từ phần dùng để huấn luyện trong lượt đó.
4. **Chọn thuật toán trên validation.** So sánh bốn mô hình cùng ngưỡng 0,50. Ưu tiên Recall rồi lần lượt ROC AUC, Precision và Recall kiểm định chéo khi có hòa. SVM RBF nhận đúng 30/32 mẫu ác tính, ba mô hình còn lại nhận đúng 29/32. Tham số SVM đã chọn là C = 10 và gamma = scale.
5. **Chọn ngưỡng.** Thử 0,20 đến 0,50, bước 0,05. Giữ các ngưỡng có Precision ít nhất 0,85 rồi ưu tiên Recall, Precision và ngưỡng cao hơn khi hòa. Báo cáo hiện có cho thấy các ngưỡng từ 0,30 đến 0,50 cùng Recall 93,75% và Precision 100%, nên chọn 0,50.
6. **Đánh giá test và xuất kết quả.** Cố định lựa chọn trước khi xem test. Việc Logistic Regression có Recall test cao hơn không làm thay đổi mô hình đã chọn. Nếu dùng test để chọn lại thì test đã tham gia vào quá trình lựa chọn.

### Đọc một kết quả cụ thể

Trên 86 mẫu test, bảng của SVM RBF có số liệu sau.

| Nhãn thực tế | Dự đoán lành | Dự đoán ác |
|---|---:|---:|
| Lành tính | 53 đúng (TN) | 1 nhầm (FP) |
| Ác tính | 2 bỏ sót (FN) | 30 đúng (TP) |

- Accuracy = (53 + 30) / 86 = **96,51%**. Đây là tỷ lệ đúng trên toàn tập test.
- Recall = 30 / (30 + 2) = **93,75%**. Mẫu số là số mẫu thực sự ác tính.
- Precision = 30 / (30 + 1) = **96,77%**. Mẫu số là số mẫu được dự đoán ác tính.
- F1 = 2 × 30 / (2 × 30 + 1 + 2) = **95,24%**.
- Specificity = 53 / 54 = **98,15%**. ROC AUC đánh giá khả năng xếp hạng phân biệt hai lớp qua nhiều ngưỡng.

Nếu một mẫu có điểm do mô hình xuất ra là 66,6%, con số ấy được so với ngưỡng 50% để gán nhãn. Không thể dùng Accuracy 96,51% làm mức tin cậy cho riêng mẫu đó. Website phục vụ học tập, không dùng để kết luận chẩn đoán.

## 3. Frontend • phần chạy trên trình duyệt

| File | Vai trò và cơ chế |
|---|---|
| `frontend/index.html` | Trang HTML ban đầu chứa phần tử có id root và lệnh nạp src.jsx. |
| `frontend/src.jsx` | Điểm vào React. Thành phần App giữ trạng thái tab, dữ liệu, biểu mẫu, kết quả, lịch sử, lỗi và kết nối. Điều phối 6 mục và mở trợ lý. |
| `frontend/Analytics.jsx` | Dựng tổng quan, so sánh và khám phá dữ liệu. Xếp hạng lại theo chỉ số đã chọn, đổi ma trận theo mô hình, hủy yêu cầu cũ khi đổi đặc trưng. |
| `frontend/AgentPanel.jsx` | Bảng hỏi đáp. Xác định lượt và dòng cần phân tích, kiểm tra trạng thái, yêu cầu đồng ý, cho phép hỏi hoặc xem báo cáo, hiển thị nguồn, giới hạn và độ nhạy. |
| `frontend/style.css` | Bố cục chung, menu, thẻ kết quả, thanh trượt, bảng và giao diện màn hình nhỏ. |
| `frontend/readability.css` | Điều chỉnh cỡ chữ, màu chữ, khoảng cách, trạng thái bàn phím và độ dễ đọc. Một số quy tắc có !important nên cần kiểm tra khi chỉnh style.css. |
| `frontend/analytics.css` | Biểu đồ vòng, thanh chia tập, biểu đồ cột, ma trận, bảng xếp hạng và bố cục đáp ứng cho ba mục phân tích. |
| `frontend/agent-panel.css` | Định dạng cửa sổ trợ lý hiện tại, khung tin nhắn, nguồn và bảng độ nhạy. AgentPanel.jsx nhập file này. |
| `frontend/package.json` | Khai báo React, Vite, lucide-react và các gói JavaScript. Định nghĩa các lệnh npm run dev, build và preview. |
| `frontend/package-lock.json` | Chốt phiên bản cụ thể của thư viện để npm cài đặt nhất quán. |
| `frontend/vercel.json` | Vercel chuyển /api/* đến backend Render và trả index.html cho đường dẫn giao diện. |

### Theo dấu một yêu cầu trong src.jsx

- `getSessionId()` đọc hoặc tạo UUID trong localStorage. `api()` đính kèm mã này trong header `X-Session-ID`. Đó là mã phân biệt phiên trình duyệt, không phải tài khoản đăng nhập.
- Khi mở trang, `connect()` kiểm tra trạng thái API rồi tải thông tin mô hình và thống kê WDBC. Khi tải ban đầu bị lỗi, giao diện thử lại sau 5 giây trong khoảng 2 phút. Lỗi đọc lịch sử được xử lý riêng.
- `loadExample()` lấy mẫu có sẵn. `loadRandomSample()` lấy một hàng từ bộ dữ liệu. `updateValue()` cập nhật giá trị người dùng nhập.
- `parseCsvLine()` và `parseCsv()` tách cột, nhận diện dấu phẩy hoặc dấu chấm phẩy, đọc tiêu đề và sắp xếp đặc trưng. Dữ liệu gửi tới API là các mảng số JSON.
- `predictSingle()` và `predictBatch()` gửi dữ liệu. `PredictionResult` và `ResultBadge` hiển thị phản hồi. `downloadTemplate()`, `exportBatch()` và `downloadCsv()` tạo file tải về trên trình duyệt.
- `navigate()` chuyển mục. `openAgent()` chuyển mã lịch sử và vị trí mẫu sang bảng trợ lý. `createRoot(...).render(<App />)` đưa ứng dụng vào trang HTML.

## 4. Backend • phần xử lý yêu cầu

| File | Vai trò và cơ chế |
|---|---|
| `backend/__init__.py` | Đánh dấu package backend để Python có thể nhập backend.main. |
| `backend/main.py` | Khởi tạo FastAPI, đọc cấu hình, nạp model và dữ liệu, tạo kết nối SQLAlchemy, khai báo API, kiểm tra đầu vào và lưu lịch sử. Cuối file gọi hàm install của breastcare_agent.api để gắn thêm các API trợ lý. |
| `backend/agent.py` | Định nghĩa CaseAgent và KnowledgeBase cho đường dẫn /api/agent/analyze. Dùng trung vị tập train, phân tích từng biến, nhóm đặc trưng, tương quan và tra cứu nguồn. |
| `backend/knowledge/seed.json` | Kho tham khảo nhỏ gồm 2 mục cho KnowledgeBase trong backend/agent.py. Kho dùng cho hộp chat hiện tại nằm ở breastcare_agent/corpus.json. |

### Các bước của backend/main.py

1. Lúc khởi động, đọc .env, nạp mô hình, metadata và dữ liệu WDBC. Kiểm tra thứ tự tên đặc trưng, nhãn lớp và ngưỡng có khớp không.
2. Khi nhận dự đoán, Pydantic đọc cấu trúc JSON. `require_session_id()` xác nhận mã phiên có dạng UUID. `validate_rows()` kiểm tra mỗi hàng đủ 30 số hữu hạn. Các kiểm tra này chưa đảm bảo một bộ số tùy ý có ý nghĩa trong thực tế.
3. `infer()` dựng DataFrame theo thứ tự cột trong metadata. Pipeline đã lưu chuẩn hóa dữ liệu rồi chạy `predict_proba()`. Mã lấy cột xác suất lớp 1 và dùng điều kiện `p >= threshold` để gán nhãn.
4. `save_history()` ghi vào bảng `prediction_history`. Mỗi lượt có mã riêng, mã phiên, thời gian, chế độ, mô hình, ngưỡng, số lượng từng lớp, dữ liệu đầu vào và kết quả dạng JSON. Dự đoán nhiều hàng được lưu chung một lượt.
5. `get_owned_record()` tìm theo cả mã lượt và mã phiên trước khi trợ lý đọc dữ liệu. `record_to_dict()` chuyển bản ghi sang dữ liệu trả về cho giao diện.

### Tra cứu nhanh các đường dẫn

| Phương thức và đường dẫn | Tác dụng |
|---|---|
| GET /api/health | Kiểm tra backend, dữ liệu, mô hình và kết nối cơ sở dữ liệu. Xem tình trạng Ollama ở API trợ lý. |
| GET /api/info | Trả tên mô hình, 30 đặc trưng, ngưỡng, siêu tham số và kết quả trên các tập. |
| GET /api/dataset | Tính số mẫu theo lớp, giá trị thiếu và min, max, trung bình, độ lệch chuẩn cho từng cột. |
| GET /api/model-comparison | Đọc báo cáo bốn mô hình, kiểm tra số mẫu và miền giá trị các chỉ số. |
| GET /api/feature-distribution | Nhận tên đặc trưng, trả ranh giới khoảng, số lượng và thống kê theo lớp. |
| GET /api/examples | Chọn hàng đầu tiên của mỗi nhãn trong CSV. |
| GET /api/random-sample | Chọn ngẫu nhiên một hàng. Hỗ trợ loại một mã hàng qua exclude_id. |
| GET /api/random-batch | Lấy từ 1 đến 100 hàng không lặp trong một lượt. API vẫn còn dù giao diện hiện không có nút tạo lô ngẫu nhiên. |
| POST /api/predict | Nhận trường values và dự đoán một mẫu. |
| POST /api/predict-batch | Nhận trường rows và dự đoán nhiều mẫu. |
| GET và DELETE /api/history | Đọc hoặc xóa lịch sử theo phiên. |
| GET /api/agent/status | Trả trạng thái bật trợ lý, số đoạn tài liệu, khả năng kết nối Ollama và khả năng tạo báo cáo. |
| POST /api/agent/chat | Đường dẫn AgentPanel đang dùng. Nhận history_id, sample_index, question, consent và report_only. |
| POST /api/agent/analyze | Đường phân tích khác dùng CaseAgent, row_index và conversation. Cấu trúc trả về khác /chat. |
| GET /charts/… | Backend phục vụ file tĩnh trong results. Các biểu đồ mới của Analytics.jsx được dựng từ số liệu JSON. |

## 5. Trợ lý AI • từ câu hỏi đến phần giải thích

| File | Vai trò và cơ chế |
|---|---|
| `breastcare_agent/__init__.py` | Khai báo package tích hợp trợ lý. |
| `breastcare_agent/api.py` | Gắn /status và /chat vào FastAPI. Kiểm tra quyền đọc ca theo phiên, sự đồng ý, chỉ số hàng, giới hạn yêu cầu, tính độ nhạy, lấy tài liệu, tạo câu trả lời và kiểm tra trích dẫn. |
| `breastcare_agent/ingest.py` | Chuẩn bị kho tài liệu. Tùy chọn --nci lấy trang NCI và UCI, --manifest đọc danh sách PDF cục bộ. Chia văn bản thành đoạn, gắn nguồn và phiên bản, cập nhật corpus.json. |
| `breastcare_agent/corpus.json` | Kho hiện có 359 đoạn văn kèm mã nguồn trích dẫn, tiêu đề, nội dung và phiên bản. Đây là số đoạn, không phải 359 cuốn tài liệu. |
| `breastcare_agent/retrieval.py` | Dùng TF-IDF trên cụm 3–5 ký tự, bổ sung một số từ khóa tiếng Anh tương ứng với câu hỏi tiếng Việt, xếp hạng độ tương đồng và lọc các đoạn liên quan. |
| `breastcare_agent/ollama_local.py` | Đọc cấu hình địa chỉ và tên mô hình, kiểm tra danh sách model qua /api/tags và gửi thông điệp tới /api/chat của Ollama. Hỗ trợ địa chỉ máy cục bộ hoặc tunnel HTTPS được mã cho phép. |
| `ollama_gateway.py` | Tiến trình riêng trên laptop. Lắng nghe 127.0.0.1 cổng 8787, kiểm tra X-Agent-Key, giới hạn đường dẫn và tên model, chuyển yêu cầu tới Ollama cổng 11434. Có trên máy nhưng hiện chưa được Git theo dõi. |
| `Modelfile` | Công thức tạo mô hình tùy chỉnh từ qwen3:4b-instruct với chỉ dẫn hệ thống và num_ctx 8192. |
| `Modelfile.instruct` | Công thức khác cùng mô hình nền với num_ctx 4096. Gateway cũng đặt num_ctx 4096 khi chuyển yêu cầu. Hai file công thức không chứa trọng số mô hình. |
| `pdf_manifest.example.json` | Mẫu khai báo đường dẫn PDF, tiêu đề, nguồn và phiên bản để ingest.py đọc. Cần thay nội dung minh họa bằng thông tin tài liệu thực khi nhập. |

### Tại sao đã có kết quả SVM mà vẫn có thể thấy trợ lý ngoại tuyến?

Ứng dụng dùng hai mô hình cho hai công việc khác nhau. SVM chạy trong tiến trình Python để phân loại. Ollama chạy một mô hình ngôn ngữ để diễn đạt phần giải thích. Khi backend chạy trên Render và Ollama chạy ở laptop, cần có đường kết nối từ Render qua tunnel tới gateway. Địa chỉ 127.0.0.1 trên Render chỉ chính máy chạy dịch vụ Render.

**Ví dụ khi hỏi về hàng thứ ba trong một lô**

1. AgentPanel gửi mã lịch sử và sample_index bằng 2 vì chỉ số bắt đầu từ 0.
2. Backend tìm đúng lô của phiên, lấy hàng thứ ba và kết quả đã lưu.
3. Hàm `explain()` tạo 31 hàng gồm một hàng gốc và 30 biến thể. Mỗi biến thể thay đúng một đặc trưng bằng trung vị của nhóm lành tính trong bộ WDBC tham chiếu. Hệ thống chạy lại bộ phân loại, so sánh điểm ban đầu với điểm mới rồi sắp xếp theo độ lớn của chênh lệch. Đây là phép đo độ nhạy, không chứng minh nguyên nhân.
4. Retriever tìm các đoạn liên quan đến câu hỏi và định nghĩa WDBC. Việc lấy thêm văn bản trước khi sinh câu trả lời gọi là RAG.
5. Khi hỏi đáp khả dụng, backend gửi ngữ cảnh và trích đoạn tới Ollama, sau đó kiểm tra mã trích dẫn trong phản hồi. Kiểm tra mã chỉ giúp đối chiếu nguồn đã truy xuất, không bảo đảm mọi phát biểu đều đúng.
6. Khi không kết nối được Ollama mà vẫn có kho tài liệu và Agent được bật, người dùng có thể yêu cầu báo cáo định lượng. Với report_only bằng true, backend trả số liệu và nguồn mà không gọi mô hình ngôn ngữ.

**Điểm dễ nhầm khi đọc mã.** Luồng /chat dùng trung vị nhóm lành của toàn bộ bộ dữ liệu tham chiếu. Luồng /analyze dùng trung vị toàn tập train. Hai cách có thể cho số liệu độ nhạy khác nhau. Không dùng kết quả giải thích của /chat để khẳng định rằng phép giải thích chỉ dựa trên train.

## 6. Đọc từng file trong results

| File | Cách dùng |
|---|---|
| `results/validation_comparison.csv` | So sánh bốn thuật toán trên validation tại ngưỡng 0,50. Đây là bảng cần mở khi giải thích vì sao chọn SVM. |
| `results/model_comparison.csv` | So sánh bốn thuật toán trên test tại ngưỡng 0,50. Cột CV_Recall vẫn ghi điểm kiểm định chéo trên train. |
| `results/threshold_comparison.csv` | Recall và Precision tại bảy ngưỡng thử trên validation cho mô hình đã chọn. |
| `results/split_metrics.csv` | Các chỉ số của riêng mô hình đã chọn trên train, validation và test tại ngưỡng đã chốt. |
| `results/split_summary.json` | Tóm tắt cách chia, tên mô hình được chọn, ngưỡng và các kết quả đánh giá. |
| `results/baseline_audit.json` | Bản đối chiếu ma trận nhầm lẫn cùng giá trị xác suất nhỏ nhất và lớn nhất của từng tập. File này có sẵn, không thấy train.py hiện tại ghi lại nó. |
| `results/train_predictions.csv` | Chi tiết từng mẫu huấn luyện, gồm hàng nguồn, đặc trưng, nhãn thật, nhãn dự đoán, xác suất và cờ đúng/sai. |
| `results/validation_predictions.csv` | Chi tiết tương tự cho 85 mẫu xác thực. |
| `results/test_predictions.csv` | Chi tiết tương tự cho 86 mẫu kiểm thử. Có thể đếm cột correct để đối chiếu Accuracy. |
| `results/train_errors.csv` | Chỉ các hàng dự đoán sai trên train. |
| `results/validation_errors.csv` | Chỉ các hàng sai trên validation. |
| `results/test_errors.csv` | Ba hàng sai trên test, gồm 2 FN và 1 FP. Có thể mở để minh họa giới hạn mô hình. |
| `results/confusion_matrix.png` | Ảnh ma trận nhầm lẫn trên test của mô hình đã chọn. |
| `results/roc_curve.png` | Đồ thị ROC của các mô hình trên test. |
| `results/model_comparison.png` | Biểu đồ so sánh Recall lớp ác tính trên test tại ngưỡng 0,50. |
| `results/feature_importance.png` | 12 đặc trưng được xếp cao theo phép đo độ quan trọng. Với SVM RBF, mã hoán vị từng cột trên validation rồi đo thay đổi Recall. Khác với phép thay trung vị cho một mẫu trong trợ lý. |

## 7. Cấu hình, tài liệu và kiểm thử

| File | Dùng khi nào |
|---|---|
| `.env` | Cấu hình riêng trên máy cho cơ sở dữ liệu, tên model, địa chỉ Ollama, khóa gateway và các tùy chọn. Không đưa giá trị bí mật vào Git hoặc slide. Render có môi trường cấu hình riêng. |
| `.env.example` | Mẫu biến cấu hình. Hiện còn biến OpenAI cũ và chưa liệt kê đủ biến Ollama. Đối chiếu với mã đang chạy. |
| `.gitignore` | Quy định các đường dẫn Git bỏ qua như .env, môi trường ảo, history.db, node_modules và dist. Không tự loại các file đã được Git theo dõi. |
| `requirements.txt` | Gói Python cho môi trường phát triển, API, học máy và vẽ đồ thị bằng Matplotlib. |
| `requirements-deploy.txt` | Gói dùng khi triển khai API, gồm trình điều khiển PostgreSQL psycopg. Không kèm Matplotlib vì web dùng model đã lưu. |
| `requirements-dev.txt` | Cài thêm httpx trên nền requirements.txt để chạy kiểm thử API. |
| `requirements-agent.txt` | Có BeautifulSoup và pypdf cho nhập tài liệu, đồng thời còn thư viện OpenAI từ cách tích hợp trước. |
| `README.md` | Hướng dẫn chung, chạy ứng dụng và triển khai. Khi có khác biệt, đối chiếu mã nguồn của phiên bản đang dùng. |
| `tests/test_predictions.py` | Kiểm tra chia tập, kết quả đã lưu với dự đoán thực, dữ liệu sai, phân tách phiên, báo cáo mô hình và phân bố đặc trưng. Dùng cơ sở dữ liệu tạm khi chạy test. |
| `tests/test_agent.py` | Kiểm thử CaseAgent trong backend/agent.py, gồm độ nhạy, truy xuất, đầu vào ngoài phạm vi và trường hợp dịch vụ AI lỗi. |
| `test_breastcare_agent.py` | Bộ kiểm thử ở thư mục gốc cho gói breastcare_agent. Một số bài giả lập OpenAI từ phiên bản cũ nên cần đối chiếu trước khi dùng để đánh giá Ollama. |

## 8. Khởi động và khôi phục

| Tệp | Vai trò |
|---|---|
| `KHOI_DONG_AI.bat` | Khởi động trình quản lý. Chạy online khi đã cấu hình Render, nếu chưa thì chạy cục bộ. |
| `CAU_HINH_RENDER.bat` | Xác minh dịch vụ và lưu khóa API được Windows mã hóa trong `.env.render`. |
| `DEMO_LOCAL.bat` | Chạy FastAPI và Vite trên máy, sử dụng Ollama cục bộ. |
| `launch_ai.py` | Theo dõi dịch vụ, quản lý Cloudflare Tunnel và cập nhật URL trên Render khi chạy online. |
| `start_assistant.py` | Cung cấp các hàm kiểm tra Ollama, chạy gateway và quản lý khóa đường hầm. |
| `tests/test_launcher.py` | Kiểm thử khởi động, lỗi DNS và cập nhật Render bằng mô phỏng. |

Bản lưu cục bộ `.backup/BreastCare_20261226.zip` chứa các bộ cài cũ, bản sao giao diện, mô hình trước khi huấn luyện lại, mã cập nhật và dữ liệu kiểm thử tạm. Khi cần đối chiếu, giải nén ra một thư mục riêng rồi chọn đúng tệp cần khôi phục. Git bỏ qua bản lưu này.

### Thư mục do công cụ tạo

| Đường dẫn | Nội dung |
|---|---|
| `.venv/`, `.venv-retrain/` | Hai môi trường Python tách biệt, gồm trình thông dịch và các gói đã cài. Tên môi trường thứ hai gợi ý mục đích huấn luyện lại. |
| `frontend/node_modules/` | Thư viện JavaScript do npm cài. Quản lý qua package.json và package-lock.json. |
| `frontend/dist/index.html` | HTML đầu ra của Vite. Thư mục dist có thể là bản build cũ, nên chỉnh frontend/index.html và mã nguồn. |
| `frontend/dist/assets/index-BGXqD-66.js` | Gói JavaScript đã biên dịch đang có trên máy. Tên có thể thay đổi sau mỗi lần build. |
| `frontend/dist/assets/index-Bo1S3jGW.css` | CSS đã gộp và nén của bản build cục bộ. |
| `__pycache__/` trong các thư mục Python | File .pyc do Python tạo để tái sử dụng mã đã biên dịch. |
| `.git/` | Dữ liệu quản lý phiên bản, nhánh và lịch sử commit. |

## 9. Nên mở file nào khi cần sửa hoặc thuyết trình?

| Tình huống | Thứ tự đọc |
|---|---|
| Thầy hỏi chương trình học thế nào | ml/train.py → results/validation_comparison.csv → results/threshold_comparison.csv → models/metadata.json |
| Thầy hỏi mô hình sai bao nhiêu | results/split_metrics.csv → results/test_errors.csv → results/confusion_matrix.png |
| Muốn sửa menu, ô nhập hoặc nút dự đoán | frontend/src.jsx → frontend/style.css → frontend/readability.css |
| Muốn sửa biểu đồ | frontend/Analytics.jsx → frontend/analytics.css → hai API thống kê trong backend/main.py |
| Dự đoán chạy nhưng trợ lý không trả lời | /api/agent/status → breastcare_agent/api.py → breastcare_agent/ollama_local.py → ollama_gateway.py nếu dùng tunnel |
| Web báo không kết nối backend | frontend/src.jsx → frontend/vercel.json → /api/health → cấu hình Render |
| Cần phân biệt kết quả hiển thị và dữ liệu lưu | frontend/src.jsx → backend/main.py → PredictionHistory → cơ sở dữ liệu theo DATABASE_URL |

**Câu trình bày ngắn:** Em dùng 569 mẫu WDBC để huấn luyện và so sánh bốn thuật toán. Em chọn SVM RBF dựa trên Recall của tập xác thực, sau đó đánh giá trên tập kiểm thử độc lập. React thu thập 30 đặc trưng, FastAPI dùng pipeline đã lưu để dự đoán và lưu kết quả theo phiên. Phần trợ lý sử dụng số liệu độ nhạy và các đoạn tài liệu được truy xuất để hỗ trợ giải thích kết quả.
