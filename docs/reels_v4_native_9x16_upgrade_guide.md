# Kế Hoạch & Giải Pháp Nâng Cấp Chất Lượng Video Reels Chuẩn Native `9:16` + Script Đa Phong Cách (Reusable Blueprint v4.0)

> **Mục đích tài liệu:** Đúc kết toàn bộ **nguyên nhân gốc rễ (Root Causes)**, **sai lầm cần tránh (Anti-Patterns)** và **giải pháp kỹ thuật đã kiểm chứng end-to-end** khi nâng cấp hệ thống sản xuất Short Video / Reels tự động (`M0 -> M2 -> M3 -> M4 -> M4.5 -> M5`). Tài liệu được viết độc lập tên kênh để có thể đưa trực tiếp cho dự án/kênh khác đang gặp vấn đề tương tự áp dụng ngay.

---

## Tóm Tắt Bảng Đối Chiếu Vấn Đề & Giải Pháp

| # | Triệu chứng thực tế trên kênh | Nguyên nhân gốc rễ (Root Cause) | Giải pháp triệt để (Verified Solution) |
|---|---|---|---|
| **1** | Vùng xem video bị thu nhỏ ở giữa, chừa dải trống lớn trên/dưới; hoặc khi phóng full-screen thì **sản phẩm bị cắt cụt (cutoff)**, **phụ đề gốc nước ngoài bị xén nửa chữ** trông rất nghiệp dư. | - Layout cũ nhốt clip `16:9` vào khung hộp nhỏ (~26% diện tích màn hình).<br>- Ép/crop clip ngang `16:9` sang dọc `9:16` làm zoom `~3.15x`, mất 68% chiều ngang.<br>- `yt-dlp ytsearch --flat-playlist` chỉ lấy `videoRenderer` (video ngang) và **bỏ sót hoàn toàn kệ `shortsLockupViewModel` (`/shorts/<id>`)** của YouTube. | - Quét trực tiếp HTML trang tìm kiếm YouTube để thu hoạch **YouTube Shorts gốc dọc `9:16` (`1080×1920`)** của hãng & hands-on sạch.<br>- Nguồn `9:16`: Render **`0%` Crop, `0%` Zoom** (`scale=1080:1920`).<br>- Fallback hiếm `16:9`: Giữ **trọn chiều rộng `1080px`** trên nền tối mờ, tuyệt đối cấm zoom cắt hai bên. |
| **2** | Ảnh **Thumbnail mở màn** trên Facebook Reels mờ nhòe, dính bảng cảnh báo chữ đỏ hoặc không thấy rõ sản phẩm là gì; chữ tiêu đề tách rời khỏi video. | - Không khóa khung hình `t=0s` vào cảnh cận cảnh sản phẩm sắc nét.<br>- Thiếu tham số `"thumb_offset": "0"` khi publish Facebook Reels.<br>- Tách vùng text ra ngoài khung hình video. | - Đưa toàn bộ chữ vào **thanh kính mờ In-Video (Translucent Glass Pill)** gọn ở 12% đỉnh video (`Giá + Tên SKU` mở màn -> `Điểm ăn tiền` -> `Chấm điểm`).<br>- Khóa AI Vision Beat 1 chọn cảnh cận cảnh SKU rõ nét ngay từ `0.0s` + truyền `"thumb_offset": "0"` ở `M5`. |
| **3** | Giọng đọc AI (`gemini-3.8-flash-tts`) **đọc thành tiếng luôn câu hướng dẫn giọng** ở đầu video; fallback TikTok TTS đôi lúc lỗi endpoint đơn lẻ. | - Nối chuỗi `style_prompt + text` kiểu cũ trong `generateContent` khiến model 3.8 TTS hiểu nhầm chỉ dẫn phong cách là lời thoại.<br>- Chỉ gán cố định 1 URL mirror TikTok TTS duy nhất. | - Chuyển sang `POST /v1beta/interactions`: tách riêng chỉ dẫn giọng vào `input[].content[].annotations: [{"type": "speech_metadata", "style": "..."}]` kèm `"response_format": {"type": "audio"}` và `"generation_config": {"speech_config": [{"voice": ...}]}`.<br>- Dùng mảng xoay vòng nhiều mirror TikTok TTS (`ottsy.weilbyte.dev` -> `tiktok-tts.weilnet.workers.dev`) kèm `cacert.pem`. |
| **4** | Kịch bản "1 màu" nhàm tai (*"Khoan vội mua..."*, *"Điểm trừ thực tế là..."*), dài lê thê, lời bình lệch cảnh hình, hoặc dễ dùng từ tâng bốc quá đà. | - Prompt đóng khung 1 công thức mở bài, target `135–160` từ quá dài cho Reels.<br>- `visual_instruction_vi` chung chung, thiếu danh sách cấm từ phóng đại (*hyperbole*). | - Cô đọng nhịp Reels **`75–120` từ (`~22–32s`)**, xoay vòng **6 Persona / Góc mở bài** khác biệt.<br>- Bắt buộc mỗi beat gắn hành động vật lý khớp lời bình.<br>- Khóa cứng **100% thông số thật từ M1** + cấm tuyệt đối từ ngữ nói quá (*"tuyệt đối"*, *"vô đối"*, *"thần thánh"*, *"sạch 100%"*...). |
| **5** | Kịch bản ngắn mới bị `M3` đánh rớt oan vì thiếu từ; hoặc video bị crop lỗi / chữ bị cắt vẫn lọt qua `M4.5`. | - Các module QA/QC (`M3`, `M4.5`) vẫn giữ ngưỡng từ cũ (`>= 115` từ) và luật bố cục hộp cũ. | - **Đồng bộ `M3`:** Hạ khung từ chuẩn Reels (`68–120` từ), thêm bộ lọc Layer-1 (0 quota) chặn cả **văn mẫu 1 màu** lẫn **từ nói quá**, đối chiếu thông số M1 ở Layer-2.<br>- **Đồng bộ `M4.5`:** Chụp Ô #1 tại `~0.35s` (Thumbnail mở màn) và thêm cờ `LAYOUT_OR_SUBTITLE_DEFECT` tự động loại video bị cắt cụt máy hoặc xén nửa chữ phụ đề gốc. |

