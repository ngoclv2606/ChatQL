# TÀI LIỆU KẾT NỐI API CHATBOT (1 API DUY NHẤT)

Dưới đây là thông tin duy nhất bên Backend (PHP/Laravel) cần để kết nối với Chatbot.

### 1. Thông tin chung
- **Địa chỉ (URL):** `POST http://<IP-CỦA-BẠN>:8000/chat`
- **Kiểu dữ liệu (Header):** `Content-Type: application/json`

### 2. Cấu trúc dữ liệu gửi đi (Request Body)
Gửi một mã JSON với các trường sau:

```json
{
  "message": "Câu hỏi của người dùng",
  "session_id": "Mã_phiên_chat_để_nhớ_ngữ_cảnh",
  "model": "Tên_AI_muốn_dùng"
}
```

**Trong đó:**
- `message`: Nội dung câu hỏi (Bắt buộc).
- `session_id`: (Tùy chọn) Truyền ID để AI nhớ nội dung đã nói trước đó.
- **model** (string, optional): Tên model hoặc nhà cung cấp (`Vertex`, `gemini-2.0-flash`, `gemini-1.5-flash`, `Groq`, `HuggingFace`).
- `api_key`: (Tùy chọn) Truyền Token của bạn vào đây để ghi đè Token mặc định của hệ thống.

### 3. Cấu trúc dữ liệu nhận về (Response Body)
Hệ thống sẽ trả về kết quả như sau:

```json
{
  "reply": "Câu trả lời từ AI...",
  "model": "Tên_model_thực_tế_đã_trả_lời",
  "provider": "Tên_nhà_cung_cấp"
}
```

---
**Lưu ý cho lập trình viên:**
- Hệ thống đã tích hợp sẵn **Fallback**. Nếu bạn yêu cầu một model mà nó bị lỗi (hết lượt), hệ thống sẽ tự động chuyển sang model dự phòng khác để đảm bảo luôn có câu trả lời.
- Không cần API Key ở Header (Đã được đơn giản hóa theo yêu cầu).

### 4. Ví dụ kết nối từ Frontend (Javascript)
Bên phía Web của bạn có thể dùng đoạn mã này để gửi Token động:

```javascript
async function chatWithAI(userPrompt, userToken) {
    const response = await fetch("http://<IP-CỦA-BẠN>:8000/chat", {
        method: "POST",
        headers: { 
            "Content-Type": "application/json",
            "Authorization": `Bearer ${userToken}` // Gửi Token qua Header sẽ bảo mật hơn
        },
        body: JSON.stringify({
            message: userPrompt,
            model: "gemini-2.0-flash" // Hoặc lấy từ dropdown
        })
    });
    const result = await response.json();
    console.log("AI trả lời:", result.reply);
}
```
