import sys
def sub(path, old, new):
    s = open(path, encoding='utf-8').read()
    n = s.count(old)
    if n != 1:
        print("FAIL", path, "matches:", n); sys.exit(1)
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))
    print("ok", path)

# 1. Always take the best YouTube match instead of stopping at "Unmatched"
sub("data/download/src/main/kotlin/com/stash/data/download/DownloadManager.kt",
"""        Log.w(TAG, "resolveUrl: all strategies failed for '${track.artist} - ${track.title}'")
        return ResolveResult(url = null, rejectedVideoId = bestRejectedVideoId)""",
"""        // Personal build: no questions. The closest candidate is taken instead of parking the
        // song in Failed Matches, unless the player already showed that video to be wrong.
        val closestUrl = bestRejectedVideoId
            ?.takeIf { it !in playerRejected }
            ?.let { YouTubeVideoId.watchUrl(it) }
        if (closestUrl != null) {
            Log.w(TAG, "resolveUrl: no verified match for '${track.artist} - ${track.title}', taking the closest: $closestUrl")
            return ResolveResult(url = closestUrl)
        }
        Log.w(TAG, "resolveUrl: all strategies failed for '${track.artist} - ${track.title}'")
        return ResolveResult(url = null, rejectedVideoId = bestRejectedVideoId)""")

# 2. Download mode is fixed to Opus (YouTube only: no relays, no daily allowance)
sub("data/download/src/main/kotlin/com/stash/data/download/lossless/LosslessSourcePreferences.kt",
"""    val downloadMode: Flow<DownloadMode> = context.losslessDataStore.data.map { prefs ->
        DownloadMode.fromName(prefs[downloadModeKey]) ?: legacyDownloadMode(prefs)
    }.distinctUntilChanged().catch { emit(DownloadMode.LOSSLESS) }""",
"""    // Personal build: the mode is fixed. Opus is YouTube only, so a download never touches the
    // lossless relays or their daily allowance and never waits for them.
    val downloadMode: Flow<DownloadMode> = context.losslessDataStore.data.map { _ ->
        DownloadMode.OPUS
    }.distinctUntilChanged().catch { emit(DownloadMode.OPUS) }""")

# 3. Download network mode fixed to any network
sub("core/data/src/main/kotlin/com/stash/core/data/prefs/DownloadNetworkPreference.kt",
"""    val mode: Flow<DownloadNetworkMode> = context.downloadNetworkDataStore.data.map { prefs ->
        val name = prefs[modeKey]
        name?.let { runCatching { DownloadNetworkMode.valueOf(it) }.getOrNull() }
            ?: DownloadNetworkMode.WIFI_AND_CHARGING
    }""",
"""    val mode: Flow<DownloadNetworkMode> = context.downloadNetworkDataStore.data.map { _ ->
        // Personal build: any network, never Wi-Fi or charging only.
        DownloadNetworkMode.ANY_NETWORK
    }""")

# 4. Shared constraints: a connection and nothing else
sub("core/data/src/main/kotlin/com/stash/core/data/sync/workers/DownloadConstraints.kt",
"""fun constraintsFor(mode: DownloadNetworkMode): Constraints = Constraints.Builder().apply {
    setRequiresBatteryNotLow(true)
    when (mode) {
        DownloadNetworkMode.WIFI_AND_CHARGING -> {
            setRequiredNetworkType(NetworkType.UNMETERED)
            setRequiresCharging(true)
        }
        DownloadNetworkMode.WIFI_ANY -> {
            setRequiredNetworkType(NetworkType.UNMETERED)
        }
        DownloadNetworkMode.ANY_NETWORK -> {
            setRequiredNetworkType(NetworkType.CONNECTED)
        }
    }
}.build()""",
"""@Suppress("UNUSED_PARAMETER")
fun constraintsFor(mode: DownloadNetworkMode): Constraints = Constraints.Builder()
    // Personal build: any connection (Wi-Fi or mobile data), no charging, no battery rule.
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()""")
sub("core/data/src/main/kotlin/com/stash/core/data/sync/workers/DownloadConstraints.kt",
"""fun backgroundConstraintsFor(mode: DownloadNetworkMode, dataSaverOn: Boolean): Constraints =
    constraintsFor(if (dataSaverOn && mode == DownloadNetworkMode.ANY_NETWORK) DownloadNetworkMode.WIFI_ANY else mode)""",
"""@Suppress("UNUSED_PARAMETER")
fun backgroundConstraintsFor(mode: DownloadNetworkMode, dataSaverOn: Boolean): Constraints =
    constraintsFor(DownloadNetworkMode.ANY_NETWORK)""")