---

## Chi Tiết Kỹ Thuật Từng Hạng Mục (Hướng Dẫn Triển Khai Cho Agent)

### Hạng mục 1: Thu hoạch Nguồn Video Dọc `9:16` Gốc (`0%` Crop, `0%` Zoom)

#### 1.1. Tại sao `yt-dlp` tìm kiếm thông thường không lấy được Shorts?
Khi chạy `yt-dlp "ytsearch10:<Brand> <Model>" --flat-playlist -J`, YouTube trả về các thẻ `videoRenderer` (đa số là clip review ngang `16:9` dài 5–15 phút) và bỏ qua kệ `shortsLockupViewModel` / `reelShelfRenderer`. Trong khi đó, hầu hết các SKU gia dụng/công nghệ hiện nay đều có **10–30 YouTube Shorts dọc `1080×1920` gốc** từ kênh hãng hoặc kênh hands-on quốc tế.

#### 1.2. Cách cài đặt `discover_native_9x16_shorts_for_sku` (Không cần cài thêm package)
Trong `brand_video_gate.py` (và gọi ưu tiên đầu tiên trong cả `m0_discovery.py` lẫn `m4_video_producer.py`):
1. Gửi HTTP GET tới `https://www.youtube.com/results?search_query=<quote_plus(q)>` với `urllib.request` + `ssl.create_default_context(cafile=cacert.pem)` (đảm bảo chạy tốt trên `macOS Big Sur 11.4`).
2. Quét regex lấy toàn bộ mã `/shorts/([A-Za-z0-9_-]{11})` (kèm tiêu đề quanh `shortsLockupViewModel` nếu có).
3. Lọc sơ bộ các video chưa nằm trong blacklist, sau đó xác thực metadata bằng `yt-dlp --skip-download -J https://www.youtube.com/shorts/<vid>`:
   - Bắt buộc `height > width` (ví dụ `1080×1920` hoặc `720×1280`) và `8 <= duration <= 180`.
   - Khớp chính xác `brand` và mã `model_code` (hỗ trợ cả mã chữ+số như `Z30`, `STH5030`, `SD68` và dòng `Series 5000`).
   - Loại bỏ tiêu đề chứa hashtag rác (`#capcut`, `#tiktok`, `#shopee`, `#lazada`, `#affiliate`, `#thanhly`).
