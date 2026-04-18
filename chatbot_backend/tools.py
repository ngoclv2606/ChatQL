import json
import logging

logger = logging.getLogger(__name__)

# --- AUTH ---

def get_current_user(api_client):
    """Lấy thông tin user đang đăng nhập hiện tại."""
    return api_client.get_data("auth/me")

def logout(api_client):
    """Đăng xuất khỏi hệ thống (thu hồi access token hiện tại)."""
    return api_client.post_data("auth/logout", {})

# --- DASHBOARD & GENERAL ---

def get_dashboard_stats(api_client, year=None, quarter=None):
    """Lấy thống kê tổng quan (doanh thu, lợi nhuận, tổng số lượng hóa đơn bán/mua) theo năm hoặc quý."""
    params = {}
    if year: params['year'] = year
    if quarter: params['quarter'] = quarter
    return api_client.get_data("dashboard/stats", params)

def get_dashboard_overview(api_client, year=None):
    """Lấy dữ liệu tổng quan chi tiết theo từng tháng trong năm."""
    params = {}
    if year: params['year'] = year
    return api_client.get_data("dashboard/overview", params)

def reset_dashboard_cache(api_client):
    """Làm mới (xóa) cache thống kê dashboard để lấy dữ liệu mới nhất."""
    return api_client.post_data("dashboard/reset", {})

def get_revenue_by_year_manual(api_client, year):
    """Tính toán doanh thu thực tế bằng cách cộng dồn các hóa đơn đã duyệt (chuẩn kế toán)."""
    # API max limit is 100. Previous 500 caused timeouts.
    res_s = api_client.get_data("invoices/sale", {"per_page": 100, "status": "approved", "year": year})
    res_p = api_client.get_data("invoices/purchase", {"per_page": 100, "status": "approved", "year": year})
    
    sales = res_s.get("data", []) if isinstance(res_s, dict) else []
    purchases = res_p.get("data", []) if isinstance(res_p, dict) else []
    
    monthly = [{"month": m, "sale": 0, "purchase": 0, "profit": 0} for m in range(1, 13)]
    total_sale = 0
    total_purchase = 0

    for inv in sales:
        d = str(inv.get("sale_date") or inv.get("issue_date") or inv.get("invoice_date") or inv.get("created_at") or inv.get("date") or "")
        if str(year) in d:
            try:
                m = int(d.split('-')[1]) if '-' in d else int(d.split('/')[1])
                amt = float(inv.get("total_amount") or inv.get("grand_total") or 0)
                monthly[m-1]["sale"] += amt
                total_sale += amt
            except (IndexError, ValueError):
                pass

    for inv in purchases:
        d = str(inv.get("purchase_date") or inv.get("issue_date") or inv.get("invoice_date") or inv.get("created_at") or inv.get("date") or "")
        if str(year) in d:
            try:
                m = int(d.split('-')[1]) if '-' in d else int(d.split('/')[1])
                amt = float(inv.get("total_amount") or inv.get("grand_total") or 0)
                monthly[m-1]["purchase"] += amt
                total_purchase += amt
            except (IndexError, ValueError):
                pass

    for m in monthly:
        m["profit"] = m["sale"] - m["purchase"]

    return {
        "success": True,
        "data": {
            "year": year,
            "total_sale": total_sale,
            "total_purchase": total_purchase,
            "total_profit": total_sale - total_purchase,
            "monthly": monthly
        }
    }

# --- INVENTORY & PRODUCTS ---

def get_inventory_report(api_client, year=None, month=None, tab="physical", limit=500, page=1):
    """Báo cáo danh sách hàng hóa/tồn kho thực tế. Hỗ trợ lấy tới 500 mục mỗi trang."""
    params = {"year": year, "month": month, "tab": tab, "per_page": limit, "page": page}
    params = {k: v for k, v in params.items() if v is not None}
    res = api_client.get_data("products", params)
    
    if isinstance(res, dict) and "data" in res:
        simplified = []
        for item in res["data"]:
            simplified.append({
                "id": item.get("id"),
                "code": item.get("code"),
                "name": item.get("name") or item.get("product_name"),
                "unit": item.get("unit"),
                "sale_price": item.get("sale_price"),
                "purchase_price": item.get("purchase_price"),
                "quantity": item.get("quantity"),
                "category": item.get("category_name")
            })
        res["data"] = simplified
        if "meta" in res:
            res["total_items"] = res["meta"].get("total")
            res["last_page"] = res["meta"].get("last_page")
    return res

def search_products(api_client, keyword=None, category=None, year=None, month=None, tab=None, limit=500):
    """Tìm kiếm sản phẩm chi tiết."""
    params = {"per_page": limit}
    if keyword: params["search"] = keyword
    if category: params["category"] = category
    if year: params["year"] = year
    if month: params["month"] = month
    if tab: params["tab"] = tab
    return api_client.get_data("products", params)

def get_product_details(api_client, product_id):
    """Xem chi tiết một sản phẩm."""
    return api_client.get_data(f"products/{product_id}")

def get_product_price_history(api_client, product_id):
    """Xem lịch sử giá của sản phẩm."""
    return api_client.get_data(f"products/{product_id}/price-history")

def get_product_movements(api_client, product_id):
    """Xem lịch sử nhập kho (purchase movements)."""
    return api_client.get_data(f"products/{product_id}/movements/purchase")

def create_product(api_client, product_name, code, unit, purchase_price=None, sale_price=None, description=None, category_id=None):
    """Tạo mới một sản phẩm."""
    data = {
        "product_name": product_name,
        "code": code,
        "unit": unit,
        "purchase_price": purchase_price,
        "sale_price": sale_price,
        "description": description,
        "category_id": category_id
    }
    return api_client.post_data("products", data)

def update_product(api_client, product_id, product_name=None, code=None, unit=None, purchase_price=None, sale_price=None, description=None, category_id=None):
    """Cập nhật thông tin sản phẩm."""
    data = {}
    if product_name: data["product_name"] = product_name
    if code: data["code"] = code
    if unit: data["unit"] = unit
    if purchase_price: data["purchase_price"] = purchase_price
    if sale_price: data["sale_price"] = sale_price
    if description: data["description"] = description
    if category_id: data["category_id"] = category_id
    return api_client.patch_data(f"products/{product_id}", data)

def delete_product(api_client, product_id):
    """Xóa một sản phẩm."""
    return api_client.delete_data(f"products/{product_id}")

def sync_inventory(api_client):
    """Yêu cầu hệ thống đồng bộ kho hàng."""
    # Some servers require a trailing slash for POST endpoints to avoid 405 after redirection
    return api_client.post_data("products/sync-inventory/", {})

# --- INVOICES ---

def get_sale_invoices(api_client, status=None, year=None, month=None, quarter=None, limit=100):
    """Danh sách hóa đơn bán. Hỗ trợ lọc theo year, quarter. Lọc month được xử lý client-side."""
    safe_limit = min(limit, 100)  # API cho phép tối đa 100
    # API không hỗ trợ month, chỉ hỗ trợ year và quarter
    params = {"per_page": safe_limit, "status": status, "year": year, "quarter": quarter}
    params = {k: v for k, v in params.items() if v is not None}
    res = api_client.get_data("invoices/sale", params)
    
    # Client-side filter theo tháng (vì API không hỗ trợ month param)
    if month is not None and isinstance(res, dict) and "data" in res:
        filtered = []
        m_str = str(month).zfill(2)
        for inv in res.get("data", []):
            # API trả về sale_date theo format YYYY-MM-DD
            d = str(inv.get("sale_date") or inv.get("issue_date") or inv.get("invoice_date") or inv.get("created_at") or inv.get("date") or "")
            matched = False
            if len(d) >= 7 and "-" in d:
                parts = d.split("-")
                if len(parts) >= 2 and parts[1].zfill(2) == m_str:
                    matched = True
            if not matched and "/" in d:
                parts = d.split("/")
                if len(parts) >= 2 and parts[1].zfill(2) == m_str:
                    matched = True
            if matched:
                filtered.append(inv)
        res["data"] = filtered
        res["total_records"] = len(filtered)
        logger.info(f"DEBUG get_sale_invoices month={month}: {len(filtered)} records after filter")
    elif isinstance(res, dict):
        res["total_records"] = (res.get("meta") or {}).get("total") or len(res.get("data", []))
    return res

def get_purchase_invoices(api_client, status=None, year=None, month=None, quarter=None, limit=100):
    """Danh sách hóa đơn mua. Hỗ trợ lọc theo year, quarter. Lọc month được xử lý client-side."""
    safe_limit = min(limit, 100)  # API cho phép tối đa 100
    # API không hỗ trợ month, chỉ hỗ trợ year, quarter, supplier_id, status
    params = {"per_page": safe_limit, "status": status, "year": year, "quarter": quarter}
    params = {k: v for k, v in params.items() if v is not None}
    res = api_client.get_data("invoices/purchase", params)
    
    # Client-side filter theo tháng (vì API không hỗ trợ month param)
    if month is not None and isinstance(res, dict) and "data" in res:
        filtered = []
        m_str = str(month).zfill(2)
        for inv in res.get("data", []):
            # API trả về purchase_date theo format YYYY-MM-DD
            d = str(inv.get("purchase_date") or inv.get("sale_date") or inv.get("issue_date") or inv.get("created_at") or inv.get("date") or "")
            matched = False
            if len(d) >= 7 and "-" in d:
                parts = d.split("-")
                if len(parts) >= 2 and parts[1].zfill(2) == m_str:
                    matched = True
            if not matched and "/" in d:
                parts = d.split("/")
                if len(parts) >= 2 and parts[1].zfill(2) == m_str:
                    matched = True
            if matched:
                filtered.append(inv)
        res["data"] = filtered
        res["total_records"] = len(filtered)
        logger.info(f"DEBUG get_purchase_invoices month={month}: {len(filtered)} records after filter")
    elif isinstance(res, dict):
        res["total_records"] = (res.get("meta") or {}).get("total") or len(res.get("data", []))
    return res

