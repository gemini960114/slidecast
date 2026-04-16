# 簡報轉影片自動化工具 (PDF + SRT + MP3)

這支工具能從 PDF 中擷取影像，並根據具備獨特標記的 SRT 字幕檔來精準安排時間轉換，最後結合 MP3 與 FFmpeg 自動合成帶有淡入淡出（Xfade）轉場特效的高流暢 MP4 影片。

## 工具特色
- **自動時間對齊**：精準解析 `[slide-N]` 標籤切換時機。
- **無縫過場補水**：自動計算 0.25 秒的畫面 `xfade` 特效重疊差，補足縮水的時間讓畫面絕對對齊音軌。
- **任意跳轉支援**：不管是同樣的畫面要多開幾秒，或歌曲副歌要跳回原本演過的 `[slide-3]`，腳本都能根據標籤順序動態生成時間軸，無限制播放次序。
- **自動化垃圾清運**：結束轉檔後會自動刪除背景處理過程中所暫存的幾十張龐大 JPG 解編圖層。
- **動態字幕開關**：預設輸出不會帶上字幕（以防您在其他平台想掛載純文字軟字幕），若需要在畫面上死貼（硬燒綠）中文字幕，即可加上專屬 `--burn-subs` 開關！

## 1. 檔案事前準備
請確保在執行的根目錄下放置相同檔名（以假定檔名為 `music` 為例）的「三劍客」檔案：
1. `democase/music.pdf` (簡報視覺畫面)
2. `democase/music.srt` (必須含有類似 `1 [slide-1]` 和時間軸的 SRT 字幕檔)
3. `democase/music.mp3` (背景音樂或者旁白配音)

## 2. 環境依賴 (全自動處理)
您 **完全不需要手動安裝任何 Python 套件**！
因為我們在 Python 腳本的最頂端植入了 `PEP 723` 標準的套件宣告 (`requires-python` 與 `dependencies`)。
只要您的電腦有安裝 `uv` 以及 `ffmpeg` 工具，當您執行 `uv run generate_video.py` 時，`uv` 會在地底世界自動幫您建立沙盒環境並將缺少的 Python 模組 (如 `pymupdf`) 準備好，跑完即用！

> **需要安裝 FFmpeg 嗎？**
> 如果您的系統中尚未安裝 FFmpeg，在 Windows 上最快的安裝方式是開啟終端機並輸入：
> ```bash
> winget install ffmpeg
> ```
> *(註：安裝完成後可能需要重開終端機，讓系統能夠抓到 `ffmpeg` 指令)*

## 3. 執行方法
請開啟 PowerShell 或命令列終端機，執行以下格式的指令：

**💡 基礎轉檔 (畫面自動切換 + 背景配音，不燒錄中文字幕)：**
```bash
uv run generate_video.py democase/music
```
> *小提醒：輸入檔名帶不帶 `.pdf` 都可以，例如 `uv run generate_video.py democase/music.pdf` 同樣有效。*

**🔥 加料燒錄版 (會額外把 SRT 裡的中文字幕燙在最後輸出的 MP4 畫面上)：**
```bash
uv run generate_video.py democase/music --burn-sub
```

## 4. 產出結果
經過 FFmpeg 高效的多線程轉碼後，您就可以在相同的資料夾目錄下取得自動轉換好的無縫特效影片成果：
- 若 **沒有開啟字幕**：將產出名為 `<檔名>.mp4` 的純淨影片（例如：`democase/music.mp4`）。
- 若使用 `--burn-sub` **開啟字幕**：系統會自動於檔名補上 `_sub` 尾綴方便您辨識與控管版本，產出名為 `<檔名>_sub.mp4` 的字幕版影片（例如：`democase/music_sub.mp4`）。
