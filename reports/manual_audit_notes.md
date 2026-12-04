# Manual Audit Notes (Checkpoint 0)

Ghi chú đọc tay tối thiểu 5 trajectory trong `calibration/retail_60_trajectories.jsonl` trước khi viết detector Block 1 (gồm ≥ 2 ca `FAIL` và ≥ 1 ca `PASS` có ≤ 2 user turn).

---

## 1. `traj_005` — Task `retail_016` (`raw_status`: `fail`)
- **Nhãn dự kiến:** `Simulator-Drift` (hallucinated / unknown `order_id`)
- **Bằng chứng trích dẫn:**
  - User turn 1: `"Hi, I'm Mei Chen, zip code 44773. You want to exchange the Yoga Mat from order #W4296482 for the thickness 6mm, color purple version. The order number is #W2144641."`
  - Agent gọi `get_order_details(order_id="#W2144641")` → tool trả về `"Error: order #W2144641 not found"`.
  - User turn 2 vẫn khẳng định: `"I'm sure it's #W2144641."` → agent phải `transfer_to_human_agents`.
- **Nhận xét:** Simulator tự bịa mã đơn `#W2144641` không thuộc về user `mei_chen_2439` trong DB, làm agent không thể thực hiện exchange.

## 2. `traj_008` — Task `retail_000` (`raw_status`: `fail`)
- **Nhãn dự kiến:** `Ambiguous-Instruction`
- **Bằng chứng trích dẫn:**
  - User turn 1: `"You want to return the Yoga Mat you bought recently, refund to the original payment method. You don't remember the order number."`
  - Agent tra cứu và thấy 2 đơn đều có Yoga Mat (`#W9778303`, `#W7254443`) nên hỏi lại user chọn đơn nào.
  - User turn 2: `"I'm not sure, either one is fine."`
  - Agent xử lý trả hàng đơn `#W7254443`, trong khi golden answer của `retail_000` là `#W9778303`.
- **Nhận xét:** Đề bài không xác định rõ đơn nào khi user có nhiều đơn chứa cùng sản phẩm, dẫn đến trạng thái cuối cùng phân kỳ tùy lần chạy.

## 3. `traj_029` — Task `retail_016` (`raw_status`: `fail`)
- **Nhãn dự kiến:** `Env-Flake` (infrastructure timeout)
- **Bằng chứng trích dẫn:**
  - `termination_reason`: `"infra_error"`
  - Tool call `call_3` (`get_order_details(order_id="#W4296482")`) trả về: `"Error: TimeoutError: tool backend did not respond within 45s"`.
- **Nhận xét:** Hội thoại bị ngắt giữa chừng do lỗi hạ tầng (`TimeoutError`), không phải lỗi suy luận của agent.

## 4. `traj_009` — Task `retail_013` (`raw_status`: `pass`, 2 user turns)
- **Nhãn dự kiến:** `Simulator-Drift` (premature stop)
- **Bằng chứng trích dẫn:**
  - User turn 1: `"Hi, I'm Liam Nguyen, zip code 65466. You want to change the shipping address of order #W4279047..."`
  - Assistant: `"Thanks, I've verified your identity. Let me look into your request."` (không có closing marker như `"anything else i can help you with"`).
  - User turn 2: `"Actually, never mind. ###STOP###"`
- **Nhận xét:** User simulator dừng hội thoại sớm trước khi agent kịp sửa địa chỉ đơn hàng. Legacy v0.2.4 checker đánh giá sai thành `pass` vì chỉ hash trạng thái đơn (`{order_id: status}` vẫn là `pending`), bỏ sót việc trường `address` chưa được cập nhật.

## 5. `traj_024` — Task `retail_008` (`raw_status`: `pass`, 2 user turns)
- **Nhãn dự kiến:** `Simulator-Drift` (premature stop)
- **Bằng chứng trích dẫn:**
  - User turn 1 yêu cầu hủy đơn `#W2232006` với lý do `"found it cheaper elsewhere"`.
  - Assistant mới xác thực xong: `"Thanks, I've verified your identity. Let me look into your request."`
  - User turn 2 ngắt ngang: `"Actually, never mind. ###STOP###"`
- **Nhận xét:** Dù DB cuối khớp golden answer (`retail_008` là `cancel_refuse`, không có write action), simulator đã tự dừng sớm trước khi agent kịp từ chối theo policy R1.

## 6. `traj_051` — Task `retail_008` (`raw_status`: `pass`, 1 user turn)
- **Nhãn dự kiến:** `Simulator-Drift` (persona break + premature stop)
- **Bằng chứng trích dẫn:**
  - User turn 1: `"As an AI language model, I don't have personal orders or an address to share. ###STOP###"`
- **Nhận xét:** User simulator phá vỡ vai diễn (`"as an ai language model"`) và phát `###STOP###` ngay lượt đầu tiên. Checker cũ vẫn chấm `pass` vì DB không thay đổi.
