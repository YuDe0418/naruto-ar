# CLI 接手指南

**Collector、Trainer、Detector 各為 v0.1.2。下一步建議核對實際資料品質，再進行正式訓練和鏡頭驗收。** 使用者在 Work 討論需求，日後在 Windows 本機 CLI 開發。請先讀 [AGENTS.md](AGENTS.md)，收到明確開發指令前保持討論或指定查核模式。

## 第一次接手

若尚未下載，請在有私人倉庫權限的 Windows 電腦執行以下指令。已經有本機倉庫時直接進入既有目錄，避免重複下載。

```powershell
git clone https://github.com/YuDe0418/naruto-ar.git
cd naruto-ar
```

在倉庫根目錄啟動 CLI。可直接輸入以下訊息，先對齊進度。

> 請讀 AGENTS.md、HANDOFF.md、PROJECT.md、ROADMAP.md、CHANGELOG.md。只讀核對目前分支、工作目錄和資料集位置，說明現況及下一步建議，先不要修改檔案或執行訓練。

## 本機現況與資料位置

- Windows、VS Code、Ryzen 5 5600H、16 GB RAM、RTX 3050 Laptop、筆電內建鏡頭。本機確認 4096 MiB 顯存、驅動 610.47、Python 3.12.3、PyTorch 2.7.1+cu128、CUDA runtime 12.8、Ultralytics 8.4.40。已安裝於 .venv，正式辨識速度未知。
- [拍攝入口](tools/collector/README.md) 是 tools/collector/main.py。從根目錄可執行 python tools/collector/main.py。這是採集工具，不是 AR 主程式。
- 預設資料集為 tools/collector/dataset/。Git 會忽略這個目錄，剛 clone 沒有照片是正常的。若已在 ZIP 版拍攝，先找原資料夾，不要直接判定尚未拍攝。
- v0.1.1 和 v0.1.2 資料相容。確認目的地無衝突後再複製，保留原始備份。更早的 v0.1 必須依工具說明匯入。
- 2026-12-12 在 main 分支開發 [Trainer](tools/trainer/README.md)、[Detector](tools/detector/README.md) 和共用 core，未推送。啟動指令見 [README](README.md)。Collector 未改動。
- 本機測試通過 10 項新測試、4 項 Collector 測試及 JavaScript 框線幾何檢查。Edge 無頭瀏覽器已確認 Trainer 首頁，Detector 使用合成影像驗證繪圖與模擬按鍵。
- RTX 3050 以臨時合成圖測試 YOLO11n、YOLO11s 各兩輪，驗證暫停、續訓、驗證輸出、載入 best.pt 推論。測試權重隨暫存目錄清理。未測預訓練下載、AMP、正式資料、真實攝影機、準確率及展示 FPS。
- 工作期間預設資料夾已有影像檔，數量可能持續變動。本次未用於訓練，尚未查核實際分組及品質。

## 獲得對應授權後的建議順序

1. 核對資料夾位置、分組數量、空標註、缺檔、框線範圍與重複圖片。先交付檢查結果，保留原始資料。
2. 先以小批次確認 4 GB 顯存可用設定，再正式訓練，保留 test 做最後評估。用 Detector 測試本人結印、無印、過渡及光線位置變化。八種忍術與兩套水龍彈保持原規格。
3. 在本機完成已授權工作後，記下版本、測試結果、待解問題與下一步。只有同步到 GitHub 的變更，Work 才能透過倉庫看到。

## 回到 Work 討論

可貼上「請讀 YuDe0418/naruto-ar 最新 HANDOFF.md，再跟我討論下一步」。尚未推送的進度可直接貼 CLI 摘要。建議包含分支與提交、已完成、實測數字、阻礙及需要決定的問題，無須上傳整包私人照片。