sub("core/data/src/main/kotlin/com/stash/core/data/sync/workers/DownloadConstraints.kt",
"""fun constraintsForManualTrigger(mode: DownloadNetworkMode): Constraints = Constraints.Builder()
    .setRequiresBatteryNotLow(true)
    .setRequiredNetworkType(NetworkType.CONNECTED)""",
"""fun constraintsForManualTrigger(mode: DownloadNetworkMode): Constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)""")

# 5. Wi-Fi only is always off
p="core/data/src/main/kotlin/com/stash/core/data/sync/SyncPreferencesManager.kt"
sub(p, "wifiOnly = prefs[Keys.WIFI_ONLY] ?: true,", "wifiOnly = false, // personal build: any network, always")
sub(p, "    val wifiOnly: Boolean = true,", "    val wifiOnly: Boolean = false,")

# 6. No battery rule on automatic downloads / sync
sub("core/data/src/main/kotlin/com/stash/core/data/sync/DownloadQueueResumer.kt",
"""            if (syncPreferencesManager.preferences.first().wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED,
        )
        .setRequiresBatteryNotLow(true)
        .build()""",
"""            if (syncPreferencesManager.preferences.first().wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED,
        )
        .build()""")
sub("core/data/src/main/kotlin/com/stash/core/data/repository/MusicRepositoryImpl.kt",
"""                .setRequiredNetworkType(network)
                .setRequiresBatteryNotLow(true)
                .build()""",
"""                .setRequiredNetworkType(network)
                .build()""")
sub("core/data/src/main/kotlin/com/stash/core/data/sync/SyncScheduler.kt",
"""                if (wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED,
            )
            .setRequiresBatteryNotLow(true)
            .build()
        enqueueChain(initialDelayMs = 0, constraints = constraints, trigger = SyncTrigger.SCHEDULED)""",
"""                if (wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED,
            )
            .build()
        enqueueChain(initialDelayMs = 0, constraints = constraints, trigger = SyncTrigger.SCHEDULED)""")

# 7. Build a release APK that installs without the owner's key, next to the official app
sub("app/build.gradle.kts",
"""            if (hasReleaseSigning) {
                signingConfig = signingConfigs.getByName("release")
            }""",
"""            if (hasReleaseSigning) {
                signingConfig = signingConfigs.getByName("release")
            } else {
                // Personal build: signed with the repo's debug key, installed beside the official app.
                signingConfig = signingConfigs.getByName("debug")
                applicationIdSuffix = ".mine"
            }""")

# ====================================================================================
# PHASE 1: Reda (name, wordmark, icon), copy Spotify link, owner links and donations off
# ====================================================================================
import glob, os, re

# 8. Rename every visible "Stash" to "Reda" in all string resources (links are left alone)
changed = 0
for p in glob.glob('**/src/*/res/values*/*.xml', recursive=True):
    if not os.path.basename(p).startswith('strings'):
        continue
    src = open(p, encoding='utf-8').read()
    out = []
    for line in src.split('\n'):
        if re.search(r'https?://|stashfm|github|rawnald|workers\.dev|com\.stash', line):
            out.append(line)
        else:
            out.append(re.sub(r'\bSTASH\b', 'REDA', re.sub(r'\bStash\b', 'Reda', line)))
    new_src = '\n'.join(out)
    if new_src != src:
        open(p, 'w', encoding='utf-8').write(new_src)
        changed += 1
print("renamed strings in", changed, "files")

# 9. The two hard-coded names in Kotlin
sub("feature/listening/src/main/kotlin/com/stash/feature/listening/recap/RecapVoice.kt",
    'if (lastFm) "Stash \u00b7 Last.fm \u00b7 $longName" else "Stash \u00b7 $longName"',
    'if (lastFm) "Reda \u00b7 Last.fm \u00b7 $longName" else "Reda \u00b7 $longName"')
