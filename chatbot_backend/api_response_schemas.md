# API Response Schemas 

Tài liệu này định nghĩa cấu trúc dữ liệu trả về (Response Data) từ các API hệ thống ERP, hỗ trợ Chatbot AI hiểu và format dữ liệu hiển thị tốt nhất.

## 1. AuthUser
Thực thể mô tả thông tin người dùng đang đăng nhập:
- `id` (integer)
- `first_name` (string)
- `last_name` (string)
- `email` (string, định dạng email)
- `phone` (string, có thể null)
- `avatar` (string, có thể null)
- `is_active` (boolean)
- `company_id` (integer, có thể null)
- `company` (object, có thể null)
- `role` (object, có thể null)

## 2. PositionItem
Thực thể mô tả thông tin cơ bản của chức vụ (Position):
- `id` (integer)
- `name` (string)
- `employees_count` (integer)
- `department` (object, chứa id, name, code)
- `created_at` (datetime)

## 3. DepartmentItem
Thông tin cơ bản của 1 phòng ban trong list:
- `id` (integer)
- `name` (string)
- `code` (string)
- `description` (string, nullable)
- `email` (string, nullable)
- `phone` (string, nullable)
- `status` (string Enum)
- `employees_count` (integer)
- `manager` (object chứa id, full_name, employee_code, nullable)
- `created_at` (datetime)

## 4. DepartmentDetail
Thông tin chi tiết của phòng ban (bao gồm các trường của Item):
- *(Giống hệt DepartmentItem)*

## 5. ContractItem
Thông tin cơ bản của hợp đồng lao động:
- `id` (integer)
- `contract_number` (string)
- `name` (string)
- `type` (string Enum: 3 loại)
- `status` (string Enum: active, expired)
- `signed_date` (date)
- `start_date` (date)
- `end_date` (date, nullable)
- `gross_salary` (float)
- `employee_id` (integer)
- `employee_name` (string)
- `department_id` (integer), `department_name` (string)
- `position_id` (integer), `position_name` (string)
- `created_at` (datetime)

## 6. ContractDetail
Thông tin đầy đủ của hợp đồng thêm các trường:
- (Kế thừa ContractItem)
- `insurance_salary` (float, nullable)
- `salary_coefficient` (float, nullable)
- `dependent_count` (integer, nullable)
- `content` (string, nullable)
- `terms` (string, nullable)
- `file_path` (string, đính kèm, nullable)
- `updated_at` (datetime)

## 7. EmployeeItem
Thông tin cơ bản nhân viên trong danh sách:
- `id` (integer)
- `full_name` (string)
- `employee_code` (string)
- `avatar` (string, nullable)
- `department_id`, `department_name`
- `position_id`, `position_name`
- `join_date` (date)
- `status` (Enum: active, inactive, terminated)
- `status_label` (string)
- `email`, `phone`
- `created_at` (datetime)

## 8. EmployeeDetail
Thông tin chi tiết hồ sơ nhân sự:
- (Kế thừa EmployeeItem)
- `date_of_birth` (date), `gender` (string)
- `permanent_address`, `native_address`, `workplace` (string)
- `citizen_id` (CCCD), `citizen_id_issued_date`, `citizen_id_issued_place`
- `citizen_id_front_image`, `citizen_id_back_image`
- `social_insurance_number`, `health_insurance_number`
- `bank_name`, `bank_account`
- `salary_coefficient` (hệ số lương), `dependent_count`
- `updated_at`

## 9. PayrollItem
Bảng lương (List):
- `id`, `employee_id`, `employee_name`, `employee_code`
- `department_id`, `department_name`
- `position_id`, `position_name`
- `year` (integer), `month` (integer)
- `status` (Enum: draft, confirmed, paid), `status_label`
- `gross_salary` (float), `net_salary` (float)
- `created_at`

## 10. PayrollDetail
Chi tiết bảng lương, chứa đầy đủ các chế độ, thuế:
- (Kế thừa PayrollItem)
- `worked_days`, `standard_days` (công chuẩn)
- `actual_gross`, `allowances_total`, `gross_income`
- `insurance_salary`, `social_insurance_employee`, `health_insurance_employee`, `unemployment_insurance_employee`
- `total_insurance_employee`, `tax_amount` (TNCN)
- `final_take_home` (Lương thực nhận)
- `notes`
- `confirmed_at`, `paid_at` (datetime)
- `updated_at`

## 11. InvoiceItem
Thông tin cơ bản của hóa đơn bán ra / mua vào:
- `id` (integer)
- `invoice_number` hoặc `code` (string)
- `sale_date` hoặc `issue_date` hoặc `invoice_date` (date/string)
- `status` (string, ví dụ: 'approved', 'pending')
- `total_amount` (float)
- `customer_name` hoặc `supplier_name` (string)
