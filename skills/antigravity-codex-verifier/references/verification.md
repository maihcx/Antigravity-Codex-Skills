# Bằng chứng và bất đồng

Ghi `criteria` dưới dạng ID để đối soát được với yêu cầu gốc. Mỗi review pass phải chỉ ra một hoặc nhiều check ID đã chạy thật và file đã xem. Runner lưu SHA-256 của log và file; gate sẽ từ chối bằng chứng stale, thiếu file bao phủ, check thất bại hoặc log bị thay đổi.

Review file cho `bridge_memory.py review`:

```json
{
  "actor": "codex-review",
  "verdict": "pass",
  "criteria": ["AC1", "AC2"],
  "checks": ["<check UUID from run>"],
  "paths": ["src/example.py", "tests/test_example.py"],
  "findings": [],
  "summary": "Verified input handling and the requested result against the listed checks.",
  "source_artifact": ".agent-bridge/artifacts/review-response.json"
}
```

Với review của Antigravity đổi actor thành `antigravity`. `fail` hoặc `unknown` phải nêu finding/hạn chế. `source_artifact` là file phản hồi reviewer đã lưu; nó được băm cùng snapshot. Không dùng file tóm tắt tự viết thay cho phản hồi gốc Codex.

Khi bất đồng, lưu cả hai ý kiến rồi tạo một trường hợp tái hiện nhỏ hoặc check phân biệt hai giả thuyết. Kết quả hành vi và yêu cầu người dùng quyết định; số lượng lần model đồng ý không phải bằng chứng. Nếu test chạy không được, ghi `needs-input`/hạn chế thay vì pass.

Với tài liệu hoặc UI không có test tự động phù hợp, chọn kiểm chứng thực tế (biên dịch/render/quan sát tương tác). Nếu không thể ghi đủ bằng chứng chạy qua runner, không ép gate complete: lưu checkpoint và báo “đã sửa, chưa xác minh đầy đủ”. Thông tin này hữu ích hơn test giả.