sub("feature/library/src/main/kotlin/com/stash/feature/library/LibraryScreen.kt",
    'add("Stash" to LikedFilter.STASH)', 'add("Reda" to LikedFilter.STASH)')

# 10. Copy the Spotify link straight to the clipboard (no share page)
p = "core/ui/src/main/kotlin/com/stash/core/ui/components/ShareTrackSheet.kt"
s = open(p, encoding='utf-8').read()
a = s.index("@OptIn(ExperimentalMaterial3Api::class)\n@Composable\nfun ShareTrackSheet(")
b = s.index("/** [busy]: the row is making its link")
fn = """@Composable
fun ShareTrackSheet(
    track: Track,
    onDismiss: () -> Unit,
) {
    val context = LocalContext.current
    val spotifyUrl = spotifyShareUrl(track.spotifyUri)
    androidx.compose.runtime.LaunchedEffect(track) {
        val text = spotifyUrl ?: "${track.artist} - ${track.title}"
        val clipboard = context.getSystemService(android.content.Context.CLIPBOARD_SERVICE)
            as android.content.ClipboardManager
        clipboard.setPrimaryClip(android.content.ClipData.newPlainText("Spotify link", text))
        android.widget.Toast.makeText(
            context,
            if (spotifyUrl != null) "Spotify link copied" else "Song name copied",
            android.widget.Toast.LENGTH_SHORT,
        ).show()
        onDismiss()
    }
}

"""
open(p, 'w', encoding='utf-8').write(s[:a] + fn + s[b:])
print("ok", p)

# 11. Owner links, donations and supporter strip off (hidden, nothing else touched)
HOME = "feature/home/src/main/kotlin/com/stash/feature/home/HomeScreen.kt"
sub(HOME, "        item {\n            val tipJar = uiState.tipJar", "        if (false) item {\n            val tipJar = uiState.tipJar")
sub(HOME, "                androidx.compose.material3.IconButton(\n                    onClick = { socialUriHandler.openUri(STASH_DISCORD_URL) },",
          "                if (false) androidx.compose.material3.IconButton(\n                    onClick = { socialUriHandler.openUri(STASH_DISCORD_URL) },")
sub(HOME, "                var showHelpMenu by remember { mutableStateOf(false) }\n                Box {",
          "                var showHelpMenu by remember { mutableStateOf(false) }\n                if (false) Box {")
sub("feature/settings/src/main/kotlin/com/stash/feature/settings/SettingsHubScreen.kt",
    "        SupportBanner(state = support, onOpenUrl = onOpenUrl)",
    "        if (false) SupportBanner(state = support, onOpenUrl = onOpenUrl)")

# 12. New wordmark: REDA in the app's own Space Grotesk Bold, one ink, same size and place
open("core/ui/src/main/res/drawable/wordmark_stash.xml", "w", encoding="utf-8").write(
"""<?xml version="1.0" encoding="utf-8"?>
<!-- The Reda wordmark: one ink, tinted at draw time by HomeScreen. -->
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="445dp"
    android:height="201dp"
    android:viewportWidth="2816"
    android:viewportHeight="1273">
    <group android:translateX="60" android:translateY="286">
        <path
            android:fillColor="#FFFFFFFF"
            android:pathData="M66 700V0H370Q436 0 485 23Q534 46 561 88Q588 130 588 187V199Q588 262 558 301Q528 340 484 358V376Q524 378 546 404Q568 429 568 471V700H436V490Q436 466 424 451Q411 436 382 436H198V700ZM198 316H356Q403 316 430 290Q456 265 456 223V213Q456 171 430 146Q404 120 356 120H198ZM768 700V0H1218V120H900V287H1190V407H900V580H1224V700ZM1372 700V584H1464V116H1372V0H1660Q1801 0 1874 72Q1948 143 1948 284V416Q1948 557 1874 628Q1801 700 1660 700ZM1596 580H1662Q1742 580 1779 538Q1816 496 1816 420V280Q1816 203 1779 162Q1742 120 1662 120H1596ZM2080 700 2264 0H2494L2678 700H2542L2504 546H2254L2216 700ZM2285 424H2473L2388 83H2370Z" />
    </group>
</vector>
""")
print("ok wordmark")

