import cv2
import numpy as np
import subprocess
import os
import time

# Đường dẫn đến file adb trong máy của bạn (Dựa trên ảnh Explorer)
ADB_PATH = r"C:\Program Files\Netease\MuMuPlayer\nx_main\adb.exe"  
FOLDER_ANH = "images"

# Danh sách các cổng Port phổ biến nhất của các phiên bản MuMu Player
PORTS_TO_TRY = ["16384", "7555", "5555"]
ACTIVE_SERIAL = ""

def run_cmd(cmd):
    """Hàm chạy lệnh subprocess an toàn, bắt được lỗi hệ thống chữ tiếng Anh"""
    try:
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        stdout, stderr = process.communicate(timeout=5)
        return stdout, stderr
    except Exception as e:
        return b"", str(e).encode('utf-8')

def find_active_mumu():
    """Tự động quét và tìm cổng ADB đang mở của MuMu Player"""
    global ACTIVE_SERIAL
    print("[ADB] Đang kiểm tra thiết bị có sẵn...")
    
    # Kiểm tra xem MuMu có tự nhận diện thiết bị nào từ trước không
    stdout, _ = run_cmd([ADB_PATH, "devices"])
    devices_list = stdout.decode('utf-8', errors='ignore').split('\n')
    
    for line in devices_list:
        if "device" in line and "List" not in line:
            parts = line.split()
            if len(parts) > 0:
                ACTIVE_SERIAL = parts[0]
                print(f"[+] Phát hiện thiết bị kết nối sẵn: {ACTIVE_SERIAL}")
                return True
                
    # Nếu không thấy có sẵn, bắt đầu thử connect lần lượt các cổng port
    print("[-] Không thấy thiết bị có sẵn. Tiến hành dò tìm cổng mở của MuMu...")
    for port in PORTS_TO_TRY:
        target = f"127.0.0.1:{port}"
        print(f" -> Thử kết nối tới: {target}")
        run_cmd([ADB_PATH, "connect", target])
        time.sleep(0.5)
        
        # Kiểm tra lại xem cổng này đã chịu nhận chưa
        stdout, _ = run_cmd([ADB_PATH, "devices"])
        if target in stdout.decode('utf-8', errors='ignore'):
            ACTIVE_SERIAL = target
            print(f"[🎯] Kết nối thành công tới MuMu tại cổng: {ACTIVE_SERIAL}")
            return True
            
    return False

def capture_screenshot_adb():
    """Chụp màn hình bằng cách lưu file tạm trên máy ảo (Đặc trị lỗi MuMu Player)"""
    if not ACTIVE_SERIAL:
        return None
        
    # 1. Ra lệnh cho MuMu tự chụp và lưu thành file screen.png ngay trong máy ảo
    cmd_capture = [ADB_PATH, "-s", ACTIVE_SERIAL, "shell", "screencap", "-p", "/sdcard/screen.png"]
    run_cmd(cmd_capture)
    
    # 2. Kéo file ảnh đó từ máy ảo về thư mục code trên máy tính
    cmd_pull = [ADB_PATH, "-s", ACTIVE_SERIAL, "pull", "/sdcard/screen.png", "temp_screen.png"]
    run_cmd(cmd_pull)
    
    # 3. Đọc file ảnh vừa kéo về bằng OpenCV
    if os.path.exists("temp_screen.png"):
        img = cv2.imread("temp_screen.png", cv2.IMREAD_COLOR)
        
        # Đọc xong thì xóa file tạm đi cho sạch thư mục tool
        try:
            os.remove("temp_screen.png")
        except:
            pass
            
        return img
    else:
        print("[-] Lỗi: Không thể kéo file ảnh từ giả lập MuMu về máy tính.")
        return None

def adb_click(x, y):
    """Gửi lệnh click trực tiếp xuống tọa độ"""
    cmd = [ADB_PATH, "-s", ACTIVE_SERIAL, "shell", "input", "tap", str(x), str(y)] if ACTIVE_SERIAL else [ADB_PATH, "shell", "input", "tap", str(x), str(y)]
    run_cmd(cmd)

def find_and_click_7_people(threshold=0.72):
    print("[+] Đang tiến hành chụp màn hình máy ảo...")
    img = capture_screenshot_adb()
    if img is None:
        print("[-] Dừng tiến trình do lỗi chụp màn hình.")
        return

    img_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    img_debug = img.copy()
    count_found = 0

    print(f"\n=== Bắt đầu quét tìm 7 nhân vật ===")
    for i in range(1, 8):
        file_path = os.path.join(FOLDER_ANH, f"{i}.png")
        if not os.path.exists(file_path):
            print(f"[-] Bỏ qua: Không thấy file '{file_path}'")
            continue

        # Sử dụng chuẩn cv2.IMREAD_GRAYSCALE để tránh lỗi Unpack shape
        template = cv2.imread(file_path, cv2.IMREAD_GRAYSCALE) 
        w, h = template.shape[::-1]
        
        best_match = None
        max_val_found = 0

        for scale in np.linspace(0.3, 1.5, 25):
            resized = cv2.resize(img_gray, (int(img_gray.shape[1] * scale), int(img_gray.shape[0] * scale)))
            r = img_gray.shape[1] / float(resized.shape[1])

            if resized.shape[0] < h or resized.shape[1] < w:
                continue

            result = cv2.matchTemplate(resized, template, cv2.TM_CCOEFF_NORMED)
            (_, max_val, _, max_loc) = cv2.minMaxLoc(result)

            if max_val > max_val_found:
                max_val_found = max_val
                best_match = (max_loc, r)

        if max_val_found >= threshold:
            max_loc, r = best_match
            start_x = int(max_loc[0] * r)
            start_y = int(max_loc[1] * r)
            end_x = int((max_loc[0] + w) * r)
            end_y = int((max_loc[1] + h) * r)
            
            center_x = (start_x + end_x) // 2
            center_y = (start_y + end_y) // 2

            print(f"🎯 Tìm thấy Người {i} ({i}.png) | Khớp: {max_val_found*100:.1f}% -> Click ({center_x}, {center_y})")
            adb_click(center_x, center_y)
            count_found += 1

            cv2.rectangle(img_debug, (start_x, start_y), (end_x, end_y), (0, 0, 255), 2)
            cv2.putText(img_debug, f"Person {i}", (start_x, start_y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            time.sleep(0.3)
        else:
            print(f"[-] Không thấy Người {i} ({i}.png) | Đạt cao nhất: {max_val_found*100:.1f}%")

    cv2.imwrite("ket_qua_tim_kiem.png", img_debug)
    print(f"\n[+] Đã quét xong. Kết quả lưu tại 'ket_qua_tim_kiem.png'")

# ==================================================
# KHỐI KHỞI CHẠY CHÍNH (ĐÃ ĐƯỢC ĐƯA RA NGOÀI SÁT LỀ TRÁI)
# ==================================================
if __name__ == "__main__":
    print("=== KHỞI ĐỘNG HỆ THỐNG KIỂM TRA MỚI ===")
    
    # Kích hoạt tìm cổng mở MuMu trước
    if find_active_mumu():
        # Tìm thấy thiết bị thì mới thực hiện quét ảnh
        find_and_click_7_people(threshold=0.68)
    else:
        print("\n[-] Không tìm thấy bất kỳ máy ảo MuMu nào đang mở hoặc sai đường dẫn ADB!")
        print("[!] Mẹo: Bạn hãy chắc chắn đã bật giả lập MuMu Player lên trước khi chạy code.")