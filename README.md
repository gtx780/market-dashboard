# 台股美股多空儀表板

## 部署（GitHub）
1. 建立新的 repository（免費方案需設為 public，網頁也會公開）。
2. 解壓縮後用 git push 上傳到 main。請確認 `.github` 隱藏資料夾有上傳。
3. Settings → Pages → Source 選 **GitHub Actions**。
4. Actions → update → Run workflow，先手動跑一次。

排程：台北 09:00、15:00、21:00、03:00。GitHub 排程可能延遲。

## 本機測試
    pip install -r requirements.txt
    python update.py
    python -m http.server -d site 8000

## 注意
- 自動分數的換算規則在 update.py，與先前手動評分不同，機率也會不同；未經回測。
- M2、GDP 本來就是月／季資料。
- 美股資金流向、台灣貨幣分數、GDP 請手動改 manual.json。
