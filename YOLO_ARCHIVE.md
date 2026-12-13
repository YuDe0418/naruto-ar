# YOLO 辨識封存 · 2026-12-13

本機分支 `archive/yolo-recognition` 保存 NarutoAR v1.0.1、Collector、Trainer、Colab 筆記本、Detector 及相關測試。交件版改用手部關鍵點。原始資料與模型不進 Git。

- `tools/collector/dataset/` 有 train 1,420、val 190、test 150 張及配對標註。`runs/train_20261212_192304_297747/` 保留 EXP-01 的資料快照、設定、權重及紀錄。根目錄另有預訓練權重。
- `exports/` 含 EXP-01.pt 和 Colab 資料包。`exports/Colab_results/` 含 EXP-02（11n，42 輪）與 EXP-03（11s，61 輪）的 best.pt、complete.json、曲線、混淆矩陣及 comparison.csv。640 px、batch 16、上限 100 輪、patience 20、seed 42、AMP、fliplr 0。兩者 val mAP50–95 分別為 88.77% 與 88.34%。真人引導紀錄在 `reports/`。
- 本機獨立備份 `.local/archive/yolo-v101/originals.zip` 與 `sha256.json` 保留原相對路徑。私人 Drive 的 `NarutoAR/experiments/e02a4e8b904d9bad-1d7010430b/` 另有兩組 last.pt、args.yaml 及輪替快照。私人備份在同一 NarutoAR 下的 `YOLO_Archive_v101_e02a4e8b904d9bad/`，實驗編號為檔名前綴。保留原雲端路徑以便筆記本恢復。

## 恢復方式

1. 用 `git worktree add ../naruto-yolo archive/yolo-recognition` 開獨立工作目錄。僅在空的新目錄還原備份，逐檔比對 SHA-256。保留目前專案與原始資料。雲端另存的 last.pt 與 args.yaml 可用對應 complete.json 校驗。
2. 按該分支 README 安裝 .venv。在根目錄以 `.\.venv\Scripts\python.exe -X utf8` 加上 `tools/collector/main.py`、`tools/trainer/main.py` 或 `tools/detector/main.py` 執行。Trainer 檢查分組後可本機訓練，或依 [Colab 說明](tools/colab/README.md) 操作。用 `.\start-ar.bat` 啟動舊版，L 切換權重。
3. 對照原報告複測獨立 Detector 和 AR。在新實驗目錄存結果，避免覆寫 EXP-01 至 03。

## 未完成的 EXP-04

寅、申、亥、酉與跨環境表現不穩。光線分布、背景依賴及整合時縮放、取樣延遲均待查。未來先用相同錄影對照兩條輸入流程，再按場次隔離新背景、光線和過渡動作，評估各印召回、誤觸、整招成功率和延遲。尚未訓練 EXP-04。
