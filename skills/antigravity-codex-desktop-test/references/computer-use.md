# Fallback: thao tác trong phiên có Computer Use

Dùng nhánh này khi cua.ai chưa cài/không khả dụng theo bước chọn công cụ, hoặc người dùng chỉ định Computer Use. Ghi lý do chọn vào report. Đọc skill Computer Use và tài liệu kèm theo đang được host cung cấp trước; hướng dẫn host quyết định runtime/API và nhịp quan sát.

Các cell dưới chỉ áp dụng nếu host hướng dẫn API `@oai/sky` qua `node_repl`; nếu host cung cấp runtime khác, dùng đúng hướng dẫn đó thay vì buộc import `@oai/sky`. Với nhánh `@oai/sky`, chạy bằng công cụ `node_repl`, không chạy dưới `node.exe`/Python/subprocess để thay thế runtime host. Token/index của cua.ai không dùng được trong Computer Use.

## Capability và chọn cửa sổ

Khởi tạo một lần mỗi kernel mới:

```javascript
if (!globalThis.sky) {
  const { sky } = await import("@oai/sky");
  globalThis.sky = sky;
}
```

Cell quan sát riêng:

```javascript
globalThis.desktopWindows = await sky.list_windows();
nodeRepl.write(JSON.stringify(desktopWindows, null, 2));
```

Đọc danh sách rồi chọn app/title đúng nhiệm vụ. Chỉ khi danh sách đã cho đúng ID, thay số ví dụ trong cell dưới. Không dùng `find()` rồi lấy cửa sổ đầu tiên khi còn nhiều ứng viên phù hợp.

```javascript
{
  const observedWindowId = 123; // Thay bằng ID vừa được discovery trả về.
  const candidates = desktopWindows.filter(w => w.id === observedWindowId);
  if (candidates.length !== 1) throw new Error("Cần đúng một cửa sổ đích");
  globalThis.desktopWindow = await sky.get_window({
    id: candidates[0].id, app: candidates[0].app,
  });
  globalThis.desktopState = await sky.get_window_state({
    window: desktopWindow, include_screenshot: true, include_text: true,
  });
  globalThis.desktopWindow = desktopState.window;
  nodeRepl.write(String(desktopState.accessibility?.tree || ""));
}
```

Screenshot của `get_window_state` tự hiển thị. Đọc trực tiếp; không decode/in lại payload để xem lại. Ghi screenshot ID và tool-call reference vào report; chỉ ghi file ảnh khi đã thực sự xuất được artifact bằng cách được runtime cho phép. Để giảm context, chỉ yêu cầu screenshot hoặc text cần cho quyết định tiếp theo, cả hai khi có ích.

## Một hành động rồi quan sát lại

Dừng sau cell quan sát để đọc tree/ảnh. Cell sau minh họa click accessibility:

```javascript
{
  const observation = globalThis.desktopState;
  if (!observation?.accessibility) throw new Error("Quan sát lại accessibility trước");
  const observedElementIndex = 12; // Thay bằng index từ tree vừa đọc.
  globalThis.desktopState = null;
  try {
    await sky.click({window: observation.window, element_index: observedElementIndex});
    globalThis.desktopState = await sky.get_window_state({
      window: observation.window, include_screenshot: true, include_text: true,
    });
  } catch (error) {
    throw new Error("Kết quả thao tác chưa rõ; quan sát lại trước khi retry", {cause: error});
  }
  globalThis.desktopWindow = desktopState.window;
  nodeRepl.write(String(desktopState.accessibility?.tree || ""));
}
```

Với click tọa độ, lấy `screenshotId` từ `observation.screenshots` đúng vùng vừa xem và truyền cùng `window`, `x`, `y`. Không đổi tọa độ màn hình thành tọa độ cửa sổ bằng suy đoán. Tọa độ, screenshot ID và index chỉ dùng cho observation hiện tại. Không chạy hàng loạt click bằng một script.

Trước `type_text`, quan sát `focused_element` trong một cell riêng; nếu sai focus, click control rồi quan sát lại. Chỉ sau khi đọc focus mới nhập text trong cell hành động kế tiếp và refresh. Dùng `press_key` cho Enter/Tab/phím tắt, không nhúng control character vào text. Không gõ credential.

Khi modal xuất hiện, `list_windows()` và chọn modal được trả về nếu state cửa sổ chính chưa cho thấy nó. Sau đóng modal phải quan sát lại cửa sổ chính. Trước ca mới, xác minh tiền điều kiện; trạng thái còn sót từ ca trước có thể làm test sai.

## Lỗi và khôi phục

- Discovery nhẹ timeout: theo hướng dẫn runtime, retry có giới hạn; không retry vô hạn.
- Input/refresh lỗi: kết quả input có thể đã xảy ra. Quan sát lại, kiểm tra actual rồi mới quyết định hành động kế tiếp; không click/submit trùng.
- Helper/cửa sổ không khôi phục được: ghi `BLOCKED`, lỗi nguyên văn và bước cuối đã thấy. Không đổi sang cơ chế GUI khác mà vẫn gọi là Computer Use.
- Desktop khóa hoặc người dùng dừng: ngừng input. Lưu checkpoint bằng công cụ file khi phù hợp và báo điều kiện tiếp tục.

Build/test command, hash file và viết báo cáo dùng công cụ shell/file thông thường. Thao tác Windows GUI chỉ dùng API Computer Use; không trộn PowerShell UI Automation, chạy terminal qua UI hoặc điều khiển UI ChatGPT/Codex.