4. **Thứ tự ưu tiên nguồn trong `M4` (An toàn Bản quyền Đa nền tảng 100% + Không bỏ sót kênh vùng của hãng):**
   - **Tắt hẳn việc lấy Shorts từ kênh cá nhân / KOL / MCN / báo chí / shop lẻ vô danh** để triệt tiêu 100% nguy cơ dính *Meta Rights Manager* trên Facebook Reels và *YouTube Copyright Match Tool*.
   - **Nâng cấp bộ nhận diện Kênh Chính Hãng Đa Hậu Tố & Nhà Phân Phối Ủy Quyền (`is_official_brand_clip`):**
     - Nhiều hãng đăng Shorts trên kênh vùng ghép nhiều hậu tố (ví dụ `Philips Home Living VN`, `Dreame Tech Vietnam`, `Xiaomi Official Store`). Thay vì chỉ so khớp chuỗi cố định, kiểm tra tiền tố `<brand>` và toàn bộ các từ còn lại thuộc tập từ khóa hãng khép kín (`OFFICIAL_CHANNEL_SUFFIX_TOKENS`: `official`, `global`, `home`, `living`, `tech`, `appliances`, `vietnam`, `vn`, `uk`, `us`...).
     - Bổ sung bảng `authorized_distributor_channels` cho các nhà phân phối độc quyền cấp 1 (như `OrroHome` cho `Deerma`/`EraClean`/`Sothing`) và cho phép khớp mã model ở cả `description` / hashtag viết liền `#DreameZ30` của Shorts hãng.
   - **Fallback an toàn khi hãng chưa có Shorts dọc:** Nếu SKU hoàn toàn chưa có Shorts dọc chính hãng/nhà phân phối đủ `>= 12.0s` (như `Fujihome SD68`), fallback thẳng sang clip ngang `16:9` chính hãng đặt trọn chiều rộng `1080px` trên nền tối mờ (`0%` cutoff, `100%` sạch bản quyền).
   - **Khóa Pool Dọc:** Ngay khi tổng thời lượng các clip `height > width` chính hãng hợp lệ đạt `>= 12.0s`, **loại bỏ hoàn toàn các clip ngang `16:9` khỏi pool** để 100% thời lượng video xuất ra là dọc nguyên bản.

#### 1.3. Quy tắc Render FFmpeg Chống Cutoff Tuyệt Đối (`_render_segment_layout_b1`)
- **Trường hợp 1 — Clip nguồn dọc (`summary.height > summary.width`, chiếm >95% trường hợp):**
  ```text
  scale=1080:1920:flags=lanczos,unsharp=3:3:0.42:3:3:0.0
  ```
  *(Giữ nguyên 100% khung hình gốc của nhà sản xuất: `0%` crop, `0%` zoom, không mất cạnh sản phẩm).*
- **Trường hợp 2 — Fallback hiếm khi SKU chỉ có duy nhất clip ngang (`summary.width >= summary.height`):**
  - **CẤM TUYỆT ĐỐI** dùng `scale=-2:1920,crop=1080:1920` (vì sẽ zoom `3.15x` gây mất sản phẩm và cắt đôi phụ đề gốc).
  - Thay vào đó: Tạo lớp nền tối mờ (`scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=38,eq=brightness=-0.28`) và đặt khung video ngang **giữ trọn 100% chiều rộng `1080px`** (`scale=1080:-2:flags=lanczos`) ở chính giữa màn hình.