def get_invoice_details(api_client, invoice_type, invoice_id):
    """Xem chi tiết các mặt hàng bên trong một hóa đơn."""
    res = api_client.get_data(f"invoices/{invoice_type}/{invoice_id}/details")
    if "error" in res or not res.get("data"):
        res_main = api_client.get_data(f"invoices/{invoice_type}/{invoice_id}")
        if "error" not in res_main and isinstance(res_main.get("data"), dict):
            data = res_main["data"]
            for key in ["details", "items", "invoice_details", "invoice_items"]:
                if key in data and isinstance(data[key], list):
                    return {"success": True, "data": data[key]}
        return res
    return res

def get_invoice_attachments(api_client, invoice_type, invoice_id):
    """Lấy danh sách file đính kèm của hóa đơn."""
    return api_client.get_data(f"invoices/{invoice_type}/{invoice_id}/attachments")

def update_purchase_invoice_status(api_client, invoice_id, status):
    """Cập nhật trạng thái hóa đơn mua vào."""
    return api_client.put_data(f"invoices/purchase/{invoice_id}/status", data={"status": status})

def bulk_update_purchase_invoice_status(api_client, invoice_ids, status):
    """Cập nhật trạng thái hàng loạt cho hóa đơn mua vào."""
    return api_client.put_data("invoices/purchase/status-bulk", data={"ids": invoice_ids, "status": status})

def upload_purchase_invoice_attachment(api_client, invoice_id, file_path):
    """Tải tệp đính kèm hóa đơn mua vào. Yêu cầu đường dẫn file hợp lệ."""
    try:
        with open(file_path, "rb") as f:
            return api_client.post_data(f"invoices/purchase/{invoice_id}/attachments", is_json=False, files={"file": f})
    except Exception as e:
        return {"error": str(e)}

def delete_purchase_invoice_attachment(api_client, attachment_id):
    """Xóa tệp đính kèm hóa đơn mua vào."""
    return api_client.delete_data(f"invoices/purchase/attachments/{attachment_id}")

def import_purchase_invoices(api_client, file_path):
    """Tải file XML/ZIP để import hóa đơn mua vào."""
    try:
        with open(file_path, "rb") as f:
            return api_client.post_data("invoices/purchase/import", is_json=False, files={"file": f})
    except Exception as e:
        return {"error": str(e)}

def update_sale_invoice_status(api_client, invoice_id, status):
    """Cập nhật trạng thái hóa đơn bán ra."""
    return api_client.put_data(f"invoices/sale/{invoice_id}/status", data={"status": status})

def bulk_update_sale_invoice_status(api_client, invoice_ids, status):
    """Cập nhật trạng thái hàng loạt cho hóa đơn bán ra."""
    return api_client.put_data("invoices/sale/status-bulk", data={"ids": invoice_ids, "status": status})

def upload_sale_invoice_attachment(api_client, invoice_id, file_path):
    """Tải tệp đính kèm hóa đơn bán ra. Yêu cầu đường dẫn file hợp lệ."""
    try:
        with open(file_path, "rb") as f:
            return api_client.post_data(f"invoices/sale/{invoice_id}/attachments", is_json=False, files={"file": f})
    except Exception as e:
        return {"error": str(e)}

def delete_sale_invoice_attachment(api_client, attachment_id):
    """Xóa tệp đính kèm hóa đơn bán ra."""
    return api_client.delete_data(f"invoices/sale/attachments/{attachment_id}")

def import_sale_invoices(api_client, file_path):
    """Tải file XML/ZIP để import hóa đơn bán ra."""
    try:
        with open(file_path, "rb") as f:
            return api_client.post_data("invoices/sale/import", is_json=False, files={"file": f})
    except Exception as e:
        return {"error": str(e)}


def get_aggregated_items_report(api_client, invoice_type="sale", year=None, quarter=None):
    """Tạo báo cáo chi tiết các mặt hàng (tổng hợp từ hóa đơn)."""
    invoices_res = get_sale_invoices(api_client, "approved", year, quarter) if invoice_type == "sale" else get_purchase_invoices(api_client, "approved", year, quarter)
    invoices = invoices_res.get("data", [])
    
    if not invoices:
        return {"success": False, "message": "Không có dữ liệu hóa đơn."}

    items_summary = {}
    for inv in invoices:
        details = get_invoice_details(api_client, invoice_type, inv["id"])
        for item in details.get("data", []):
            name = item.get("product_name") or item.get("name") or "N/A"
            qty = float(item.get("quantity") or 0)
            total = float(item.get("total_amount") or item.get("grand_total") or 0)
            if name not in items_summary:
                items_summary[name] = {"qty": 0, "revenue": 0}
            items_summary[name]["qty"] += qty
            items_summary[name]["revenue"] += total

    return {
        "success": True,
        "items": [{"name": k, "total_quantity": v["qty"], "total_revenue": v["revenue"]} for k, v in items_summary.items()]
    }

# --- CUSTOMERS & SUPPLIERS ---

def search_customers(api_client, keyword=None, limit=500):
    """Lấy danh sách và đếm TỔNG SỐ khách hàng. Trường 'total_records' chứa tổng số thực tế trong CSDL (không bị giới hạn bởi phân trang)."""
    params = {"per_page": limit}
    if keyword: params["search"] = keyword
    result = api_client.get_data("customers", params)
    # Gắn thêm total_records để AI đọc được tổng số thực tế
    if isinstance(result, dict):
        total = (result.get("meta") or {}).get("total") or len(result.get("data", []))
        result["total_records"] = total
        logger.info(f"DEBUG search_customers => total_records={total}, data_count={len(result.get('data', []))}")
    return result


def create_customer(api_client, customer_name, email=None, phone=None, address=None, tax_id=None, bank_account=None):
    """Tạo mới một khách hàng."""
    data = {
        "customer_name": customer_name,
        "email": email,
        "phone": phone,
        "address": address,
        "tax_id": tax_id,
        "bank_account": bank_account
    }
    return api_client.post_data("customers", data)

def update_customer(api_client, customer_id, customer_name=None, email=None, phone=None, address=None, tax_id=None, bank_account=None):
    """Cập nhật thông tin khách hàng."""
    data = {}
    if customer_name: data["customer_name"] = customer_name
    if email: data["email"] = email
    if phone: data["phone"] = phone
    if address: data["address"] = address
    if tax_id: data["tax_id"] = tax_id
    if bank_account: data["bank_account"] = bank_account
    return api_client.patch_data(f"customers/{customer_id}", data)

def delete_customer(api_client, customer_id):
    """Xóa một khách hàng."""
    return api_client.delete_data(f"customers/{customer_id}")

def get_customer_details(api_client, customer_id):
    """Chi tiết khách hàng."""
    return api_client.get_data(f"customers/{customer_id}")

def get_customer_invoices(api_client, customer_id, year=None, quarter=None, status=None):
    """Lấy tổng hợp hóa đơn của một khách hàng cụ thể."""
    params = {"year": year, "quarter": quarter, "status": status}
    params = {k: v for k, v in params.items() if v is not None}
    return api_client.get_data(f"customers/{customer_id}/invoices/summary", params)

def get_customer_account(api_client, customer_id):
    """Xem thông tin tài khoản đối tác (partner) của khách hàng."""
    return api_client.get_data(f"customers/{customer_id}/account")

def create_customer_account(api_client, customer_id):
    """Tạo tài khoản đăng nhập cho khách hàng. Trả về mật khẩu tạm thời."""
    return api_client.post_data(f"customers/{customer_id}/account", data={})

def reset_customer_password(api_client, customer_id):
    """Đặt lại mật khẩu tài khoản khách hàng. Trả về mật khẩu tạm mới."""
    return api_client.post_data(f"customers/{customer_id}/account/reset-password", data={})

def get_suppliers(api_client, keyword=None, limit=500):
    """Lấy danh sách và đếm TỔNG SỐ nhà cung cấp. Trường 'total_records' chứa tổng số thực tế trong CSDL (không bị giới hạn bởi phân trang)."""
    params = {"per_page": limit}
    if keyword: params["search"] = keyword
    result = api_client.get_data("suppliers", params)
    if isinstance(result, dict):
        total = (result.get("meta") or {}).get("total") or len(result.get("data", []))
        result["total_records"] = total
        logger.info(f"DEBUG get_suppliers => total_records={total}, data_count={len(result.get('data', []))}")
    return result

def get_supplier_details(api_client, supplier_id):
    """Chi tiết nhà cung cấp."""
    return api_client.get_data(f"suppliers/{supplier_id}")

def get_supplier_invoices(api_client, supplier_id, year=None, quarter=None, status=None):
    """Lấy tổng hợp hóa đơn của một nhà cung cấp cụ thể."""
    params = {"year": year, "quarter": quarter, "status": status}
    params = {k: v for k, v in params.items() if v is not None}
    return api_client.get_data(f"suppliers/{supplier_id}/invoices/summary", params)

def create_supplier(api_client, supplier_name, is_foreign=False, **kwargs):
    """Tạo nhà cung cấp mới."""
    data = {"supplier_name": supplier_name, "is_foreign": is_foreign}
    data.update(kwargs)
    return api_client.post_data("suppliers", data=data, is_json=False)

def update_supplier(api_client, supplier_id, **kwargs):
    """Cập nhật thông tin nhà cung cấp."""
    data = {"_method": "PATCH"}
    data.update(kwargs)
    return api_client.post_data(f"suppliers/{supplier_id}", data=data, is_json=False)

def delete_supplier(api_client, supplier_id):
    """Xóa nhà cung cấp."""
    return api_client.delete_data(f"suppliers/{supplier_id}")


