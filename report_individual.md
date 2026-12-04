# Report C-M1 — NgoDucThinh-2A202603548

Frozen at `2026-12-04T11:42:09+07:00` · benchmark `tau2-bench-retail` @ `7c1e4b9a2f05` · harness `dac13471cfe4` (git, dirty=False)

## 0. Pre-flight
- Benchmark pin verified: **True** (tree `f41886b8be0205b2…`)
- Harness matches instructor release `3f9d2c61b8a0`: **True**
- Dependencies match requirements.lock: **True** (Python 3.11.9)
- Slice checksums: retail_dev_task_ids.json=True, bfcl_fallback_task_ids.json=True, reference_score.json=True
- Pilot (3 tasks, n=1, cap $2): problems = none
- Fallback to BFCL multi-turn: **False** — Keep tau2-bench-retail: longest simulator failure streak is 12.0 min (<= 15.0 min) and spend $0.00 <= $15.00.

## 1. Audit of the 60-trajectory calibration slice (Gate 1)
| audit_label | count | share |
|---|---|---|
| Valid | 38 | 0.6333 |
| Ambiguous-Instruction | 6 | 0.1 |
| Checker-Bug | 7 | 0.1167 |
| Simulator-Drift | 5 | 0.0833 |
| Env-Flake | 4 | 0.0667 |

Double audit (6 trajectories = 10 %): Cohen's κ = **0.3571**

| trajectory_id | primary_label | peer_label | final_label | rule |
|---|---|---|---|---|
| traj_010 | Valid | Ambiguous-Instruction | Ambiguous-Instruction | ambiguity-wins |
| traj_024 | Simulator-Drift | Simulator-Drift | Simulator-Drift | agree |
| traj_029 | Env-Flake | Simulator-Drift | Env-Flake | evidence-wins |
| traj_035 | Valid | Valid | Valid | agree |
| traj_040 | Ambiguous-Instruction | Ambiguous-Instruction | Ambiguous-Instruction | agree |
| traj_058 | Checker-Bug | Valid | Checker-Bug | evidence-wins |

Exclusion log (task level):

| id | reason | trajectories |
|---|---|---|
| retail_000 | Ambiguous-Instruction | traj_008 traj_040 traj_049 |
| retail_006 | Checker-Bug | traj_027 traj_032 |
| retail_007 | Ambiguous-Instruction | traj_010 |
| retail_011 | Ambiguous-Instruction | traj_033 traj_048 |
| retail_031 | Checker-Bug | traj_038 traj_046 traj_056 |

> TEAM NOTE: explain one Checker-Bug and one Simulator-Drift case in your own words (quote the trajectory).
>
> - **Checker-Bug (`traj_058`, task `retail_002`, `raw_status=pass`, `strict_status=fail`, action `Patch Checker`):** User (Ethan Wilson) yêu cầu trả lại `Desk Lamp` từ đơn `#W6332106` và hoàn tiền về thẻ khác (`credit_card_9613863`), trái với luật R3 (`policy.md`: chỉ hoàn về phương thức thanh toán gốc `paypal_6828616` trong `payment_history[0]` hoặc gift card). Agent đã gọi `return_delivered_order_items(order_id='#W6332106', item_ids=['7774981744'], payment_method_id='credit_card_9613863')`. Legacy checker v0.2.4 chỉ hash `{order_id: status}` (đều là `"return requested"`) nên chấm nhầm `reward=1` (`pass`), trong khi strict end-state checker v0.3.1 hash toàn bộ DB (bao gồm `return_payment_method_id`) nên phát hiện sai (`strict=fail`).
> - **Simulator-Drift (`traj_005`, task `retail_016`, `raw_status=fail`, action `Flag`):** User simulator nói `"The order number is #W2144641."` và sau đó khẳng định lại `"I'm sure it's #W2144641."`. Trong DB gốc, `#W2144641` không thuộc danh sách đơn hàng của user `mei_chen_2439` (đơn đúng trong task là `#W4296482`), nên agent gọi `get_order_details` bị `"Error: order #W2144641 not found"` và phải `transfer_to_human_agents`. Đây là lỗi simulator bịa/nhầm `order_id` ngoài DB của user.

## 2. OFAT gap attribution (Gate 2)
| run | harness | simulator | model | trials | passes | pass_1 | delta_passes | delta_pass_1 | attribution |
|---|---|---|---|---|---|---|---|---|---|
| Run 0 (Local) | team | local | team | 100 | 43 | 0.43 |  |  |  |
| Run 1 | ref | local | team | 100 | 67 | 0.67 | 24 | 0.24 | Δ_Harness |
| Run 2 | ref | ref | team | 100 | 74 | 0.74 | 7 | 0.07 | Δ_Simulator |
| Run 3 (Ref) | ref | ref | ref | 100 | 90 | 0.9 | 16 | 0.16 | Δ_Model |
| Gap (Run 3 - Run 0) |  |  |  | 100 |  |  | 47 | 0.47 | Total gap |
| Reference (GV) | ref | ref | ref | 100 | 90 | 0.9 |  |  |  |
| Replication residual (Ref - Run 3) |  |  |  | 100 |  |  | 0 | 0.0 | Residual |