---

### Hạng mục 2: Thiết Kế Giao Diện In-Video & Tối Ưu Thumbnail Mở Màn (`t=0s`)

1. **Xóa bỏ khung hộp tách biệt trên/dưới:** Toàn bộ không gian `1080×1920` dành cho hình ảnh sản phẩm.
2. **Thanh kính mờ In-Video (Translucent Glass Pill) nhỏ gọn ở đỉnh (`y=132`, rộng `860px`, cao `136–148px`):**
   - Nền bo tròn bán trong suốt (`RGBA(14, 18, 25, 158)` — thấy rõ chuyển động video xuyên qua nền kính), viền mảnh `1.5px`.
   - **Xoay 3 trạng thái động theo dòng chảy video** để giữ mắt người xem:
     - **Mở màn (`Beat 1`, bao gồm `t=0.0s`):** Badge giá ước tính (`~850K`) + Tên SKU in đậm (`PHILIPS STH5030`) + dòng hook ngắn -> Người lướt Reels nhìn 0.5 giây biết ngay video review máy gì, tầm giá bao nhiêu.
     - **Thân bài (`Beat 2..N-1`):** Đổi sang thẻ **`ĐIỂM ĂN TIỀN`** (hoặc **`SO GĂNG TRỰC TIẾP`** với bài đối đầu 2 SKU) nêu thông số/công năng nổi bật nhất.
     - **Kết bài (`Beat cuối`):** Đổi sang thẻ **`CHẤM 8.6/10 • LỜI KHUYÊN`** tóm tắt đối tượng nên mua.
3. **Phụ đề 1 dòng gọn trong vùng an toàn Reels (`y ≈ 1435`, `MarginV=375`):**
   - Dùng ASS `BorderStyle=3` (hộp nền tối mờ bo gọn quanh chữ `BackColour=&H66000000`, cỡ chữ `52–54px`), tự tô màu vàng kim (`&H0045D6FF&`) vào các con số công suất, dung tích, mức giá.
   - Nằm cao hơn vùng caption/tên kênh của Facebook Reels & YouTube Shorts nên không bao giờ bị giao diện nền tảng đè chữ.
4. **Khóa Thumbnail `t=0s`:**
   - Trong prompt chọn cảnh Gemini Vision của `M4`: Bắt buộc phân cảnh của `Beat 1` là góc cận cảnh rõ nét toàn thân sản phẩm đang hoạt động, cấm chọn cảnh intro logo trắng, cảnh làm mờ hoặc cảnh có bảng chữ cảnh báo đỏ.
   - Trong `m5_publisher.py` (Facebook Graph API `video_reels` bước `finish`): Truyền thêm `"thumb_offset": "0"` để Facebook lấy đúng khung hình `t=0s` đã có thẻ tên SKU sắc nét làm ảnh bìa Reels.

---

### Hạng mục 3: Chuẩn Hóa Gemini 3.8 Flash TTS Qua `/v1beta/interactions` (0% Đọc Nhầm Prompt)

Với các model `gemini-3.8-flash-tts` và `gemini-3.8-flash-lite-tts`, **không** ghép chuỗi hướng dẫn giọng vào `contents.parts.text` của `generateContent`. Hãy gọi trực tiếp REST API `/v1beta/interactions` bằng `urllib.request`:

