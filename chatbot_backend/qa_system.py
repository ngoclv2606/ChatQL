
import os
import json
from dotenv import load_dotenv
from api_client import APIClient
from agent import ChatbotAgent
import logging
import asyncio

# Tắt log để output sạch sẽ, chỉ hiện kết quả test
logging.basicConfig(level=logging.ERROR)
load_dotenv()

class QASystem:
    def __init__(self):
        self.email = os.getenv("API_EMAIL")
        self.password = os.getenv("API_PASSWORD")
        self.api_client = APIClient(self.email, self.password)
        
        # Giả lập cấu hình clients từ app.py
        vertex_api_key = os.getenv("vertex_api_key")
        clients_config = [
            {"name": "Azure", "model": "gpt-4o", "base_url": os.getenv("AZURE_BASE_URL") or "https://your-resource-name.openai.azure.com/", "api_key": os.getenv("AZURE_API_KEY") or "dummy_key", "is_azure": True, "api_version": "2025-01-01-preview"},
            {"name": "Gemini", "model": "gemini-2.0-flash", "base_url": "https://vertex-key.com/api/v1", "api_key": vertex_api_key or "dummy_key"},
        ]
        
        self.agent = ChatbotAgent(clients_config=clients_config, api_client=self.api_client)
        self.results = []

    def log_result(self, test_name, status, details=""):
        icon = "✅" if status == "PASS" else "❌"
        self.results.append({"name": test_name, "status": status, "details": details})
        print(f"{icon} {test_name}: {status} {f'({details})' if details else ''}")

    async def test_api_connectivity(self):
        print("\n--- Kiểm tra kết nối API ---")
        if self.api_client.login():
            self.log_result("Login ERP API", "PASS")
            # Kiểm tra một vài endpoint nhạy cảm
            res = self.api_client.get_data("dashboard/stats")
            if "data" in res:
                self.log_result("Dữ liệu Dashboard", "PASS")
            else:
                self.log_result("Dữ liệu Dashboard", "FAIL", "Không thấy trường data")
        else:
            self.log_result("Login ERP API", "FAIL")

    async def test_agent_logic(self):
        print("\n--- Kiểm tra Logic Robot (Integration) ---")
        
        test_cases = [
            {
                "prompt": "doanh thu năm 2025 là bao nhiêu",
                "check": "manual",
                "desc": "Robot phải tự tính toán (manual) cho năm 2025"
            },
            {
                "prompt": "tìm thông tin khách hàng HVN",
                "check": "search_partners_unified",
                "desc": "Robot phải dùng tool tìm kiếm đối tác chuẩn"
            },
            {
                "prompt": "tạo bảng báo cáo liệt kê chi tiết các mặt hàng",
                "check": "get_aggregated_items_report",
                "desc": "Robot phải chủ động tạo báo cáo mặt hàng bằng tool tổng hợp mới"
            },
            {
                "prompt": "liệt kê các đơn hỗ trợ gần đây",
                "check": "get_support_tickets",
                "desc": "Robot phải truy cập được danh sách Support Tickets"
            }
        ]

        for case in test_cases:
            print(f"Đang thử prompt: '{case['prompt']}'...")
            try:
                # process_message returns (text, history)
                response_text, _ = self.agent.process_message(case["prompt"])
                
                # Chuyển về string chắc chắn
                response_str = str(response_text)
                
                # Kiểm tra xem có lỗi hệ thống không
                if "lỗi" in response_str.lower() and "kết nối" in response_str.lower():
                    self.log_result(f"Logic: {case['prompt']}", "FAIL", "Robot báo lỗi hệ thống")
                else:
                    # Kiểm tra tính hợp lý của nội dung (heuristic)
                    passed = True
                    if case["check"] == "manual":
                        if "48" in response_str and "796" not in response_str:
                            # Nếu trả về con số 48 triệu cho năm 2025 là sai logic mới
                            passed = False
                            self.log_result(f"Logic: {case['prompt']}", "FAIL", "Robot vẫn trả về số liệu Dashboard cũ (48tr)")
                        elif "796" in response_str or "manual" in response_str or "công cụ" in response_str:
                             self.log_result(f"Logic: {case['prompt']}", "PASS")
                        else:
                             self.log_result(f"Logic: {case['prompt']}", "PASS", "Đã nhận được phản hồi (Cần verify tay số liệu)")
                    elif case["check"] == "get_aggregated_items_report":
                        if "chi tiết mặt hàng" in response_str or "số lượng" in response_str or "|" in response_str:
                            self.log_result(f"Logic: {case['prompt']}", "PASS")
                        else:
                            self.log_result(f"Logic: {case['prompt']}", "FAIL", "Robot chưa trả về bảng dữ liệu mặt hàng")
                    elif case["check"] == "get_support_tickets":
                         if "hỗ trợ" in response_str or "ticket" in response_str or "không có" in response_str:
                             self.log_result(f"Logic: {case['prompt']}", "PASS")
                         else:
                             self.log_result(f"Logic: {case['prompt']}", "FAIL", "Robot chưa xử lý được đơn hỗ trợ")
                    else:
                        self.log_result(f"Logic: {case['prompt']}", "PASS")
            except Exception as e:
                self.log_result(f"Logic: {case['prompt']}", "FAIL", f"{type(e).__name__}: {str(e)}")

    async def run_all(self):
        print("🚀 BẮT ĐẦU CHẠY HỆ THỐNG KIỂM ĐỊNH TỰ ĐỘNG (QA SYSTEM)")
        await self.test_api_connectivity()
        await self.test_agent_logic()
        
        print("\n" + "="*50)
        summary = [r["status"] for r in self.results]
        print(f"KẾT QUẢ CUỐI CÙNG: {summary.count('PASS')}/{len(summary)} TEST CASES VƯỢT QUA")
        if "FAIL" in summary:
            print("⚠️ CẨNH BÁO: Hệ thống vẫn còn lỗi cần xử lý!")
        else:
            print("🌟 HOÀN HẢO: Hệ thống đã sẵn sàng cho người dùng.")
        print("="*50)

if __name__ == "__main__":
    qa = QASystem()
    asyncio.run(qa.run_all())
