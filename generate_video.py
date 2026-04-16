import fitz # PyMuPDF
import re
import os
import sys
import argparse
import subprocess

def time_to_seconds(time_str):
    time_str = time_str.strip()
    h, m, s_ms = time_str.split(':')
    s, ms = s_ms.split(',')
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0

def main():
    parser = argparse.ArgumentParser(description="從 PDF, SRT, MP3 生成自動轉場特效的 MP4 影片")
    parser.add_argument("filename", help="基礎檔名，可包含或不包含 .pdf 副檔名 (例如: music_145938)")
    parser.add_argument("--burn-subs", "--burn-sub", action="store_true", dest="burn_subs", help="是否將字幕硬燒錄進影片中 (若不加此參數則為無字幕)")
    args = parser.parse_args()
    
    # 取得 base 檔名
    base_name = args.filename
    if base_name.lower().endswith('.pdf'):
        base_name = base_name[:-4]
        
    pdf_path = f"{base_name}.pdf"
    srt_path = f"{base_name}.srt"
    audio_path = f"{base_name}.mp3"
    
    if args.burn_subs:
        output_path = f"{base_name}_sub.mp4"
    else:
        output_path = f"{base_name}.mp4"
    
    # 檢查檔案是否都存在
    missing_files = []
    if not os.path.exists(pdf_path): missing_files.append(pdf_path)
    if not os.path.exists(srt_path): missing_files.append(srt_path)
    if not os.path.exists(audio_path): missing_files.append(audio_path)
    
    if missing_files:
        print("錯誤：缺少以下機礎關聯檔案，請確保它們都在同一個目錄下：")
        for f in missing_files:
            print(f"  - {f}")
        sys.exit(1)
        
    ffmpeg_bin = r"C:\Users\c00cjz00\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1-full_build\bin\ffmpeg.exe"
    if not os.path.exists(ffmpeg_bin):
        ffmpeg_bin = "ffmpeg"
        
    # 1. 擷取 PDF (解析度大約為 1080p 級別)
    print(f"正在從 {pdf_path} 提取圖片...")
    doc = fitz.open(pdf_path)
    zoom = 2.5
    mat = fitz.Matrix(zoom, zoom)
    slide_images = []
    
    for i in range(len(doc)):
        page = doc.load_page(i)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        # 用 base_name 避免不同簡報產生的圖片覆蓋
        img_name = f"{base_name}_slide_{i+1:03d}.jpg" 
        pix.save(img_name)
        slide_images.append(img_name)
    print(f"成功萃取 {len(slide_images)} 張圖片。")

    # 2. 解析 SRT 取得每一頁的時間標記序列
    print(f"正在解析 {srt_path} 的轉場時間標記...")
    with open(srt_path, 'r', encoding='utf-8') as f:
        content = f.read().strip()
        
    blocks = content.split('\n\n')
    end_video_time = 0.0
    
    raw_events = []
    for block in blocks:
        lines = block.split('\n')
        if len(lines) >= 2:
            index_line = lines[0]
            time_line = lines[1]
            try:
                end_time = time_to_seconds(time_line.split(' --> ')[1])
                start_time = time_to_seconds(time_line.split(' --> ')[0])
                if end_time > end_video_time:
                    end_video_time = end_time
                    
                m = re.search(r'\[slide-(\d+)\]', index_line)
                if m:
                    slide_num = int(m.group(1))
                    if slide_num < 1 or slide_num > len(slide_images):
                        print(f"警告： SRT 標記了不合法的 slide 號碼 [slide-{slide_num}]，跳過此標記。")
                        continue
                    raw_events.append((start_time, slide_num))
            except Exception as e:
                # 忽略格式不正確的字幕區塊
                continue

    # 過濾出有效的狀態轉換事件
    # 如果緊接的字幕標籤顯示同一個 slide，代表不換圖，我們只在「切換圖片時」記錄事件
    events = []
    for t, sid in raw_events:
        if not events or events[-1][1] != sid:
            events.append((t, sid))
            
    if not events:
        print("錯誤： SRT 檔案中沒有找到任何有效的 [slide-X] 標記！")
        sys.exit(1)
        
    # 如果第一個事件不是從 0 開始，我們確保畫面一開始有畫面
    if events[0][0] > 0.5:
        # 強制第一個 slide 提早出現
        events.insert(0, (0.0, events[0][1]))

    # 3. 根據事件計算每個輸入的實際長度
    input_durations = []
    sequence_images = []
    M = len(events)
    
    for i in range(M):
        t_current = events[i][0]
        slide_num = events[i][1]
        
        img_name = f"{base_name}_slide_{slide_num:03d}.jpg"
        sequence_images.append(img_name)
        
        if i == M - 1:
            dur = end_video_time - t_current + 1.25 # 最後一個事件：到影片結尾
        else:
            t_next = events[i+1][0]
            if i == 0:
                dur = t_next # 第一個必定從 0 開始
            else:
                dur = t_next - t_current + 0.25
                
        input_durations.append(dur)
        
    print(f"總共排定了 {M} 個影片過場片段。")
        
    # 4. 生成 FFmpeg 編碼序列
    print("正在準備 FFmpeg 編碼...")
    
    filter_lines = []
    for i in range(M):
        # 不論何種解析度都預防性縮放與加上黑邊補齊 16:9
        filter_lines.append(f"[{i}:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black[v{i}s]")
        
    if M > 1:
        prev_node = "v0s"
        for i in range(1, M):
            curr_node = f"v{i}s"
            out_node = f"xf{i}" if i < M - 1 else "v_raw"
            # 觸發轉場的絕對時間點 (以影片整體 timeline 計算) = t_next - 0.25
            offset = max(0, events[i][0] - 0.25)
            fade_cmd = f"[{prev_node}][{curr_node}]xfade=transition=fade:duration=0.250:offset={offset:.3f}[{out_node}]"
            filter_lines.append(fade_cmd)
            prev_node = out_node
    else:
        filter_lines.append("[v0s]null[v_raw]")
        
    if args.burn_subs:
        srt_clean = srt_path.replace("\\", "/") 
        # 加入 YouTube 風格的透明黑底與微軟正黑體
        # BorderStyle=3 代表背景使用色塊框框, BackColour=&HB0000000 (B0 為透明度約 70%, 數字越大越透明，FF 為全透明)
        style = "Fontname=Microsoft JhengHei,BackColour=&HB0000000,BorderStyle=3,Outline=1,Shadow=0"
        filter_lines.append(f"[v_raw]subtitles='{srt_clean}':force_style='{style}'[v_out]")
        map_node = "[v_out]"
    else:
        map_node = "[v_raw]"
        
    fc_str = ';'.join(filter_lines)
    
    # 組合 ffmpeg 指令
    cmd = [
        ffmpeg_bin, "-y",
        "-hwaccel", "auto",
        "-threads", "4", "-filter_threads", "4"
    ]
    
    for img, dur in zip(sequence_images, input_durations):
        cmd.extend(["-loop", "1", "-t", f"{dur:.3f}", "-i", img])
        
    cmd.extend(["-i", audio_path])
    
    cmd.extend(["-filter_complex", fc_str])
    cmd.extend([
        "-map", map_node,
        "-map", f"{M}:a",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest",
        output_path
    ])
    
    print(f"\n======================================")
    print(f"即將開始生成影片： {output_path}")
    print(f"是否有硬燒字幕： {'是' if args.burn_subs else '否'}")
    print(f"這可能需要一點時間，具體取決於您的電腦效能...")
    print(f"======================================\n")
    
    # 透過 subprocess 呼叫可避免 batch script 遇到長指令被截斷或逸出錯誤的問題
    try:
        subprocess.run(cmd, check=True)
        print(f"\n✅ 編碼成功！您的影片已儲存為：{output_path}")
        
        # 刪除處理過程產生的暫存圖片
        print("正在清理暫存圖片...")
        for img in slide_images:
            if os.path.exists(img):
                os.remove(img)
        print("清理完成！")
        
    except subprocess.CalledProcessError as e:
        print(f"\n❌ FFmpeg 執行時發生錯誤: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