def search_partners_unified(api_client, keyword=None):
    """Tìm kiếm một công ty CỤ THỂ theo tên. Chỉ dùng khi đã biết tên công ty. KHÔNG dùng để đếm tổng số hay liệt kê danh sách."""
    customers = search_customers(api_client, keyword=keyword, limit=500)
    suppliers = get_suppliers(api_client, keyword=keyword, limit=500)
    
    total_c = customers.get("total_records", len(customers.get("data", []))) if isinstance(customers, dict) else 0
    total_s = suppliers.get("total_records", len(suppliers.get("data", []))) if isinstance(suppliers, dict) else 0
    
    return {
        "success": True,
        "total_customers": total_c,
        "customers": customers.get("data", []) if isinstance(customers, dict) else [],
        "total_suppliers": total_s,
        "suppliers": suppliers.get("data", []) if isinstance(suppliers, dict) else []
    }

def get_partners(api_client, keyword=None, customer_id=None, limit=500):
    """Danh sách tài khoản đối tác (partner)."""
    params = {"per_page": limit}
    if keyword: params["search"] = keyword
    if customer_id: params["customer_id"] = customer_id
    return api_client.get_data("partners", params)

def create_partner(api_client, customer_id, first_name, last_name, email, role_id, password, phone=None, is_active=True):
    """Tạo tài khoản partner mới."""
    data = {"customer_id": customer_id, "first_name": first_name, "last_name": last_name, "email": email, "role_id": role_id, "password": password, "is_active": is_active}
    if phone: data["phone"] = phone
    return api_client.post_data("partners", data)

def get_partner_details(api_client, partner_id):
    """Chi tiết tài khoản partner."""
    return api_client.get_data(f"partners/{partner_id}")

def update_partner(api_client, partner_id, **kwargs):
    """Cập nhật thông tin partner."""
    return api_client.patch_data(f"partners/{partner_id}", data=kwargs)

def delete_partner(api_client, partner_id):
    """Xóa tài khoản partner."""
    return api_client.delete_data(f"partners/{partner_id}")

def search_partners(api_client, keyword=None, limit=25):
    """Tìm kiếm tài khoản partner theo tên (autocomplete). KHÔNG dùng hàm này để đếm tổng số khách hàng hoặc nhà cung cấp."""
    if not keyword:
        return {"data": [], "total_records": 0}
    return api_client.get_data("partners/search", {"q": keyword, "limit": limit})

# --- CONTRACTS & OTHERS ---

def get_contracts(api_client, type="sale", limit=500):
    """Danh sách hợp đồng."""
    return api_client.get_data(f"contracts/{type}", {"per_page": limit})

def get_sale_contract_details(api_client, contract_id):
    """Xem chi tiết hợp đồng bán."""
    return api_client.get_data(f"contracts/sale/{contract_id}")

def create_sale_contract(api_client, name, contract_number, customer_id, signed_date, start_date, total_value, **kwargs):
    """Tạo hợp đồng bán ra."""
    data = {"name": name, "contract_number": contract_number, "customer_id": customer_id, "signed_date": signed_date, "start_date": start_date, "total_value": total_value}
    data.update(kwargs)
    return api_client.post_data("contracts/sale", data=data)

def update_sale_contract(api_client, contract_id, **kwargs):
    """Cập nhật hợp đồng bán ra."""
    return api_client.patch_data(f"contracts/sale/{contract_id}", data=kwargs)

def delete_sale_contract(api_client, contract_id):
    """Xóa hợp đồng bán ra."""
    return api_client.delete_data(f"contracts/sale/{contract_id}")

def get_sale_contract_invoices(api_client, contract_id):
    """Lấy danh sách hóa đơn của hợp đồng bán."""
    return api_client.get_data(f"contracts/sale/{contract_id}/invoices")

def upload_sale_contract_attachment(api_client, contract_id, file_path):
    """Tải tệp đính kèm lên hợp đồng bán ra."""
    try:
        with open(file_path, "rb") as f:
            return api_client.post_data(f"contracts/sale/{contract_id}/attachments", is_json=False, files={"file": f})
    except Exception as e:
        return {"error": str(e)}

def delete_sale_contract_attachment(api_client, attachment_id):
    """Xóa tệp đính kèm hợp đồng bán."""
    return api_client.delete_data(f"contracts/sale/attachments/{attachment_id}")

def get_purchase_contract_details(api_client, contract_id):
    """Xem chi tiết hợp đồng mua."""
    return api_client.get_data(f"contracts/purchase/{contract_id}")

def create_purchase_contract(api_client, name, contract_number, supplier_id, signed_date, start_date, total_value, **kwargs):
    """Tạo hợp đồng mua hàng."""
    data = {"name": name, "contract_number": contract_number, "supplier_id": supplier_id, "signed_date": signed_date, "start_date": start_date, "total_value": total_value}
    data.update(kwargs)
    return api_client.post_data("contracts/purchase", data=data)

def update_purchase_contract(api_client, contract_id, **kwargs):
    """Cập nhật hợp đồng mua hàng."""
    return api_client.patch_data(f"contracts/purchase/{contract_id}", data=kwargs)

def delete_purchase_contract(api_client, contract_id):
    """Xóa hợp đồng mua hàng."""
    return api_client.delete_data(f"contracts/purchase/{contract_id}")

def get_purchase_contract_invoices(api_client, contract_id):
    """Lấy danh sách hóa đơn của hợp đồng mua."""
    return api_client.get_data(f"contracts/purchase/{contract_id}/invoices")

def get_contract_attachments(api_client, contract_type, contract_id):
    """Lấy file đính kèm của hợp đồng."""
    return api_client.get_data(f"contracts/{contract_type}/{contract_id}/attachments")

def upload_purchase_contract_attachment(api_client, contract_id, file_path):
    """Tải tệp đính kèm lên hợp đồng mua hàng."""
    try:
        with open(file_path, "rb") as f:
            return api_client.post_data(f"contracts/purchase/{contract_id}/attachments", is_json=False, files={"file": f})
    except Exception as e:
        return {"error": str(e)}

def delete_purchase_contract_attachment(api_client, attachment_id):
    """Xóa tệp đính kèm hợp đồng mua."""
    return api_client.delete_data(f"contracts/purchase/attachments/{attachment_id}")

def get_purchase_orders(api_client, limit=500):
    """Danh sách lệnh mua."""
    return api_client.get_data("purchase-orders", {"per_page": limit})

def get_purchase_order_details(api_client, po_id):
    """Chi tiết lệnh mua."""
    return api_client.get_data(f"purchase-orders/{po_id}")

def create_purchase_order(api_client, order_number, supplier_id, order_date, expected_delivery_date, status="pending", **kwargs):
    """Tạo lệnh mua hàng."""
    data = {"order_number": order_number, "supplier_id": supplier_id, "order_date": order_date, "expected_delivery_date": expected_delivery_date, "status": status}
    data.update(kwargs)
    return api_client.post_data("purchase-orders", data=data)

def update_purchase_order(api_client, po_id, **kwargs):
    """Cập nhật lệnh mua hàng."""
    return api_client.patch_data(f"purchase-orders/{po_id}", data=kwargs)

def delete_purchase_order(api_client, po_id):
    """Xóa lệnh mua hàng."""
    return api_client.delete_data(f"purchase-orders/{po_id}")

def approve_purchase_order(api_client, po_id):
    """Duyệt lệnh mua (chỉ khi đang pending)."""
    return api_client.post_data(f"purchase-orders/{po_id}/approve", {})

def reject_purchase_order(api_client, po_id):
    """Huỷ lệnh mua (chỉ khi đang pending)."""
    return api_client.post_data(f"purchase-orders/{po_id}/reject", {})

def link_contract_to_purchase_order(api_client, po_id, contract_id):
    """Gắn/bỏ gắn hợp đồng cho lệnh mua."""
    return api_client.patch_data(f"purchase-orders/{po_id}/contract", data={"contract_id": contract_id})

def get_quotations(api_client, limit=500):
    """Danh sách báo giá."""
    return api_client.get_data("quotations", {"per_page": limit})

def create_quotation(api_client, **kwargs):
    """Tạo báo giá."""
    return api_client.post_data("quotations", data=kwargs)

def get_quotation_details(api_client, quotation_id):
    """Chi tiết báo giá."""
    return api_client.get_data(f"quotations/{quotation_id}")

def update_quotation(api_client, quotation_id, **kwargs):
    """Cập nhật báo giá."""
    return api_client.patch_data(f"quotations/{quotation_id}", data=kwargs)

def delete_quotation(api_client, quotation_id):
    """Xóa báo giá."""
    return api_client.delete_data(f"quotations/{quotation_id}")

def approve_quotation(api_client, quotation_id):
    """Duyệt báo giá và tạo hóa đơn bán ra."""
    return api_client.post_data(f"quotations/{quotation_id}/approve", {})

def get_roles(api_client, page=1, limit=500, search=None, sort_by=None, sort_dir="asc"):
    """Danh sách vai trò."""
    params = {"page": page, "per_page": limit}
    if search: params["search"] = search
    if sort_by: params["sort_by"] = sort_by
    if sort_dir: params["sort_dir"] = sort_dir
    return api_client.get_data("roles", params)

def create_role(api_client, code, name, description=None, permissions=None):
    """Tạo vai trò mới."""
    data = {"code": code, "name": name}
    if description: data["description"] = description
    if permissions: data["permissions"] = permissions
    return api_client.post_data("roles", data=data)

def get_role_details(api_client, role_id):
    """Chi tiết vai trò."""
    return api_client.get_data(f"roles/{role_id}")

def update_role(api_client, role_id, code=None, name=None, description=None, permissions=None):
    """Cập nhật vai trò."""
    data = {}
    if code: data["code"] = code
    if name: data["name"] = name
    if description is not None: data["description"] = description
    if permissions is not None: data["permissions"] = permissions
    return api_client.patch_data(f"roles/{role_id}", data=data)

def delete_role(api_client, role_id):
    """Xóa vai trò."""
    return api_client.delete_data(f"roles/{role_id}")

