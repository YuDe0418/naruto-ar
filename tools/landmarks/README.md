# Landmark Detector v0.1.0

可直接雙擊根目錄的 `start-detector.bat`。命令列請在專案根目錄執行。主程式與獨立測試使用相同的 `.ar-venv`。先用 `.\start-ar.bat --prepare` 準備環境，然後執行

```powershell
.\.ar-venv\Scripts\python.exe -X utf8 -m tools.landmarks.detect
.\.ar-venv\Scripts\python.exe -X utf8 -m tools.landmarks.detect --video "D:\videos\practice.mp4"
```

Q 或 Esc 離開。畫面顯示原始候選分數、手數、耗時、穩定時間及最後確認的印。僅影片可加 `--headless`。同時只開一個鏡頭程式。預設讀取本機 model.json，也支援 `--model lr`、`rf` 或 `gb`。只載入本人訓練或信任的 joblib，雜湊可檢查損毀。

## 2026-12-13 測試結果

選模時只用 train 擬合，以 190 張 val 評估。每次計分都把缺手的正樣本當漏判。

| 分類器 | 門檻 | 正確率 | Macro F1 | 結印序列重播 | 分類 P95 |
| --- | --- | --- | --- | --- | --- |
| Random Forest | 0.70 | 91.58% | 94.59% | 52/60 | 4.52 ms |
| Gradient Boosting | 0.70 | 91.58% | 94.59% | 52/60 | 1.23 ms |
| Logistic Regression | 0.80 | 94.21% | 96.19% | 54/60 | 0.75 ms |

選模版 LR 在驗證照變暗、變亮、縮遠、放近、旋轉及左右邊緣換成灰色後的正確率依序為 90.53%、73.68%、92.11%、92.63%、92.11% 與 97.89%。這是合成情境。過曝會明顯退化，無印即使未達確認時間仍有單張誤判。

**交件版 LR** 使用 1,253 筆訓練、152 筆驗證及 1,244 筆訓練衍生的完整雙手樣本重新擬合，測試圖 0 筆參訓。同一組測試照片曾用於前版評估，以下屬複測，不能推論全新場地表現。150 張含無印的正確率 88.67%（133/150），Macro Precision 88.61%、Recall 87.86%、F1 86.82%。130 張正樣本正確 113，漏判 15（含 7 張未定位雙手），錯印 2。20 張無印皆拒絕。

**限制**　寅 10/10、申 10/10、亥 9/10、酉 0/10、巳 4/10，其餘各 10/10。酉的 8 張被拒絕，2 張錯認寅。巳的 6 張漏判都未能定位雙手。測試照順序重播 44/60，通靈 0/10、豪火球 4/10，另四招各 10/10。若需可靠演示，按 3 點選忍術。補強可優先以不同角度的 Bird、Snake 短片匯入，留新場次做驗收。

Windows 隱藏視窗以驗證照重播，六招自由及引導鳳仙火各一次完成，影分身、通靈、豪火球的短段畫面約 60 FPS，取樣到回傳中位數 47 ms、P95 79 ms。7 秒攝影機探測無雙手入鏡，僅確認取流。尚無真人跨環境連招成功率。

同 64 張驗證圖逐張暖機後量測，舊版 YOLO11n 與手掌定位分別消耗約 16.1 和 30.0 CPU 毫秒／張，新版合併定位與分類約 39.1 CPU 毫秒／張。舊模型 Torch CUDA 配置峰值約 64 MiB，新辨識器不用 CUDA。這是元件比較，未量測整機功耗或全程 GPU 使用率，渲染仍使用 OpenGL。

## 本機重建

現有電腦和交件包可直接使用模型。以下指令會更新 `.local/landmarks/` 的衍生資料、報告和模型。需保留的舊實驗先另存，原始照片、標註和 YOLO 檔案不變。

```powershell
.\.ar-venv\Scripts\python.exe -X utf8 -m tools.landmarks.extract
.\.ar-venv\Scripts\python.exe -X utf8 -m tools.landmarks.train
.\.ar-venv\Scripts\python.exe -X utf8 -m tools.landmarks.check
.\.ar-venv\Scripts\python.exe -X utf8 -m tools.landmarks.train --release
.\.ar-venv\Scripts\python.exe -X utf8 -m tools.landmarks.train --test
```

- `extract` 讀取 Collector 的 train、val、test。正樣本由 txt 取 0–12，空白註記為內部 Unknown（−1）。跨組同連拍 ID、相同縮圖或 64×36 灰階縮圖平均差低於 1.5 會停止。拍攝時間與連拍 ID 不能證明環境獨立。
- 選用 `extract --videos "D:\seals"` 加入已分類影片。例 `train\Tiger\take1.mp4`、`val\Unknown\take2.mov`。資料夾用原英文類名或 Unknown，每秒約取 3 張。一次拍攝只分配給一組，整支影片需同一類，切勿把轉場混入正類。用不同場次驗收。訓練集另做一次明暗及 ±12° 旋轉後重新定位，測試圖不參與擴增或訓練。
- `samples.csv` 保留每張圖的來源、分組、批次、類別、手數、原因及耗時。`extraction.json` 記錄各類擷取率。`data.npz` 保存原始點、特徵及訓練增強的來源索引。缺手樣本保留原標籤，排除於擬合之外，仍納入端到端評分。
- `train` 比較 RF、GB、LR。依驗證集的無印誤觸、錯招、單次推論 P95、整招成功次數和 Macro F1 選擇。每個分類器產生 .joblib、val_*.json 及混淆矩陣 CSV。test.json 和 test_confusion.csv 由 `--test` 獨立產生，不更新模型。端到端指標含 13 印及 Unknown。另列正樣本命中、漏判、錯印、非印誤收與定位失敗率。
- `--release` 固定選出的模型種類與門檻後，將選模版另存於 selection/，用訓練資料及合資格的驗證批次重新擬合預設模型。與同類測試照拍攝時間相差不足 60 秒的連拍批次整組排除。test 不參與擬合。驗證報告只適用於重新擬合前的選模版。
- `check` 以選模版和 Collector 驗證照片測光線、遠近、傾斜及左右背景遮換並輸出 stress.json。每條路線從 10 個起點輪播同類照片，每印 1 秒、過渡 0.2 秒，15 Hz 判定、5 Hz 換圖。這項測試只驗證結印事件，不代表真人影片、完整施術或不同房間的成功率。

## 辨識方式

參考 [PoseClassificationCvzone](https://github.com/donsolo-khalifa/PoseClassificationCvzone) 的擷取、分類、推論流程。原作者已於 2026 年 12 月 13 日以電子郵件同意本專題的使用申請，詳見[第三方來源與授權聲明](../../THIRD_PARTY_NOTICES.md)。本專題自行實作雙手結印辨識。沿用專案既有 MediaPipe Tasks，不另載入 CVZone、人體骨架或臉部分類器。

所有輸入先統一為自拍鏡像，缺手時嘗試反向偵測。若僅定位一手，以該手為中心局部搜尋雙手並還原全圖座標，不用真實框。按手腕位置固定順序，兩手共用中心和尺度。深度以各自手腕為原點，跨手距離只用 XY。126 座標加上指節、指尖、掌面、腕距與比例，共 215 維。平均兩種鏡像的機率，缺手、低信心、首兩名差距不足 0.15 或負類均拒絕。穩定累計 0.4 秒才確認，短暫漏判可保留進度但不累計漏判時間，持續同印只觸發一次。
