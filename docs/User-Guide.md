# Storm Notebook user guide

[简体中文](使用指南.md) · English

Storm Notebook runs on 64-bit Windows 10 and 11. It indexes Heroes of the Storm replays on your PC. The library keeps your match history and personal tags. Keep the original `.StormReplay` files for chat and detailed analysis.

## Choose a language

On first launch, the bilingual build uses the Windows display language. It starts in Simplified Chinese on Chinese systems and English elsewhere. Choose **English** or **简体中文** in the upper right, either during setup or on any main page. Save pending settings before switching. The page reloads and remembers the language in `data\language.txt` in the installation folder.

Browser sources and analysis pages follow the change within a few seconds. Reopen a native window to use the new language. Player names, tags, chat, file names and paths retain their original text. Match timestamps use UTC+8 in both languages. Replay names outside the known English and Chinese game vocabulary can appear in their original language.

If you don't see a selector, close the old console and start v1.2.3 or later. Both the Windows ZIP and the source ZIP support English and Simplified Chinese.

## Manual updates and migration

To update in place, select **Check & update** under **Replay Library** in v1.2.3 or **Updates** in v1.2.4 or later. Once the download finishes, close the console and restart the original launcher. Use the following process for a separate installation or a move to another PC.

### 1. Prepare both folders

