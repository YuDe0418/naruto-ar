# NarutoAR

影像處理期末專題｜用筆電鏡頭辨識雙手結印，依照結印順序觸發即時 AR 特效。

[主程式 v1.3.1](ar/README.md) 與[獨立 Detector](tools/landmarks/README.md) 共用 MediaPipe 手部骨架與 CPU 分類器。支援六招結印、張掌螺旋丸與閉單眼無限月讀。YOLO 工具已[另行封存](YOLO_ARCHIVE.md)。

只看特效可雙擊 **start-vfx.bat** 開啟 [VFX Preview](tools/vfx_preview/README.md)。預設使用合成畫面，不需要開鏡頭或結印。

## 直接玩八種忍術

Windows 安裝 64 位元 Python 3.12 後，雙擊根目錄的 **start-ar.bat**。第一次執行會建立專用的 `.ar-venv`，需連網下載套件及三個 MediaPipe 模型。已準備好的電腦可離線啟動。在 PowerShell 也可執行

```powershell
.\start-ar.bat
```

預設為 **1 自由模式**，等左上角顯示 CPU，做十字印 0.4 秒即可試影分身。按 **2 引導模式** 選「通靈之術」，照右側參考圖依序做亥、戌、酉、申、未。召喚後雪豹或山鴞會變成隨頭部轉向、眨眼與張嘴的頭套。空白鍵解除或重置，Esc 離開。

**3 展示模式** 可用滑鼠直接施放前七招。缺少模型的電腦可用 `.\start-ar.bat --mode demo`。自由與引導模式使用本機 `.local/landmarks/` 的 model.json 和三個 .joblib 檔。交件包隨附這些模型。單獨複製 Git 原始碼需另外帶入可信任的模型，或依[訓練說明](tools/landmarks/README.md) 從本機資料建立。操作詳見[主程式說明](ar/README.md)。

雙擊 **audio-ar.bat** 可逐軌或整招試聽，不會開啟鏡頭。八招的日語喊招、音效、背景配樂及操作提示都使用[合成音訊](ar/README.md#全合成音訊)。

## 單獨測試結印

雙擊 **start-detector.bat**，手腕和雙手入鏡。辨識器會顯示手數、候選分數、計時和最後確認的印。按 Q 或 Esc 離開。與主程式分開啟動。模型比較與測試限制見 [辨識說明](tools/landmarks/README.md)。

## 手勢辨識參考來源

感謝 [donsolo-khalifa](https://github.com/donsolo-khalifa) 分享 [PoseClassificationCvzone](https://github.com/donsolo-khalifa/PoseClassificationCvzone)。作者已於 2026 年 12 月 13 日透過電子郵件同意本團隊在非商業學術專題中使用、修改相關程式碼，並隨作品集在 GitHub 發布。

NarutoAR 參考該專案的關鍵點擷取、分類器訓練與即時推論流程，自行實作雙手結印辨識。系統將雙手 42 個關鍵點一起正規化，保留兩手的相對位置，並加入信心門檻與時間穩定判斷。

[辨識方式](tools/landmarks/README.md#辨識方式) · [第三方來源與授權聲明 / Third-party notices](THIRD_PARTY_NOTICES.md)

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

## 封存工具 · YOLO Trainer 與 Detector

以下為舊版操作紀錄。現行主程式與手部 Detector 使用 `.ar-venv`，不需安裝下列套件。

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

## 封存流程 · 使用 Colab 訓練

在 Trainer 按「匯出 Colab 資料集 ZIP」，再依 [Colab 訓練指南](tools/colab/README.md) 操作。獨立的 [Colab Trainer v0.1.0](tools/colab/NarutoAR_Trainer.ipynb) 支援雲端硬碟快照、YOLO11n / YOLO11s 比較及權重下載。資料不會自動上傳。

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
