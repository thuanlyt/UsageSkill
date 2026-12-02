# UsageSkill — Tiếng Việt

**Đo usage thực tế và đưa báo cáo vào cuối tin nhắn Codex chính thống và Claude Code.** Không phải CodexManager, không cần API key, không chạy daemon, không cần dịch vụ bên ngoài.

V0.1.0 là bản candidate công khai. Đã chạy 15 unit test tổng hợp và smoke test cài/gỡ trên Linux; chưa nghiệm thu Codex Desktop thật trên Windows/macOS.

## Hỗ trợ Claude Code (candidate)

Từ thư mục repo đã xem xét source, chạy `py -3 install_claude.py install --automatic` trên Windows hoặc `python3 install_claude.py install --automatic` trên macOS/Linux. Bỏ `--automatic` nếu chỉ muốn cài skill thủ công. Bản Claude riêng không thay đổi Codex; đã qua 12 test collector giả lập và smoke test cài/gỡ Linux, chưa nghiệm thu phiên Claude Code thực. Xem [hướng dẫn Claude Code](docs/CLAUDE.md) về cách đo, giới hạn và gỡ cài đặt.

## Cài đặt Codex

Cần Python 3.10+ và Git (hoặc tải ZIP source từ GitHub). Đọc source trước khi cài.

Windows PowerShell:

```powershell
git clone https://github.com/thuanlyt/UsageSkill.git
cd UsageSkill
py -3 install.py install --automatic
```

Nếu không có lệnh py, dùng python. macOS/Linux:

```bash
git clone https://github.com/thuanlyt/UsageSkill.git
cd UsageSkill
python3 install.py install --automatic
```

Tham số --automatic là lựa chọn chủ động: thêm một đoạn hướng dẫn có marker vào global AGENTS.md hoặc AGENTS.override.md đang có hiệu lực và backup file cũ. Bỏ tham số này nếu chỉ muốn cài skill để gọi thủ công. Không sửa config.toml, hook, credential, sandbox hay Codex executable.

Mặc định thư mục skill là ~/.agents/skills/usage-skill theo tài liệu hiện hành. Với Codex cũ dùng CODEX_HOME/skills, thêm --legacy. Nếu sử dụng CODEX_HOME riêng, chỉ định --codex-home hoặc đặt biến môi trường phù hợp.

Cũng có thể dùng built-in $skill-installer với URL thư mục skills/usage-skill của repo, rồi tự thêm hướng dẫn vào AGENTS.md nếu muốn tự động.

Khởi động lại Codex hoặc mở hội thoại mới. Giao nhiệm vụ như bình thường, hoặc gọi $usage-skill. Với chế độ tự động, Agent được hướng dẫn gọi collector đúng một lần trước tin nhắn cuối.

## Báo cáo

Báo cáo gồm input, cached input, uncached input, cache-write, output, reasoning, total, cache hit, thời gian và model/effort context nếu có dữ liệu. Nó là MEASURED_PARTIAL / PRE_FINAL_SNAPSHOT, chưa bao gồm output của tin nhắn cuối. Không dùng để suy diễn quota thuê bao.

Nếu không xác định được chính xác thread/turn, log bị chặn hoặc telemetry thiếu, báo UNAVAILABLE thay vì đọc hội thoại mới nhất hoặc đoán số liệu.

Chế độ tự động là hướng dẫn cho Agent, không phải hook cưỡng chế. Không bảo đảm tất cả phiên Codex đều gọi được skill. Không cần gửi yêu cầu bổ sung để cập nhật số liệu của chính báo cáo.

## Gỡ bỏ

Từ đúng phiên bản source đã cài:

```powershell
py -3 install.py uninstall --automatic
```

macOS/Linux dùng python3. Dùng lại các lựa chọn đường dẫn/legacy lúc cài. Bộ gỡ chỉ xóa file khớp source và đoạn hướng dẫn có marker nguyên vẹn; giữ các nội dung khác. Backup vẫn lưu cục bộ. Để cập nhật, gỡ bản cũ rồi cài bản mới.

Xem [README tiếng Anh](README.md), [đặc tả đo lường](docs/MEASUREMENT.md), [quyền riêng tư và bảo mật](SECURITY.md) để biết đầy đủ giới hạn.
