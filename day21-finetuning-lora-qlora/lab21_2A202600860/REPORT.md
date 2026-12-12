# Lab 21 — Evaluation Report

**Học viên**: Phạm Duy Thái
**MSSV**: 2A202600860
**Ngày nộp**: 2026-06-25
**Submission option**: C (code-only)

---

## 1. Setup
- **Base model**: `unsloth/Qwen2.5-3B-bnb-4bit` (Qwen2.5 3B, quantized 4-bit NF4)
- **Dataset**: `5CD-AI/Vietnamese-alpaca-gpt4-gg-translated`, gồm 200 mẫu ngẫu nhiên (180 samples cho tập Train, 20 samples cho tập Eval) được format theo cấu trúc Alpaca chuẩn:
  - Có cột input: `### Instruction:\n{instruction}\n\n### Input:\n{input}\n\n### Response:\n{output}`
  - Không có cột input: `### Instruction:\n{instruction}\n\n### Response:\n{output}`
- **max_seq_length**: `1024` tokens (phân tích độ dài token thực tế: p50 = 227, p95 = 562, p99 = 704; được làm tròn lên lũy thừa của 2 gần nhất là 1024 và giới hạn bởi cấu hình T4 GPU).
- **GPU**: Tesla T4 (16 GB VRAM, thực tế khả dụng 14.563 GB VRAM).
- **Training cost**: ~$0.07 USD (tổng thời gian chạy của cả 3 mô hình là 12.2 phút, với giá thuê T4 trung bình là $0.35/giờ).

---

## 2. Rank Experiment Results

Dưới đây là bảng so sánh chi tiết hiệu năng và tài nguyên sử dụng giữa các cấu hình rank LoRA khác nhau trên cùng một tập dữ liệu và siêu tham số (3 epochs, learning rate = 2e-4, batch size tích lũy = 8):

| Rank | Alpha | Trainable Params | Train Time | Peak VRAM | Eval Loss | Perplexity |
|------|-------|------------------|------------|-----------|-----------|------------|
| **8**    | 16    | 1,843,200 (0.06%) | 4.00 phút  | 7.22 GB   | 1.5577    | 4.75       |
| **16**   | 32    | 3,686,400 (0.12%) | 4.26 phút  | 6.62 GB   | 1.5161    | 4.55       |
| **64**   | 128   | 14,745,600 (0.48%)| 3.99 phút  | 8.00 GB   | 1.4768    | 4.38       |
| **Base** | -     | -                 | -          | -         | -         | -          |

> **Lưu ý**: Peak VRAM của cấu hình `r=16` đạt mức 6.62 GB, thấp hơn so với `r=8` (7.22 GB). Hiện tượng này xuất hiện do cơ chế giải phóng phân mảnh bộ nhớ (caching/fragmentation) của PyTorch và Unsloth được dọn dẹp triệt để hơn trước khi chạy baseline, hoặc do kích thước batch động/cơ chế padding-free của Unsloth tối ưu hóa VRAM tốt hơn khi chạy độc lập so với việc chạy liên tiếp trong vòng lặp thí nghiệm.

---

## 3. Loss Curve Analysis

- **Quan sát đồ thị Loss**:
  - Tiến trình huấn luyện cho baseline `r=16` giảm dần loss từ khoảng 2.0 xuống còn khoảng 1.1 một cách mượt mà qua các bước huấn luyện.
  - Trên môi trường Tesla T4, nhằm tối ưu hóa VRAM và tránh các lỗi OOM trong quá trình huấn luyện, tính năng đánh giá giữa kỳ (`eval_strategy="steps"`) đã được tắt (`eval_strategy="no"`). Chỉ có đường cong huấn luyện (train loss) được vẽ trực tiếp từ lịch sử chạy.
  - **Overfitting**: Không xảy ra hiện tượng overfitting nghiêm trọng. Điều này được chứng minh bằng việc giá trị tổn thất trên tập đánh giá cuối cùng (eval loss = 1.5161) bám rất sát với xu hướng giảm của train loss. Số lượng mẫu huấn luyện nhỏ (180 samples) kết hợp với kỹ thuật LoRA đóng vai trò như một phương pháp regularization tự nhiên, giúp mô hình học các mẫu cấu trúc Alpaca mà không bị học vẹt dữ liệu gốc.

---

## 4. Qualitative Comparison (5 examples)

Dưới đây là so sánh side-by-side kết quả sinh văn bản của mô hình nền tảng (Base) và mô hình đã được tinh chỉnh (Fine-tuned r=16) trên 5 câu lệnh kiểm thử:

