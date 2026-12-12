# NarutoAR Colab Trainer v0.1.0

[開啟筆記本檔案](NarutoAR_Trainer.ipynb) · [本機 Trainer](../trainer/README.md) · [Detector](../detector/README.md)

## 本機準備

1. 在 Windows 專案根目錄執行 `.\.venv\Scripts\python.exe -X utf8 tools/trainer/main.py`，確認頁首為 0.1.3。
2. 停止拍攝後，在「資料集」按「匯出 Colab 資料集 ZIP」。即使未手動檢查，匯出也會重新檢查三個分組。錯誤會中止，警告會列在結果中。請先排除跨組重複等會影響比較的問題。
3. 取用 `exports/narutoar_識別碼.zip`。不要改名或重新壓縮。ZIP 只含 train 和 val 的照片與標註、13 類 data.yaml、數量和 SHA-256 清單。原始 test 留在本機。無印照片仍配空白標註。相同內容會沿用原 ZIP。
4. 本次實驗已備妥 `exports/EXP-01.pt`，是第一版 YOLO11n 最佳權重的副本。往後匯出資料集時不會自動複製任何模型。

## 在 Colab 執行

1. 在 Google Drive「我的雲端硬碟」建立私人的 `NarutoAR` 資料夾，將 ZIP 放入。若要一併比較第一版模型，將可信任的 `EXP-01.pt` 放在 ZIP 旁。這兩份檔案都不放入 Git。勿共用此資料夾或上傳未經授權的影像。
2. 在 [Colab](https://colab.research.google.com/) 選「檔案 → 上傳筆記本」，選取 `tools/colab/NarutoAR_Trainer.ipynb`。選 GPU 執行階段，優先使用 T4。
3. 先跑第 1 至 3 節，確認 GPU、授權掛載 Drive、檢查 ZIP 檔名及張數。若同一資料夾有多份 ZIP，將第 2 節的 ARCHIVE 改為指定檔名。本次 1,760 張中應顯示 train 1,420、val 190。Drive 掛載後筆記本能存取雲端硬碟，請只執行自己信任的程式。
4. 第 4 節依序執行 EXP-02（YOLO11n）、EXP-03（YOLO11s）。兩組均採官方預訓練、640 px、batch 16、100 輪上限、早停 20 輪、seed 42、AMP，停用水平翻轉。若顯存不足可將 BATCH 改為 8 並重新執行，兩組都會使用新設定。GPU 使用時間與可用額度以 Colab 實際顯示為準。
5. 第 5 節在同一份 val 上重評新權重與可選的 EXP-01，產生比較表、各類 AP50–95、訓練曲線及混淆矩陣。舊報告的 150 張驗證集與新版 190 張不同，請用此次重評的結果比較。EXP-01 與 EXP-02 亦有硬體、批次等差異，不能將所有差異歸因於補拍。最後 150 張 test 不參與選模。
6. 第 6 節提供結果 ZIP 下載。本次主程式使用本機 `exports/Colab_results/` 下的 `EXP-02/best.pt`、`EXP-03/best.pt`，並核對權重雜湊。請保留既有結果。其他實驗另存於 `runs/` 的獨立資料夾，解壓後在 Detector 用 L 選擇權重。沿用同一信心門檻與場景比較真人結印成功率、手勢過渡誤觸和 FPS。

## 中斷與恢復

雲端資料夾結構如下。識別碼由資料與訓練設定決定。

```text
MyDrive/NarutoAR/
  narutoar_識別碼.zip
  EXP-01.pt                    選用
  experiments/實驗識別碼/
    EXP-02/                    含 best.pt、last.pt、紀錄、圖表、快照
    EXP-03/
    comparison.csv
    NarutoAR_results_實驗識別碼.zip
```

第 1 輪、每 5 輪和結束輪會輪替寫入 slot0.zip、slot1.zip，含最佳與最後權重、最佳輪次、訓練紀錄與設定。請預留雲端空間，每次只開一個訓練工作階段。中斷後保持原檔、路徑及參數不變，從頭執行同一份筆記本。程式會用最近可用的完整快照繼續，略過已完成且校驗通過的實驗。未同步的輪次可能需要重跑。不要拿已完成並移除最佳化器的 last.pt 續訓。

## 開發驗證

在倉庫根目錄執行 `.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v`。另可執行 `.\.venv\Scripts\python.exe -X utf8 tests/smoke_colab.py`，以本機 CUDA、合成小圖和暫存目錄執行筆記本的訓練、恢復、比較和打包程式。這項離線測試不連接 Google Drive，不代表 Colab T4 實測結果。
