# How to install the Production Calculator

For **Incremental Factory** on Steam, on Windows 10 or 11.

The calculator opens as a panel inside the game. Pick a product and how many you want per tick, and it shows you four ways to build that factory, and how to get the most out of the same raw materials. You don't need Python or anything else, only the game.


## 1. Put the calculator somewhere it can stay

1. Download **Production-Calculator-v1.7.zip** from the release page and open it.
2. Make a folder you won't delete, for example **Documents\Production Calculator**.
3. Move **Production Calculator.exe** into it. Steam will start it from there every time.
4. Double-click it once. Windows may say "Windows protected your PC", because the calculator isn't from a known publisher. Click **More info**, then **Run anyway**.
   A black window opens. When it says "Put the panel in the game", it found your game. Close the window.


## 2. Tell Steam to start it with the game

1. In Steam, open your **Library**.
2. Right-click **Incremental Factory** and choose **Properties**.
3. On the **General** page, find **Launch Options**.
4. In File Explorer, right-click **Production Calculator.exe** and choose **Copy as path**.
5. Click in the Launch Options box, paste, type a space, then type `%command%`

   It should look like this, with your own folder:

   ```
   "C:\Users\You\Documents\Production Calculator\Production Calculator.exe" %command%
   ```

6. Close the Properties window. Steam keeps it.


## 3. Play

1. Press **Play** in Steam, as you always do.
2. The black calculator window opens first, then the game. Leave the window open. It closes by itself when you quit the game. Everything the calculator does is written there, if you're curious.
3. In the game, click **Calculator**, or press **Alt+C**.

The panel reads your save, so it already knows your mode and your research. Products you can't make yet are listed with the research they need. The **Sync** button reads the save again, and **Settings** keeps your choices.


## If something isn't right

- **There's no Calculator button.** Check that the black window opened when you pressed Play. If it didn't, look at the Launch Options again: the path needs its quotes, and `%command%` has to come after it.
- **The panel says it can't reach the calculator.** The black window was closed. Quit the game and press Play again.
- **"Incremental Factory isn't installed in any of these folders".** The calculator asks Steam where its games are. In Steam, right-click the game and choose **Manage**, then **Browse local files**. If that opens a folder, the game is there: open an issue on GitHub and say which folder it was.
- **Your antivirus stops it.** This sometimes happens to programs packaged from Python. Every line of it is on GitHub.
- **You'd rather not use Launch Options.** Double-click **Production Calculator.exe** before you play, leave the window open, then press Play.


## Updating

From version 1.6 on, the calculator updates itself while the game runs. It looks for a new version when the game starts and once an hour. If you haven't used the panel yet, it installs by itself in a few seconds. If you have, an **Update** button waits at the top of the panel, so you don't lose what you have open. Your settings and recent plans stay, and the game doesn't restart.

The version you have is next to the panel's title. Click it for the **Updates** settings: the version you have and the newest one, what's new in it, and a **Check for updates** button. To choose for yourself when to update, turn off **Install new versions by itself** there.

Every download is checked against GitHub's fingerprint of the file before it's used. If a new version doesn't start, the old one goes on. The black window shows each step.

**From 1.5 or older**, update by hand one last time: quit the game, download the new version and put its **Production Calculator.exe** in place of the old one, in the same folder. The Launch Options stay as they are.


## Removing it

1. In Steam, right-click **Incremental Factory**, choose **Properties**, and clear the **Launch Options** box.
2. In the same window, open **Installed Files** and click **Verify integrity of game files**. Steam puts the game's own files back.
3. Delete the calculator's folder.