```python
url = "https://generativelanguage.googleapis.com/v1beta/interactions"
joined_script_text = " <short pause> ".join(cleaned_clauses)

# Lưu ý: /v1beta/interactions bắt buộc dùng input=[{"type": "user_input", ...}],
# response_format={"type": "audio"} và generation_config (KHÔNG dùng khóa "config" vì sẽ báo lỗi HTTP 400).
payload = {
    "model": "gemini-3.8-flash-tts",  # fallback: "gemini-3.8-flash-lite-tts"
    "input": [
        {
            "type": "user_input",
            "content": [
                {
                    "type": "text",
                    "text": joined_script_text,
                    "annotations": [
                        {
                            "type": "speech_metadata",
                            "style": (
                                "Natural, warm, engaging Vietnamese short-form product reviewer "
                                "with crisp diction, lively conversational pacing, and authentic inflection."
                            ),
                        }
                    ],
                }
            ],
        }
    ],
    "response_format": {"type": "audio"},
    "generation_config": {
        "speech_config": [{"voice": voice_name}],  # Ví dụ: "Aoede"/"Puck" hoặc "Despina"/"Orus"
    },
}
```
- **Ưu điểm kép:**
  1. Chỉ dẫn `style` được tách hoàn toàn sang `annotations`, tuyệt đối không bao giờ bị đọc thành tiếng ở giây `0.0s`.
  2. Toàn bộ kịch bản được tổng hợp trong **1 lần gọi duy nhất** (đọc từ `body["steps"][].type == "model_output"` -> `content[].type == "audio"`, base64 RIFF `audio/wav` `24kHz`), giữ ngữ điệu xuyên suốt tự nhiên giữa các câu và chỉ tốn **1 request quota/video**. Sau đó tách mốc thời gian từng câu bằng khoảng lặng `<short pause>` (`silencedetect` hoặc tỷ lệ âm tiết có trọng số dấu câu) để đồng bộ chuyển cảnh và phụ đề chính xác.
  3. **Fallback đa tầng:** Nếu hết quota Gemini 3.8 TTS -> thử `gemini-2.5-flash-preview-tts` -> mảng xoay vòng TikTok TTS `("https://ottsy.weilbyte.dev/api/generation", "https://tiktok-tts.weilnet.workers.dev/api/generation")` (**lưu ý bắt buộc truyền đầy đủ Chrome `User-Agent` header** vì `ottsy.weilbyte.dev` sẽ timeout nếu dùng `urllib` UA mặc định) -> `Edge-TTS`.

---

### Hạng mục 4: Đa Dạng Hóa Script `M2` — Chính Xác 100%, Chống "Chém Gió" & "Nói Quá"

Trong `m2_script_gen.py`, áp dụng đồng thời 4 quy tắc vào cả `system_instruction`, `_build_prompt` và `_build_rewrite_prompt`:

1. **Khung độ dài chuẩn Reels hiện đại:**
   - Tổng kịch bản **`75 – 120` từ** (`~22 – 32` giây, chia làm `4 – 5` beats, mỗi beat tối đa `32` từ, thời lượng `>= 3.8s`). Đi thẳng vào vấn đề ngay từ giây đầu tiên.
2. **Xoay vòng 6 Góc Kể Chuyện (`narrative_angle`) — Xóa sổ văn mẫu "1 màu":**
   - `PAIN_HOOK_RELATABLE`: Mở bằng tình huống bức xúc đời thường cụ thể (giày ẩm mùa mưa, cổ áo nhăn sát giờ đi làm...).
   - `REVERSE_CAVEAT_FIRST`: Lật ngược vấn đề — nói thẳng điểm giới hạn của máy ngay câu 1 để lọc đúng người thật sự cần mua.
   - `HABIT_DIAGNOSIS_STORY`: Bắt bệnh thói quen sai lầm phổ biến trong nhà trước khi đưa giải pháp.
   - `MYTH_VS_REALITY`: Bóc tách kỳ vọng ảo so với hiệu năng thực tế ngoài đời.
   - `HIDDEN_COST_WARNING`: Góc nhìn chi phí ẩn / công sức vệ sinh, bảo dưỡng, thay lõi về lâu dài.
   - `FAST_25S_MICRO_LOOP`: Nhịp nhanh gọn 3 ý (Đúng bệnh -> Thông số ăn tiền -> Chốt gọn cho ai).
   - **Danh sách câu sáo rỗng bị cấm cứng:** `"Khoan vội mua..."`, `"Đừng vội xuống tiền..."`, `"Điểm trừ thực tế là..."`, `"Điểm hạn chế cần biết..."`, `"Tóm lại trong tầm giá..."`, `"Một sản phẩm không thể thiếu..."`.
