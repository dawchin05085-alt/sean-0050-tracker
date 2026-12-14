# Sean 0050追蹤器

追蹤 Sean 的台股部位盈虧，股價每 15 分鐘（盤中）由 GitHub Actions 從臺灣證券交易所抓取。

## 修改持股
編輯 `data/holdings.json`：
- `shares` 股數、`total_cost` 總成本（含買進手續費）、`avg_cost` 均價
- 可加多檔股票；上櫃股票 `market` 填 `otc`，個股 `type` 填 `stock`（證交稅 0.3%）
- 有手續費折扣可改 `fee_discount`（例如 6 折填 0.6）

## 手動更新股價
Actions → Update stock prices → Run workflow

損益算法比照券商：市值 − 賣出手續費 − 證交稅 − 總成本。僅供參考。
