import argparse
import sys
import io
import time
from pathlib import Path

# Đảm bảo in UTF-8 không bị lỗi trên Windows cmd/powershell
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.app.domains.execution.infrastructure.windows_desktop.os_probes import OSProbes
from pywinauto import Desktop


def dump_tree(element, output_lines: list[str], depth: int = 0, max_depth: int = 8):
    if depth > max_depth:
        return

    indent = "  " * depth
    try:
        info = element.element_info
        auto_id = getattr(info, "automation_id", "") or ""
        control_type = getattr(info, "control_type", "") or ""
        name = getattr(info, "name", "") or ""
        class_name = getattr(info, "class_name", "") or ""

        parts = [f"{indent}- [{control_type}]"]
        if auto_id:
            parts.append(f"auto_id='{auto_id}'")
        if name:
            parts.append(f"name='{name}'")
        if class_name:
            parts.append(f"class='{class_name}'")

        line = " ".join(parts)
        output_lines.append(line)
        print(line)

        for child in element.children():
            dump_tree(child, output_lines, depth + 1, max_depth)
    except Exception as e:
        err_line = f"{indent}<Lỗi đọc node: {e}>"
        output_lines.append(err_line)
        print(err_line)


def main():
    parser = argparse.ArgumentParser(description="Track & dump UIA tree của ứng dụng đang mở.")
    parser.add_argument(
        "--title",
        default=".*Calculator.*|.*Máy tính.*",
        help="Regex pattern tiêu đề cửa sổ (mặc định: '.*Calculator.*|.*Máy tính.*')",
    )
    parser.add_argument(
        "--out",
        default="calc_uia_tree.txt",
        help="Đường dẫn file text kết quả (mặc định: calc_uia_tree.txt)",
    )
    parser.add_argument(
        "--depth",
        type=int,
        default=6,
        help="Độ sâu tối đa khi duyệt cây UIA (mặc định: 6)",
    )
    args = parser.parse_args()

    print(f"🔍 Đang tìm cửa sổ khớp pattern: '{args.title}'...")
    hwnd = OSProbes.find_window_by_criteria(title_pattern=args.title)

    if not hwnd:
        print("   Chưa thấy cửa sổ, thử tìm theo process_name='CalculatorApp.exe'...")
        hwnd = OSProbes.find_window_by_criteria(process_name="CalculatorApp.exe")

    if not hwnd:
        print("   Khởi động 'calc.exe'...")
        import subprocess
        subprocess.Popen("calc.exe")
        for _ in range(20):
            time.sleep(0.5)
            hwnd = OSProbes.find_window_by_criteria(title_pattern=args.title)
            if hwnd:
                break

    if not hwnd:
        print("❌ Không tìm thấy HWND của Calculator!")
        sys.exit(1)

    print(f"✅ Tìm thấy HWND: {hwnd}")
    OSProbes.bring_window_to_front(hwnd)
    time.sleep(0.5)

    desktop = Desktop(backend="uia")
    win = desktop.window(handle=hwnd)
    print(f"📱 Cửa sổ UIA: '{win.window_text()}'\n")

    lines = [f"=== UIA TREE DUMP: HWND {hwnd} - '{win.window_text()}' ==="]
    dump_tree(win, lines, depth=0, max_depth=args.depth)

    out_path = Path(args.out)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n💾 Đã lưu toàn bộ cây UIA vào file: {out_path.resolve()}")


if __name__ == "__main__":
    main()