3. **Đồng bộ Lời bình <-> Hình ảnh (`Visual-Action Sync`):**
   - Trường `visual_instruction_vi` của mỗi beat phải mô tả **hành động vật lý cụ thể đang diễn ra trên hình** khớp với lời thoại của đúng beat đó (VD: nói tới lực hút kẽ sofa thì hình phải là đầu hút dẹt đang đưa vào khe nệm; nói tới bình nước nhỏ 120ml thì hình là thao tác tháo bình nước cầm trên tay).
4. **Kỷ luật Chống Chém Gió (Zero Hallucination) & Chống Nói Quá (Zero Hyperbole):**
   - **Chống chém gió:** Chỉ được phép dùng các con số thông số, mức giá, ưu điểm và nhược điểm có thật trong JSON đầu vào từ `M1`. Không có thông số nào thì mô tả công năng thực tế, tuyệt đối cấm tự bịa số Watt, Pa, mAh, dung tích hay tính năng diệt khuẩn/AI không có trong hồ sơ.
   - **Chống nói quá:** Cấm tuyệt đối các từ ngữ phóng đại kiểu quảng cáo lố: *"tuyệt đối"*, *"sạch tuyệt đối"*, *"sạch 100%"*, *"hoàn hảo 100%"*, *"vô đối"*, *"thần thánh"*, *"siêu phẩm"*, *"đỉnh nóc"*, *"chấp hết mọi..."*, *"xài cả đời không hỏng"*, *"tốt nhất thế giới"*. Luôn giữ 1 điểm lưu ý/giới hạn vật lý có thật diễn đạt tự nhiên để giữ chữ tín cho kênh.

---

### Hạng mục 5: Đồng Bộ Hóa Các Module Kiểm Định QA/QC (`M3` & `M4.5`)

> **Lưu ý cực kỳ quan trọng:** Khi thay đổi độ dài kịch bản và bố cục video ở `M2`/`M4`, **bắt buộc** phải cập nhật đồng bộ `M3` và `M4.5`. Nếu không, `M3` sẽ đánh trượt oan kịch bản ngắn mới, còn `M4.5` sẽ bỏ lọt lỗi cắt cụt hình ảnh!

#### 5.1. Module `M3` — Kiểm Định Kịch Bản (`m3_qaqc.py`)
1. **Cập nhật ngưỡng độ dài & nhịp beat:**
   - Đơn SKU: `min_total_words = 68`, `max_total_words = 120` (Combo/Đối đầu 2 SKU: `75 – 150` từ).
   - Mỗi beat: `>= 10` từ, thời lượng ước tính `>= 3.6s`.
2. **Layer-1 Deterministic Gate (Kiểm tra tức thì, tốn 0 LLM quota):**
   - Quét cả 2 danh sách cấm trên toàn bộ `voiceover_vi`, `title_vi`, `hook_title_short_vi`:
     - `banned_ai_phrases`: Chặn văn mẫu "1 màu" lặp đi lặp lại.
     - `banned_hyperbole_phrases`: Chặn toàn bộ từ ngữ nói quá (*"tuyệt đối 100%"*, *"sạch tuyệt đối"*, *"vô đối"*, *"thần thánh"*, *"chấp hết mọi"*...).
   - Nếu dính bất kỳ cụm nào -> trả về `NEEDS_M2_REWRITE` ngay lập tức kèm chỉ dẫn viết lại cụ thể cho `M2`, không tốn token gọi giám khảo AI.
3. **Layer-2 AI Fact-Check & Auto-Patch:**
   - Giám khảo LLM đối chiếu từng con số trong kịch bản với hồ sơ gốc `M1`: lệch thông số hoặc tự bịa tính năng -> chấm `factual_accuracy_score = 0` và bắt viết lại.
   - Hậu xử lý tự động khôi phục các tên thương hiệu/đơn vị kỹ thuật nếu LLM lỡ viết phiên âm tiếng Việt (`"Đờ rim mi" -> "Dreame"`, `"Phi líp" -> "Philips"`, `"át quát" -> "AW"`).