def get_roles_permissions(api_client):
    """Tra cứu danh sách quyền hạn."""
    return api_client.get_data("roles/permissions")

def get_profile_info(api_client):
    """Thông tin cá nhân/công ty."""
    return api_client.get_data("profile")

def update_profile_user(api_client, first_name=None, last_name=None, phone=None):
    """Cập nhật hồ sơ cá nhân của người dùng hiện tại."""
    data = {}
    if first_name: data["first_name"] = first_name
    if last_name: data["last_name"] = last_name
    if phone: data["phone"] = phone
    # Spec says multipart/form-data for profile updates
    return api_client.put_data("profile/user", data, is_json=False)

def update_profile_company(api_client, company_name=None, address=None, phone=None, email=None, tax_id=None, bank_account=None, bank_code=None, bank_name=None, bank_logo=None):
    """Cập nhật thông tin công ty của người dùng hiện tại."""
    data = {}
    if company_name: data["company_name"] = company_name
    if address: data["address"] = address
    if phone: data["phone"] = phone
    if email: data["email"] = email
    if tax_id: data["tax_id"] = tax_id
    if bank_account: data["bank_account"] = bank_account
    if bank_code: data["bank_code"] = bank_code
    if bank_name: data["bank_name"] = bank_name
    if bank_logo: data["bank_logo"] = bank_logo
    # Usually company profile updates also support/expect multipart if they allow logo uploads
    return api_client.put_data("profile/company", data, is_json=False)

def get_support_tickets(api_client, page=1, limit=500, search=None, status=None, priority=None, assigned_to=None, sort_by="created_at", sort_dir="desc"):
    """Danh sách đơn hỗ trợ."""
    params = {"page": page, "per_page": limit, "sort_by": sort_by, "sort_dir": sort_dir}
    if search: params["search"] = search
    if status: params["status"] = status
    if priority: params["priority"] = priority
    if assigned_to: params["assigned_to"] = assigned_to
    return api_client.get_data("support-tickets", params)

def get_support_ticket_details(api_client, ticket_id):
    """Chi tiết đơn hỗ trợ."""
    return api_client.get_data(f"support-tickets/{ticket_id}")

def create_support_ticket(api_client, title, contact_name, company_name, status, priority, content, **kwargs):
    """Tạo đơn hỗ trợ mới."""
    data = {"title": title, "contact_name": contact_name, "company_name": company_name, "status": status, "priority": priority, "content": content}
    data.update(kwargs)
    return api_client.post_data("support-tickets", data=data, is_json=False)

def update_support_ticket(api_client, ticket_id, **kwargs):
    """Cập nhật đơn hỗ trợ."""
    data = {"_method": "PATCH"}
    data.update(kwargs)
    return api_client.post_data(f"support-tickets/{ticket_id}", data=data, is_json=False)

def delete_support_ticket(api_client, ticket_id):
    """Xóa đơn hỗ trợ."""
    return api_client.delete_data(f"support-tickets/{ticket_id}")

def delete_support_ticket_attachment(api_client, file_id):
    """Xóa tệp đính kèm của đơn hỗ trợ."""
    return api_client.delete_data(f"support-tickets/files/{file_id}")


# --- CATEGORIES ---

def get_categories(api_client):
    """Lấy danh sách các danh mục."""
    return api_client.get_data("categories")

def get_category_details(api_client, category_id):
    """Xem chi tiết một danh mục."""
    return api_client.get_data(f"categories/{category_id}")

def create_category(api_client, name, keywords=""):
    """Tạo mới một danh mục."""
    return api_client.post_data("categories", {"name": name, "keywords": keywords})

def update_category(api_client, category_id, name=None, keywords=None):
    """Cập nhật thông tin danh mục."""
    data = {}
    if name: data["name"] = name
    if keywords: data["keywords"] = keywords
    return api_client.patch_data(f"categories/{category_id}", data)

def delete_category(api_client, category_id):
    """Xóa một danh mục."""
    return api_client.delete_data(f"categories/{category_id}")

# --- OTHERS ---

def get_users(api_client, page=1, limit=500, search=None, role_id=None, is_active=None, sort_by=None, sort_dir=None):
    """Lấy danh sách và đếm TỔNG SỐ người dùng (nhân viên) hệ thống. Trường 'total_records' chứa tổng số thực tế trong CSDL (không bị giới hạn bởi phân trang)."""
    params = {"page": page, "per_page": limit}
    if search: params["search"] = search
    if role_id: params["role_id"] = role_id
    if is_active is not None: params["is_active"] = is_active
    if sort_by: params["sort_by"] = sort_by
    if sort_dir: params["sort_dir"] = sort_dir
    result = api_client.get_data("users", params)
    
    if isinstance(result, dict):
        total = (result.get("meta") or {}).get("total") or len(result.get("data", []))
        result["total_records"] = total
        logger.info(f"DEBUG get_users => total_records={total}, data_count={len(result.get('data', []))}")
    return result

def create_user(api_client, first_name, last_name, email, password, role_id, **kwargs):
    """Tạo người dùng mới."""
    data = {"first_name": first_name, "last_name": last_name, "email": email, "password": password, "role_id": role_id}
    data.update(kwargs)
    return api_client.post_data("users", data=data, is_json=False)

def get_user_details(api_client, user_id):
    """Chi tiết người dùng."""
    return api_client.get_data(f"users/{user_id}")

def update_user(api_client, user_id, **kwargs):
    """Cập nhật người dùng."""
    data = {"_method": "PATCH"}
    data.update(kwargs)
    return api_client.post_data(f"users/{user_id}", data=data, is_json=False)

def delete_user(api_client, user_id):
    """Xóa người dùng."""
    return api_client.delete_data(f"users/{user_id}")

def get_notifications(api_client, type=None, is_read=None, limit=500):
    """Danh sách thông báo theo công ty. Có thể lọc theo loại (type) hoặc trạng thái đã đọc (is_read)."""
    params = {"per_page": limit}
    if type: params["type"] = type
    if is_read is not None: params["is_read"] = is_read
    return api_client.get_data("notifications", params)

def get_notification_details(api_client, notification_id):
    """Chi tiết một thông báo."""
    # Testing with trailing slash to avoid 404
    return api_client.get_data(f"notifications/{notification_id}/")

def mark_notification_read(api_client, notification_id):
    """Đánh dấu một thông báo là đã đọc."""
    return api_client.post_data(f"notifications/{notification_id}/read/", {})

def mark_all_notifications_read(api_client):
    """Đánh dấu tất cả thông báo là đã đọc."""
    return api_client.post_data("notifications/mark-all-read", {})

def get_settings(api_client):
    """Cấu hình hệ thống."""
    return api_client.get_data("settings")

def change_password(api_client, current_password, new_password, new_password_confirmation):
    """Đổi mật khẩu người dùng."""
    return api_client.post_data("settings/change-password", {"current_password": current_password, "new_password": new_password, "new_password_confirmation": new_password_confirmation})

def update_mail_settings(api_client, **kwargs):
    """Cập nhật cài đặt mail."""
    return api_client.put_data("settings/mail", data=kwargs)

def update_automation_settings(api_client, **kwargs):
    """Cập nhật cài đặt tự động."""
    return api_client.put_data("settings/automation", data=kwargs)

def update_general_settings(api_client, **kwargs):
    """Cập nhật cài đặt chung."""
    return api_client.put_data("settings/general", data=kwargs)

def clear_system_cache(api_client):
    """Xóa cache hệ thống."""
    return api_client.post_data("settings/cache/clear", {})

def optimize_system_cache(api_client):
    """Tạo cache tĩnh để tối ưu ứng dụng."""
    return api_client.post_data("settings/cache/optimize", {})

def restart_application(api_client):
    """Khởi động lại ứng dụng (làm mới cache & queue)."""
    return api_client.post_data("settings/restart", {})

# --- HR: EMPLOYEE CONTRACTS ---

def get_employee_contracts(api_client, page=1, limit=500, search=None, status=None, department_id=None, employee_id=None):
    """Danh sách hợp đồng lao động."""
    params = {"page": page, "per_page": limit}
    if search: params["search"] = search
    if status: params["status"] = status
    if department_id: params["department_id"] = department_id
    if employee_id: params["employee_id"] = employee_id
    return api_client.get_data("employee-contracts", params)

def create_employee_contract(api_client, employee_id, department_id, position_id, name, contract_number, type, status, signed_date, start_date, gross_salary, end_date=None, insurance_salary=None, salary_coefficient=None, dependent_count=None, content=None, terms=None):
    """Tạo hợp đồng lao động mới."""
    data = {
        "employee_id": employee_id, "department_id": department_id, "position_id": position_id,
        "name": name, "contract_number": contract_number, "type": type, "status": status,
        "signed_date": signed_date, "start_date": start_date, "gross_salary": gross_salary
    }
    if end_date: data["end_date"] = end_date
    if insurance_salary is not None: data["insurance_salary"] = insurance_salary
    if salary_coefficient is not None: data["salary_coefficient"] = salary_coefficient
    if dependent_count is not None: data["dependent_count"] = dependent_count
    if content: data["content"] = content
    if terms: data["terms"] = terms
    return api_client.post_data("employee-contracts", data=data, is_json=False)

def get_eligible_employees_for_contract(api_client):
    """Lấy danh sách nhân viên chưa có hợp đồng hiệu lực (form tạo hợp đồng)."""
    return api_client.get_data("employee-contracts/eligible-employees")

def check_employee_contract_status(api_client, employee_id):
    """Kiểm tra trạng thái hợp đồng của nhân viên."""
    return api_client.get_data(f"employee-contracts/check-employee/{employee_id}")

def get_employee_contract_details(api_client, contract_id):
    """Chi tiết hợp đồng lao động."""
    return api_client.get_data(f"employee-contracts/{contract_id}")

