# 第三方來源與授權聲明 · Third-party notices

NarutoAR 是國立嘉義大學影像處理課程的非商業學術專題。以下說明本專題參考的辨識流程與隨附素材。各項授權分別適用。

## PoseClassificationCvzone

感謝 [donsolo-khalifa](https://github.com/donsolo-khalifa) 分享 [PoseClassificationCvzone](https://github.com/donsolo-khalifa/PoseClassificationCvzone)，並同意本專題使用其成果。

**書面許可**　2026 年 12 月 13 日，作者透過電子郵件同意 NarutoAR 團隊在申請所述的非商業教學與學術作品集範圍內，使用、修改及再散布相關程式碼，包括隨專題原始碼在 GitHub 發布。團隊承諾標明出處、保留原有著作權聲明並記錄修改。私人往來信件由團隊留存。

**實際參考範圍**　依本版[辨識器文件](tools/landmarks/README.md#辨識方式)，團隊參考原專案從影像擷取關鍵點、訓練分類器及即時推論的流程，自行實作雙手結印辨識。下表說明 NarutoAR 的實作，不代表直接修改了上游檔案。

| 階段 | NarutoAR 的實作 |
| --- | --- |
| [雙手定位](core/landmarks.py) | 以 MediaPipe Tasks 擷取雙手共 42 個關鍵點，保留兩手的相對位置。 |
| [特徵與分類](tools/landmarks/README.md) | 共用中心與尺度正規化，組合座標、角度與距離等 215 維特徵，比較三種分類器。 |
| [即時判定](core/recognition.py) | 雙手定位不完整或分類結果不夠明確時不確認結印，穩定累計 0.4 秒才觸發。 |

**Permission and scope.** On December 13, 2026, [donsolo-khalifa](https://github.com/donsolo-khalifa) granted permission by email to use, modify and redistribute relevant portions of [PoseClassificationCvzone](https://github.com/donsolo-khalifa/PoseClassificationCvzone) for NarutoAR’s non-commercial educational project, including publication on GitHub as an academic portfolio. NarutoAR references the original workflow and implements its own two-hand recognition pipeline. This project-specific permission does not grant a general license to downstream users.

## 隨附元件與素材

| 項目 | 來源與使用方式 |
| --- | --- |
| MediaPipe Tasks Vision | Collector 隨附 Google MediaPipe Tasks Vision 0.10.21、WebAssembly 執行檔與 Hand Landmarker 模型。詳見[來源清單](tools/collector/ui/mp/NOTICE.txt)與 [Apache License 2.0](tools/collector/ui/mp/LICENSE.txt)。 |
| Yuji Boku 字型 | Copyright 2021 The Yuji Project Authors。見[字型來源](https://github.com/google/fonts/tree/main/ofl/yujiboku)與 [SIL Open Font License 1.1](ar/assets/OFL.txt)。 |
| 日語合成語音 | 內建八句備援語音由 pyopenjtalk-plus 和 HTS Voice “Mei” 合成。製作方式、原作者與授權條件見[語音聲明](ar/assets/ja/NOTICE.md)。 |
| 手勢圖例 | Collector 的十二印圖取自團隊提供的巴哈姆特頁面截圖，十字印另依參考圖繪製。原圖作者及公開再散布權限尚待確認。 |

## 使用界線

NarutoAR 為非官方專題，與《火影忍者》權利人無隸屬或代言關係。上述手勢辨識許可僅涉及原作者授權的程式碼，未涵蓋動漫圖像、角色、影音、商標或其他第三方素材。自行匯入的錄音與內建合成語音分開管理。公開發布或重新散布前，請逐項確認素材權限，替換或排除尚未取得許可的素材。
