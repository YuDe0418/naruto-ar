# 八術日語合成備援

此資料夾內的八個 WAV 由 [make_calls.py](../../make_calls.py) 使用 [pyopenjtalk-plus 0.4.1.post10](https://pypi.org/project/pyopenjtalk-plus/0.4.1.post10/) 與 **HTS Voice “Mei”** 合成。已調整語速和音高、裁除首尾靜音、加入短反射聲並調整峰值。這些合成音檔與使用者自行匯入的動畫錄音分開保存。

HTS Voice “Mei” was released by the [MMDAgent Project Team](https://www.mmdagent.jp/). Copyright © 2009–2013 Nagoya Institute of Technology, Department of Computer Science. [Original voice model notice](https://raw.githubusercontent.com/tsukumijima/pyopenjtalk-plus/master/pyopenjtalk/htsvoice/LICENSE_mei_normal.htsvoice) · [Creative Commons Attribution 3.0](https://creativecommons.org/licenses/by/3.0/).

播放無須安裝語音模型。只有需要重建這八個 WAV 時才需另備 Python 3.12 環境及上述套件，在專案根目錄執行 `python -m ar.make_calls`。