def update_employee_contract(api_client, contract_id, department_id=None, position_id=None, name=None, contract_number=None, type=None, status=None, signed_date=None, start_date=None, gross_salary=None, end_date=None, insurance_salary=None, salary_coefficient=None, dependent_count=None, content=None, terms=None):
    """Cập nhật hợp đồng lao động."""
    data = {"_method": "PUT"}
    if department_id is not None: data["department_id"] = department_id
    if position_id is not None: data["position_id"] = position_id
    if name: data["name"] = name
    if contract_number: data["contract_number"] = contract_number
    if type: data["type"] = type
    if status: data["status"] = status
    if signed_date: data["signed_date"] = signed_date
    if start_date: data["start_date"] = start_date
    if gross_salary is not None: data["gross_salary"] = gross_salary
    if end_date: data["end_date"] = end_date
    if insurance_salary is not None: data["insurance_salary"] = insurance_salary
    if salary_coefficient is not None: data["salary_coefficient"] = salary_coefficient
    if dependent_count is not None: data["dependent_count"] = dependent_count
    if content: data["content"] = content
    if terms: data["terms"] = terms
    return api_client.post_data(f"employee-contracts/{contract_id}", data=data, is_json=False)

def delete_employee_contract(api_client, contract_id):
    """Xóa hợp đồng lao động."""
    return api_client.delete_data(f"employee-contracts/{contract_id}")

def renew_employee_contract(api_client, contract_id, contract_number, name, type, signed_date, start_date, gross_salary, end_date=None, insurance_salary=None, content=None, terms=None):
    """Gia hạn / tạo hợp đồng thay thế."""
    data = {"contract_number": contract_number, "name": name, "type": type, "signed_date": signed_date, "start_date": start_date, "gross_salary": gross_salary}
    if end_date: data["end_date"] = end_date
    if insurance_salary is not None: data["insurance_salary"] = insurance_salary
    if content: data["content"] = content
    if terms: data["terms"] = terms
    return api_client.post_data(f"employee-contracts/{contract_id}/renew", data=data)

# --- HR: DEPARTMENTS ---

def get_departments(api_client, search=None, status=None, sort="id", direction="asc", limit=500, page=1):
    """Danh sách phòng ban."""
    params = {"per_page": limit, "page": page, "sort": sort, "direction": direction}
    if search: params["search"] = search
    if status: params["status"] = status
    return api_client.get_data("departments", params)

def create_department(api_client, name, description=None, email=None, phone=None, manager_id=None, status="active"):
    """Tạo phòng ban mới."""
    data = {"name": name, "status": status}
    if description: data["description"] = description
    if email: data["email"] = email
    if phone: data["phone"] = phone
    if manager_id: data["manager_id"] = manager_id
    return api_client.post_data("departments", data=data)

def get_department_details(api_client, department_id):
    """Chi tiết phòng ban."""
    return api_client.get_data(f"departments/{department_id}")

def update_department(api_client, department_id, name=None, description=None, email=None, phone=None, manager_id=None, status=None):
    """Cập nhật phòng ban."""
    data = {}
    if name: data["name"] = name
    if description: data["description"] = description
    if email: data["email"] = email
    if phone: data["phone"] = phone
    if manager_id is not None: data["manager_id"] = manager_id
    if status: data["status"] = status
    return api_client.put_data(f"departments/{department_id}", data=data)

def delete_department(api_client, department_id):
    """Xóa phòng ban."""
    return api_client.delete_data(f"departments/{department_id}")

def get_department_positions(api_client, department_id):
    """Danh sách chức vụ theo phòng ban."""
    return api_client.get_data(f"departments/{department_id}/positions")

# --- HR: POSITIONS ---

def get_positions(api_client, search=None, department_id=None, limit=100):
    """Danh sách chức vụ."""
    safe_limit = min(limit, 100)
    params = {"per_page": safe_limit}
    if search: params["search"] = search
    if department_id: params["department_id"] = department_id
    return api_client.get_data("positions", params)

def create_position(api_client, name, department_id):
    """Tạo chức vụ mới."""
    return api_client.post_data("positions", data={"name": name, "department_id": department_id})

def get_position_details(api_client, position_id):
    """Chi tiết chức vụ."""
    return api_client.get_data(f"positions/{position_id}")

def update_position(api_client, position_id, name=None, department_id=None):
    """Cập nhật chức vụ."""
    data = {}
    if name: data["name"] = name
    if department_id: data["department_id"] = department_id
    return api_client.put_data(f"positions/{position_id}", data=data)

def delete_position(api_client, position_id):
    """Xóa chức vụ."""
    return api_client.delete_data(f"positions/{position_id}")

# --- HR: EMPLOYEES ---

def get_employees(api_client, page=1, limit=100, search=None, status=None, department_id=None, position_id=None):
    """Danh sách nhân viên."""
    safe_limit = min(limit, 100)
    params = {"page": page, "per_page": safe_limit}
    if search: params["search"] = search
    if status: params["status"] = status
    if department_id: params["department_id"] = department_id
    if position_id: params["position_id"] = position_id
    return api_client.get_data("employees", params)

def create_employee(api_client, full_name, employee_code, department_id, position_id, **kwargs):
    """Tạo nhân viên mới."""
    data = {"full_name": full_name, "employee_code": employee_code, "department_id": department_id, "position_id": position_id}
    data.update(kwargs)
    return api_client.post_data("employees", data=data, is_json=False)

def get_employee_details(api_client, employee_id):
    """Chi tiết nhân viên."""
    return api_client.get_data(f"employees/{employee_id}")

def update_employee(api_client, employee_id, **kwargs):
    """Cập nhật nhân viên."""
    data = {"_method": "PUT"}
    data.update(kwargs)
    return api_client.post_data(f"employees/{employee_id}", data=data, is_json=False)

def delete_employee(api_client, employee_id):
    """Xóa nhân viên."""
    return api_client.delete_data(f"employees/{employee_id}")

def get_employee_contracts_history(api_client, employee_id):
    """Danh sách hợp đồng của nhân viên."""
    return api_client.get_data(f"employees/{employee_id}/contracts")

def get_employee_payroll_history(api_client, employee_id):
    """Lịch sử lương của nhân viên."""
    return api_client.get_data(f"employees/{employee_id}/payroll")

# --- HR: PAYROLL ---

def get_payrolls(api_client, page=1, limit=500, year=None, month=None, status=None, department_id=None, employee_id=None, search=None):
    """Danh sách phiếu lương."""
    params = {"page": page, "per_page": limit}
    if year: params["year"] = year
    if month: params["month"] = month
    if status: params["status"] = status
    if department_id: params["department_id"] = department_id
    if employee_id: params["employee_id"] = employee_id
    if search: params["search"] = search
    return api_client.get_data("payroll", params)

def create_payroll(api_client, employee_id, year, month, gross_salary, **kwargs):
    """Tạo phiếu lương cho một nhân viên."""
    data = {"employee_id": employee_id, "year": year, "month": month, "gross_salary": gross_salary}
    data.update(kwargs)
    return api_client.post_data("payroll", data=data)

def get_payroll_batch_preview(api_client, year, month, department_id=None):
    """Xem trước dữ liệu bảng lương theo kỳ (để tạo batch)."""
    params = {"year": year, "month": month}
    if department_id: params["department_id"] = department_id
    return api_client.get_data("payroll/batch-preview", params)

def get_payroll_details(api_client, payroll_id):
    """Chi tiết phiếu lương."""
    return api_client.get_data(f"payroll/{payroll_id}")

def get_payroll_summary(api_client, year=None, month=None, department_id=None):
    """Tổng hợp bảng lương: tổng phụ cấp (allowances_total), tổng lương gross/net, tổng BHXH từ TẤT CẢ phiếu lương.
    Dùng hàm này khi hỏi 'tổng phụ cấp', 'cơ cấu chi phí nhân sự', 'tổng BHXH', 'tổng lương'.
    Kết quả: total_allowance = tổng phụ cấp; total_net = tổng lương thực nhận; total_gross = lương cơ bản; total_bh_employee = BHXH phía nhân viên."""
    params = {"per_page": 500}
    if year: params["year"] = year
    if month: params["month"] = month
    if department_id: params["department_id"] = department_id
    res = api_client.get_data("payroll", params)
    
    records = res.get("data", []) if isinstance(res, dict) else []
    
    total_gross = 0
    total_net = 0
    total_allowance = 0
    total_bh_employee = 0
    count = len(records)
    
    for r in records:
        pid = r.get("id")
        # Lấy thêm chi tiết từng phiếu để có allowances_total
        detail_res = api_client.get_data(f"payroll/{pid}")
        detail = detail_res.get("data", detail_res) if isinstance(detail_res, dict) else {}
        
        total_gross += float(detail.get("gross_salary") or r.get("gross_salary") or 0)
        total_net += float(detail.get("net_salary") or r.get("net_salary") or 0)
        # field chính xác là allowances_total (từ API detail)
        total_allowance += float(detail.get("allowances_total") or 0)
        total_bh_employee += float(detail.get("total_insurance_employee") or detail.get("social_insurance_employee", 0) or 0)
    
    return {
        "success": True,
        "count": count,
        "year": year,
        "month": month,
        "total_gross": total_gross,
        "total_net": total_net,
        "total_allowance": total_allowance,
        "total_bh_employee": total_bh_employee,
    }

def update_payroll(api_client, payroll_id, **kwargs):
    """Cập nhật phiếu lương (chỉ ở trạng thái nháp)."""
    return api_client.put_data(f"payroll/{payroll_id}", data=kwargs)

def delete_payroll(api_client, payroll_id):
    """Xóa phiếu lương (chỉ ở trạng thái nháp, tháng hiện tại)."""
    return api_client.delete_data(f"payroll/{payroll_id}")

def create_payroll_batch(api_client, year, month, items):
    """Tạo bảng lương hàng loạt cho một kỳ."""
    data = {"year": year, "month": month, "items": items}
    return api_client.post_data("payroll/batch", data=data)

