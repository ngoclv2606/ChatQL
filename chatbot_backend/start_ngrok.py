from pyngrok import ngrok
import time

try:
    # Mở tunnel HTTP tại cổng 8000
    public_url = ngrok.connect("127.0.0.1:8000").public_url
    print(f"\n[NGROK] Link truy cập chatbot của bạn: {public_url}")
    print("\n[CHÚ Ý] Vui lòng KHÔNG TẮT cửa sổ này để link luôn hoạt động.\n")
    
    # Giữ script chạy
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\n[NGROK] Đã dừng tunnel.")
except Exception as e:
    print(f"\n[LỖI] Có lỗi xảy ra: {e}")