#### 5.2. Module `M4.5` — Kiểm Định Hình Ảnh AI Vision (`m4_5_video_qaqc.py`)
1. **Lấy mẫu đúng khung Thumbnail mở màn:**
   - Chỉnh tỷ lệ trích xuất 6 khung Storyboard `3x2` thành `(0.015, 0.22, 0.40, 0.58, 0.76, 0.92)` sao cho **Ô #1 (`~0.35s`)** phản ánh chính xác khung hình Thumbnail mở màn trên Facebook Reels.
2. **Cập nhật mô tả giao diện hợp lệ & thêm luật bắt lỗi Cutoff / Rác phụ đề gốc:**
   - Khai báo rõ thanh kính mờ phía trên và dòng phụ đề tiếng Việt phía dưới là UI hợp lệ của kênh (tránh nhận nhầm là watermark).
   - Bổ sung trường kiểm định thứ 4 (`layout_and_subtitles_clean` -> mã lỗi `LAYOUT_OR_SUBTITLE_DEFECT`):
     - Đánh trượt (`REJECTED_BAD_VIDEO`) ngay lập tức nếu sản phẩm bị zoom/crop mất phần lớn thân máy một cách nghiệp dư, **hoặc** xuất hiện phụ đề tiếng nước ngoài kích thước lớn của video gốc bị cắt cụt chữ đè lên hình.
   - Khi bị loại ở chế độ chạy thật (`purge_on_reject=True`): Tự động xóa file `.mp4` lỗi, đưa YouTube ID nguồn vào `blacklisted_video_ids.json` để không tái sử dụng, và hạ trạng thái kịch bản về `SCRIPT_APPROVED` để vòng sau tự tìm nguồn Shorts khác sạch hơn.

---

### Hạng mục 6: Quy Trình Triển Khai An Toàn & Xả Hàng Chờ Cũ Trên Máy Production

1. **Bảo toàn tương thích máy Mac đời cũ (`macOS Big Sur 11.4`, Intel `x86_64`):**
   - Toàn bộ nâng cấp trên chỉ dùng thư viện chuẩn Python (`urllib.request`, `ssl`, `json`, `re`, `base64`, `subprocess`) và các gói sẵn có, **không đụng tới `requirements.txt`**, giữ nguyên `config/cacert.pem`, giới hạn luồng FFmpeg (`2` luồng trên CPU Dual-Core) và `nice +10`.
2. **Xả hàng chờ kiểu cũ từ xa qua Telegram Bot (`/flush_queue`) khi vừa cập nhật code:**
   - Trên máy chạy ngầm 24/7 thường đang tồn sẵn vài kịch bản `SCRIPT_APPROVED` (viết theo lối cũ) hoặc 1–2 video `RENDERED` (render theo khung hộp nhỏ cũ) chưa đăng trong `data/video_registry.json`.
   - Bổ sung nút **`🧹 Xả hàng chờ cũ chưa đăng (/flush_queue)`** ngay trong `telegram_health_bot.py` (có khóa `SingleInstanceLock`): chỉ xóa các mục **chưa đăng lên bất kỳ kênh nào** (`status != "PUBLISHED"` và `published_platforms == []`), hoàn lại quota trong ngày và xóa cache `m4_5_video_qaqc_report.json`, trong khi **giữ nguyên 100% lịch sử bài đã đăng (`m5_publish_state.json` & cooldown `sku_registry.json`)** và các bài đang đăng dở 1 kênh. Khi nâng cấp từ xa qua điện thoại, chỉ cần bấm **`🔄 Cập nhật Code`** (để bot tự `git pull` + `os.execv` nạp menu mới) rồi bấm **`🧹 Xả hàng chờ cũ chưa đăng`** là chu kỳ kế tiếp áp dụng chuẩn Native `9:16` mới ngay lập tức.