def confirm_payroll(api_client, payroll_id):
    """Xác nhận phiếu lương."""
    return api_client.post_data(f"payroll/{payroll_id}/confirm", {})

# --- UTILS & MAPPING ---

def get_tool_schemas():
    return [
        {"type": "function", "function": {"name": "get_current_user", "description": "Lấy thông tin user đang đăng nhập hiện tại (id, họ tên, email, vai trò, công ty).", "parameters": {"type": "object", "properties": {}}}},
        {"type": "function", "function": {"name": "logout", "description": "Đăng xuất khỏi hệ thống, thu hồi access token hiện tại.", "parameters": {"type": "object", "properties": {}}}},
        {"type": "function", "function": {"name": "reset_dashboard_cache", "description": "Làm mới cache thống kê dashboard để lấy dữ liệu mới nhất.", "parameters": {"type": "object", "properties": {}}}},
        {"type": "function", "function": {"name": "get_dashboard_stats", "description": "Lấy thống kê tổng quan (doanh thu, lợi nhuận, tổng số lượng hóa đơn bán/mua) theo năm hoặc quý.", "parameters": {"type": "object", "properties": {"year": {"type": "integer"}, "quarter": {"type": "integer"}}}}},
        {"type": "function", "function": {"name": "get_dashboard_overview", "description": "Lấy dữ liệu tổng quan chi tiết theo từng tháng trong năm.", "parameters": {"type": "object", "properties": {"year": {"type": "integer"}}, "required": ["year"]}}},
        {"type": "function", "function": {"name": "get_inventory_report", "description": "Lấy danh sách hàng hóa/tồn kho thực tế của một năm/tháng cụ thể. Hỗ trợ lấy tới 500 mặt hàng.", "parameters": {"type": "object", "properties": {"year": {"type": "integer"}, "month": {"type": "integer"}, "tab": {"type": "string", "enum": ["physical", "service"]}, "page": {"type": "integer", "description": "Số trang cần lấy."}}}}},
        {"type": "function", "function": {"name": "search_products", "description": "Tìm kiếm sản phẩm chi tiết.", "parameters": {"type": "object", "properties": {"keyword": {"type": "string"}, "category": {"type": "integer"}, "year": {"type": "integer"}, "month": {"type": "integer"}, "tab": {"type": "string"}}}}},
        {"type": "function", "function": {"name": "get_product_details", "description": "Xem chi tiết một sản phẩm.", "parameters": {"type": "object", "properties": {"product_id": {"type": "integer"}}, "required": ["product_id"]}}},
        {"type": "function", "function": {"name": "get_product_price_history", "description": "Xem lịch sử giá của sản phẩm.", "parameters": {"type": "object", "properties": {"product_id": {"type": "integer"}}, "required": ["product_id"]}}},
        {"type": "function", "function": {"name": "get_product_movements", "description": "Xem lịch sử nhập kho (purchase movements).", "parameters": {"type": "object", "properties": {"product_id": {"type": "integer"}}, "required": ["product_id"]}}},
        {"type": "function", "function": {"name": "get_aggregated_items_report", "description": "Tạo báo cáo chi tiết các mặt hàng (tổng hợp từ hóa đơn).", "parameters": {"type": "object", "properties": {"invoice_type": {"type": "string", "enum": ["sale", "purchase"]}, "year": {"type": "integer"}, "quarter": {"type": "integer"}}, "required": ["invoice_type"]}}},
        {"type": "function", "function": {"name": "get_invoice_details", "description": "Xem chi tiết các mặt hàng bên trong một hóa đơn.", "parameters": {"type": "object", "properties": {"invoice_type": {"type": "string", "enum": ["sale", "purchase"]}, "invoice_id": {"type": "integer"}}, "required": ["invoice_type", "invoice_id"]}}},
        {"type": "function", "function": {"name": "get_invoice_attachments", "description": "Lấy danh sách file đính kèm của hóa đơn.", "parameters": {"type": "object", "properties": {"invoice_type": {"type": "string", "enum": ["sale", "purchase"]}, "invoice_id": {"type": "integer"}}, "required": ["invoice_type", "invoice_id"]}}},
        {"type": "function", "function": {"name": "get_sale_contract_details", "description": "Xem chi tiết hợp đồng bán.", "parameters": {"type": "object", "properties": {"contract_id": {"type": "integer"}}, "required": ["contract_id"]}}},
        {"type": "function", "function": {"name": "get_purchase_contract_details", "description": "Xem chi tiết hợp đồng mua.", "parameters": {"type": "object", "properties": {"contract_id": {"type": "integer"}}, "required": ["contract_id"]}}},
        {"type": "function", "function": {"name": "get_contract_attachments", "description": "Lấy file đính kèm của hợp đồng.", "parameters": {"type": "object", "properties": {"contract_type": {"type": "string", "enum": ["sale", "purchase"]}, "contract_id": {"type": "integer"}}, "required": ["contract_type", "contract_id"]}}},
        {"type": "function", "function": {"name": "get_roles_permissions", "description": "Tra cứu danh sách quyền hạn.", "parameters": {"type": "object", "properties": {}}}},
        {"type": "function", "function": {"name": "search_customers", "description": "Lấy danh sách khách hàng và đếm tổng số. Trường 'total_records' trong kết quả chứa TỔNG SỐ khách hàng thực tế (dùng để trả lời câu hỏi 'có bao nhiêu khách hàng').", "parameters": {"type": "object", "properties": {"keyword": {"type": "string", "description": "Từ khóa tìm kiếm (tùy chọn, để trống để lấy tất cả)"}, "limit": {"type": "integer", "description": "Số bản ghi mỗi trang"}}}}},
        {"type": "function", "function": {"name": "get_suppliers", "description": "Lấy danh sách nhà cung cấp và đếm tổng số. Trường 'total_records' trong kết quả chứa TỔNG SỐ nhà cung cấp thực tế (dùng để trả lời câu hỏi 'có bao nhiêu nhà cung cấp').", "parameters": {"type": "object", "properties": {"keyword": {"type": "string", "description": "Từ khóa tìm kiếm (tùy chọn, để trống để lấy tất cả)"}, "limit": {"type": "integer", "description": "Số bản ghi mỗi trang"}}}}},
        {"type": "function", "function": {"name": "search_partners_unified", "description": "Tìm kiếm một CÔNG TY CỤ THỂ theo tên trong cả danh sách khách hàng và nhà cung cấp. CHỈ dùng khi đã biết tên công ty. KHÔNG dùng để đếm tổng hay liệt kê toàn bộ.", "parameters": {"type": "object", "properties": {"keyword": {"type": "string", "description": "Tên công ty cần tìm"}}, "required": ["keyword"]}}},
        {"type": "function", "function": {"name": "get_partners", "description": "Danh sách tài khoản đối tác (partner).", "parameters": {"type": "object", "properties": {"search": {"type": "string"}, "customer_id": {"type": "integer"}, "limit": {"type": "integer"}}}}},
        {"type": "function", "function": {"name": "get_partner_details", "description": "Chi tiết tài khoản partner.", "parameters": {"type": "object", "properties": {"partner_id": {"type": "integer"}}, "required": ["partner_id"]}}},
        {"type": "function", "function": {"name": "search_partners", "description": "Tìm kiếm partner (autocomplete).", "parameters": {"type": "object", "properties": {"keyword": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["keyword"]}}},
        {"type": "function", "function": {"name": "get_customer_invoices", "description": "Lấy tổng hợp thống kê hóa đơn của một khách hàng (tổng tiền, số lượng...).", "parameters": {"type": "object", "properties": {"customer_id": {"type": "integer"}, "year": {"type": "integer"}, "status": {"type": "string"}}, "required": ["customer_id"]}}},
        {"type": "function", "function": {"name": "get_supplier_invoices", "description": "Lấy tổng hợp thống kê hóa đơn của một nhà cung cấp (tổng tiền, số lượng...).", "parameters": {"type": "object", "properties": {"supplier_id": {"type": "integer"}, "year": {"type": "integer"}, "status": {"type": "string"}}, "required": ["supplier_id"]}}},
        {"type": "function", "function": {"name": "get_customer_account", "description": "Xem thông tin tài khoản đối tác của khách hàng.", "parameters": {"type": "object", "properties": {"customer_id": {"type": "integer"}}, "required": ["customer_id"]}}},
        {"type": "function", "function": {"name": "reset_customer_password", "description": "Đặt lại mật khẩu tài khoản khách hàng.", "parameters": {"type": "object", "properties": {"customer_id": {"type": "integer"}}, "required": ["customer_id"]}}},
        {"type": "function", "function": {"name": "get_customer_details", "description": "Chi tiết khách hàng.", "parameters": {"type": "object", "properties": {"customer_id": {"type": "integer"}}, "required": ["customer_id"]}}},
        {"type": "function", "function": {"name": "get_supplier_details", "description": "Chi tiết nhà cung cấp.", "parameters": {"type": "object", "properties": {"supplier_id": {"type": "integer"}}, "required": ["supplier_id"]}}},
        {"type": "function", "function": {"name": "get_purchase_order_details", "description": "Chi tiết lệnh mua.", "parameters": {"type": "object", "properties": {"po_id": {"type": "integer"}}, "required": ["po_id"]}}},
        {"type": "function", "function": {"name": "get_quotation_details", "description": "Chi tiết báo giá.", "parameters": {"type": "object", "properties": {"quotation_id": {"type": "integer"}}, "required": ["quotation_id"]}}},
        {"type": "function", "function": {"name": "get_sale_invoices", "description": "Danh sách hóa đơn bán ra. Dùng trường 'total_records' để đếm tổng số. Status thường là 'pending' (chưa duyệt), 'approved' (đã duyệt).", "parameters": {"type": "object", "properties": {"status": {"type": "string", "enum": ["pending", "approved", "rejected", "paid"]}, "year": {"type": "integer"}, "month": {"type": "integer", "description": "Tháng cần lọc (1-12)"}, "quarter": {"type": "integer"}}}}},
        {"type": "function", "function": {"name": "get_purchase_invoices", "description": "Danh sách hóa đơn mua vào. Dùng trường 'total_records' để đếm tổng số. Status thường là 'pending' (chưa duyệt), 'approved' (đã duyệt).", "parameters": {"type": "object", "properties": {"status": {"type": "string", "enum": ["pending", "approved", "rejected", "paid"]}, "year": {"type": "integer"}, "month": {"type": "integer", "description": "Tháng cần lọc (1-12)"}, "quarter": {"type": "integer"}}}}},
        {"type": "function", "function": {"name": "get_profile_info", "description": "Thông tin cá nhân/công ty.", "parameters": {"type": "object", "properties": {}}}},
        {"type": "function", "function": {"name": "get_revenue_by_year_manual", "description": "Tính toán doanh thu thực tế thủ công.", "parameters": {"type": "object", "properties": {"year": {"type": "integer"}}, "required": ["year"]}}},
        {"type": "function", "function": {"name": "get_categories", "description": "Lấy danh sách các danh mục.", "parameters": {"type": "object", "properties": {}}}},
        {"type": "function", "function": {"name": "get_category_details", "description": "Xem chi tiết một danh mục.", "parameters": {"type": "object", "properties": {"category_id": {"type": "integer"}}, "required": ["category_id"]}}},
        {"type": "function", "function": {"name": "get_support_tickets", "description": "Danh sách đơn hỗ trợ.", "parameters": {"type": "object", "properties": {"page": {"type": "integer"}, "limit": {"type": "integer"}, "search": {"type": "string"}, "status": {"type": "string"}, "priority": {"type": "string"}, "assigned_to": {"type": "integer"}}}}},
        {"type": "function", "function": {"name": "get_support_ticket_details", "description": "Chi tiết đơn hỗ trợ.", "parameters": {"type": "object", "properties": {"ticket_id": {"type": "integer"}}, "required": ["ticket_id"]}}},
        {"type": "function", "function": {"name": "create_support_ticket", "description": "Tạo đơn hỗ trợ mới.", "parameters": {"type": "object", "properties": {"title": {"type": "string"}, "contact_name": {"type": "string"}, "company_name": {"type": "string"}, "status": {"type": "string"}, "priority": {"type": "string"}, "content": {"type": "string"}}, "required": ["title", "contact_name", "company_name", "status", "priority", "content"]}}},
        {"type": "function", "function": {"name": "get_users", "description": "Lấy danh sách và đếm TỔNG SỐ người dùng (nhân viên) hệ thống. Trường 'total_records' chứa tổng số thực tế.", "parameters": {"type": "object", "properties": {"page": {"type": "integer"}, "limit": {"type": "integer"}, "search": {"type": "string"}, "role_id": {"type": "integer"}, "is_active": {"type": "boolean"}}}}},
        {"type": "function", "function": {"name": "get_user_details", "description": "Chi tiết người dùng.", "parameters": {"type": "object", "properties": {"user_id": {"type": "integer"}}, "required": ["user_id"]}}},
        {"type": "function", "function": {"name": "get_notifications", "description": "Danh sách thông báo theo công ty. Có thể lọc theo loại hoặc trạng thái đọc.", "parameters": {"type": "object", "properties": {"type": {"type": "string", "description": "Lọc theo loại thông báo"}, "is_read": {"type": "string", "enum": ["true", "false"], "description": "Lọc theo trạng thái đã đọc"}, "limit": {"type": "integer", "description": "Số lượng thông báo mỗi trang (mặc định 500)"}}}}},
        {"type": "function", "function": {"name": "get_notification_details", "description": "Chi tiết một thông báo.", "parameters": {"type": "object", "properties": {"notification_id": {"type": "integer"}}, "required": ["notification_id"]}}},
        {"type": "function", "function": {"name": "mark_notification_read", "description": "Đánh dấu một thông báo là đã đọc.", "parameters": {"type": "object", "properties": {"notification_id": {"type": "integer"}}, "required": ["notification_id"]}}},
        {"type": "function", "function": {"name": "mark_all_notifications_read", "description": "Đánh dấu tất cả thông báo là đã đọc.", "parameters": {"type": "object", "properties": {}}}},
        {"type": "function", "function": {"name": "get_settings", "description": "Cấu hình hệ thống.", "parameters": {"type": "object", "properties": {}}}},

        {"type": "function", "function": {"name": "get_employee_contracts", "description": "Danh sách hợp đồng lao động, lọc theo trạng thái, phòng ban, hoặc nhân viên.", "parameters": {"type": "object", "properties": {"page": {"type": "integer"}, "limit": {"type": "integer"}, "search": {"type": "string"}, "status": {"type": "string", "enum": ["active", "expired"]}, "department_id": {"type": "integer"}, "employee_id": {"type": "integer"}}}}},
        {"type": "function", "function": {"name": "get_eligible_employees_for_contract", "description": "Lấy danh sách nhân viên chưa có hợp đồng hiệu lực.", "parameters": {"type": "object", "properties": {}}}},
        {"type": "function", "function": {"name": "check_employee_contract_status", "description": "Kiểm tra trạng thái hợp đồng của nhân viên.", "parameters": {"type": "object", "properties": {"employee_id": {"type": "integer"}}, "required": ["employee_id"]}}},
        {"type": "function", "function": {"name": "get_employee_contract_details", "description": "Chi tiết hợp đồng lao động.", "parameters": {"type": "object", "properties": {"contract_id": {"type": "integer"}}, "required": ["contract_id"]}}},
        {"type": "function", "function": {"name": "get_departments", "description": "Danh sách phòng ban.", "parameters": {"type": "object", "properties": {"search": {"type": "string"}, "status": {"type": "string", "enum": ["active", "inactive"]}, "limit": {"type": "integer"}}}}},
        {"type": "function", "function": {"name": "get_department_details", "description": "Chi tiết phòng ban.", "parameters": {"type": "object", "properties": {"department_id": {"type": "integer"}}, "required": ["department_id"]}}},
        {"type": "function", "function": {"name": "get_department_positions", "description": "Danh sách chức vụ theo phòng ban.", "parameters": {"type": "object", "properties": {"department_id": {"type": "integer"}}, "required": ["department_id"]}}},
        {"type": "function", "function": {"name": "get_employees", "description": "Danh sách nhân viên (phân trang).", "parameters": {"type": "object", "properties": {"page": {"type": "integer"}, "limit": {"type": "integer"}, "search": {"type": "string"}, "status": {"type": "string", "enum": ["active", "inactive", "terminated"]}, "department_id": {"type": "integer"}, "position_id": {"type": "integer"}}}}},
        {"type": "function", "function": {"name": "get_employee_details", "description": "Chi tiết nhân viên.", "parameters": {"type": "object", "properties": {"employee_id": {"type": "integer"}}, "required": ["employee_id"]}}},
        {"type": "function", "function": {"name": "get_employee_contracts_history", "description": "Danh sách hợp đồng của nhân viên.", "parameters": {"type": "object", "properties": {"employee_id": {"type": "integer"}}, "required": ["employee_id"]}}},
        {"type": "function", "function": {"name": "get_employee_payroll_history", "description": "Lịch sử lương của nhân viên.", "parameters": {"type": "object", "properties": {"employee_id": {"type": "integer"}}, "required": ["employee_id"]}}},
        {"type": "function", "function": {"name": "get_payrolls", "description": "Danh sách phiếu lương.", "parameters": {"type": "object", "properties": {"page": {"type": "integer"}, "limit": {"type": "integer"}, "year": {"type": "integer"}, "month": {"type": "integer"}, "status": {"type": "string", "enum": ["draft", "confirmed", "paid"]}, "department_id": {"type": "integer"}, "employee_id": {"type": "integer"}, "search": {"type": "string"}}}}},
        {"type": "function", "function": {"name": "get_payroll_batch_preview", "description": "Xem trước dữ liệu bảng lương theo kỳ (để tạo batch).", "parameters": {"type": "object", "properties": {"year": {"type": "integer"}, "month": {"type": "integer"}, "department_id": {"type": "integer"}}, "required": ["year", "month"]}}},
        {"type": "function", "function": {"name": "get_payroll_details", "description": "Chi tiết phiếu lương.", "parameters": {"type": "object", "properties": {"payroll_id": {"type": "integer"}}, "required": ["payroll_id"]}}},
        {"type": "function", "function": {"name": "get_payroll_summary", "description": "Tổng hợp bảng lương: tổng phụ cấp, tổng lương gross/net, tổng BHXH. Dùng khi hỏi 'Tổng phụ cấp là bao nhiêu', 'cơ cấu chi phí nhân sự', 'Tổng BHXH'. Kết quả trả về các trường: total_allowance, total_net, total_gross, total_bh_employee, total_bh_company.", "parameters": {"type": "object", "properties": {"year": {"type": "integer"}, "month": {"type": "integer"}, "department_id": {"type": "integer"}}}}},
        {"type": "function", "function": {"name": "get_positions", "description": "Danh sách chức vụ.", "parameters": {"type": "object", "properties": {"search": {"type": "string"}, "department_id": {"type": "integer"}, "limit": {"type": "integer"}}}}},
        {"type": "function", "function": {"name": "get_position_details", "description": "Chi tiết chức vụ.", "parameters": {"type": "object", "properties": {"position_id": {"type": "integer"}}, "required": ["position_id"]}}},
        {"type": "function", "function": {"name": "get_purchase_contract_invoices", "description": "Danh sách hóa đơn của hợp đồng mua.", "parameters": {"type": "object", "properties": {"contract_id": {"type": "integer"}}, "required": ["contract_id"]}}},
        {"type": "function", "function": {"name": "import_purchase_invoices", "description": "Tải file XML/ZIP để import hóa đơn mua vào.", "parameters": {"type": "object", "properties": {"file_path": {"type": "string", "description": "Đường dẫn tuyệt đối của file trên server"}}, "required": ["file_path"]}}},
        {"type": "function", "function": {"name": "import_sale_invoices", "description": "Tải file XML/ZIP để import hóa đơn bán ra.", "parameters": {"type": "object", "properties": {"file_path": {"type": "string", "description": "Đường dẫn tuyệt đối của file trên server"}}, "required": ["file_path"]}}},

        {"type": "function", "function": {"name": "get_sale_contract_invoices", "description": "Danh sách hóa đơn của hợp đồng bán.", "parameters": {"type": "object", "properties": {"contract_id": {"type": "integer"}}, "required": ["contract_id"]}}},

        {"type": "function", "function": {"name": "get_role_details", "description": "Chi tiết vai trò.", "parameters": {"type": "object", "properties": {"role_id": {"type": "integer"}}, "required": ["role_id"]}}},

        {"type": "function", "function": {"name": "get_contracts", "description": "Danh sách hợp đồng bán hoặc mua.", "parameters": {"type": "object", "properties": {"type": {"type": "string", "enum": ["sale", "purchase"], "description": "Loại hợp đồng: 'sale' (bán) hoặc 'purchase' (mua)"}}}}},

        {"type": "function", "function": {"name": "get_purchase_orders", "description": "Danh sách lệnh mua hàng.", "parameters": {"type": "object", "properties": {}}}},

        {"type": "function", "function": {"name": "get_quotations", "description": "Danh sách báo giá.", "parameters": {"type": "object", "properties": {}}}},

        {"type": "function", "function": {"name": "get_roles", "description": "Danh sách vai trò trong hệ thống.", "parameters": {"type": "object", "properties": {"search": {"type": "string"}}}}}
    ]

def execute_tool(tool_call, api_client):
    func_name = tool_call.function.name
    try:
        arguments = json.loads(tool_call.function.arguments)
    except json.JSONDecodeError:
        arguments = {}

    tools_map = {
        "get_current_user": get_current_user,
        "logout": logout,
        "reset_dashboard_cache": reset_dashboard_cache,
        "get_dashboard_stats": get_dashboard_stats,
        "get_dashboard_overview": get_dashboard_overview,
        "get_inventory_report": get_inventory_report,
        "search_products": search_products,
        "create_product": create_product,
        "update_product": update_product,
        "delete_product": delete_product,
        "get_product_details": get_product_details,
        "get_product_price_history": get_product_price_history,
        "get_product_movements": get_product_movements,
        "get_aggregated_items_report": get_aggregated_items_report,
        "get_invoice_details": get_invoice_details,
        "get_invoice_attachments": get_invoice_attachments,
        "get_sale_contract_details": get_sale_contract_details,
        "create_sale_contract": create_sale_contract,
        "update_sale_contract": update_sale_contract,
        "delete_sale_contract": delete_sale_contract,
        "get_sale_contract_invoices": get_sale_contract_invoices,
        "upload_sale_contract_attachment": upload_sale_contract_attachment,
        "delete_sale_contract_attachment": delete_sale_contract_attachment,
        "get_purchase_contract_details": get_purchase_contract_details,
        "get_contract_attachments": get_contract_attachments,
        "upload_purchase_contract_attachment": upload_purchase_contract_attachment,
        "delete_purchase_contract_attachment": delete_purchase_contract_attachment,
        "get_roles_permissions": get_roles_permissions,
        "search_partners_unified": search_partners_unified,
        "get_partners": get_partners,
        "create_partner": create_partner,
        "get_partner_details": get_partner_details,
        "update_partner": update_partner,
        "delete_partner": delete_partner,
        "search_partners": search_partners,
        "get_customer_invoices": get_customer_invoices,
        "get_supplier_invoices": get_supplier_invoices,
        "search_customers": search_customers,
        "create_customer": create_customer,
        "update_customer": update_customer,
        "update_customer": update_customer,
        "delete_customer": delete_customer,
        "get_customer_account": get_customer_account,
        "create_customer_account": create_customer_account,
        "reset_customer_password": reset_customer_password,
        "get_customer_details": get_customer_details,
        "get_suppliers": get_suppliers,
        "get_supplier_details": get_supplier_details,
        "create_supplier": create_supplier,
        "update_supplier": update_supplier,
        "delete_supplier": delete_supplier,
        "get_purchase_order_details": get_purchase_order_details,
        "get_quotation_details": get_quotation_details,
        "get_sale_invoices": get_sale_invoices,
        "get_purchase_invoices": get_purchase_invoices,
        "get_profile_info": get_profile_info,
        "update_profile_user": update_profile_user,
        "update_profile_company": update_profile_company,
        "get_revenue_by_year_manual": get_revenue_by_year_manual,
        "get_categories": get_categories,
        "get_category_details": get_category_details,
        "create_category": create_category,
        "update_category": update_category,
        "delete_category": delete_category,
        "get_roles": get_roles,
        "create_role": create_role,
        "get_role_details": get_role_details,
        "update_role": update_role,
        "delete_role": delete_role,
        "get_support_tickets": get_support_tickets,
        "get_support_ticket_details": get_support_ticket_details,
        "create_support_ticket": create_support_ticket,
        "update_support_ticket": update_support_ticket,
        "delete_support_ticket": delete_support_ticket,
        "delete_support_ticket_attachment": delete_support_ticket_attachment,
        "get_users": get_users,
        "create_user": create_user,
        "get_user_details": get_user_details,
        "update_user": update_user,
        "delete_user": delete_user,
        "get_notifications": get_notifications,
        "get_notification_details": get_notification_details,
        "mark_notification_read": mark_notification_read,
        "mark_all_notifications_read": mark_all_notifications_read,
        "get_settings": get_settings,
        "change_password": change_password,
        "update_mail_settings": update_mail_settings,
        "update_automation_settings": update_automation_settings,
        "update_general_settings": update_general_settings,
        "clear_system_cache": clear_system_cache,
        "optimize_system_cache": optimize_system_cache,
        "restart_application": restart_application,
        "get_contracts": get_contracts,
        "get_purchase_orders": get_purchase_orders,
        "get_quotations": get_quotations,
        "create_quotation": create_quotation,
        "update_quotation": update_quotation,
        "delete_quotation": delete_quotation,
        "approve_quotation": approve_quotation,
        "sync_inventory": sync_inventory,
        "get_employee_contracts": get_employee_contracts,
        "create_employee_contract": create_employee_contract,
        "get_eligible_employees_for_contract": get_eligible_employees_for_contract,
        "check_employee_contract_status": check_employee_contract_status,
        "get_employee_contract_details": get_employee_contract_details,
        "update_employee_contract": update_employee_contract,
        "delete_employee_contract": delete_employee_contract,
        "renew_employee_contract": renew_employee_contract,
        "get_departments": get_departments,
        "create_department": create_department,
        "get_department_details": get_department_details,
        "update_department": update_department,
        "delete_department": delete_department,
        "get_department_positions": get_department_positions,
        "get_employees": get_employees,
        "create_employee": create_employee,
        "get_employee_details": get_employee_details,
        "update_employee": update_employee,
        "delete_employee": delete_employee,
        "get_employee_contracts_history": get_employee_contracts_history,
        "get_employee_payroll_history": get_employee_payroll_history,
        "get_payroll_summary": get_payroll_summary,
        "get_payrolls": get_payrolls,
        "create_payroll": create_payroll,
        "get_payroll_batch_preview": get_payroll_batch_preview,
        "get_payroll_details": get_payroll_details,
        "update_payroll": update_payroll,
        "delete_payroll": delete_payroll,
        "create_payroll_batch": create_payroll_batch,
        "confirm_payroll": confirm_payroll,
        "get_positions": get_positions,
        "create_position": create_position,
        "get_position_details": get_position_details,
        "update_position": update_position,
        "delete_position": delete_position,
        "create_purchase_contract": create_purchase_contract,
        "update_purchase_contract": update_purchase_contract,
        "delete_purchase_contract": delete_purchase_contract,
        "get_purchase_contract_invoices": get_purchase_contract_invoices,
        "update_purchase_invoice_status": update_purchase_invoice_status,
        "bulk_update_purchase_invoice_status": bulk_update_purchase_invoice_status,
        "upload_purchase_invoice_attachment": upload_purchase_invoice_attachment,
        "delete_purchase_invoice_attachment": delete_purchase_invoice_attachment,
        "import_purchase_invoices": import_purchase_invoices,
        "update_sale_invoice_status": update_sale_invoice_status,
        "bulk_update_sale_invoice_status": bulk_update_sale_invoice_status,
        "upload_sale_invoice_attachment": upload_sale_invoice_attachment,
        "delete_sale_invoice_attachment": delete_sale_invoice_attachment,
        "import_sale_invoices": import_sale_invoices,
        "create_purchase_order": create_purchase_order,
        "update_purchase_order": update_purchase_order,
        "delete_purchase_order": delete_purchase_order,
        "approve_purchase_order": approve_purchase_order,
        "reject_purchase_order": reject_purchase_order,
        "link_contract_to_purchase_order": link_contract_to_purchase_order
    }
    
    if func_name in tools_map:
        # Convert ID arguments to integers if they are provided as strings
        id_keys = ['customer_id', 'supplier_id', 'product_id', 'invoice_id', 'contract_id', 'po_id', 'quotation_id', 'role_id', 'notification_id', 'category_id', 'partner_id', 'ticket_id', 'department_id', 'employee_id', 'payroll_id', 'position_id', 'attachment_id']
        if isinstance(arguments, dict):
            for key in id_keys:
                if key in arguments and arguments[key] is not None:
                    try:
                        arguments[key] = int(arguments[key])
                    except (ValueError, TypeError):
                        pass
        return tools_map[func_name](api_client, **arguments)
    else:
        return {"error": f"Unknown function: {func_name}"}