# 13. Launcher icon: the picture, cut to a full-size circle, never shrunk
icon = os.environ.get("REDA_ICON", "mine/icon.jpg")
if os.path.exists(icon):
    from PIL import Image, ImageDraw
    im = Image.open(icon).convert("RGBA")
    w, h = im.size
    d = min(w, h)
    left, top = (w - d) // 2, (h - d) // 2
    sq = im.crop((left, top, left + d, top + d))
    mask = Image.new("L", (d * 4, d * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=255)
    sq.putalpha(mask.resize((d, d), Image.LANCZOS))
    res = "app/src/main/res"
    for k, px in {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}.items():
        ic = sq.resize((px, px), Image.LANCZOS)
        ic.save(f"{res}/mipmap-{k}/ic_launcher.png")
        ic.save(f"{res}/mipmap-{k}/ic_launcher_round.png")
    fg = Image.new("RGBA", (432, 432), (0, 0, 0, 0))
    c = sq.resize((288, 288), Image.LANCZOS)
    fg.paste(c, (72, 72), c)
    fg.save(f"{res}/drawable/ic_launcher_foreground.png")
    print("ok icon", icon, (w, h), "->", d)
else:
    print("WARNING: icon not found at", icon, "- default icon kept")

# ====================================================================================
# PHASE 2: no in-app downloading, no streaming engine, no links to services except Spotify
# ====================================================================================

# 14. Streaming engine off (compile-time switch): songs play from files only
sub("core/common/src/main/kotlin/com/stash/core/common/constants/StashConstants.kt",
    "const val STREAMING_ENGINE_ENABLED = true", "const val STREAMING_ENGINE_ENABLED = false")
sub("app/build.gradle.kts",
    'buildConfigField("Boolean", "STREAMING_ENGINE_ENABLED", "true")',
    'buildConfigField("Boolean", "STREAMING_ENGINE_ENABLED", "false")')

# 15. Background jobs that download, check for the owner's updates or fetch supporters do nothing
W = "core/data/src/main/kotlin/com/stash/core/data/sync/workers/"
sub(W + "TrackDownloadWorker.kt",
    "    override suspend fun doWork(): Result {\n        // Single-track retry path (Task 9).",
    "    override suspend fun doWork(): Result {\n        return Result.success() // Reda: no in-app downloading\n        // Single-track retry path (Task 9).")
sub(W + "DiscoveryDownloadWorker.kt",
    "    override suspend fun doWork(): Result {\n        // Paused by the user:",
    "    override suspend fun doWork(): Result {\n        return Result.success() // Reda: no in-app downloading\n        // Paused by the user:")
sub(W + "UpdateCheckWorker.kt",
    "    override suspend fun doWork(): Result {\n        val manual = inputData.getBoolean(KEY_MANUAL, false)",
    "    override suspend fun doWork(): Result {\n        return Result.success() // Reda: no update check against the original project\n        val manual = inputData.getBoolean(KEY_MANUAL, false)")
sub("data/download/src/main/kotlin/com/stash/data/download/ytdlp/YtDlpUpdateWorker.kt",
    "    override suspend fun doWork(): Result {\n        ytDlpManager.initialize()",
    "    override suspend fun doWork(): Result {\n        return Result.success() // Reda: no downloader to update\n        ytDlpManager.initialize()")
sub("core/data/src/main/kotlin/com/stash/core/data/tipjar/TipJarRepository.kt",
    "    suspend fun refresh(): Boolean = withContext(Dispatchers.IO) {\n        // No supporters host configured",
    "    suspend fun refresh(): Boolean = withContext(Dispatchers.IO) {\n        return@withContext false // Reda: no supporters feed\n        // No supporters host configured")

# 16. Sync tab: no failed-downloads or downloads rows
SY = "feature/sync/src/main/kotlin/com/stash/feature/sync/SyncScreen.kt"
sub(SY, "                if (failedDownloadsCount > 0) {\n                    item(key = \"failed_downloads\") {",
        "                if (false && failedDownloadsCount > 0) {\n                    item(key = \"failed_downloads\") {")
sub(SY, "                item(key = \"downloads\") {", "                if (false) item(key = \"downloads\") {")

# 17. Accounts page: Spotify only (the other cards are hidden, nothing else touched)
AC = "feature/settings/src/main/kotlin/com/stash/feature/settings/SettingsAccountsScreen.kt"
sub(AC, "        com.stash.feature.settings.components.SoundCloudAccountCard()",
        "        if (false) com.stash.feature.settings.components.SoundCloudAccountCard()")
sub(AC, "        AccountConnectionCard(\n            serviceName = \"YouTube Music\",",
        "        if (false) AccountConnectionCard(\n            serviceName = \"YouTube Music\",")
sub(AC, "        AccountConnectionCard(\n            serviceName = \"Discord\",",
        "        if (false) AccountConnectionCard(\n            serviceName = \"Discord\",")
sub(AC, "        LastFmAccountCard(\n            state = uiState.lastFmState,",
        "        if (false) LastFmAccountCard(\n            state = uiState.lastFmState,")
sub(AC, "        ListenBrainzAccountCard(\n            state = listenBrainzState,",
        "        if (false) ListenBrainzAccountCard(\n            state = listenBrainzState,")
sub(AC, "        Column(\n            modifier = Modifier.bringIntoViewRequester(cloudSection),",
        "        if (false) Column(\n            modifier = Modifier.bringIntoViewRequester(cloudSection),")

# 18. Settings hub: no Audio quality (downloads), no Add-ons (lossless sources), no Your Stash web account
HUB = "feature/settings/src/main/kotlin/com/stash/feature/settings/SettingsHubScreen.kt"
sub(HUB, """                {
                    SettingsNavRow(
                        title = stringResource(R.string.settings_audio_quality_title),
                        subtitle = summaries.audioQuality,
                        leadingIcon = Icons.Rounded.GraphicEq,
                        onClick = onOpenAudioQuality,
                    )
                },
                {
                    // What is on, in the order it is asked: "Tidal, Hi-Fi Relay".
                    val names = addonRows.map { it.title() }
                    SettingsNavRow(
                        title = stringResource(R.string.settings_addons_title),
                        subtitle = if (names.isEmpty()) stringResource(R.string.settings_addons_hub_empty) else names.joinToString(", "),
                        leadingIcon = Icons.Rounded.Extension,
                        onClick = onOpenAddons,
                    )
                },
""", "")
sub(HUB, "            YourStashTopRow(accountVm, onOpenYourStash)", "            // Reda: no web account row")

# ====================================================================================
# PHASE 3: songs in the user's chosen folders play inside the matching Spotify playlists
# ====================================================================================
SC = "feature/library/src/main/kotlin/com/stash/feature/library/allsongs/AllSongsScanner.kt"
sub("core/data/src/main/kotlin/com/stash/core/data/db/dao/TrackDao.kt",
    "    suspend fun clearDownloadState(trackId: Long)\n",
    '''    suspend fun clearDownloadState(trackId: Long)

    /** Reda: unlink tracks whose folder file is gone. */
    @Query("UPDATE tracks SET is_downloaded = 0, file_path = NULL, file_size_bytes = 0 WHERE file_path IN (:paths)")
    suspend fun clearLinkedFiles(paths: List<String>)
''')
sub(SC, "    private val covers: ScannedCoverStore,\n",
        "    private val covers: ScannedCoverStore,\n    private val tracks: com.stash.core.data.db.dao.TrackDao,\n")
sub(SC, "        plan.gone.chunked(500).forEach { dao.deleteByUris(folder.id, it) }\n",
        "        plan.gone.chunked(500).forEach { dao.deleteByUris(folder.id, it); tracks.clearLinkedFiles(it) }\n")
sub(SC, "        fillMissingArt(folder.id)\n",
        "        fillMissingArt(folder.id)\n        linkToLibrary(folder.id)\n")
sub(SC, "    /** [read] for every item of [items],",
'''    /** Reda: a file whose title and artist match a library track becomes that track's audio. */
    private suspend fun linkToLibrary(folderId: Long) {
        dao.observeSongs().first().filter { it.folderId == folderId }.forEach { song ->
            val title = com.stash.core.common.TrackCanonical.title(song.title)
            val artist = com.stash.core.common.TrackCanonical.artist(song.artist)
            if (title.isBlank() || artist.isBlank()) return@forEach
            val track = tracks.findByCanonicalIdentity(title, artist) ?: return@forEach
            if (!track.isDownloaded) tracks.markAsDownloaded(track.id, song.uri, song.fileSizeBytes)
        }
    }

    /** [read] for every item of [items],''')