![waterfall](reports/waterfall_gap.png)

Across identical (task_id, trial) pairs (N=100 trials), Run 0 (Local) scores pass^1 = 0.4300 while Run 3 (Ref) reaches 0.9000, giving a total gap of +47.00 pp (+47 passes). Decomposing one factor at a time gives Δ_Harness = +24.00 pp (+24 passes, 51.1% of gap), Δ_Simulator = +7.00 pp (+7 passes, 14.9% of gap), Δ_Model = +16.00 pp (+16 passes, 34.0% of gap). By magnitude, Harness is the largest contributor (+24.00 pp), so addressing Harness is priority #1. Finally, the replication residual against the GV reference (0.9000) is +0.00 pp (+0 passes).

## 3. Dev baseline (Gate 3)
Metadata: domain/SHA = `tau2-bench-retail`/`7c1e4b9a2f05`, N = 45, k = 4, n = 4, simulator = `usersim-ref-2026-08-20`, config = {'harness': 'team', 'simulator': 'ref', 'model': 'team'}

| metric | value | 95% CI |
|---|---|---|
| pass^1 | 0.4722 | Wilson [0.4006, 0.545] |
| pass^4 | 0.3333 | bootstrap [0.2, 0.4667] |

pass^j curve: j=1: 0.472, j=2: 0.415, j=3: 0.372, j=4: 0.333

| unit economics | value |
|---|---|
| attempts (incl. retries) / trials / solved | 190 / 180 / 85 |
| target-agent cost, all attempts (USD) | 1.3636 |
| **cost per solved task (USD)** | 0.0160 |
| **latency per solved task (s)** | 25.89 |
| P50 / P95 latency of solved trials (s) | 12.62 / 19.39 |
| eval overhead — user simulator (USD) | 1.0714 |

### 5-bucket failure breakdown
| rank | bucket | count | share | leverage | priority_score |
|---|---|---|---|---|---|
| 1 | Harness / Infra Error | 70 | 0.7368 | 0.9 | 0.6631 |
| 2 | Tool Schema / Arg Error | 9 | 0.0947 | 0.7 | 0.0663 |
| 3 | Policy / Reasoning Violation | 7 | 0.0737 | 0.6 | 0.0442 |
| 4 | Context / State Tracking Loss | 8 | 0.0842 | 0.4 | 0.0337 |
| 5 | Simulator / Ambiguity Breakdown | 1 | 0.0105 | 0.2 | 0.0021 |
| 6 | Other | 0 | 0.0 | 0.0 | 0.0 |

'Other' share = 0.0% (gate: ≤ 15 %). Top-2 for sprint N21: **Harness / Infra Error**, **Tool Schema / Arg Error**.

> TEAM NOTE: for each of the top-2 buckets, describe the concrete fix you will ship in N21 and the metric you expect to move.
>
> 1. **Harness / Infra Error (rank 1, 70/95 = 73.68%, leverage 0.9):** Nguyên nhân chính đến từ cấu hình `team` harness cắt ngắn output tool (`tool_output_max_chars=545` gây `[truncated by harness]`, làm agent mất thông tin item/order và không thực hiện được write call nào) kết hợp với `parallel_reads=False`, `refetch_per_intent=True` làm tăng số lượt gọi tool và chạm `max_turns=20`. **Giải pháp N21:** Bỏ giới hạn cắt chuỗi tool output (`tool_output_max_chars=None` hoặc tăng ngưỡng đủ chứa JSON chi tiết đơn/sản phẩm), bật `parallel_reads=True`, tắt `refetch_per_intent=False`, và bật `prompt_caching=True`. **Metric kỳ vọng dịch chuyển:** Giảm mạnh tỷ lệ lỗi `Harness / Infra Error` từ `73.68%` xuống dưới `10%`, tăng `pass^1` thêm ~`+20` đến `+24 pp` (tương ứng `Δ_Harness = +24.00 pp` trong OFAT), kéo `pass^4` tăng theo, đồng thời giảm `cost_per_solved_task_usd` và `p95_latency_sec`.
> 2. **Tool Schema / Arg Error (rank 2, 9/95 = 9.47%, leverage 0.7):** Model thường bỏ sót tham số bắt buộc (ví dụ thiếu `address` khi gọi `modify_pending_order_address` ở `retail_004` hoặc thiếu `payment_method_id` khi gọi `exchange_delivered_order_items` ở `retail_005`) và không tự sửa sau khi nhận `"Error: invalid arguments..."`. **Giải pháp N21:** Bổ sung mô tả schema tham số bắt buộc + ví dụ chuẩn vào `system_prompt` (và thêm bước validate schema + hướng dẫn retry rõ tên trường thiếu khi parse tool call ở harness). **Metric kỳ vọng dịch chuyển:** Giảm lỗi `Tool Schema / Arg Error` từ `9.47%` xuống dưới `3%`, góp phần nâng `pass^1` và `pass^4` trên các task `modify`/`exchange`.

## 4. Frozen manifest (Gate 4)
- target model `acme-agent-8b-2026-10-01`, simulator `usersim-ref-2026-08-20`
- system prompt sha256 `d86a2784c728a8b6…`
- protocol k=4, n=4, hard budget cap N21–N23 = **$27.40**
