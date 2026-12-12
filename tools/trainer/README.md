# NarutoAR Trainer v0.1.3

在倉庫根目錄使用 PowerShell。首次安裝請見[根目錄說明](../../README.md)。已有 .venv 時直接執行

```powershell
.\.venv\Scripts\python.exe -X utf8 tools/trainer/main.py
```

服務只監聽 127.0.0.1，預設連接埠 8766。可加 `--port 0` 自動挑選空埠，或加 `--no-browser` 自己開啟終端機顯示的網址。

## 匯出給 Colab

按「匯出 Colab 資料集 ZIP」可直接重新檢查並封裝 train、val，保留 test 於本機。結果會顯示 ZIP 位置、SHA-256、照片數及警告。請勿在匯出期間修改資料。資料夾 exports/ 內含私人照片，已由 Git 忽略。後續操作見 [Colab Trainer 指南](../colab/README.md)。

## 從拍攝到訓練

1. 用 Collector v0.1.1 或 v0.1.2 拍攝。請把同一段連拍留在同一組，另外換時段或背景採集 val、test。舊版 v0.1 請先按 Collector 文件匯入。
2. 使用預設位置，或貼上含 data.yaml 的本機資料夾完整路徑。按「檢查資料」後查看各組數量、錯誤及警告。可用下拉清單或左右鍵按鈕逐張抽查綠框是否涵蓋雙手。按住圖片放大。
3. 缺照片、缺標註、無效框、類別錯誤、train 或 val 無正樣本會阻止開始。相同圖片檔案跨組、類別數量落差或缺負樣本會警告。重複檢查使用 SHA-256，無法排除相似連拍。請保留原始備份，修正後重新檢查。工具不改原資料。
4. 預設使用 YOLO11n、GPU 0、640 px、batch 4、100 輪、早停 20 輪、workers 2、seed 42。建議先用少量輪數確認顯存。記憶體不足可降低 batch 或尺寸，Windows 資料載入有問題時可把 workers 設為 0。可切換 YOLO11s。CPU 需手動選擇。
5. 按「開始訓練」後會再次檢查並複製 train 和 val，請預留磁碟空間並暫停拍攝。test 保留給最後評估。預訓練會使用同名官方權重，AMP 自檢也可能下載權重。離線從頭訓練請取消預訓練及 AMP。水平翻轉固定關閉。
6. 瀏覽器可關閉再開啟，請保持原服務終端機運作，同時間只開一個 Trainer。按「安全停止」會等本輪訓練與驗證寫入 last.pt 後暫停。若已到最後一輪或觸發早停則直接完成。從歷史下拉選取「已暫停」紀錄再按「續訓」，沿用原始設定、快照及權重。不要移動目錄。強制中斷、損壞或已完成的紀錄不提供續訓。
7. 訓練結束後再按 Ctrl+C 關閉服務。到 [Detector](../detector/README.md) 選取最佳權重。

## 解讀結果

每輪曲線取自 results.csv，依序呈現三種訓練損失與驗證集 Precision、Recall、mAP50、mAP50–95。顯存為 PyTorch 保留的記憶體。續訓後經過時間從本次啟動計算。歷史表使用最佳權重的最終驗證結果，個別類別 AP 僅列出有驗證樣本的類別。比較兩次訓練時應維持驗證集一致。

各次輸出位於 `runs/train_日期_時間_微秒/`。包含 dataset 副本、job.json、args.yaml、training.log、status.json、results.csv、圖表、驗證預測圖、summary.json、weights/best.pt 和 last.pt。圖表依實際產出顯示。這些目錄含個人照片，僅留本機。
