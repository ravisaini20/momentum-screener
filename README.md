# Momentum Screener

Ranks NSE stocks by 12-1 month momentum and shows the top 10 for each index, with price charts and Trendlyne SWOT counts. It runs on your own computer, only reads data, and never places orders.

**Login needs a KITE account (Zerodha).**

## Download

### [⬇ Download for Windows](https://github.com/ravisaini20/momentum-screener/releases/latest/download/MomentumScreener-Windows.zip)

Windows 10 or 11, 64-bit, 17 MB. Choose **Extract All**, then double-click `START.bat`. Not yet tested on a real Windows PC.

### [⬇ Download for Linux](https://github.com/ravisaini20/momentum-screener/releases/latest/download/MomentumScreener-Linux.tar.gz)

x86_64 or ARM64 (ARM64 is untested). Extract, run `./install.sh`, then open **Momentum Screener** from the app menu.

Both files are also available under [Releases](../../releases/latest), with `SHA256SUMS.txt` to check them. Neither needs admin rights. The first start downloads about 500 stocks and takes about 3 minutes.

- **Windows** may warn about an unknown publisher because `START.bat` is not signed: choose More info, then Run anyway.
- **Linux** needs Python 3.9 or newer. The installer downloads Zerodha's Kite CLI if you don't have it.

## Use

1. Sign in when asked. The login lasts about a day.
2. Pick an index. Click **chart** for prices, or **S**, **W**, **O**, **T** to sort by SWOT counts. **SWOT** opens Trendlyne's own box.
3. **Look up any stock** in the Nifty 500 to see its score, its rank in each index, its SWOT and its score chart.
4. Click **Refresh data** for the latest prices. Before 15:45 IST it uses the previous day's close.

The app's "What this tool does and how it works" page explains the score with diagrams.

## Know the limits

This is a ranking, not investment advice. In a 2022-2026 Nifty 200 backtest, the top-ranked stock made money in only 47% of 30-day holds, and its worst was -47%. The test used today's index members, so real results would probably be weaker. Only the Nifty 50, 100 and 200 were tested.

SWOT counts belong to Trendlyne and are read from its public widget, only for the stocks on screen, and kept 7 days. Its [terms](https://trendlyne.com/terms) restrict reuse of its information. Not affiliated with Zerodha, NSE or Trendlyne.

## Change it

- `config.json`: score dates, list length, dropdown choices
- `template.html`: main page and charts; `about.html`: explanation page
- `screener.py`: download and ranking; `app.py`: local page, SWOT and history lookup
- `packaging/build.sh`: builds both downloads into `dist/`

To run from source: `python3 app.py`, with the [Kite CLI](https://github.com/zerodha/kite-cli) installed.