Download a Windows x64 ZIP from [GitHub Releases](https://github.com/worcher/StormNotebook/releases/latest) or [Quark Drive](https://pan.quark.cn/s/69faf75e49cb). Check the version and language support. The mirror may be a little behind. Extract the entire ZIP into a new writable folder. Wait for the old scan to finish, save your tags, close the editor and exit the old console. Keep the old folder as a backup. When moving PCs, copy the old folder and your original replays separately.

### 2. Select the old installation

Run **Start Storm Notebook.cmd** in the new folder. Choose **Merge old library** on the welcome screen before importing anything. If you have already set up the new library, go to **Updates → Merge old library**.

Select the old folder containing the launcher, including if you previously used automatic updates. You can also paste its path and click **Preview**. The game’s Accounts folder contains replays. The folder you need here contains Storm Notebook. It usually has `data\notebook.sqlite`. If a database also exists directly beside the old launcher, that database takes priority.

### 3. Check the preview and merge

Review the old library path, new matches, tags and settings. Click **Confirm merge**. The app backs up the current database in `backups` under the new installation, then merges the records. The old library stays intact. If either database changes after the preview, run the preview again.

- Matches count once per match ID. The library retains multiple file locations for a match. If the same path points to two different games, a valid record in the new library takes priority.
- Tags merge by player account. Duplicates are removed. If a combined tag list exceeds 500 characters, the current tags stay in place. Review the skipped count and check the old library for those players.
- Your existing settings take priority. Missing settings can come from the old replay path, roster overlay, post-game editor, match brief, live analysis and recap. Check the language, update preference and browser filters separately.

Verify one older game and one previously tagged player. If the original replays moved, choose the new location in **Replay Library** and click **Save & scan**. If the merge asks for a restart, close the console and start the new copy again.

### Restore a pre-merge backup

Exit Storm Notebook and keep your current folder. Extract the same version into an empty folder. Create a `data` folder beside its launcher. Copy `notebook.sqlite` from the backup location shown after the merge into `data`. Launch the restored copy and verify it. Changes made after the backup are separate.

### Manual copying as a last resort

Only do this when merging is unavailable and the destination is empty. Copying cannot combine two populated databases.

1. Close both copies and the tag editor. Extract the new ZIP into another empty folder and leave it unopened.
2. Copy the entire old `data` folder beside the new launcher. Verify `StormNotebook\data\notebook.sqlite`. If `notebook.sqlite` was directly beside the old launcher, copy that database and any adjacent `notebook.sqlite-wal` and `notebook.sqlite-shm` files directly beside the new launcher instead.
3. Leave `program`, `.updates` and old launchers behind. Cancel any overwrite prompt. Run the new launcher and check your history, tags and replay location.

## Import your first replay

Extract the entire bilingual Windows package and double-click **Start Storm Notebook.cmd**. Both launchers open the same library. Minimize the console to keep the service running. Closing the browser leaves the service running. If a browser tab doesn't open, visit [the local library](http://127.0.0.1:18764/).

If an older source ZIP reports “No module named 'mpyq'”, extract v1.2.3 or later into a new folder. The source ZIP includes the runtime, vendor and dotnet folders alongside the launchers. Keep the folders together.

Confirm the detected folder or click **Browse…**. You can also paste the full path. Click **Start import** and wait for the progress bar.

- For several accounts, select `Documents\Heroes of the Storm\Accounts`.
- For one account, select its `Replays` or `Multiplayer` folder.
- For a collection, select the top-level folder. The scan includes subfolders.

An empty folder works if you haven't played yet. Enable automatic replay saving in the game. New matches are imported after the game finishes writing each replay.

## Check the loading screen

In **Roster Overlay**, turn on **Show on loading screen**. When Storm Notebook can identify the match, it displays teammates, opponents, their current hero, favorite hero portraits and your tags. Your own row comes first. Select a map with a recorded game and click **Preview roster** to try it. Portraits ship with the program and fall back to hero names when an image is missing.

If someone shows 45 games and 66.7% under **My WR with**, you won about two thirds of your decided games together. A result of 40% under **My WR vs.** is your win rate when they were on the opposing side. A dash means there's no usable result. An asterisk marks a count that includes games with unknown outcomes.

- A star before a name marks players who queued together. Players in the same party share a color, and a hollow circle marks a solo player. The lineup table in the roster overlay and the post-game tag editor use the same marks.
- Drag the title bar to move the window. **Alt + Shift + H** hides or shows it again.
- The default is 30 seconds. A previous 45-second setting changes to 30 once during migration. You can set it back. Available durations are 20, 30, 45 and 90 seconds, plus manual hiding.
- Set **History → Current account** for one account. If automatic detection picks the wrong player, select your account under **My account**.
- If the preview works but a real roster doesn't appear, check whether the game wrote the loading information and whether the account is identifiable. Try borderless mode if exclusive fullscreen hides the window.

## In-game overlay and match brief

Start Storm Notebook before loading into the map. You can close the browser and leave the console running. Both controls are in **Live Analysis** and work with streaming off. Automatic display and the brief hotkey are off by default on first use.

### In-game overlay

Once the gates open, press **Ctrl + F7** to show or hide the overlay for this match. It closes at match end. Select **Show automatically during matches** to display it every game when data arrives. The hotkey leaves this preference unchanged.

Choose **Preview and drag**. Without live data, the overlay shows a sample first. Release the mouse to save the position and use the sliders to adjust width and opacity. Right-click the overlay, finish editing in the app or wait two minutes to lock it. A locked overlay lets clicks through to the game.

### Match brief

Select **Enable hotkey** under **Match brief**. Press **Ctrl + F8** to show a click-through brief above the game for **5 seconds**. Press again to fetch the latest available data and restart the timer. **Alt + Shift + H** controls only the pregame roster.

In **Live Analysis → Match brief**, click **Preview brief** for an example. The preview stays on this PC. The hotkey is fixed at **Ctrl + F8**. You can turn it off or set a duration of 3, 5 or 8 seconds. On upgrade or import, the app replaces earlier shortcuts with Ctrl + F8 and keeps the on/off setting and duration. If registration fails, free this shortcut in the other application and click **Retry hotkey**.

- The top row shows the map, the game clock at the sample and how long ago the data arrived. The game writes in batches. After 60 seconds without an update, the brief warns that the data is stale.
- The middle shows the lead, levels, living heroes and each team's estimated chance of winning within 45 seconds. The five lower tiles compare levels, structures, lanes, resources and objectives.
- Once the hotkey is registered, the brief can calculate locally with live streaming off. It works without identifying your account. The preview and historical reviews leave the live match untouched.
- Before gates open, on an unsupported map, after a match or when no match is active, expect a status message. If the brief is hidden, try borderless mode. Desktop capture may include it.

If the app says the running server lacks brief support, close all Storm Notebook consoles, launch the new version, then click **Reconnect** or refresh the page. Closing a tab alone leaves the older server running.

## Add post-game notes

Once the game saves a replay, use the tag editor to make quick notes such as “good engages, often flanks”. Each row shows that player's most played hero portrait. Separate tags with commas. Press **Tab** to move between players, **Ctrl + S** to save or **Save all & close** to finish.

Turn off **Open the tag editor after each match** in **Roster Overlay** to stop the popup. Choose **Edit last match** to reopen it. For older games, open the match details and select **Edit match tags**.

## Find a player

In **Players**, search a name, alias, account ID or tag. Filter by previous allies, opponents or tagged players and sort by encounter count. Players are tracked by game account ID, so matching names stay separate and name changes stay connected.

Click a name to edit tags. Clear the field and save to delete them. Switch between **All games**, **As ally** and **As opponent**. Use **Heroes**, **Map**, **Party members** or **Matches** to explore that player's history. Hero and map tables in a player's profile use their perspective. The roster lists both your win rate and theirs when you were on opposing sides.

## Compare parties

In **Party Stats**, select up to four players from frequent allies or search by name, ID or tag. Click × beside a player to remove them. The win rate and match list update with the selection.

- **We were all in a party** includes larger parties with other friends.
- **Our party had exactly these members** includes only you and the selected players in that party.
- **We were on the same team** also includes allies matched with you by chance. Use this when party data is missing.

## Explore match history and chat

Use **My Stats** to filter by account, mode, period and map. Combine local accounts or select one account. Choose the past 24 hours, 3 days, 7 days, 1 month, 3 months, 6 months or a calendar year. **PvP only** filters for two teams of human players. **Reset** clears the filters.

The colored squares represent your last 20 decided games. Sort heroes, maps and party members by game count, win rate or losses. Game counts and shares include undecided matches. Win rates use wins divided by wins plus losses.

In **Match History**, search a date, player, tag or hero and click **View**. Check lineups, hero portraits, tags, party assignments and chat. In a narrow window, switch to **Chat**. Filter by team or search messages, players and heroes. Click a sender to open their profile. Only text saved in the replay is available. Voice chat is never transcribed.

## Add the roster to a stream

1. In **Roster Overlay → OBS / Bilibili Live**, click **Copy URL**.
2. In OBS or Bilibili Live on the same PC, create a browser source using [the roster URL](http://127.0.0.1:18764/obs). Set its size to **1280 × 540** and opacity to 100%.
3. Select a map, click **Preview roster**, position the source and click **Clear overlay**.

The intro changes by map. Your side appears on the left, including your map and overall win rates. The whole panel disappears when cleared or timed out. If OBS shows the old design after an update, refresh the source.

**Previews are visible to viewers.** The roster shows player names including any numeric suffixes, favorite hero portraits and win rates. It excludes private tags, chat and replay paths. Check your desktop capture separately for private windows.

## Follow live analysis

Enable **Live Analysis** before the game. This setting starts off and is remembered. Turning it off clears the live scoreboard. You can keep using the roster and historical reviews.

- **Browser source.** Copy [the scoreboard URL](http://127.0.0.1:18764/situation/overlay) into a separate source on the same PC. The source is transparent before gates open, then shows the map and scoreboard.
- **Overlay style.** Select Classic (default, **352 × 240**) or Minimal (**352 × 40**). The choice is saved and applied to the same live URL. Resize the source in your streaming software to fit the strip or leave it centered on a transparent canvas.
- **Minimal.** The strip normally shows advantage. It switches for three seconds when performance changes by at least 10 points or core threat by at least 10 percentage points in one sample. A change of at least 15 percentage points over 15 seconds also qualifies if threat is still moving in that direction. Simultaneous alerts show threat first, then performance.
- **Read the change.** Current values appear beside arrows showing the size and direction of the change. For example, 61% ↑25 means threat rose from 36% to 61%. Each sparkline runs from left to right and covers up to 20 seconds. The Minimal recap marks the winner and cycles through the selected final scores.
- **Classic.** The full board shows all factors at once and ends with trend charts.
- **Advantage.** The arrows point toward the leading team. Each 20 points adds an arrow, up to five. The middle rows show which factors contribute to the lead.
- **Performance.** The arrow shows recent performance against expected opportunity value. Around 50, it points horizontally.
- **Core threat.** Stronger flames indicate a higher estimated chance of ending the match in the next 45 seconds. Both teams can have low estimates at the same time.
- **Team colors.** When you play, your team is blue on your spawn side. If you spawn on the right, the overlay and match brief show red on the left and blue on the right. Custom game observers and unknown perspectives get blue on the left and red on the right. Reviews follow the recorded perspective.
- **Match recap.** A completed match triggers a recap that fades after 20 seconds by default. On the advantage chart, up favors Blue and down favors Red. Performance and core threat have separate lines for each team. An interrupted feed doesn't trigger a full recap.
- **Customize.** Choose up to eight metrics and click **Save settings**. The defaults are advantage, performance and core threat. You can also include level, structures, lanes, resources and objectives. Each page shows up to three metrics. All pages share the duration. Set it to zero to skip the recap. Changes apply at the next match end.
- **Test.** Editing recap options updates a private preview. **Preview recap** and **Test full match** send examples to the stream without saving. **Clear** ends a test. A real match takes over when the gates open.
- **Detailed analysis.** Click **Open analysis** or visit [the analysis page](http://127.0.0.1:18764/situation/analysis). Drag the timeline to look back, then click **Go live** to follow the latest frame.

The game writes temporary events in batches. Updates can pause between batches. Check the state shown in Live Analysis if no data appears.

## Review a finished match

Choose **Match History → View → Analyze match**. Keep the original replay. Playback, timeline seeking and event links work even if streaming was off during that match. The embedded scoreboard follows your selected frame. Your live broadcast continues independently.

Click **Last frame** for the last complete sample. Use **Frame details** for the five factors, team status and estimates. **Opportunities** compares expected and actual outcomes. **Event log** links each event to its first visible sample. **All frames** shows five-second samples. Export frames, events or opportunities to CSV for your own analysis.

Analysis covers 15 battlegrounds, including Haunted Mines and Blackheart's Bay. ARAM and training maps are currently unsupported. Scores are estimates and can be wrong.

## Choose how to update

Automatic updates are off by default. Enable them during setup or under **Updates** in the sidebar. Expand any version in **Release notes** to read its changes offline. Use **Check & update** for a single manual check.

When enabled, Storm Notebook checks stable releases on GitHub at startup and every six hours. It downloads, verifies and installs updates separately. It doesn't upload replays, chat or tags. Once an update is installed, finish your game, close the console and run the original launcher again.

- **Cancel update** stops a download or cancels activation before the next launch.
- Use **Retry** after a failure or cancel to stay on the current version.
- **Skip this version** leaves later versions eligible for updates.
- If a new version fails to launch, the app attempts to restore the previous version. Keep the `.updates` folder in place.

## Troubleshooting

**Why am I still running the old build?**

Close the old console, then start the desired installation. For automatic updates, use the original launcher. Verify the version in **Updates**. A newer local version is kept when GitHub's latest stable release is older.

**Can I use the library if GitHub is unavailable?**

Yes. Retry later after a timeout or rate limit. Check the system clock if certificate validation fails. The Quark mirror supports manual downloads. Automatic updates still use GitHub.

**How do I add copied replays or change folders?**

For files added under the current folder, click **Scan replays**. For a new path, choose it in **Replay Library** and click **Save & scan**. Earlier matches and tags stay in the library. The app groups duplicate or partial replays when possible. Review failed files near the bottom of the page.

**What should I back up or share?**

Exit the editor and console. Back up the entire `data` folder or the database beside the launcher and its sidecar files, plus your original replays. Share only the original ZIP. Your working installation, database and backups can contain personal records.