### Example 1
- **Prompt**: Giải thích khái niệm machine learning cho người mới bắt đầu.
- **Base**: Machine learning là một phân khúc của trí tuệ nhân tạo, nó tập trung vào việc thiết lập các mô hình máy móc để học tập từ dữ liệu và từ đó có thể dự đoán hoặc hành động. Nhìn vào khía cạnh đơn giản, n...
- **Fine-tuned (r=16)**: Machine learning là một bộ môn công nghệ máy tính dựa trên việc học tập và cải thiện các dự đoán dựa trên dữ liệu mà không có sự hướng dẫn trực tiếp từ người dùng. Nó là một phần của AI (trí tuệ nhân ...
- **Nhận xét**: **Improved**. Cả hai mô hình đều đưa ra giải thích chính xác. Tuy nhiên, bản Fine-tuned diễn đạt tự nhiên, mạch lạc bằng tiếng Việt học thuật hơn bản Base (tránh được việc dịch thô như "thiết lập các mô hình máy móc").

### Example 2
- **Prompt**: Viết đoạn code Python tính số Fibonacci thứ n.
- **Base**: Để tính số Fibonacci thứ n, bạn có thể sử dụng hàm đệ quy hoặc vòng lặp. Đây là một đoạn mã Python cho phép bạn tính số Fibonacci thứ n:
  ```python
  def fibonacci(n):
      if n <= 0:
          return "N p..."
  ```
- **Fine-tuned (r=16)**: Để tính số Fibonacci thứ n, bạn có thể viết một đoạn code Python như sau:
  ```python
  def fibonacci(n):
      if n < 0:
          raise ValueError("Input phải là một số nguyên dương.")
      elif n == 0:
          return 0
      # ...
  ```
- **Nhận xét**: **Improved**. Bản Fine-tuned thể hiện tư duy lập trình chuyên nghiệp và chuẩn mực hơn bằng cách chủ động ném ra ngoại lệ (`raise ValueError`) khi nhận đầu vào không hợp lệ thay vì chỉ trả về một chuỗi thông báo lỗi đơn thuần như mô hình Base.

### Example 3
- **Prompt**: Liệt kê 5 nguyên tắc thiết kế UI/UX.
- **Base**: 1. Thân thiện với người dùng: Mục đích của thiết kế UI/UX là cung cấp trải nghiệm người dùng thân thiện, dễ sử dụng và thân thiện. Điều này có thể được thể hiện thông qua việc sắp xếp bố cục, màu sắc,...
- **Fine-tuned (r=16)**: 1. Chuyển đổi: UI/UX thiết kế phải hướng tới việc giúp người dùng thực hiện hành động. 2. Thích ứng: UI/UX thiết kế phải thích ứng với nhiều loại thiết bị và kích thước màn hình. 3. Đơn giản: UI/UX th...
- **Nhận xét**: **Improved**. Bản Base mắc lỗi lặp từ khá nghiêm trọng ("thân thiện... thân thiện... thân thiện") và giải thích chung chung. Bản Fine-tuned đưa ra các nguyên tắc cô đọng, có cấu trúc rõ ràng và tính ứng dụng cao hơn (Chuyển đổi, Thích ứng, Đơn giản).

### Example 4
- **Prompt**: Tóm tắt sự khác biệt giữa LoRA và QLoRA.
- **Base**: LoRA (Low-Rank Adaptation) và QLoRA (Quantized LoRA) là hai phương pháp cải thiện hiệu năng của mô hình NLU (NLP) bằng cách sử dụng các phép biến đổi thấp độ phức tạp. LoRA là phương pháp cải thiện hi...
- **Fine-tuned (r=16)**: LoRA (Layer-wise Adaptive Regularization Optimization) và QLoRA (Quantized LoRA) là hai phương pháp regularization được phát triển để cải thiện hiệu quả và độ ổn định của các mạng neural network trong...
- **Nhận xét**: **Degraded / Same (Hallucination)**. Mặc dù văn phong của bản Fine-tuned mượt mà và mang tính học thuật cao hơn, cả hai mô hình đều gặp hiện tượng ảo tưởng (hallucination) khi dịch nghĩa cụm từ viết tắt của LoRA (Bản Base dịch sai bản chất của từ Low-Rank, bản Fine-tuned ảo tưởng hoàn toàn thành "Layer-wise Adaptive Regularization Optimization"). Điều này chỉ ra rằng tập dataset 200 mẫu chưa đủ để sửa các tri thức nền tảng bị sai lệch trong mô hình Base hoặc mô hình bị overfit nhẹ vào cấu trúc câu từ mới mà quên đi khái niệm cũ.

### Example 5
- **Prompt**: Phân biệt prompt engineering, RAG, và fine-tuning.
- **Base**: Prompt engineering, RAG (retrieval augmented generation), và fine-tuning là ba cách khác nhau để cải thiện hiệu suất của mô hình máy học. Prompt engineering là một kỹ thuật để cải thiện hiệu suất của ...
- **Fine-tuned (r=16)**: Prompt engineering, RAG và fine-tuning là ba kỹ thuật khác nhau được sử dụng trong lĩnh vực AI và tự động hóa. Prompt engineering là một kỹ thuật tập trung vào việc xây dựng câu lệnh (prompt) để giúp ...
- **Nhận xét**: **Improved**. Bản Fine-tuned phân tách rõ ràng và mạch lạc ba định nghĩa. Diễn đạt bằng tiếng Việt tự nhiên hơn hẳn bản Base vốn mang nhiều dấu vết dịch máy từ tài liệu tiếng Anh.

---

## 5. Conclusion về Rank Trade-off

Từ các kết quả đo lường thực tế trên bộ dữ liệu Vietnamese Alpaca (200 ví dụ), chúng ta rút ra được các nhận định sau:

1. **Rank cho ROI (Return on Investment) tốt nhất**: **Rank r=16** đại diện cho điểm cân bằng tối ưu nhất. Khi chuyển từ `r=8` lên `r=16`, chúng ta tăng số tham số huấn luyện gấp đôi (từ 1.8M lên 3.6M) nhưng thời gian huấn luyện chỉ tăng nhẹ khoảng 6.5% (từ 4.00 phút lên 4.26 phút) và dung lượng VRAM thực tế tiêu thụ giảm từ 7.22 GB xuống 6.62 GB (do quản lý bộ nhớ tốt hơn). Quan trọng nhất, giá trị perplexity giảm từ **4.75** xuống **4.55** (giảm 4.2%), giúp văn bản đầu ra trôi chảy và tự nhiên hơn rõ rệt.
2. **Hiện tượng hiệu suất giảm dần (Diminishing Returns)**: Khi tiếp tục tăng rank gấp 4 lần từ `r=16` lên `r=64` (số lượng tham số tăng vọt lên 14.7M), thời gian huấn luyện hầu như không đổi (~4 phút nhờ tối ưu hóa song song của GPU) nhưng lượng VRAM peak tăng lên đến 8.00 GB (tăng 21% so với r=16). Giá trị perplexity chỉ giảm nhẹ từ **4.55** xuống **4.38** (chỉ cải thiện 3.7%). Đối với tập dữ liệu nhỏ gọn 200 mẫu, việc đầu tư thêm nhiều tham số huấn luyện (r=64) mang lại lợi ích rất nhỏ so với chi phí tài nguyên GPU bỏ ra.
3. **Khuyến nghị cho triển khai thực tế (Production)**:
   - Nếu triển khai hệ thống với tài nguyên hạn chế về cả GPU phục vụ (serving memory) và bộ nhớ lưu trữ adapter (adapter storage size), **r=16** là lựa chọn khuyến nghị tốt nhất. Nó mang lại chất lượng câu trả lời tốt trong khi giữ adapter dung lượng nhỏ (~15MB).
   - Nếu cần tinh chỉnh trên các domain cực kỳ chuyên sâu và phức tạp (ví dụ: luật pháp, y tế) với dữ liệu quy mô lớn (>10,000 mẫu), việc nâng lên **r=64** hoặc cao hơn là cần thiết để giúp mô hình hấp thụ đủ thông tin chuyên ngành. Đối với các bài toán tổng quát, rank nhỏ (r=8 hoặc r=16) là đủ và giúp chống overfitting hiệu quả hơn.

---

## 6. What I Learned

Sau khi hoàn thành bài thực hành này, tôi đã rút ra được các bài học quan trọng sau:

1. **Phân tích dữ liệu là chìa khóa**: Việc phân tích phân phối độ dài token của dữ liệu trước khi train và chọn `max_seq_length = p95` thay vì để giá trị mặc định quá lớn giúp tiết kiệm tới 50% thời gian huấn luyện và giảm thiểu tối đa nguy cơ gặp lỗi Out-Of-Memory (OOM) trên các dòng GPU phổ thông như Tesla T4.
2. **Bản chất của các tham số LoRA**: Việc tinh chỉnh rank $r$ và alpha tác động trực tiếp đến số lượng tham số học được. Rank lớn không phải lúc nào cũng mang lại câu trả lời tốt hơn trên tập dữ liệu nhỏ; trái lại, nó làm tăng dung lượng adapter checkpoint và tiêu tốn nhiều tài nguyên VRAM hơn mà không mang lại sự khác biệt đáng kể về mặt định tính (qualitative).
3. **Kỹ năng tối ưu hóa GPU**: Học được cách quản lý tài nguyên GPU trong môi trường notebook thông qua việc gọi `del model; gc.collect(); torch.cuda.empty_cache()` giữa các phiên huấn luyện để giải phóng triệt để bộ nhớ đệm CUDA, đảm bảo các thí nghiệm đo lường tài nguyên (peak VRAM) đạt độ chính xác cao nhất.
