# NarutoAR

影像處理期末專題｜用筆電鏡頭辨識雙手結印，依照結印順序觸發即時 AR 特效。

目前可用 [Collector v0.1.2](tools/collector/README.md) 拍攝、[Trainer v0.1.2](tools/trainer/README.md) 訓練模型與 [Detector v0.1.2](tools/detector/README.md) 測試辨識。AR 主程式與忍術施放尚未實作。Collector 視窗仍沿用早期名稱 Shinobi Vision。

## 在 Windows 開始拍攝

準備 Python 3.9 以上版本及 Edge 或 Chrome。在專案根目錄開啟 PowerShell，執行

```powershell
cd tools/collector
python main.py
```

如果 Windows 使用 Python Launcher，第二行可改用 `py -3 main.py`。模型與瀏覽器執行檔已隨附，不需要另外安裝 pip 套件。瀏覽器若沒有自動開啟，請使用終端機顯示的本機網址。

1. 允許攝影機權限，選擇「訓練集」和要拍的印。右側會顯示手勢圖。
2. 先試拍 10 張，間隔 0.5 秒。綠框表示定位到兩隻手，手勢類別仍由拍攝者選定。
3. 按「待修」檢查漏抓的影格。把框調整到涵蓋兩手，捨棄模糊的照片，再按儲存。
4. 關閉網頁並在終端機按 Ctrl+C 結束。

## 安裝 Trainer 與 Detector

在倉庫根目錄開啟 PowerShell。以下為本機驗證過的 Python 3.12、NVIDIA GPU 及 CUDA 12.8 版 PyTorch 安裝方式。已建好的 .venv 可直接使用，請勿重建。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

從根目錄開啟 Trainer。瀏覽器可貼上 Collector 資料夾路徑或使用預設位置。

```powershell
.\.venv\Scripts\python.exe -X utf8 tools/trainer/main.py
```

完成訓練後，關閉 Collector 攝影機並執行 Detector，選擇該次 runs 內的 weights/best.pt。

```powershell
.\.venv\Scripts\python.exe -X utf8 tools/detector/main.py
```

## 專案導覽

| 位置 | 用途 |
| --- | --- |
| [tools/collector](tools/collector) | 手勢採集工具、完整操作說明與版本升級方式 |
| [ui/tracking.js](tools/collector/ui/tracking.js) | MediaPipe 雙手骨架及合併框計算 |
| [ui/mp](tools/collector/ui/mp/NOTICE.txt) | 離線模型、WebAssembly 執行環境與來源 |
| [開發進度](ROADMAP.md) | 版本規劃、操作模式與辨識測試重點 |

## 資料管理

預設資料夾為 `tools/collector/dataset/`，照片與標註分別存入 `images/` 和 `labels/`。每組包含 train、val、test 三個分組。建議換背景或另一次拍攝來收集驗證與測試資料，避免相似的連拍影格跨組。

資料集包含真人影像，請留在本機。Git 已忽略資料集、訓練輸出和本機環境。手勢圖使用專題提供的參考素材，公開分享前請確認素材權利及截圖資訊。

## 檢查工具

在 `tools/collector` 內執行 `python -m unittest -v` 驗證資料標註。若已安裝 Node.js，可另執行 `node test_tracking.js` 檢查框線計算。一般拍攝不需要 Node.js。

在根目錄測試 Trainer、Detector 與共用模組。第一行不訓練且不開啟鏡頭。第二行是另行選用的離線 GPU 流程測試，僅使用暫存合成圖，支援把 yolo11n 改成 yolo11s。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -X utf8 tests/smoke_training.py 0 yolo11n
```

## 工作交接

在 Work 討論需求，在 Windows 上使用 Codex CLI 開發。首次接手請先讀 [協作規則](AGENTS.md) 和 [交接指南](HANDOFF.md)。

[專案規格](PROJECT.md) · [開發進度](ROADMAP.md) · [變更紀錄](CHANGELOG.md)
