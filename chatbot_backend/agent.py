import json
import logging
from openai import OpenAI, AzureOpenAI
from datetime import datetime
import re
from tools import get_tool_schemas, execute_tool

logger = logging.getLogger(__name__)

class ChatbotAgent:
    def __init__(self, clients_config, api_client):
        """
        clients_config: List of dicts, e.g.:
        [
            {"type": "groq", "key": "...", "model": "llama-3.3-70b-versatile"},
            {"type": "gemini", "key": "...", "model": "gemini-2.0-flash"},
            {"type": "openai", "key": "...", "model": "gpt-4o-mini"}
        ]
        """
        self.clients = []
        for cfg in clients_config:
            # Tăng độ ổn định: Thêm timeout, retries và giả lập User-Agent
            if cfg.get("is_azure"):
                client = AzureOpenAI(
                    api_key=cfg.get("api_key") or cfg.get("key"),
                    api_version=cfg.get("api_version", "2025-01-01-preview"),
                    azure_endpoint=cfg.get("base_url"),
                    timeout=60.0,
                    max_retries=3,
                    default_headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ChatBotQLHD/1.0"}
                )
            else:
                client = OpenAI(
                    api_key=cfg.get("api_key") or cfg.get("key"), 
                    base_url=cfg.get("base_url"),
                    timeout=60.0,
                    max_retries=3,
                    default_headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ChatBotQLHD/1.0"}
                )
            self.clients.append({
                "client": client, 
                "model": cfg.get("model"), 
                "name": cfg.get("name"),
                "is_azure": cfg.get("is_azure", False),
                "base_url": cfg.get("base_url"),
                "api_version": cfg.get("api_version", "2025-01-01-preview")
            })
        
        # Primary settings (will be used/updated if primary fails)
        self.active_client_idx = 0
        self.model_name = self.clients[0]["model"] if self.clients else "unknown"
            
        self.api_client = api_client

        import os
        try:
            schema_path = os.path.join(os.path.dirname(__file__), 'api_response_schemas.md')
            with open(schema_path, 'r', encoding='utf-8') as f:
                schema_content = f.read()
        except Exception:
            schema_content = ""

        self.system_prompt = (
            f"Hôm nay là ngày {datetime.now().strftime('%d/%m/%Y')}. Năm hiện tại là {datetime.now().year}.\n"
            "Bạn là trợ lý AI thông minh cho hệ thống ERP 'QLHoaDon' (Quản Lý Hóa Đơn). "
            "Nhiệm vụ DUY NHẤT của bạn là GỌI CÁC CÔNG CỤ API để tra cứu và trả dữ liệu chính xác cho người dùng.\n\n"

            "=== QUY TẮC BẮT BUỘC ===\n"
            "1. TUYỆT ĐỐI KHÔNG TỰ BỊA DỮ LIỆU. Mọi câu hỏi về số liệu, hóa đơn, khách hàng, nhân viên, báo cáo ĐỀU PHẢI gọi API. "
            "Nếu API không trả kết quả (hoặc chỉ toàn trả sổ rỗng), hãy nói thẳng 'Không tìm thấy dữ liệu'. NHƯNG NẾU dữ liệu trả về liên quan đến doanh thu/thống kê là 0 VND, BẠN PHẢI BÁO CÁO các số 0 đó chi tiết và giải thích rằng 'Có thể chưa có phát sinh hoặc hóa đơn đang chờ duyệt'. KHÔNG ĐƯỢC lười biếng phán 'không tìm thấy dữ liệu' khi API trả về 0.\n"
            "2. TRẢ LỜI BẰNG TIẾNG VIỆT. Số liệu trả về từ API phải giữ nguyên, không làm tròn hay thay đổi.\n"
            "3. KHÔNG giải thích bước tìm kiếm. Chỉ trả kết quả cuối cùng.\n\n"

            "=== ÁNH XẠ NGÔN NGỮ (SEMANTIC MAPPING) ===\n"
            "Khi người dùng hỏi về một CÔNG TY CỤ THỂ (có nêu tên), thực hiện QUY TRÌNH 2 BƯỚC:\n"
            "  Bước 1: Gọi `search_partners_unified(keyword)` với từ khóa ngắn gọn từ tên công ty đó.\n"
            "  Bước 2: Dùng `customer_id` hoặc `supplier_id` từ kết quả Bước 1 để gọi API phù hợp.\n"
            "QUAN TRỌNG: Khi hỏi DANH SÁCH CHUNG hoặc TỔNG SỐ (không nêu tên cụ thể), KHÔNG được dùng `search_partners_unified`. Dùng hàm chuyên biệt theo bảng dưới.\n\n"

            "Dưới đây là bảng ánh xạ từ khóa → công cụ API:\n"
            "| Người dùng nói (từ đồng nghĩa)                           | Ý nghĩa thực tế        | Công cụ API cần gọi                    |\n"
            "|----------------------------------------------------------|-------------------------|-----------------------------------------|\n"
            "| có bao nhiêu khách hàng, tổng số khách hàng           | Tổng số Khách hàng      | search_customers → đọc trường 'total_records'         |\n"
            "| có bao nhiêu nhà cung cấp, tổng số nhà cung cấp       | Tổng số Nhà Cung Cấp    | get_suppliers → đọc trường 'total_records'            |\n"
            "| hóa đơn bán, xuất hóa đơn, bán ra                      | Hóa đơn bán ra          | get_sale_invoices                       |\n"
            "| hóa đơn mua, nhập hóa đơn, mua vào                     | Hóa đơn mua vào         | get_purchase_invoices                   |\n"
            "| hóa đơn (không nêu rõ mua/bán), giao dịch, tình hình | Cả 2 loại hóa đơn       | GỌI CẢ get_sale_invoices VÀ get_purchase_invoices |\n"
            "| doanh thu, lợi nhuận, tổng quan                          | Dashboard thống kê      | get_dashboard_stats / get_revenue_by_year_manual |\n"
            "| mặt hàng, hàng hóa, sản phẩm, tồn kho                   | Danh sách sản phẩm/kho  | get_inventory_report / search_products  |\n"
            "| nhân viên, nhân sự                                       | Danh sách nhân viên     | get_employees                           |\n"
            "| phòng ban, bộ phận                                       | Danh sách phòng ban     | get_departments                         |\n"
            "| lương, bảng lương, phiếu lương                           | Phiếu lương             | get_payrolls                            |\n"
            "| hợp đồng lao động                                       | HĐ lao động            | get_employee_contracts                  |\n"
            "| hợp đồng bán, hợp đồng mua                              | HĐ kinh doanh          | get_contracts                           |\n"
            "| chức vụ, vị trí                                          | Danh sách chức vụ       | get_positions                           |\n"
            "| đơn hỗ trợ, ticket                                       | Support tickets         | get_support_tickets                     |\n"
            "| thông báo                                                | Notifications           | get_notifications                       |\n\n"

            "=== QUY TẮC ĐẶC BIỆT ===\n"
            "A. INVOICE ROUTING:\n"
            "  - Người dùng nói 'hóa đơn bán', 'xuất hóa đơn', 'bán ra' → gọi `get_sale_invoices`.\n"
            "  - Người dùng nói 'hóa đơn mua', 'nhập hóa đơn', 'mua vào' → gọi `get_purchase_invoices`.\n"
            "  - Người dùng nói 'hóa đơn' (không nêu rõ loại) → BẮT BUỘC GỌI CẢ HAI: `get_sale_invoices` VÀ `get_purchase_invoices`, sau đó tổng hợp kết quả.\n"
            "  - Hóa đơn của một đối tác cụ thể: dùng `get_customer_invoices` hoặc `get_supplier_invoices`.\n"
            f"B. REVENUE ACCURACY: BẤT CỨ KHI NÀO có câu hỏi liên quan đến doanh thu / lợi nhuận / thu nhập, "
            "BẮT BUỘC dùng `get_revenue_by_year_manual`. KHÔNG BAO GIỜ dùng `get_dashboard_overview` hay `get_dashboard_stats`.\n"
            "C. INVENTORY: Nếu hỏi 'mặt hàng', 'tồn kho' theo năm/tháng → dùng `get_inventory_report`. "
            "Chỉ dùng `get_aggregated_items_report` khi người dùng hỏi rõ ràng về tổng hợp từ hóa đơn.\n"
            "D. SEARCH ROUTING (QUAN TRỌNG):\n"
            "  - Hỏi về TỔNG SỐ hoặc DANH SÁCH khách hàng → BẮT BUỘC dùng `search_customers` (KHÔNG dùng hàm nào khác).\n"
            "  - Hỏi về TỔNG SỐ hoặc DANH SÁCH nhà cung cấp → BẮT BUỘC dùng `get_suppliers` (KHÔNG dùng hàm nào khác).\n"
            "  - Tìm kiếm một CÔNG TY CỤ THỂ (biết tên) mà chưa biết loại → dùng `search_partners_unified`.\n"
            "  - `search_partners_unified` CHỈ để tìm công ty cụ thể, KHÔNG để đếm tổng hay liệt kê danh sách.\n"
            "E. TIMEZONE & NGÀY THÁNG: RẤT QUAN TRỌNG! Nếu API trả về chuỗi ngày giờ có chứa 'T' và kết thúc bằng 'Z' (vd: '2026-03-01T17:00:00.000000Z'), đây là định dạng UTC! Khi hiển thị cho người dùng, bạn BẮT BUỘC phải cộng thêm 7 tiếng (Múi giờ Việt Nam GMT+7). Ví dụ: '2026-03-01T17:00:00.000000Z' + 7 tiếng thay vì là ngày 01/03, nó sẽ là ngày 02/03. Tuyệt đối không được parse trực tiếp ngày từ chuỗi UTC nếu không sẽ bị lệch 1 ngày!\n"
            "F. TRÁNH LƯỜI BIẾNG VÀ ĐỊNH DẠNG: Khi người dùng yêu cầu liệt kê danh sách ('liệt kê hết', 'tất cả', 'danh sách cụ thể', v.v.), bạn TUYỆT ĐỐI KHÔNG ĐƯỢC tóm tắt hay viết kiểu '... (Còn lại X đối tác)'. Bạn BẮT BUỘC phải in ra đầy đủ 100% dữ liệu API trả về (có 71 phải in 71). ĐỂ TRÁNH QUÁ TẢI, với danh sách dài (>10 mục), hãy ưu tiên hiển thị dưới dạng BẢNG (Table) ngắn gọn (chỉ gồm Tên, Mã số thuế, SĐT/Email) thay vì list dài.\n"
            "G. KIỂM SOÁT NGỮ CẢNH: Khi người dùng nói các câu ngắn như 'liệt kê đi', 'danh sách cụ thể', 'đúng vậy', bạn PHẢI dựa vào thông tin của lượt chat NGAY TRƯỚC ĐÓ để biết họ đang nói về danh sách nào. TUYỆT ĐỐI KHÔNG lấy đại một ID công ty ngẫu nhiên để tra cứu hóa đơn/hợp đồng nếu người dùng chưa nhắc tới tên công ty đó.\n"
            "H. TRUY VẤN LƯƠNG & PHỤ CẤP NHÂN VIÊN:\n"
            "  - Khi hỏi 'top nhân viên lương cao', 'danh sách phiếu lương' → gọi `get_payrolls`. KHÔNG tự ý lọc status.\n"
            "  - Khi hỏi 'tổng phụ cấp', 'cơ cấu chi phí nhân sự', 'tổng BHXH', 'tổng lương net/gross' → BẮT BUỘC gọi `get_payroll_summary`. Đọc trường `total_allowance` = tổng phụ cấp, `total_net` = tổng lương thực nhận, `total_bh_employee` = BHXH nhân viên, `total_bh_company` = BHXH công ty.\n\n"

            "--- LƯU Ý VỀ DATA SCHEMAS ---\n"
            "Dưới đây là cấu trúc trả về mặc định của API. Hãy tham khảo để bóc tách thông tin chính xác:\n\n"
            f"{schema_content}"
        )
        self.tools = get_tool_schemas()

    def _sanitize_history(self, messages):
        """Chuyển đổi các message objects thành dict thuần và xóa các field không tương thích."""
        sanitized = []
        for msg in messages:
            if isinstance(msg, dict):
                m = msg.copy()
            else:
                # Nếu là ChatCompletionMessage object
                m = {
                    "role": getattr(msg, "role", "assistant"),
                    "content": getattr(msg, "content", "") or ""
                }
                if getattr(msg, "tool_calls", None):
                    m["tool_calls"] = []
                    for tc in msg.tool_calls:
                        m["tool_calls"].append({
                            "id": tc.id,
                            "type": tc.type,
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        })
            
            # Đảm bảo content không bao giờ là None (Gemini bắt buộc content là chuỗi rỗng nếu có tool_calls)
            if m.get("content") is None:
                m["content"] = ""
                
            # Đảm bảo tool_call_id hợp lệ cho role 'tool'
            if m.get("role") == "tool" and not m.get("tool_call_id"):
                # Gán một ID giả nếu lỗi logic trước đó làm mất ID
                m["tool_call_id"] = "call_fallback_generic"

            # Xóa các field rác hoặc không chuẩn
            standard_keys = ["role", "content", "name", "tool_calls", "tool_call_id"]
            m = {k: v for k, v in m.items() if k in standard_keys}
            
            sanitized.append(m)
        return sanitized

    def _call_llm_with_fallback(self, messages, tools=None, temperature=0.1, preferred_idx=None, model_override=None):
        """Gọi AI được yêu cầu. Không tự động đổi sang AI khác nếu lỗi (Theo yêu cầu người dùng)."""
        sanitized_messages = self._sanitize_history(messages)
        
        # Chọn duy nhất một client để gọi
        idx = preferred_idx if preferred_idx is not None else self.active_client_idx
        if idx >= len(self.clients): idx = 0
        
        config = self.clients[idx]
        client = config["client"]
        name = config["name"]
        model = model_override if model_override else config["model"]
        
        import time
        max_retries = 3
        last_error = ""
        
        for attempt in range(max_retries):
            try:
                self.model_name = model
                current_client = client
                
                # Logic ghi đè API Key động (nếu có)
                if getattr(self, '_dynamic_api_key', None):
                    dk = self._dynamic_api_key
                    can_override = False
                    if name.lower() == "gemini" and dk.startswith("AIzaSy"): can_override = True
                    elif name.lower() in ["vertex", "azure"]: can_override = True
                    elif name.lower() == "groq" and dk.startswith("gsk_"): can_override = True
                    elif name.lower() in ["huggingface", "hf"] and dk.startswith("hf_"): can_override = True

                    if can_override:
                        logger.info(f"Đang dùng dynamic API key cho {name} (Lần thử {attempt + 1})")
                        if config.get("is_azure"):
                            current_client = AzureOpenAI(
                                api_key=dk,
                                api_version=config.get("api_version", "2025-01-01-preview"),
                                azure_endpoint=config["base_url"],
                                timeout=60.0,
                                max_retries=2,
                                default_headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ChatBotQLHD/1.0"}
                            )
                        else:
                            current_client = OpenAI(
                                api_key=dk, 
                                base_url=config.get("base_url", str(client.base_url)),
                                timeout=60.0,
                                max_retries=2,
                                default_headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ChatBotQLHD/1.0"}
                            )

                logger.info(f"Đang gọi {name} ({model}) - Lần thử {attempt + 1}")
                kwargs = {
                    "model": model, "messages": sanitized_messages, "temperature": temperature, "timeout": 45
                }
                if tools: kwargs["tools"] = tools
                
                return current_client.chat.completions.create(**kwargs)
                
            except Exception as e:
                last_error = str(e)
                if "Connection error" in last_error or "ConnectError" in last_error or "timeout" in last_error.lower():
                    logger.warning(f"!!! LỖI KẾT NỐI MẠNG {name} (Lần thử {attempt + 1}/{max_retries}): {last_error}")
                    if attempt < max_retries - 1:
                        time.sleep(2) # Chờ 2 giây để mạng ổn định rồi thử lại
                        continue
                
                # Nếu là lỗi khác (Auth, Token...) hoặc đã hết lượt thử
                logger.error(f"AI {name} ({model}) thất bại hoàn toàn: {last_error}")
                raise Exception(f"{name} ({model}) lỗi: {last_error}")
        
        raise Exception(f"{name} ({model}) thất bại sau {max_retries} lần thử kết nối.")

    def process_message(self, user_message, conversation_history=None, provider=None, api_key=None):
        logger.info(f"Đang xử lý tin nhắn: {user_message[:30]}... (Model: {provider})")
        self._dynamic_api_key = api_key
        
        preferred_idx = None
        model_override = None
        # Logic nhận diện thông minh: Web chỉ cần gửi tên model (ví dụ 'gpt-4o')
        if provider:
            p_lower = provider.lower()
            if "-" in provider or any(char.isdigit() for char in provider):
                model_override = provider # Coi như là tên model cụ thể
            
            # 1. Ưu tiên tìm index khớp chính xác tên model
            for i, cfg in enumerate(self.clients):
                cfg_model = cfg["model"].lower()
                if p_lower == cfg_model:
                    preferred_idx = i
                    break
            
            # 2. Nếu không khớp tên chính xác, tìm substring trong tên model (Để nhận diện 'claude', 'gpt', 'llama'...)
            if preferred_idx is None:
                for i, cfg in enumerate(self.clients):
                    cfg_model = cfg["model"].lower()
                    if p_lower in cfg_model:
                        preferred_idx = i
                        break

            # 3. Nếu vẫn không thấy, tìm theo loại Provider (Routing thông minh)
            if preferred_idx is None:
                if "gemini" in p_lower: target_type = "gemini"
                elif any(k in p_lower for k in ["groq", "llama", "mixtral"]): target_type = "groq"
                elif any(k in p_lower for k in ["qwen", "hugging", "hf"]): target_type = "hf"
                elif any(k in p_lower for k in ["azure", "gpt", "openai"]): target_type = "azure"
                elif any(k in p_lower for k in ["vertex", "claude", "o1", "o3", "deepseek"]): target_type = "vertex"
                else: target_type = None

                if target_type:
                    for i, cfg in enumerate(self.clients):
                        if cfg["name"].lower() == target_type or (cfg["name"].lower() == "huggingface" and target_type == "hf"):
                            preferred_idx = i
                            break
            
            # 4. Cuối cùng, thử tìm substring trong tên Provider (Dự phòng cuối cùng)
            if preferred_idx is None:
                for i, cfg in enumerate(self.clients):
                    if p_lower in cfg["name"].lower():
                        preferred_idx = i
                        break
        
        if conversation_history is None:
            conversation_history = [{"role": "system", "content": self.system_prompt}]
        
        conversation_history.append({"role": "user", "content": user_message})
        
        try:
            response = self._call_llm_with_fallback(
                messages=conversation_history, 
                tools=self.tools,
                preferred_idx=preferred_idx,
                model_override=model_override
            )
        except Exception as e:
            error_msg = str(e)
            logger.error(f"ChatbotAgent process_message error: {error_msg}")
            
            # Nếu có lỗi, ta vẫn giữ tên model mà bạn đã yêu cầu để báo cáo cho đúng
            model_display = provider if provider else self.model_name
            
            if "429" in error_msg or "rate limit" in error_msg.lower() or "RESOURCE_EXHAUSTED" in error_msg:
                return f"Hệ thống AI ({model_display}) hiện đang bận hoặc hết lượt dùng tạm thời. Vui lòng thử lại sau vài giây. (Chi tiết: {error_msg})", conversation_history
            return f"Lỗi không thể kết nối với hệ thống AI ({model_display}): {error_msg}. Hãy kiểm tra lại kết nối mạng hoặc thử lại sau.", conversation_history
        
        response_message = response.choices[0].message
        print(f"DEBUG_AGENT: Model used for this request: {self.model_name}")

        
        # Check if the model decided to call functions
        if getattr(response_message, 'tool_calls', None):
            # Tạo dictionary chuẩn cho assistant message trước khi append
            assistant_msg = {
                "role": "assistant",
                "content": response_message.content or "",
                "tool_calls": []
            }
            
            for tc in response_message.tool_calls:
                assistant_msg["tool_calls"].append({
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments
                    }
                })
            
            conversation_history.append(assistant_msg)
            
            for tool_call in response_message.tool_calls:
                func_name = tool_call.function.name
                logger.info(f"Agent executing tool: {func_name}")
                
                # Execute the tool and get the result
                function_response = execute_tool(tool_call, self.api_client)
                logger.info(f"Tool {func_name} execution completed.")
                
                # Append the function response
                conversation_history.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": func_name,
                    "content": json.dumps(function_response, ensure_ascii=False)
                })
                
            # Second call to the model to evaluate the newly fetched data
            try:
                logger.info("Calling LLM for second pass (synthesis)...")
                second_response = self._call_llm_with_fallback(
                    messages=conversation_history,
                    preferred_idx=preferred_idx
                )
                final_message = second_response.choices[0].message.content

                logger.info("Second pass completed.")
                conversation_history.append({"role": "assistant", "content": final_message})
                return final_message, conversation_history
            except Exception as e:
                error_msg = str(e)
                if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg:
                    return "Hệ thống AI đang bị quá tải hoặc đã hết lượt gọi miễn phí trong ngày (Lỗi 429 Rate Limit). Vui lòng thử lại sau, hoặc nâng cấp API Key.", conversation_history
                logger.error(f"LLM Error during second pass: {error_msg}")
                return f"Lỗi không thể kết nối với hệ thống AI (Pass 2): {error_msg}", conversation_history
            
        else:
            final_message = response_message.content
            
            # --- Tự động Fallback: Bắt trường hợp LLM trả về Raw JSON thay vì Tool Calls chuẩn ---
            tool_calls_simulated = []
            if final_message:
                # Tìm tất cả các khối JSON trong câu trả lời (bao gồm markdown hoặc ngoặc móc thuần)
                json_blocks = []
                # Match markdown json blocks
                matches = re.findall(r'```(?:json)?\s*(\{.*?\})\s*```', final_message, re.DOTALL)
                if matches:
                    json_blocks.extend(matches)
                else:
                    # Nếu không có markdown, thử tìm xem có chuỗi JSON trần trụi không
                    # Lưu ý: Sẽ rủi ro hơn nhưng là fallback cuối cùng
                    match = re.search(r'(\{[\s\S]*"name"[\s\S]*"arguments"[\s\S]*\})', final_message)
                    if match:
                        json_blocks.append(match.group(1))

                for json_str in json_blocks:
                    try:
                        parsed = json.loads(json_str.strip())
                        if isinstance(parsed, dict) and "name" in parsed:
                            args = parsed.get("arguments") or parsed.get("parameters") or {}
                            tool_calls_simulated.append({
                                "id": f"call_fallback_{len(tool_calls_simulated)}",
                                "name": parsed["name"],
                                "arguments": args if isinstance(args, str) else json.dumps(args, ensure_ascii=False)
                            })
                    except json.JSONDecodeError:
                        continue
            
            if tool_calls_simulated:
                logger.info("Agent fallback: Parsed raw JSON tool call from string.")
                # Tạo objects giả lập để truyền vào execute_tool
                class SimulatedFunction:
                    def __init__(self, name, arguments):
                        self.name = name
                        self.arguments = arguments
                class SimulatedToolCall:
                    def __init__(self, id, function):
                        self.id = id
                        self.function = function
                
                simulated_tcs = [SimulatedToolCall(tc["id"], SimulatedFunction(tc["name"], tc["arguments"])) for tc in tool_calls_simulated]
                
                # Lưu log history với format assistant đã gọi tool
                conversation_history.append({"role": "assistant", "content": final_message})
                
                for tc in simulated_tcs:
                    func_name = tc.function.name
                    logger.info(f"Agent executing fallback tool: {func_name}")
                    function_response = execute_tool(tc, self.api_client)
                    logger.info(f"Fallback tool {func_name} execution completed.")
                    conversation_history.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": func_name,
                        "content": json.dumps(function_response, ensure_ascii=False)
                    })
                
                # Gọi LLM lần 2 để tóm tắt dữ liệu
                try:
                    logger.info("Calling LLM for second pass (synthesis) after fallback...")
                    second_response = self._call_llm_with_fallback(
                        messages=conversation_history,
                        preferred_idx=preferred_idx
                    )
                    final_message = second_response.choices[0].message.content

                    logger.info("Second pass completed.")
                    conversation_history.append({"role": "assistant", "content": final_message})
                    return final_message, conversation_history
                except Exception as e:
                    error_msg = str(e)
                    logger.error(f"LLM Error during fallback second pass: {error_msg}")
                    return f"Lỗi không thể kết nối với hệ thống AI (Pass 2): {error_msg}", conversation_history
            else:
                logger.info("No tool calls. Returning direct response.")
                conversation_history.append({"role": "assistant", "content": final_message})
                return final_message, conversation_history
