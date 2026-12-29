MOMENTUM SCREENER FOR WINDOWS
Login needs a KITE account (Zerodha).

START
1. Right-click the zip and choose Extract All. Use a folder you own, such as
   Documents or Desktop, not Program Files.
2. Open the extracted folder and double-click START.bat.
3. If it asks, press Enter and sign in with your Kite user ID, password and
   2FA code. The login lasts about a day.
4. The first start downloads about 500 stocks, which takes about 3 minutes.
   Then your browser opens the screener.
5. Later, click Refresh data for the latest prices.
Keep the black window open while you use it. Close it to stop.

GOOD TO KNOW
- Needs 64-bit Windows 10 or 11 and internet. No admin rights, nothing to install.
- Windows may warn about a file from an unknown publisher, because START.bat
  is not signed. A work PC may block it completely.
- It never places orders.
- Desktop shortcut: right-click START.bat, then Send to > Desktop.
- To sign out, open a terminal in this folder and run: runtime\kite.exe auth logout
- To remove it, sign out, then delete the folder.

INSIDE
app\      the screener (settings are in app\config.json)
runtime\  Python 3.14.4 from python.org and Zerodha's Kite CLI 0.3.1
