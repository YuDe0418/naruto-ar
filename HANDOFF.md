# CLI 接手指南

**目前停在 Collector v0.1.2。下一個建議工作是確認本機資料集品質。** 使用者在 Work 討論需求，日後在 Windows 本機 CLI 開發。請先讀 [AGENTS.md](AGENTS.md)，收到明確開發指令前保持討論或指定查核模式。

## 第一次接手

若尚未下載，請在有私人倉庫權限的 Windows 電腦執行以下指令。已經有本機倉庫時直接進入既有目錄，避免重複下載。

```powershell
git clone https://github.com/YuDe0418/naruto-ar.git
cd naruto-ar
```

在倉庫根目錄啟動 CLI。可直接輸入以下訊息，先對齊進度。

> 請讀 AGENTS.md、HANDOFF.md、PROJECT.md、ROADMAP.md、CHANGELOG.md。只讀核對目前分支、工作目錄和資料集位置，說明現況及下一步建議，先不要修改檔案或執行訓練。

## 本機現況與資料位置

- Windows、VS Code、Ryzen 5 5600H、16 GB RAM、RTX 3050 Laptop、筆電內建鏡頭。顯存大小、驅動、CUDA、PyTorch 和實際速度尚未確認。
- [拍攝入口](tools/collector/README.md) 是 tools/collector/main.py。從根目錄可執行 python tools/collector/main.py。這是採集工具，不是 AR 主程式。
- 預設資料集為 tools/collector/dataset/。Git 會忽略這個目錄，剛 clone 沒有照片是正常的。若已在 ZIP 版拍攝，先找原資料夾，不要直接判定尚未拍攝。
- v0.1.1 和 v0.1.2 資料相容。確認目的地無衝突後再複製，保留原始備份。更早的 v0.1 必須依工具說明匯入。
- 已有測試紀錄涵蓋四項 Python 測試、框線幾何檢查及模擬鏡頭連拍。尚未確認使用者實機效果、樣本數或任何 YOLO 準確率。

## 獲得對應授權後的建議順序

1. 核對資料夾位置、分組數量、空標註、缺檔、框線範圍與重複圖片。先交付檢查結果，保留原始資料。
2. 若資料仍在拍攝，可先討論 Trainer 的操作方式。未確認前不要替使用者選定介面、安裝版本或自行降低八種忍術的範圍。
3. 在本機完成已授權工作後，記下版本、測試結果、待解問題與下一步。只有同步到 GitHub 的變更，Work 才能透過倉庫看到。

## 回到 Work 討論

可貼上「請讀 YuDe0418/naruto-ar 最新 HANDOFF.md，再跟我討論下一步」。尚未推送的進度可直接貼 CLI 摘要。建議包含分支與提交、已完成、實測數字、阻礙及需要決定的問題，無須上傳整包私人照片。
