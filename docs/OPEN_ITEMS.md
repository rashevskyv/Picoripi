---
status: current
updated: 2026-10-26
owns: unfinished work
tokens: 75.1k
purpose: Everything left open, one line each, by work package
---
# Open items

## Castlevania: Harmony of Despair, PS3 and Xbox 360 (no plugin, parked 2026-10-21, branch `feat/harmony-of-despair`)
- PS3 `data/text/textres_*.txrc`: header (magic, per-file u32 at 0x4, version 1), 18 groups, 2528 entries, pooled strings from 0x2800. Pool bytes look encrypted (7.9 bits per byte); no keystream found for LCG (MSVC, glibc, Konami, NR, 69069) or xorshift, byte or shift variants, per file or per entry.
- Decrypted EBOOT (RPCS3 `--decrypt`, local copy only): TOC base r2 = 0xB70E60 from the descriptor pairs. The slot at r2-0x1404 is read as a size limit in a string routine, not as a file opener. Decoder not found.
- Runtime: the header copy sits in RPCS3 memory as raw ciphertext. Plaintext "Press the START" is not in memory. GDB stub reads stall; guest mapping of the copy is unresolved. No watchpoints tried.
- X360 (LIVE STFS, `58410A7A\000D0000\652844FE...`): directory at block 0; start block u24 LE at 0x2F; size u32 BE at 0x34; hash pages verified by SHA-1 through L0 table 3, then +1 shift, last group +2. Extracted TXRC files are not valid yet.
- Next: find the TXRC reader with RPCS3 debugger memory breakpoints, or give up on text and keep this note as the record.

Every unchecked item that is not already a task in `docs/audit/2026-10-01/TASKS.md`. One line each; delete
the line when it is done or moved into a plan.

## Shared translation, stage 1 follow-ups (2026-12-08, `core/collab/repo/`, `components/collab_repo/`, DECISIONS D51)

- Stage 2 and later: comments, votes and glossary proposals (the inbox fields exist, empty); the GitHub transport with device sign-in (members submit a pull request that touches only `inbox/<login>.json`); the public web page; the co-author ROM build.
- N64 projects: `Block.source_file` is the ROM file name, so two people with differently named ROM files get different fingerprints; add a stable per-source id to the row key and the fingerprint.
- Plugin hook for fonts and text textures that live outside the project's source folder; today the owner adds their folder by hand in Share, and it always unpacks under `fonts/extra<N>` (the "textures" kind of `export_package` has no dialog field). Needs `plugins/base_game_rules.py` and `plugins/spec.py` (AGENTS checklist item 4).
- A local block rename changes the key and the fingerprint, so Get is refused until the name is restored; a stable block id would remove this.
- The series glossary is copied into the member project at package time; decide how later glossary changes reach members.
- `reviews/*` only grows and a moderator's approvals are re-sent with every Send; prune both after Get confirms them.
- Toolbar counters "new / mine" for shared translation.

## Companion translation rows (2026-11-09, branch `claude/web-translation-companion-82b8dc`)

- Rows sync only by hand (Tools → Sync Translation with Companion); add them to the auto-sync on project open and close if the owner wants it.
- Every push sends the whole project; send only changed rows when a big project makes the push slow.

## Quick find follow-ups (2026-10-26)

- `handlers/search_handler.py::_find`: Prev repeats a match at character zero because `-1` also means the end-of-string sentinel; reproduce with two matching strings before changing the reverse-search offset.
- `handlers/list_selection/physical_selection_mixin.py::select_string_by_absolute_index`: when an active physical-view filter excludes the target, the absolute-index fallback can select a different visible row; define how navigation reveals filtered results. Hide empty strings cannot hide a nonempty original match with a valid empty cache.

## Luigi's Mansion, GameCube and 3DS (`plugins/luigis_mansion_1_gc`, `plugins/luigis_mansion_1_3ds`, 2026-10-22, branch `feat/luigis-mansion`)

- GameCube, done: the disc unpacks, 1226 message records in 89 files read and write byte-identical, a build changes one record and keeps `sys/main.dol`. Dolphin boots the built image (movie-driven run, frame dumps).
- GameCube, done: on-screen proof. The owner's Dolphin screenshots show the marker IDs of the translated build in the game's text box. The first boxes show records of event 001.
- 3DS, open: Azahar still renders black at 0 FPS. Tried: Vulkan (`graphics_api=2`), Software (`graphics_api=0`), and no LayeredFS mod. The log stops about 1.3 s after the service stubs in every run. The preview recipe (`azahar_home_manual.ps1`) uses the same runner, so the difference is not in the launch method. A visible Azahar window (normal desktop, sound 100%) is black too, so the hidden desktop is not the cause.
- Owner checks (not in the repo): `Luigi's Mansion\1\GameCube\owner_check_marked.bat` (marked build, Dolphin) and `Luigi's Mansion\1\3DS\owner_check_new_game.bat` (3DS mod, Azahar). Both start their private emulator and were tested; the owner reports what is on screen.
- GameCube, done: the preview window (`window.py`, from main.dol `fn_800433B4` / `fn_80041DB8` / `fn_8004225C`): window place, texture, speaker colour and icon, text place, scale 0.85, shadow, two lines a page. `config.json` width limits are now 502 (the scissor edge in font pixels) and 471 (the earlier box measurement).
- GameCube, open: the preview does not draw the choice box (`<CHOICE>`, nine-piece frame `fn_8003B390`) or the window open/close animation; a message shown only as a choice gets the default window. Inline `<COLOR>(n)` in a message is not coloured in the preview. The window is from static code reading, not checked against a screenshot of the game.
- GameCube, open: the port (`Luigi's Mansion Recompiled` v1.1) is not run. The release is unpacked in a private folder; the port needs `--us-disc <iso>` and a private `APPDATA` (its settings and install.ini live there).
- GameCube, done: the dialogue font `FONTbfn1` inside `sys/main.dol` is a font source (`dol_font.py`); the port draws with that copy (`text_archive.cpp::findFont`, guest address 0x80306560), not `font_12.bfn`.
- GameCube, open: 130 Ukrainian lines are over the 471-unit box limit (46 over the 502 clip). Measured with the in-game WID1 widths; the English example calibrates to 429 exactly. Grouped by scene in `over471_by_scene.json` (local working file, not in the repository). Translator work: shorten or rewrap.
- GameCube, open: `event38:3` has `è` (French `très`), which Shift-JIS cannot encode; the line stays English. Translator fix, not changed here.
- GameCube, open: the Shift-JIS fallback maps `—` to `―`, `«` to `“`, `»` to `”`. The owner must approve these as text marks.
- GameCube, open: the draft font's 66 letters come from three sources (copies, game glyphs modified, donor-drawn). The 40 donor-drawn cells are the ones to redraw (`lm_font_work\sheet\README.md`). No LM3 or 3DS Cyrillic font was used.
- GameCube, open: Luigi's Mansion Recompiled (lm-nx, Switch and PC target) refuses any changed `main.dol`: SHA-1 of the whole file is compared at `src/port/main.cpp:70`, `src/recomp/main.cpp:447-453` and `src/setup/disc.cpp:40` (constants `src/port/dol.cpp:75-78`, hard-coded, not read from a config file). No external font or second DOL is loaded. Needs the authors: a hash of the code sections only, or a font override. Not forked.
- GameCube, open: textures with English text (`game_usa.szp`, `e_*.bti`) are not in `texture_sources.json` yet. The Yay0 writer is literal-only (larger archives); add the matcher if the disc runs short.
- 3DS, done: the CIA unpacks with the key file; the English `main.gmsg` reads 2182 messages (2181 text, 1 raw) and writes byte-identical.
- 3DS, done: GAR version 5 reads in `core/containers/grezzo.py` (read only): the eight `Region_US/English/UI*.gar` archives parse, 285 entries, names and data offsets check out. Write-back is refused (the write layout is not verified).
- 3DS, done: the black render was a private-copy config fault. The region was forced to Europe; region set to auto fixes it. The title menu shows the test mod string in Azahar.
- 3DS, open: the UI texts and textures are not listed in a source file yet; the archives are readable, the member formats (layout, texture) are not classified.
- 3DS, open: the fonts `romfs/Region_US/*.gzf` (GZFX) are not listed in `font_sources.json`; check them with `core/font_formats/gzf.py`.
- 3DS, done: the plain CXI loads in Azahar. The first load failed (`Failed to load ROM (Error 1)`) because the seeded KeyY was applied to the exheader and ExeFS header; the repo reader uses it only for ExeFS `.code` and RomFS (`core/containers/n3ds.py` `_key`). Fixed in the scratch decrypt step (not committed; the repo's reader already does it).
- Workspaces: the series folder (GameCube and 3DS subfolders); the `zt` bat scripts were not made (no `zt` module for these games); the Picoripi project file is the working path.

## Default key source (`core/project_library/key_source.py`, 2026-10-22, branch `feat/key-source`)

- Done: consent-gated download of the 3DS, Switch and Wii key files from the pinned default source (D48), with the
  wizard (Get keys first, then Choose a file) and the Console keys tab (source settings, Download again).
- Not done: the owner's first real download in the app. The tests use a loopback server only, by design.
- Open: Wii U keys (`keys.txt`, `otp.bin`, `seeprom.bin`) are in the source, but Picoripi has no Wii U key slot. Add a slot
  and a reader first.
- Note: Switch `title.keys` is not in the download table (`SOURCE_FILES`). No reader uses it.
- Open: a source the user sets has no hash record. Only the registered file gets a parser check. `boot9.bin` and
  `seeddb.bin` from such a source are not checked.
- Open: on an update of the default commit, `DEFAULT_REF` and `SOURCE_FILES` change together. Nothing checks that they
  agree; a test would need the repository.
- Open: the legal status of these keys depends on the user's country. The owner decides whether the default stays.
- Open: `core/containers/gcm.py` refuses a Wii disc with "a Wii disc: its files need a key, which Picoripi does not read yet". The Wii reader exists now (`wii_disc.py`, `keys.bin`). Reword the message to point to Console keys.
- Open: some plugin build messages say "console keys" in lower case (`plugins/madworld`, `no_more_heroes`, `okami_wii`, `wario_land_shake_it`). The settings tab is "Console keys". Align the wording with a `uk.json` pair per string.
## 3DS image formats (`core/containers/n3ds.py`, `z3ds.py`, `core/project_library/images.py`, 2026-10-22, branch `fix/3ds-image-formats`)

- Open: encrypted 3DS formats are proven on synthetic data only. The owner's key store had no 3DS key file on 2026-10-22, so no real encrypted `.cia` or `.cci` ran. Set the 3DS key file (Settings, Console keys), then check Luigi's Mansion 2 `legit.cia` and Yo-kai Watch encrypted files.
- Open: no real Z3DS sample is on disk (`.zcia`, `.zcci`, `.zcxi`, `.z3ds`). The reader follows Azahar's `file_derived.cpp`; a real file is the first proof.
- Open: a multi-content CIA is read from content index 0 only (for example the e-manual at index 1 is not read).
- Open: a manual `.cfa` has a base-game title ID (`00040000...`), so the wizard treats it as a game and unpacks it whole. A manual belongs to `manual_3ds`.
- Open: the update overlay of a game with no unpack hook is checked on the owner's Luigi's Mansion 2 dump only, not on a base game with its update.
## Fixed-key 3DS and compressed Switch RomFS (`n3ds.py`, `switch_compressed.py`, LM2 plugin, 2026-10-22, branch `feat/fixedkey-nca-compressed`)

- Open: the fixed system key (title ID category bit 0x10) is not checked on a real system title; no owner sample. The zero key is checked on the four owner manuals (`.cfa`, all pass).
- Open: a compressed RomFS in an update (a BKTR patch over a compressed base) is not tested; a compressed patch section and a compressed ExeFS are refused.
- Open: the LZ4 decoder is pure Python. The Luigi's Mansion 2 HD RomFS (6.5 GB logical) reads whole in about 190 s on this PC; a full unpack to disk is not timed. The plugin writes only `romfs/art/fe`.
- Open: the HD pairs are unpacked as the workspace does (`bundle.nlgh`, `strings.nloc`). The 8 workspace files match byte for byte; the 15 other files have no workspace copy to compare. Repacking HD pairs is not in the product.

## Supported images (`supported_images`, `feat/supported-images`, 2026-10-22)

- Open: 95 plugins declare `unchecked` (their identify reads no game ID; the folder or image is taken as the game). Each needs the owner's image ID and a detection check, then the entry becomes `disc`, `title`, `code` or `serial`.
- Open: 46 entries have region `Not stated` (3DS title IDs of pokemon_gen6, pokemon_md_3ds, Wii U HD titles of zelda_bmg and zelda_ww, pokemon_gen5 and gen7 codes, and the unchecked plugins with no region in the wiki). Read the region from the owner's copy.
- Open: `pokemon_gen5` codes IRBO, IRAO, IRBE, IREO, IRDO, IREE: which game and region each one is.
- Open: `castlevania_gba`, `mhp3rd`, `policenauts`, `xenoblade_2`, `zelda_totk` ids come from the wiki and tests only (not from detection code); declared as `unchecked` with the id in the note.
- Open: Switch title regions are `All regions`; the Switch title ids are region-free, so confirm each one on a real title.
- Open: `supported_images` on `default_plugin`, `plain_text`, `manual_3ds`, `system_3ds`, `wii_sysfont` is `any`; confirm no plugin needs a narrower list.

## Share project (`core/project_library/share.py`, 2026-10-20, branch `feat/project-share`)

- Open: translation files outside `translation_path` are not packed; their paths are cleared. Example: the
  Twilight Princess fonts in `ISO/UA/root/res/Fontus` (`fonts_dir_path`).
- Open: import takes an extracted game folder (or the one file); it does not unpack a game image as the wizard does.
## Silent Hill 2 sh23ds 3DS and the message table (`plugins/silent_hill2_switch`, `plugins/silent_hill2_pc`, 2026-10-20, branch `feat/port-sh2-3ds`)

- Blocked for the pack gate: the packer (`pack.py`) requires the Director's Cut `sh2pc.exe`, MD5 `f3f5360298b6d0f6f2e09cf24a0925d1`. Checked 2026-10-20, no copy of that exe exists on disk: the EE installer, the EE folder and the sh2-nx package keep no original exe (no embedded PE with that hash).
- Found 2026-10-20: the Ukrainian DC patch installer `silent_hill_2_dc_ukr_patch.exe` (Inno Setup, extracted with innoextract to a private scratch folder) holds `app\sh2pc.exe` (6,238,208 B, MD5 `b5c07aa4`). It is not the gate exe, but it has the DC layout: all 174 stage-table pointers of the packer (58 stages, addr/ev_list/ev_pos) are in it, the font table sits at the packer's address `0x806480`, and `events.py` on it gives 58 stages and 2,078 events (the documented DC count). The EE exe gives unmapped addresses in the same run.
- Done 2026-10-21: the full pack is built in WSL (`PACK_EXIT 0`, 5,750 files, 1.4 GB) from a private DC-layout game folder with the gate bypassed (`SH23DS_BYPASS_MD5=1` in the scratch copy only). The Ukrainian `events` and `font` overlay is copied over it. The port builds (`make`, devkitARM) and `makerom -f ncch` packs a plain CXI.
- Open 2026-10-21: the CXI boots in a private Azahar copy (preview NAND, sdmc and nand pointed at the private copy; the shared tool's config had pointed at the shared folder). The Silent Hill 2 and Konami logos show. The game process then exits about 34 s after launch, with no fatal line in `azahar_log.txt`. Blocker: the exit reason is not known yet; the log shows repeated `svc=0x32 ... description=1015` errors.
- Done 2026-10-21: the private Azahar copy points its NAND and SD at its own folders. The port's `debug.txt` (`logos 0`, `newgame 1`) starts a new game: the restroom (stage 2, `er01`) runs with the in-game HUD, and the game keeps running past 34 s. The earlier exit came from the shared-folder SD path, not from the homebrew.
- Open 2026-10-21: no Ukrainian line on screen. A-press runs (examine the mirror) and `itemget 1` showed no message; `itemget 1` ended on the start-up screens. Next: use `pt` playtest lines (`ev <n>`) from `port/source/playtest.c` to trigger a stage message, and check `ptlog.txt` on the private SD.
- Open: no Ukrainian line is on screen yet (not reached yet).
- Open: the packer's MD5 gate still refuses this exe. A scratch copy with the gate removed is the next test, but a full pack also needs tex3ds (devkitPro), ffmpeg (Bink movies) and texture encoding in WSL. None is installed on Windows; WSL has gcc.
- Reference: the patch's Ukrainian data files are byte-identical to our Switch translation (109 files). Its font differs in one glyph (cell 122, the Ї cell) and two width entries (cells 61 and 173). Treat the patch as a reference for the Ї glyph; the translator decides.
- Done 2026-10-20: stage 1 is `Stg_tgs_trial` (`s01.msg` from `stage_tgs_trial_msg_e.mes`). The Switch translation has no file for it, so nothing is written until the file is translated.
- Open: the stage 0 message file (`stage_sample_msg_e.mes`) has no stage. The packer's stage table (`sh2-3ds-port-kit/data/dc/stage_table.json`, ids 1..58) has no stage 0 (`Stg_null`). No exe on disk holds the stage names (only the PS2 debug enum in the packer's table).
- Open: full-width codes (0xE0 and up: the results-screen star and the Latin letters) have no glyph in the Ukrainian font, so they are not drawn. The port cuts each line at 128 characters.
- Open: the 3DS font comes only from the Switch Ukrainian atlas, scaled. The capital Ї is the spare cell 122 (Ъ shape) until the translator draws it.
- Open: the sh23ds packer writes 7 kinds of `.msg`. The 8 translated files it does not read (`config_pc`, `item_msg_e`, `letter_*`, `m_card_msg_e`, `memo_msg_e`) are not in `3ds/sh23ds`.
- Done 2026-10-20: the session restore calls the plugin's `migrate_session_snapshot` when a session's `data_layout` differs from the plugin's `session_data_layout()` (`core/data_processor/session_manager.py`; the PC plugin declares layout 2 in `plugins/silent_hill2_pc/rules.py`). The PC plugin maps the rows and the edits with `mes_legacy.migrate_block`; a merged-row edit whose length changed is dropped with a log line. The Switch plugin does not migrate (its rows are message bodies without the head and tail bytes): such a session is not restored and the project opens from its files, which are unchanged. The user's unsaved edits in that session are lost. Save before upgrading.
- Font: the base is our Switch font (`EE\sh2e\font`, with our capital-Ї work). The Ukrainian patch differs in cell 122 (its Ї) and in the width entries 61 and 173. Not adopted.
- Open: the sh23ds packer does not need a patch for the messages or the font. Copy the output over the packer's `3ds` folder.

## Wario Land: Shake It! (Wii, USA, `RWLE01`; workspace in a private folder, 2026-10-20)

- Done: the RVZ is copied from `_new\Wario Land - Shake It (USA) (EnFrEs).zip` to `Wii\source\` (the zip stays). The RVZ is read with `core/containers/wia.py` (no key). Partition 1 is the game (`RWLE01`); partition 0 is `RELSAB`. The FST offsets and sizes are shifted by 2 (Wii).
- Open: no plugin yet. Needed: `wario_land_shake_it` with unpack (RVZ, partition 1), text, fonts (`.breft`/`.breff`), textures, and a Dolphin/Riivolution mod build. The visible-edit proof in a private muted Dolphin copy is not done.
- Done 2026-10-20: the game partition is extracted to `Wii\ISO\files` (2,341 files, 3.5 GB) and `Wii\ISO\sys` (boot.bin, bi2.bin, fst.bin); the listing is `Wii\ISO\_listing.txt`. Formats by magic: `GFAC` packs (`.gfa`, 2,225 files; the packs hold `BRRES` graphics, `TPL` textures and the messages), `RSTM` (`.brstm`), `THP` (movies), `RSAR` (`wario.brsar`), `REFT`/`REFF` (effects), `U\xaa8-` (`.arc` sound archives), a UTF-16BE `home.csv`.
- Open: the text is `message_english_USA_*.bmg` (BMG, `MESGbmg1` with INF1 and DAT1) inside `env\Message\<language>\__PACK__.gfa`. The BMG magic is in clear, but the section bytes after it are not a plain BMG. The GFAC/GFCP payload is compressed or encrypted: not decoded yet. Next: find the GFCP entry table and test the Nintendo LZ and the other codecs in `core/containers`.
- Open: `plugins/zelda_bmg/bmg_tool.py` cannot read these BMG bytes yet (encoding ID error), so the reader needs the decoded payload first.
- Open: no UA translation exists. This is a new translation project.
- Open: the Switch recomp of this game has no public repo. A search on GitHub (`gh search repos`) found none; the Reddit post was not reachable.

## Black & White (openblack, Switch) and Black & White PC

- Handed to another agent (2026-10-20). Not worked on in this branch.
- Open: openblack has no string-table or font loader, and `LOAD_LANGUAGE` throws. A local text path in openblack may come later (licence ignored for internal use; code never committed).
## Okami HD Switch (`plugins/okami_hd`, 2026-10-21, branch `feat/okami`)
- Text codes (2026-10-21, fix on `fix/okami-ps2-text`): 0x0001 is the period, 0x0002 the comma, 0x0003 the question mark, 0x0004 the exclamation mark, 0x0009 the opening quote, 0x000A the apostrophe, 0x00C6 the hyphen. 0x0001 was taken for a space, so a typed space drew a dot. There is no space code: a space is a string break of the record, and 0xA001 is a line break (shown as a newline). Still tags: 0x0005-0x0008, 0x000B-0x0010 and the 0x80xx / 0xA0xx / 0xD0xx control codes.
- Text rows: one row per record (was one row per string). The first letter of a record was taken for a header (1241 records in PS2 `_DATA0.AFS`); the header is now only a control unit or the "me51" header.
- Text growth: a record may change length. The codec keeps every record on a 4-byte boundary and every section on a 16-byte boundary (the disc layout, checked on all 345 PS2 entries), and rewrites the container offsets and RUNOFS64 starts. A section never shrinks below its loaded size. The HD Switch build is not proven in the game (see the next item for the PS2 result).
- Emulator proof: the private Eden route needs a `prod.keys` file in the private copy, which the rules do not allow. The real Switch MCP (`switch_mcp.py frame`) did not answer. Built test mod: `atmosphere/contents/0100276009872000/romfs/data/st1/r101.bin` (+12 bytes, one line grown by 40 %).
- Eleven small MSD sections (`r011`, `r030`, `r031`-`r034`, `rd02`-`rd06`): no dialogue; their only printable runs are block names (`MessR031`) and two resource names (`hm29`); the rest is big-endian u32 values. Kept as raw bytes, never changed.
- Ukrainian glyphs: 66 atlas cells are assigned to the Ukrainian letters (codes 0x5E-0xE2, cell = code + 3), chosen among codes the English strings never use. Their glyphs are blank or Latin-1 accents today; the owner draws them in the Font Editor (`font_sources.json`, texture `etc/core_30.bin` at 0x93C0, `texture_grid` with the DDS backend). Packing an unedited atlas returns the original bytes (checked).
- Textures with text: sixteen English pictures (`data/illust/help_*.dds` DXT3, `control_*.dds` BC7) are listed in `texture_sources.json`; the DDS backend (`core/texture_formats/dds.py`) reads them and writes changed blocks only. Not yet opened in the Texture window by a person, not checked in the game.
- PC version (Okami HD, PC): the owner asked for a clean installed copy; the SKIDROW ISO is at 95.3 % and the Catalyst repack at 1.2 %.
- PS2 (`plugins/okami_ps2`, USA disc, SLUS_211.15): the build writes a new disc image. Proved on the owner's disc: a rebuild that rewrites all 345 `_DATA0.AFS` entries with their own bytes gives the identical ISO (SHA-256 equal); a +26 byte edit of entry 14 reads back exactly and keeps the archive in place. An archive that grows past the free sectors moves to the image end (synthetic test only; the owner's disc has about 289 free sectors after `_DATA0.AFS`). `_DATA1.AFS` has no message entries.
- PS2 emulator proof (PCSX2 2.8.2, private copy, hidden desktop, no audio): the build with entry `1179` grown +48 bytes (container `_DATA0.AFS`) boots and runs. The grown narration line wraps inside the box in three lines (`reports/proof/fix_grown_line_wrapped_in_box.png`, local only). The game passes the Sakuya talk that froze before (`fix_sakuya_talk_start_grown_1179.png`, `fix_after_sakuya_issun_run1.png`) and reaches the field (`fix_field_run1_600_presses.png`). Likely cause of the old freeze: the +38 byte growth moved every later record and section off its 4-byte and 16-byte boundary. The fix keeps both boundaries; no control run with the misaligned layout was repeated. Not yet proven: the other 1179 cutscenes and the full game; the red box on picture 0072 is not on the screen check.
- Wii (`ROWP08`, Ready at Dawn port, encrypted image): `plugins/okami_wii` reads the 1034 message containers of `files/_data0.afs` (streamed) and the two archives' entries through `WiiImage`. The containers are big-endian (AFS table is little-endian); the codec takes `endian`. Round trip: 1034 of 1034 unchanged. Build writes only the changed entries as files (`afs/DATA0/NNNN.bin`); the Wii disc image is written by `wii_writer` (see the Wii disc build item below).
- PS2 pictures (2026-10-21, branch `feat/fonts-tex-okami-wario`): 18 TIM2 pictures with Japanese labels or menu text are Textures sources (`plugins/okami_ps2/texture_sources.json`, `pictures/DATA0/NNNN.tm2`). Proof at file level (no PS2 BIOS, no emulator): entry 0022 (a label, 2,176 bytes) edited with a red box in its translation copy; the built disc image holds it; 4,010 other AFS entries are identical to the owner's disc; the edited entry reads back equal.
- PS2 font: not found. `_DATA0.AFS` entries 0–12 and 397–411 (66,624 and 66,144 bytes, TIM2 / TPL 256×256) are illustrations, not glyph pages. The Japanese labels are pictures, so the text is not a font.
- Wii disc build (2026-10-21, `plugins/okami_wii/build.py`, target `wii_iso`): a plain copy of the base disc with the changed archives rebuilt (`core.containers.afs`) and written with `wii_writer.write_changes`. Proof at file level: entry 0886 grown by 64 bytes in its translation copy; the built disc reads it back equal; the other 4,527 entries of `files/_data0.afs` are identical to the owner's disc. No emulator run.
- Wii font search (2026-10-21): the `_data0.afs` entries are 4,528; no RFNT, FONT or CMAP magic; the nested `AFS\0` archives (233) hold CRI audio (`(C)CRI` headers); the message containers carry TPL sections of UI panels (no text); the `files/dll/Release` modules and `sys/main.dol` hold no TPL or RFNT headers. The font is not located yet.
- Wii pictures and font: not found yet. The small TPLs of `_data0.afs` (entries 21, 31, 33–37) are effects and icons; the large ones (entries 0–12, 397–411, 855–864) are illustrations and maps; `_data1.afs` holds movies and illustrations. The Wii label pictures are still unlocated; next: find the Wii counterpart of the PS2 label pictures by their size class.
- Wii text: 474,945 strings; about 1/3 of strings hold a `{xxxx}` tag, and 81 % of the 16-bit units are known letters or control codes (PS2: 86 %). The unknown units that look like ASCII (`Mess`, `Info`) sit in records the table layout may misread; check on the screen before the translator relies on them.
- Wii: no emulator run (Dolphin is not used here). Growth of a Wii entry is untested in the game.
## Pokémon recomp packages (`plugins/common/pokemon_recomp.py`, 2026-10-22, branch `feat/pokemon-recomps2`)

- Done: a pret build with a same-length message change runs in EmeraldRecomp v0.1.2 (SHA-1 `7c3ab2…`, the same bytes as an in-place patch).
- Done: the GBA re-recompile route (`plugins/common/recomp_templates/gba_resym.sh`, copied into the package as `recompile_UA.sh`). It imports the build's ELF with gbarecomp's importer, derives a base config for the new SHA-1, runs `gba_recompile` and builds the port (WSL, gbarecomp 215da74). The ROM address of the port's ReadFlash1 stack copy comes from the ELF (`rf_old` in `PORTS_BY_BASE_SHA1`; FireRed 0x081DEA30, LeafGreen 0x081DEA0C).
- Done: FireRed (USA v1.0, base `41cb23…`) and LeafGreen (USA, base `574fa5…`) use that route. The base ROM is a clean pret build of `port\pokefirered` (no source overlay): it gives `41cb23…`. Proof edit: the intro line "creatures called POKéMON." gets a second sentence, "Stay safe out there, kids." (+27 bytes, its own page). FireRed ROM `84edb17e…`, LeafGreen ROM `430578a3…`. The stock FireRedRecomp v0.0.4 exits with code 3 on the FireRed ROM (self-heal: interpreter Undefined at pc 0x03007F88). The re-recompiled ports show "Stay safe out there, k" at frame 1720 (headless, `shots\oak27c_1720.png`, `shots\lg27c_1720.png`).
- Done: Gold (USA) Gen 2 route. `set_gen2_gate_UA.py` takes the pret build's `.sym`, writes `tools/rom_manifest_<block>_<sha8>.json` (RAM symbols keep the shipped values), adds `manifestBySha1` to the block and makes `RomImporter` load that manifest for the SHA-1. It also moves the baked `{GEN2_TEXT:BB:AAAA:Label}` placeholders of `data/generated_gen2_<block>/text.lua` that still point at a moved label; the importer reads label texts from there, not from the manifest. Proof: New Bark Town sign text +25 bytes (ROM `1553efb4…`), portable import in LÖVE 11.5, window hidden. The sign shows "Watch your step, friend!" (`runs\gold_sign2\shots\sign_10_page.png`).
- Open: Silver and Crystal ship the same package (the gate, the symbol map, the manifest rule). Not run in the port.
- Open: the Gen 2 gate edits two files of the user's Gen2Recomp checkout (`src\core\GameVersion.lua`, `src\import\RomImporter.lua`; `.bak` for each). A Gen2Recomp version with other text at those lines makes the script stop with an error; nothing is half-written.
- Open: the owner's translated FireRed build (`_tmp\proof_ws`, ROM `5a45d0e6…`, built from the source overlay) ran in the stock release with FULLY_STATIC coverage. A changed build is still re-recompiled, because a changed build can move code (the +27 ROM does).
- Open: the pret WSL tree `~\pk\work\pokefirered` is not a clean base (it holds the owner's source overlay). A clean build needs `agbcc\install.sh` run into the tree first; `2_build.bat` does this.
- Open: the Gen 2 cache is keyed on the canonical SHA-1 (`RomImporter.lua`). A translated import in the default save folder can replace an official import. Portable mode (`portable.txt`) keeps them apart; the package README says so.
- Open: the recompile step needs WSL, cmake, ninja and the port's submodules. gba_recompile takes about a minute; the FireRed port build about four minutes. Keep the build tree on the WSL disk.
- Owner decision: the package ships no GBA BIOS and no LÖVE runtime. Both come from the owner's own copies.
## Castlevania: Belmont's Curse (Switch, `plugins/castlevania_belmonts_curse`, 2026-10-21, branch `feat/castlevania-new`)

- Open: the English string tables are translated (SWUK, 2 698 of 2 751 strings changed; 53 lines stay English: debug texts, names, resolutions; 18 empty originals). Owner decision: keep those 53 English, or translate them too.
- Open: the mod is not checked on a console. NX-MCP (`nxmcp.py`, 192.168.50.69:57331) answered with a screenshot: the Homebrew menu, the game not running, so the mod has not loaded. A run needs the owner's go-ahead and the console lease (`console_lock`). Verified without a console: the rebuilt bundles are uncompressed with the flags of the SWUK bundles (0x240); the catalog is the game's catalog with `m_BundleSize` set to the new file size for the two rebuilt bundles and nothing else (all 3 051 records have `m_Crc` 0 and size equal to the file, so `m_Crc` stays 0).
- Open: the SWUK catalog differs from the game's catalog as a whole (prefix-compressed internal ids `0#/`, `m_RedirectLimit` 255) and keeps the old sizes (104 012 and 427 304). Ours keeps the game's layout; SWUK's localization and font bundles are 344 276 and 3 319 672 bytes.
- Open: the rebuilt localization bundle is 558 468 bytes (the 2 698 changed tables are appended after the data, so the old copies stay in the file). The SWUK file is 344 276. Size only; no load check yet.
- Open: the SWUK font has no `{`, `}`, `ê`, U+200B or `№` (5 characters the translation uses; they stay English). Owner decision: keep, or add glyphs.
- Open: 7 632 interface, room and narration texts (30 bundles, `source\ui\`) are in the project and write back, but the translation copy is still English. The build writes no interface bundle until a text differs.
- Open: room text (`room-*`) without shown text (`New Text` placeholders, locale-key sprites) is not in the project.
- Done: every text object of the interface, room and narration bundles reads (the managed-reference fix below).
- Done (2026-10-21): the managed references read. All 4 958 156 objects of the 3 051 bundles read and round-trip byte for byte (was 1 841 unread: 1 824 MonoBehaviours in narration, projectiles and mob-data). The fix is in `core/unity/typetree.py`: the `ManagedReferencesRegistry` is read once per object (a registry nested in a managed type is skipped, as UnityPy does), and an array of aligned items aligns once after the array. Seven type names missing from `common_strings.py` were added (`FileSize`, `Hash128`, ...). On four bundles the decoded values equal UnityPy's for all 9 884 readable objects.
- Open: the narration dialogue lines (`Narration_ACT1`, `ACT2`, `ACT3`, `ArcanaDialogueCompletion`) are the English table entries: 1 334 of 1 497 references resolve to them. Their `scenes` and `speakers` fields are metadata; the build ignores them.
- Open: 163 dialogue references name their collection by GUID or leave it empty. The GUID collection (the character names) is not in the English localization bundle, so those lines are not exported. The speakers are actor GUIDs without names: the catalog keeps its keys encoded and they were not decoded.
- Open: the narration bundle has its own copy of the text "All is silent..." (a TextMesh Pro object). It is the same text as in `ui\ui-dialogues.json`; both are translatable entries.
- Open: the Unity format 22 reader is verified on the 3 051 bundles of the base and update (all bundles and plain serialized files parse; unchanged files round-trip byte for byte). Raw `.resS` and `.resource` streams are not parsed (they are not serialized files).
- Done: `picoripi\project.uiproj` is made by `run_unpack` and `ProjectManager.create_new_project` (the wizard's calls, headless); it loads with 74 blocks (45 tables, 29 interface) and 10 379 strings. The GUI wizard click path was not exercised.
- Owner decision: DLC (the 106 KB stub and the add-on NSP) is out of scope.
## Wario Land: Shake It! Wii (`plugins/wario_land_shake_it`, 2026-10-21, branch `feat/wario-land`)

- Done: GFAC + GFCP (BPE) codec in `core/containers/gfac.py`; 2225 packs parse; the English pack round-trips; the entry checksum is a function of the name and is kept as stored.
- Done: the English BMG files (575 messages) load and re-save byte for byte.
- Done: the build "Wii disc image (ISO, English)" writes a plain ISO with the English pack replaced (`wii_writer.copy_as_iso` + `write_changes`). Needs the Wii key file (`console_keys`).
- Done (proof): the ISO boots in a private Dolphin copy; a test edit in a story subtitle shows on screen (scratch build only, not in the project). Input: a Wii Remote timer expression for 2, A and + (`Device = DInput/0/Keyboard Mouse`, `Extension = None`) and BackgroundInput.
- Done: the wizard path creates the project in `picoripi\` (unpack through `build.run_unpack`, project file through `ProjectManager`).
- Removed: the Riivolution patch and Dolphin descriptor target (the loading was never shown in Dolphin).
- Open: the checksum hash function is unknown, so a new file name cannot be added to a pack yet. Only edits to existing entries are supported.
- Done (2026-10-21): three game fonts are Font Editor sources (`font_sources.json`, format `brfnt`): `GameFont.brfnt` (menus and messages, `Common/Common` `common.arc`; the copy in `menu_bar.arc` follows it through `sync_glyphs_with`), `movieFont.brfnt` (story subtitles, `Common/Movie`) and `StaffRollFont.brfnt` (credits, `Common/Ending`). `params.min_sheets` 16 gives 77 spare cells (483 codes used). Ukrainian letters: type them in the Font Editor; each typed letter gets its own code and cell (`bcfnt` adds CMAP entries). Checked on the real font with a scratch script (not in the test suite, game data is not allowed there): an unchanged pack is byte-identical, and two new codes map to spare cells.
- Done (2026-10-21): seven English picture packs are unpacked (`ResultResource`, `ShopResource`, `FileSelectResource`, `CommonResource`, `TitleResource`, `SelectMainResource`, `PadGuide`); `texture_sources.json` lists about 52 TPL pictures with English words (result labels, Buy / Don't Buy, Missions, New Record!, Exit Shop, Stage Select, Treasure List, Save Data1, the Wii Remote tip). The GFAC pack opens as an archive (`gfac.GfacContainer`), so `member` walks reach the U8 files inside.
- Done (2026-10-21): the disc build writes every edited font or picture pack from the translation folder. Proof: the built ISO holds the edited font pack (byte-equal to the translation copy); all six message entries decode to the same text.
- Open: Japanese-only pictures (for example `mission_comp_icon_01`, the Japanese result and shop labels) are not listed.
- Done (visible proof, 2026-10-21): the story subtitles use `movie_talk.brlyt` with `movieFont.brfnt` (Common/Movie). A private Dolphin copy of the built ISO (scratch, frame dumps, muted) shows the test block in place of every 'e' in the subtitle "Now both this legendary treasure...". The first build used the wrong cell geometry for movieFont (25 x 33, one column); the fixed build is the proof.
- Open: GameFont (menus, dialogue window, pause and menu bar layouts: `window_01_talk`, `pause_window`, `menu_bar`) is not shown on screen yet. The GameFont 'e' cell is solid in the built ISO (759 of 759 pixels); the screens need gameplay.
- Open: the Ukrainian letters have no glyphs yet; the owner draws them. The cell check shows the edited test glyph is solid (759 of 759 pixels) in both font copies.
- Open: other languages (`English_EUR`, `French_USA`, ...) are not reference columns yet.
- Open: no text-fit problems (no length limit is known for the BMG strings).
- Open: the build takes about 13 to 17 minutes (the writer seals every cluster in Python).
- Open: the Emu Radar report is a status page only (no game screenshots, no game text).
- Owner check: the console key store file in the Picoripi data folder (`console_keys.json`) was written twice by a helper that imported the main checkout; the `wii` entry is the owner's `keys.bin` path. The previous value is not known.
## Black & White, openBlack Switch port (`plugins/black_and_white`, 2026-10-21, branch `feat/black-and-white`)

- Open: the port draws no game text. `RUN_TEXT` plays voice only, `LOAD_LANGUAGE` throws "not implemented", and nothing reads `ADD_TEXT` (`src/CHLApi.cpp`, `src/LHScriptX/MapScriptCommands.cpp`). A translated line shows only after an openblack change: a text parser, a text display for `RUN_TEXT`, and a font with Cyrillic glyphs.
- Open: no visible proof yet. The Switch console was on another game (Animal Well) and the port is not installed there; the Switch MCP timed out on connect. A Windows proof needs Visual Studio Build Tools and vcpkg; a Switch build needs devkitPro. Both are owner decisions.
- Open: the port NSP holds three encrypted NCAs, so its binary cannot be read without keys. The keys are not used.
- Open: the escape for a line break inside a text. The file keeps `\\n` (two backslashes and n) and a few bare line feeds; the game's reading of them is not checked.
- Open: fonts (`Font0-0.bmp`, `Font0-1.bmp`, `HelpFont.bmp`, `*.fff`) and textures with text (`Front_end_buttons.raw` and others) are not in the plugin. The port loads neither, so their formats are not checked against it.
- Open: the translation is empty: 0 of 6,974 lines are translated.
- Owner: the reference files of the Russian overlay (`reference\ru_mod\`) are for format study only. Its text and voice are not used.

## Conker: Live & Reloaded (Xbox, USA) (`plugins/conker_lr`, 2026-10-21, branch `feat/conker-lr`)

- Done (build, not checked in game, 2026-10-22): the subtitle box constants are in the XBE (wrap 20 to 40 characters, line limit 4 to 6, fixed height 160.0 to 240.0). `xbe_box.py` changes them in a copy of `default.xbe` after each site holds its original bytes; the build target `xbe_box` writes the copy. The original is not changed. The height is not a change to the shared float at 0x00649428 (25 other instructions read it): the two height loads of the bubble point at a float 240.0 at 0x00566FD0, which no 32-bit value refers to. Config: `config.py` (`BOX_WRAP_CHARS`, `BOX_LINE_LIMIT`, `BOX_HEIGHT`). Open: the recomp port reads the same constants from its lifted code (request in the report, not applied there); the in-game size is not checked yet.
- Done (growth): a longer line rebuilds the blob and moves the table, the block index, header pointers and section sizes (`caff_text.write_slots`); all 69 English files pass identity and growth checks on the disc. Found on 2026-10-22: the strings are read from the LSBL table (the old text scan read the index as text and overwrote it); with this, MPDuel marked alone runs past the multiplayer menu in a private Eden copy.
- Fixed in the writer (2026-10-22, cause from the recomp session's report `docs/conker-text-limits-picoripi.md`): a grown bank kept its old data size (header +0x34) and its checksum (+0x14); the game sizes its buffers from those fields and rejects a wrong checksum. `caff_text.write_slots` now grows +0x34 and recomputes +0x14, and `caff_text.check` runs before every write. Open: the on-screen check in a private Eden copy is not run yet.
- Open: the header field +0x34 is the data size; the tail holds a copy of that value (0x22B0 in MPFortress, after the build path). The writer leaves the copy as it is; the recomp session's grown build boots with the same bytes.
- Oracle check (2026-10-22, real files, scratch script): the recomp reference tool and the writer give identical header, table, text and checksum after growing 4 strings by 520 characters in MPFortress and TrainingLevel. They differ only in pointers the reference leaves stale: block index units (104 and 60 bytes), LSBL+0x18 and LSBL+0x1C (both files), and LSBL+0x14 (TrainingLevel). In the writer output every moved pointer still reaches the same text; in the reference output it does not (for example LSBL+0x1C then reads a different string). The writer keeps those moves. Whether the game reads them is not proven yet: the MPFortress retest in the private Eden copy decides.
- Open (2026-10-22, old): MPFortress freezes in the multiplayer menu at about 20-30 s (guest loop on `FE0000E8`/`FE0000F0`). Tested in a private Eden copy: not the index units (left unrelocated, still freezes); not the letters (same length, letters to `x`, runs); not the LSBL+0x1C relation (kept, still freezes). Growth of translatable strings 0-1 alone runs; 2-3 alone runs; 0-1 and 2-3 together freeze (translatable indexes in `prep_subset`); 0-1 grown to 520 characters each freezes. A flat file-size limit is refuted (MPDuel marked is 10740 bytes and runs). Next: find the per-string or total-length limit in the game code.
- Open: the LSBL fields at +0x14/+0x18/+0x1C point at structures the writer does not decode (`+0x1C` often lands inside a string). They are moved as positions only.
- Done (2026-10-22): `UIFrontend` (219 entries) and `UIPause` (81 entries) match their LSBL counts; the old note was out of date. Both are now in the plugin: identity and growth checks pass on the disc, and the numeric entries (`0`, ...) are not text. The reference tool differs in the same pointer and index fields as in the dialogue banks.
- Open: `chapters_text` has a second text blob after its LSBL block (`Options`, `Chapters`, `Game 1`...); the plugin reads only the LSBL strings. Labels like `Game 1` on the title screen are pictures, not text.
- Open: other languages (Japanese, French, German, Spanish, Italian) use the same container; the scanner reads Latin-1 text only, so Japanese needs a wider scan. Only the English slot is in scope.
- Open: fonts (`dvddata/aid/font/ConkerFont`, `FrontendTitle`) and `media/ArialUni.Ttf` are not analysed; width checks are off until a font map exists.
- Open: no XISO rebuild. The build writes the changed `default.bin` files into a folder; a playable image needs a rebuild step (extract-xiso `-c` or a Python writer).
- Open: no Picoripi project file in the workspace yet (the wizard step is not run in the GUI) and no `zt_game.txt`.
- Open: Eden proof: the game boots from a private copy and draws the Frontend subtitles from `Frontend/default.bin`. A changed subtitle was not captured yet (the scene order differs between runs; a fixed pad script is needed).
- Open: the N64 Conker script is a different file set (ASCII tables in the ROM, not CAFF UTF-16); it is not a line-for-line reference.
- Done (on screen, 2026-10-22): a grown voicemail line (`Frontend` string 0, English extra sentence) shows in a private Eden copy with the new writer; the bubble scrolls in its 4-line box and the game runs at 25 FPS. Not tested: Ukrainian length, a long play session, the multiplayer freeze.
- Done (2026-10-22): the ConkerFont atlas (`dvddata/aid/font/ConkerFont/default.bin`, `.gpu` section at 0x3458, 0xF000 bytes) is a linear 8-bit luminance texture, 256 x 240, D3DFMT_LIN_L8 (0x13 in the xboxrecomp D3D8 headers). The format was matched by viewing the bytes, not by reading the game's create call. `font_atlas.py` exports it as a grey PNG and imports it back; export and import are byte-identical on the disc bank. Not wired into the editor or the build yet.

## Guardian Heroes (Xbox 360 XBLA, 2011) (`plugins/guardian_heroes`, 2026-10-23, branch `claude/plugin-guardian-heroes-311285`)

- Done (2026-10-23): the STFS package is read (`stfs.py`, title id 0x58410B2B) and `media/script_eng.mrg` is parsed (`script.py`): 50 scenes, 1338 strings, UTF-16BE, each string ends with 0xFFFF. All six language scripts rebuild byte for byte; the build without edits equals the original; one edited line changes only that string (checked on the real package with a scratch script). Not checked in the game.
- Open: `media/font.xprc` (2.8 MB) starts with two u32 (BE) sizes, the unpacked size 0x00BF3000 and the packed size, then an LZ-type stream (literal runs, back references) that holds an XPR2 package (`TX2D`, `USER`, a character map, glyph textures). The stream is not decoded, so no Ukrainian letters can be added. Needed from the recomp session: the decompressed buffer of `font.xprc` (12 529 664 bytes) dumped from guest memory, or the decompressor function and its address in `default.xex`. The other `.mrgc` files use the same scheme.
- Open (runtime facts, ask the recomp session): the width of the dialogue window for the three string kinds (`E000` bubbles, `E100` story pages, `E200` battle quotes), and whether the game reads the script into a fixed buffer. The largest shipped script is the Spanish one, 243 572 bytes (English 230 688), so that size is known to load; a bigger translation is not proven. The plugin's length warning (34 visible characters, 50 in battle quotes) is only the 99th percentile of the French, German and Spanish scripts.
- Open: the first parameter word after `E0xx`/`E1xx`/`E2xx` is a speaker or window id; it is not mapped to character names, so the editor shows no speaker.
- Open: the menu, title and character-select pictures (`title.mrg`, `new_game.mrg`, `chara_select.mrg`, `param_edit.mrg`) are Xenos textures with text inside; `default.xex` is compressed, so strings inside it are not read. Both are untouched.
- Open: the addon package `58410B2B/00009000/*` (13 files) is avatar clothes and props only; it has no text.
- Done: the platform id `x360` (Xbox 360) is in `plugin_facts.PLATFORM_LABELS`.

## Conker's Bad Fur Day N64 (`plugins/conker_bfd`, 2026-10-18, branch `feat/conker-bfd`)
## Conker's Bad Fur Day N64 (`plugins/conker_bfd`, 2026-10-18, branch `feat/conker-grow`)

- Boot (2026-10-21): a grown code archive boots on BizHawk Mupen64Plus when the header checksum is recomputed. Proven: the original ROM, a single moved chunk with its header CRC recomputed (C1), and the multi-chunk grown build (`grown_archive_test_crcfix.z64`) all reach the Rare credits at 600 frames. Without the recomputed header the same builds stay black: the game checks the header words after copying the first 1 MB to RAM. The header checksum is CIC-6105 (CRC1, CRC2), implemented in `plugins/conker_bfd/header_crc.py`.
- Proven (2026-10-21): text box scale 1.25 changes the on-screen box. The owner's QuickSave2 state shows a speech bubble; at frame 50 the scaled bubble is larger than the original with the same text. The scale values are written to RDRAM after the state load (the same values the patched boot code sets; the state skips boot). Run-time values in the patched ROM: D_800380A0 1.253219, D_800380A4 1.255814.
- Open (marker text, 2026-10-21): no changed string is on screen. Owner QuickSave1/QuickSave2 show talk bubbles (not in banks 0x1A/0x1C), and Start did not open the pause menu from these states (short and held presses). Marker ROMs exist: `marker_book.z64` (instruction-book text) and `marker_quit.z64` (pause QUIT GAME).
- Open (font, 2026-10-21): the font relocation and Ukrainian cells are not in the ROM. Facts from the decomp: the font range is in data at `D_80082F80` (ROM `0x40F10`, `0x42450`); the loader `func_15015920` walks records by size into a 10 KB buffer (room to grow); each glyph's pixels are a fixed `u8[224]` (`D_80085990`); the metrics are `D_80085994[glyph * 4]`, whose array size is not in the decomp; the lookup `func_15042C40` scans the 95-byte map `D_80085930[0x5F]` (data `0x2E10`). Two glyph slots (83, 91) are shadowed by duplicate map codes. Eight cells need more glyph slots: the count 95 in the lookup, the metrics and pixel arrays must grow first.
- Open: on BizHawk Ares64 (the core that enforces the checksum at boot) the CRC-fixed variant B and the CRC-fixed grown build did not finish: CPU-bound with no frame output for about 20 minutes. Not explained. Real-hardware and Ares64 boot are not proven.
- Open: no game-play proof yet (no input route, no changed text on screen). The code archive is not yet written by the build path (`build_target` relays text banks only).

- Open: the recompiled port's data checkout pins the US ROM SHA-1 in `SHA1SUMS`. The build script that reads the ROM lives in CBFD-Recompiled, which is not on this machine; whether it rejects a patched ROM is unknown.
- Done (2026-10-21, branch `feat/conker-dialogue`): the talk bubbles are in bank 0x06 (entries 0-49, 47 non-empty). Each entry is a container of scene containers; a text leaf holds the bubble pages separated by 0xBD and NUL padding. `plugins/conker_bfd/dialogue.py` reads 2935 pages in 870 text leaves; no-edit rebuild gives the same bank bytes. Written as `text/bank_06/entry_NNNN.json` (format `conker-bfd-dialogue/1`) and rebuilt with growth (relayout from bank 0x06 to the end, free tail about 466 KB).
- Open: a grown bank 0x06 moves banks 0x06-0x1D, including the 23 MB voice bank 0x16. The table is rewritten, but no game run with a moved voice bank is proven yet.
- Open: no on-screen proof of an edited bubble. A bubble's leaves are decoded when its scene loads, before the owner's save states (QuickSave1 shows page 2 of leaf 3.30 at frame 1; the .bak state at 3.29 still shows the original text of 3.30). A BizHawk run from the title (New game, Start and A presses, 9000 frames) did not reach a talk. Needs a save state from before the first talk (the owner's procedure: the first text window after control) or a route that walks to it.
- Open: the Spanish reference column does not read bank 0x06 yet (the fan's leaves differ in count: entry 41 has 470 leaves in US, 390 in ES).
- Open: bubble width is not checked against the bubble box (the box is not enlarged). Ukrainian glyph cells are not added.
- Open: no link from the 453 bank-0x16 streams to events or text lines. The decompilation documents one loader call site ("the exact US caller", `docs/rzip-assets.md`); its table of event to stream index is not extracted. Proxy only, unverified: 220 streams with L: cues (speech-like) and 233 without (music or ambient-like).
- Open: the text preview uses the decompiled metrics and is not checked in an emulator frame. The canvas (320x240), the box position and the icon widths are assumptions. An owner save state at the catapult book is needed (`owner_play_to_catapult_book.bat`). The preview widget is not wired into the app; only the width hook is.
- Owner decision: commit 7a3765db holds real game sentences in its test file (since removed). A local squash of the unpushed branch would remove them from its history.
- Open: the font has no Font Editor format yet; the 95 glyphs are PGM sources only.
- Open: no ROM proof of the text growth. The patched ROM is built and reads back (synthetic and real ROM tests), and the plugin build writes a ROM and a BPS. The emulator frame is not captured: a private ares copy runs the original and the patched ROM at 60 VPS, but the window shows black in every capture (PrintWindow, screen copy, OpenGL and Direct3D 11). Needs a capture route that shows the game picture.
- Open: the text box is not enlarged. The line buffer (80 bytes, `func_1516C934`), the lines per page and the display-list budget (`D_800BEBA4`) are the ceilings; the box constants are in game code stored in RZIP code chunks (XOR table). Patching them needs the chunk pipeline and a frame measure.
- Open: no Ukrainian glyphs. The font is a fixed 95-record table at ROM 0x40F10 with 13 bytes of slack; the glyph map sits in the RZIP game data. New glyphs need a relocated font and a patched address in code.
- Open: a longer voice stream needs a bank 0x16 repack (the index holds start and length per entry).
- Open: the port (CBFD-Recompiled) plays speech through the game's MP3 player and extracts its assets at build time from the ROM. No runtime audio override exists in its `host/src`: a new voice needs a patched ROM and a port rebuild (not yet built).
- Open: the Spanish fan reference (beta, `_reference\ES\conker_esp_v1.1beta.z64` in the workspace) is a patched ROM. Its tables `bank_1C/sub_0002` (110 US strings, 94 in the fan) and `bank_1C/sub_0003` (196 vs 200) are skipped; no content-based alignment yet. Patch files (xdelta, BPS) are not applied: give the patched ROM.
- Open: the voice re-encode and cue re-splice are proven on a file (`voice.splice_cues`, 40 of 40 cues); the stream has not played in the game or in the port.

## Same text in manuals (`plugins/manual_3ds`, D46, 2026-10-18, branch `feat/manual-same-text`)

- Done: one paragraph text in two manuals folds into one translation (the manual's duplicate context is a constant); every writer of a repeated translation checks the place's layout first.
- Open (owner): the coordinator's count of 37 texts and 172 places does not match the files. The fold compares the Russian source: 148 texts and 3161 places. Confirm which count the owner meant.
- Open: a repeated place that the translation does not fit stays untranslated after a run. A batch could send these places to the model instead (not built; the status bar says how many).
- Open: the apply-time check is layout only. The render checks (CELL, OVERLAP, COVERED) stay with the issue scan, so a place can pass the apply and still be flagged.
- Open: the speaker of a manual paragraph is equal across manual blocks in the tests (a two-word text). It is not yet checked in a run of the owner's project in the app.

## Grandia PS1, PC HD Remaster and Grandia II HD (`plugins/grandia`, 2026-10-17)

- Grandia PS1: the plugin lists the PlayStation 1 platform; the wizard unpacks the disc (`core/containers/psx_disc.py`,
  `images.identify`). The input is two RAR archives: Picoripi has no RAR reader, so one extract step runs outside it
  until the owner decides otherwise.
- Grandia PS1 text: field dialogue (`FIELD/*.MDP`) and battle strings (`BATLE/B*.BBG`, `FIELD/WINDT.BIN`) open as
  editor text (`plugins/grandia/psx_text.py`). The writer uses a pooled byte budget per script: a longer text is paid
  for by the shorter blocks that follow it, the file keeps its length, and a growth nothing pays for is refused. The
  build refuses a translated script whose length changed. Proven in a frame: one pair of messages in FIELD/2000.MDP
  (one extra "!" in one message, one fewer in the next). Not proven: references into a moved region. The section's
  6-byte RAM address records and the message opcode are not decoded (`psx_text` docstring).
- Grandia PS1 budget rule (`GR2_BYTE_BUDGET`, `psx_text.write_report`): until relocation is proven, every longer line is
  over budget (`psx_text.POOLED_GROWTH = False`): a longer line shifts the bytes after it. The pooled net-zero pair
  (FIELD/2000.MDP, one frame) stays behind the switch. An over-budget line is flagged in the editor and saved as typed;
  the build refuses the script with "over its script budget by N bytes" (no partial write). The save base is the source
  file, not the last translation (`prepare_save_context`).
- Grandia PS1 per-message budget (2026-10-21): growth is allowed inside one message when the message total stays the same (`psx_text._plan_messages`). In-game proof done: DuckStation, RAM copy of FIELD/BA38.MDP, the two-line box at 0x9D2 ("We assigned an elite battallion / of our Forces to this excavation site."), the scene continues. Screenshots in reports\proof\ (not in git). Limit found: the budget counts bytes, not box width. A line that is already full clips at the box edge ("battallion now" showed as "battallion n"). Growth must also fit the box width; the editor does not check pixel width yet.
- Grandia PS1 reference scan (2026-10-20, FIELD_2000.MDP, not conclusive): 343 words in 0x80000000..0x801FFFFF, 167
  distinct. The best RAM base for the file (0x80000000) puts 83 of 167 values inside the file; a random base gives about
  a third. No base maps the section to its own offsets, so no absolute-pointer table is shown. Relative operands: no
  branch rule found (earlier 13-of-13 check). Opcode decoding is still open; growth stays unproven for other scripts.
- Grandia PS1 disc writer: `psx_disc.write_file` rewrites one file in place with the same length and regenerates EDC and
  P/Q parity. The plugin target `psx_disc_set` copies the cue set (`psx_disc.write_set`) and writes the edited files into
  the copy. Run on a copy of the owner's disc 1 (original read only): the two edited files change, the rest is equal, and
  the build boots and shows the edited text in the game.
- Grandia PS1 emulator state trap (2026-10-18): a DuckStation save state stores the disc path. When the state loads,
  DuckStation boots that path, not the path on the command line. A proof disc must sit at the path in the state header,
  or the state header must be patched to the proof folder (same length). Earlier "fresh boot" and "disc" runs in this
  work ran the clean disc for this reason.
- Grandia PS1 emulator proof (2026-10-18): DuckStation (private portable copy, muted, hidden desktop) shows an edit
  from disc: every message of FIELD/2000.MDP starts with a same-length marker, and the message box shows it after the
  scene loads from disc. The owner's save state (first dialogue) is the start; the route is a fixed key list. A fresh
  boot still does not reach the dialogue (key input stops at the title and the memory card screen).
- Grandia PS1 font: not located. Checked: the TIM headers of FIELD, BATLE, BIN and the boot executable; two TIM images
  match VRAM in the save state (a star field and a battle ground, not text). AKLZ: no AKLZ file among the extracted
  files. `BIN/WIN.BIN` (7094 bytes) starts with a bit-packed stream and no Game Arts header; `FIELD/FWIN.BIN` is a text
  table with pointers. The VRAM glyph page was not searched in the disc files.
- Grandia PS1 VRAM (2026-10-21): in the owner's save state's main frame, RAM starts at frame offset 0x1A62 (address
  0x80000000) and VRAM follows RAM at offset 0x201A62 (1024x512 RGB555). The dialogue box text is in that VRAM and
  its white pixels give an exact glyph mask. The glyph advance table and the drawer are not identified: a scan of
  RAM for GPU packets found no text quads (only 3D polygons and one 24x32 box sprite). `GR2_LINE_WIDTH` is not
  implemented: the widths are not known.
- Grandia PS1 growth (2026-10-21, not proven): tests on a RAM copy of FIELD/BA38.MDP in a private DuckStation, from a
  fixed save state. A clean copy advances the cursor. Each test with a longer line (+8 or +5 bytes) faults: a reserved
  instruction at the vector (cursor global overwritten), an instruction bus error at 0x80084100, a data error with
  BadVAddr 0x00800000 and sp past RAM, or an address error on 0x07070707. Shifting the 8-byte directory, the cursor
  global or the far script-pointer globals, alone or together, does not remove the fault. The text pointers (typewriter
  slots near 0x800AD9D4) move every frame, and the connect point differs per launch, so single-shot shifts are not
  reproducible. The fault site is not identified (EPC is not in the GDB register packet).
- Grandia PS1 growth next step: a deterministic start (halt at a VM loop head at a fixed cursor), a breakpoint at the
  exception vector that records the first non-interrupt exception, then the instruction that faults (VM entry
  0x8005CF84, sub-evaluator 0x800600B4). Keep growth refused (`POOLED_GROWTH = False`) until a +30 % line shows in a
  frame and the scene continues.
- Grandia HD Remaster (PC, scene release): the game data is inside `skidrow.bin`, an installer payload with no known
  format. Owner question: a copy of the installed game folder.
- Grandia II HD Remaster (PC, scene release): the image is UDF, not ISO 9660; Picoripi has no UDF reader.

## Super Mario Galaxy 1 and 2 (`plugins/super_mario_galaxy`, 2026-10-15, D39)

- The Wii fonts get the Ukrainian mod's Cyrillic glyphs, scaled from the Switch fonts (`font_port.py`); the mod has
  no ґ, so the builds write г for it. The scaled glyphs are not reviewed letter by letter yet. The Switch fonts
  (little-endian `TNFR`) do not open in the Font Editor.
- Picoripi cannot read a Switch update's RomFS (BKTR). The Switch build takes the update's archives from the imported
  mod; a project without a mod builds on the base game's archives, which lack the update's labels (SMG1 v0 has 2246,
  the mods 2247). The update the Ukrainian SMG1 mod was made for is unknown (its labels are those of the Russian mod,
  which needs v1.3.0 = v196608).
- Switch build not run in an emulator (skipped for now): Eden cannot open the `.nsz` packages (NCZ inside); an NSP is
  needed.
- 73 SMG1 labels (110 in SMG2) are worded differently on the Wii and the Switch, so each has a Wii row and a Switch
  row (warning "Switch translation; Wii English differs"). The SMG1 Wii rows have no Ukrainian yet and build as the
  Wii English; the Wii title prompt ("Press both A and B") is one of them.
- Nebula: the build's `sys/fst.bin` must also replace Nebula's `content\sys\fst.bin` (the runtime loads that copy at
  boot). Setup or repair of Nebula writes it back.
- 132 imported SMG1 messages have other tags than the English (colour and timing tags the translator moved);
  every button picture in a Wii row is now a Wii picture.
- The 22 SMG1 Wii-only labels with text have no Ukrainian yet (the Switch mod does not have them); the Switch
  `System.arc` (6 messages) is not in the mod either.

## Write hardening (audit r28, 2026-10-15)

- Rule 5 (pre-existing): the Font Editor saves a font on the UI thread — `save_changes` repacks the BFN and
  `window_tree_mixin.save_disk_font` reads, rebuilds and writes the archive synchronously. Not moved into a font
  job: `switch_active_bfn_new` loads the next disk font at once, so it must first wait for the save job.
- Rule 9: `io_save_mixin.save_changes` writes `data.json` and `sheet_*.png` with plain `open`/`QImage.save`; in
  extracted-folder mode (no BFN path) these are the user's files, so a crash mid-save can leave them torn.
- `WiaStream.read()` with no size allocates the header-declared disc size at once; only tests call it so.
- `bfn_actions.save_callback` puts the font into the project's in-memory archive before the disk write; after a
  failed write the in-memory archive is ahead of the file until the next save.
- A plugin BFN font's width map, translation map and main-window preview cache are updated before its file is written (unchanged); a failed font
  write leaves them ahead of the file.

## 3DS system menus: build, save check, budgets (`plugins/system_3ds`, 2026-10-17, branch `feat/system-3ds-ready`)

- Done: the Project Manager builds the mod with the owner's Makefile (`build_mod.py`): targets `build-ru` (`dist/`) and `build-en` (`dist_en/`), platform `3ds`, kind `layeredfs`. The make runs on a staged copy in the build folder; the repo is not written and `work/` is a junction removed before the staging folder (`build_mod.unstage`). Export uses the host's folder copy. Run in emulator starts the platform command with the folder. Needs GNU make on PATH (`scoop install make`, ezwinports 4.4.1 checked).
- Verified (2026-10-17, scratch copy, same input): the Picoripi build and a plain `make build-ru` / `make build-en` give byte-identical output, 246 files each (`sha256` of every file). Both slots built with the owner's Makefile on the scratch tree; the owner's `repo_manual` was not written (git status clean, `dist` and `work` mtimes unchanged).
- Open, owner's data: the owner's `repo_manual/work` cannot run `make build-ru` as it stands. `validate` needs `UA_SKIP_TITLES` for 8 titles with no `romfs` (`activity_log`, `download_play`, `mii_maker`, `camera`, `sound`, `mii_plaza`, `ar_games`, `eshop`); the build then stops at `banner` of `0004001000022000` and at the `area` archive (`work/0004009B00010402/romfs`), and needs `work/0004001B00018002/romfs` (NNID pages). The decrypted NAND dump in the scratchpad (`sysfont
and_dec`) has all of them. A scratch tree was built from it with the owner's `tools/cia.py` `unpack`, plus three titles from `work/` that the dump lacks (`browser_n3ds`, `error_strings`, `health_safety_n3ds`). Filling the owner's `work/` from the dump is the owner's decision.
- Done (save check): a save refuses a file that changed on disk since Picoripi read or wrote it (a digest per file, kept in the session); the message names the file. Abort, not skip: the host has no per-file skip for a plugin save. A session saved before this change adopts the file as it is.
- Done (budgets): `budgets.json` has 67 `area` budgets (one per country or region file: the widest of the twelve official names, as the owner's `validate_area`) and the New 3DS titles `browser_n3ds` and `health_safety_n3ds` (478 label budgets) taken from `<repo>/work` where no dump exists. Labels 10,508 -> 10,986 in 32 titles. `scripts/build_system_3ds_budgets.py` does this; rebuild when the owner's layouts or `work/` change.
- Not done: `validate_plaza_map` (needs the StreetPass Map CSV and the `area` names of both files) and `validate_nnid` / `validate_nnid_pages` (glyph and tag checks on `message__EU.json`, and the account-page HTML). Their logic is in the owner's `validate.py` (lines 488-end, 675-end); they are per-string checks and can become problem rules once the glyph set (`assets/font_charset.txt`) is read on the plugin side.
- Not done (host change): reference column read on the UI thread. `core/settings/plugin_settings.py` `load_reference` calls `ReferenceManager.load_multi_reference` synchronously from project open (`handlers/project_action/session_mixin.py` `_load_reference`, `ui/main_window/main_window_event_handler.py`). Moving it to a `QThread` changes when the reference column fills, so every plugin is affected; not done in this round. `manual_3ds` shares the path.
- Not done (backdrop): candidates in the owner's layouts: `StartTop_U_00_J.bclyt` / `StartTop_U_00_SC.bclyt` / `StartTop1_U_00.bclyt` (`up_LZ.bin`) hold full-screen pictures `P_BG_White_00` and `P_BG_White_01` (400 x 240). They are named white; the colour is probably set at run time through vertex colours, which the owner's `bclyt.py` does not read. `Bg_U_00.bclyt` (`P_BG_Legacy`, pale yellow) stays rejected. The placeholder stays.
- Not done (text colour): the System Settings text panes carry the layout's own colours (`style` = font 0, `0xFFFFFFFF` top and bottom). With a white backdrop that is white on white; the console's run-time colour is not known here.

## 3DS system menus (`plugins/system_3ds`, 2026-10-15)

- Live preview, phase 2 (`plugins/system_3ds/box.py`, `preview_panel.py`): every string is drawn as a budget box with the console system font, with the real width and line budgets; the status line marks overflow and missing glyphs. Not done: the string drawn in its own layout pane. Layout coverage, measured on the owner's repo_manual folder:
  - (a) layout spec: 1 string (`up_LZ.bin` / `StartTopEU_U_00.bclyt` / `TextBoxTitle_00`, system_settings), rendered in place from a scratch copy of the decrypted romfs. `work\0004001000022000\` has no `romfs`; the owner's folder was not written.
  - (b) user-data labels: a `usd1` section follows the text pane it belongs to, and its entry name is the label. 0 panes are named after a label. 0 text panes hold a label's English as their own default text (the matches are generic words such as "Back"). The builder links 33 unique labels in 48 part-and-label pairs (browser 16, miiverse 16, miiverse_post 9, game_notes 7). 29 labels have Ukrainian text and draw in place. 4 have empty text (`STR_DATE_TIME`, `STR_SAVE_CONF_00`, `STR_SAVE_CONF_01`, `SaveImage_Lower`). `PageNum` is a group pane without text, so it is not linked.
  - The preview panel draws (a) and (b) in place from `plugins/system_3ds/layout_links.json` (built by `scripts/build_system_3ds_layouts.py`). The backdrop is a placeholder dark colour. Candidate `base_LZ.bin` / `Bg_U_00.bclyt` is pale yellow and makes the white text unreadable, so it is not used. The real backdrop is not found. Limits: the text colour is the layout's own, so white text on a white field stays hidden; the console may set colours at run time.
  - (c) box preview: all 35 parts. Labels with a width budget: 10,508 in 30 titles; the rest show the width only.
  - Owner's rule on the Ukrainian text: 0 labels wider than their budget and 0 with more lines than their line budget (`scan_fit`, rounded widths as validate.py).
- Width budgets (`budgets.json`, built by `scripts/build_system_3ds_budgets.py` from the decrypted NAND titles and the owner's validate.py): 10,533 of 16,235 strings have one (10,508 label budgets in 30 titles and 1 pane). On the owner's text with a wide word added to every string, the plugin and the owner's gate flag the same 5,640 strings. Still without a budget: the New 3DS titles `browser_n3ds` and `health_safety_n3ds` (no decrypted dump), `area`, `plaza_map` and `nnid` (the owner checks them with their own functions: `validate_area`, `validate_plaza_map`, `validate_nnid`), labels no official localisation has, and the `_smdh.json` files. Rebuild the file when the owner's layouts, `budget_groups` or `budget_px` change.
- The host reads the reference column while a project's files are still loading. `system_3ds` matched files by the blocks parsed so far and showed 792 of 2,317 Russian strings on a fresh open; it now reads each project block's own file. `manual_3ds` matched its reference by the manuals parsed so far: a session without plugin state lost the English of the manuals not yet read. Done (2026-10-18): the state-only read reads the reference again when the state arrives (`handlers/project_action/session_mixin.py`), test `tests/test_plugins/test_manual_3ds/test_reference.py` (red before the fix).
- A save writes every `ua` the editor holds that differs from the file on disk, so a `ua` changed outside Picoripi in a file that is open is written back with the editor's text. The reference read of `system_3ds` (0.15 s for 138 files in the owner's test) and of `manual_3ds` runs on a worker now (`reference_worker_rules`, 2026-10-18); the other plugins still read it on the UI thread. The session keeps the string ids (about 310 KB).

## Link's Awakening Switch for LAS Recomp (`plugins/zelda_las`, 2026-10-14)

- Run in LAS Recomp beta_4 (2026-10-15) with the owner's v1.0.0 dump, the SWUK import and DejaVu Sans 2.37: the Ukrainian title screen, file select, difficulty choice and name entry show. Not reached yet: the first dialogue (the scripted run did not get past the name entry). Noto Sans 2.015 crashed the game at start (no U+25A1); the build now refuses such a font. The font is not in the repo. Not checked yet: the font's size and line height in long dialogue against the Standard font.
- Button icons come from the NintendoExt font (`runtime/hle/pl.c`, type 5). Without the owner's dump of `nintendo_ext_003` the title screen still showed the L and R icons; other icons in text are not checked.
- The SWUK import copies `region_common/ui/StartUp.arc` and `jpn_heading.bffnt`, made for v1.1.0, over the 1.0.0 files. On 1.0.0 in LAS Recomp the Ukrainian title logo shows and nothing crashed up to the title screen; later screens are not checked.
- A killed process or a power loss during an unpack leaves `.unpack-<id>` in the project folder (a cancel or an error removes it), now with the NCZ cache inside; nothing removes it later.
- An `.nsz` needs Python 3.14: `core/containers/switch_nsz.py` takes the streaming decoder from `core/zstd_frame.stdlib()` (no `zstandard` fallback). NCZBLOCK blocks above 16 MiB (`MAX_BLOCK_EXP` 24) are refused; nsz writes 1 MiB by default.

## 3DS manual preview UX (`manual_3ds`, 2026-10-18)

- Done: a click selects the paragraph (`ManualPreviewPanel.select_at` -> `paragraph_at` -> `navigate_to_physical_string`); a drag scrolls; the selector draws the original beside the translation (`ru`: the stored console layout; `en`: the English field in the Russian panes); NEWLINE with its autofix and `Enter` -> `{br}`; the fit numbers in the status line and the problem details (`layout.fit_hint`, `_cell_hint`). Tests: `test_manual_ux.py`.
- Done, measured (`home_menu_manual`, `small/Page_021_small`, offscreen): a click on 20 of 20 random drawn lines selects its own string on each canvas; the translation shows in 0.68 s with the selector on, 0.63 s with it off; a cached selection takes 1.5 ms.
- Open, owner decision: the English side lays the `en` field into the Russian panes. The console's English slot (`EUR_en`, 103 small files, in `Manual.bcma`) is not drawn yet: its pane names differ from `EUR_ru`, so the click map needs its own flows.
- Open, finding: the layout model breaks the Russian lines of `small/Page_021_small` differently from the stored console layout in 41 of 375 lines (for example a word left at the end of a line). The fit checks use the model, so this may hide or invent a line problem. Compare more pages before the model is trusted for Russian.
- Open: Shift+Enter and Ctrl+Enter still type a newline (NEWLINE flags it). Only Enter types `{br}`, because those keys feed the text formatter's page break (`get_shift_enter_char`).
- Open: the original selector is not kept between sessions. A click in a plugin virtual folder (Small text, Sections) selects the physical row and leaves the folder (the existing navigation route).

## 3DS manual simulator (`plugins/manual_3ds`, 2026-10-14)

- Done: `core/texture_formats/flim.py` reads 3DS CLIM / flag 0 BFLIM pictures as stored (top row first, picture top-left; `fix/flim-orientation`), and `console_render.decode_bclim` is `flim.read`; the merged render still matches the console on the pages with pictures (home_menu_manual page 7: text difference 0.86).
- The viewer's line wrap (2026-10-15, D40): it breaks a stored line only when the line is wider than its pane by more than `SUB_PIXEL` (`WRAP_SLACK` is −0.5). The New 3DS pairs of the card build `nd000_card_1653` draw lines whole at 0.17, 0.33, 0.50, 0.83 and 1.71 px short of the pane and at 0.09 px past it (home_menu_manual pages 8, 21, 22, 3; crops in the report folder `wrapcrops`). The earlier 2 px (a break at 0.8 px on shots_r17b, round-8 health document) came from the older font's widths. Open: how far past its pane a line may go before the viewer breaks it; no pair shows a line wider than its pane by more than 0.09 px (the build widens every pane to its text).
- The scroll bar's length and position are modelled (190 px track, length by the visible share), not fitted per shot; the bar rows of every shots_r17b pair are in the chrome notes of the simulator report.
- The real-data screenshot test (`tests/test_plugins/test_manual_3ds/test_simulator.py`) needs `PICORIPI_3DS_CALIB` (the folder that holds `shots_r17b`) besides `PICORIPI_ROMHACKING`; the chrome crops come from `<data>/plugins/manual_3ds/chrome` (git-ignored, cut from console screenshots).
- One layout truth (chosen 2026-10-14): the plugin's problems take the lines from the owner's model (that is where the build puts them: `layout.layout_for`, since round 19 the console's own measure: `fontSize / 25`, each pane's charSpace, the card edge, the ink overhangs) and judge each stored line with the console's measure (`layout.console_problems`: `console_render.FONT_WIDTH`, `WRAP_SLACK`, `COLUMN_WIDTH`, `FRAME_INNER`, `SUB_PIXEL`): WRAP (the viewer breaks the line inside its pane), WIDTH (ink past the card edge), BESIDE (past a picture's edge or a box frame's inner edge; the clearance before a picture is the owner layout's job, so Nintendo's own "/" panes are no defect). The preview runs the real render (`simulator.defects_of`) on the worker; the scan does not render (the per-line measure is the same arithmetic). The owner's column-budget WIDTH rule is gone from the plugin; the gate-comparison test compares the gate's text and pane failures only.
- Done (owner round 19, 848d04b): the owner's model measures as the console draws (`fontSize / 25`, `charSpace`, ink overhangs, frame widths from the textures), so the 329 cand_r18 lines past the card edge belong to the past builds; the next build's render decides.
- New 3DS screenshots (2026-10-15, D40): `shots_r19` holds 150 pairs; 36 are the old `shots_r17b` and `shots_new` pairs (byte-identical), 114 are new (console clock 2011-01-01), 113 of them viewer pairs. Classified by machine (shots_r19_0101.json). The 9 pairs of the 21:00 batch are cand_r19; the 103 pairs of the 03:06–04:24 batch were shot with the card copy `nd000_card_1653.bin` (`calib\nd000`), a build no tmp folder holds; one pair matches `nd000_card_1621.bin`. The report folder has the per-pair sheets and the categorised list. `shots_r19_new` (36 pairs) is `shots_r17b` plus `shots_new`, byte-identical, not a new batch.
- Done (2026-10-15): the editor scan reports the render-only defects (`M3D_CELL`, `M3D_OVERLAP`, `M3D_COVERED`) by building and drawing the string's page with the owner's tools (`page_build.page_kinds`), and `geometry.json` carries the painted frame widths, so BESIDE agrees with the render. Open: the whole-project scan runs on the UI thread (`IssueScanHandler._perform_issues_scan_for_block`), so there the page render goes to one background `WorkerThread` at a time (texts read on the UI thread, interrupted between pages by the preview panel's shutdown on window close or plugin switch, results of a replaced manual dropped) and the block is rescanned when it is done (`rules._ScanRender` -> `_render_done` -> `rescan_issues_for_single_block`; audit r33); a project of 18 manuals renders 352 pages once after load (about 0.5 s a page, in the background). Without the owner's folder (`<data>/plugins/manual_3ds/preview.json`) the three kinds are not reported; the layout kinds are.
- Chrome from the viewer's own romfs (title 0004003000009B02, 87 files: `layout/*.arc` LZ10 darc with BCLYT, BCLAN and BCLIM; `message/*/ebird.msbt`): the header, badge, scroll indicator, arrows and bottom-bar textures are there (`BtnHeadLineTxt`, `PageNum`, `ScrollIndicator`, `SideScrollArw`, `BtnBack00`, `BtnClose00`, `BtnTextSize00`, `PageShdw00`), but their stored positions are moved by the applet's code and animations (the badge sits at x −120 in the layout and at canvas x 54 on the console), so the screenshot crops stay. No New 3DS variant of the viewer exists in the NAND dump (`00040030` has no `2000xxxx` title). A page's own structure needs no code: `__AREA__` blocks of 480 px, `HorizonG` rows, `wnd1` cells, `txt1` lines of one stored line each (Nintendo ends a continued line with `\n`).
- Done (2026-10-15, `fix/manual-preview-pm-search`): a project of many manual files keeps one manual per block (`rules._Manual`; before, only the file parsed last, and nothing after a restored session, so every string was looked up in the wrong manual and the preview said "The index is not drawn here"). The session carries the manuals without `ua` (`export_runtime_state`, about 1.4 MB for the 18 manuals, exported at each autosave); a session written before (the owner's has no plugin state) is completed once by a state-only read of the project files on a worker (`SessionMixin._read_missing_plugin_state`), then the issues are scanned again. While that read runs, the plugin may be asked from both threads; the geometry of a block is resolved on the thread that asks first. Checked offscreen on a copy of the owner's project: one page paragraph of each of the 18 blocks draws its Ukrainian text, except `browser` (no `Manual.bcma` on the owner's disk: the panel says so).
- Audit r30 on the state-only read: it now reads the source files only (before: the translation files too). The worker only appends to `rules._manuals`; the readers take the list once (`_manual`, `_keys_of`), so a list the UI thread replaces never gives an IndexError. Open, small: (1) Picoripi closed or killed while that read runs saves a session with part of the manuals, and the next open does not read the files again; the blocks without a manual say "This manual is not read yet" until a session predates the plugin code. Fix: write no plugin state while the read runs. (2) After a restored session the first issue scan resolves the geometry on the UI thread (`geometry.json`, 3.8 MB, once per process: about 0.25 s measured). Fix: resolve it on a worker after the restore. (3) The autosave (pickle on the UI thread, as before) now also copies the manuals (about 1.4 MB).
- Open: `face_raiders` and `face_raiders_n3ds` have the same key list, so `geometry.json` (keyed by the key-list fingerprint) holds one of them (`face_raiders`, the later in `manual.MANUALS`). The preview picks the archive by the block's name; the problems of `face_raiders_n3ds` use the `face_raiders` geometry. Fix when the two layouts differ: key `geometry.json` by manual name and match a file by its block name.
- Not ported from the owner's `beside_overruns`: the icon bands of other lines (an icon whose origin is at the bottom reaches up into the line above). The plugin's BESIDE sees pictures and frames only; the preview's render (`simulator.defects_of`) sees every icon as a picture. The parity test does not compare BESIDE.
- Open (2026-10-16): `geometry.json` is stamped with the owner commit it was built from, so any change to the owner's `src/manuals` breaks the gated real-data tests until `scripts/build_manual_geometry.py` is run again (r35 rebuilt it for 1e25146). Either rebuild the stamp with every owner change, or let the gate compare against the commit the file names.
- Done (2026-10-16): the simulator was checked against Azahar screenshots of our own build (Camera, Face Raiders, System Settings; small and large text, tables): 698 lines, 0 wrap or line-position mismatches; small text in Azahar is within the console band (median 0.66 vs 1.13). Report: `_shared/reports/azahar_large_2026-10-16/index.html` (owner workspace, not in git).

## Slop baseline: reduce the count (deslop, 2026-10-14)

- Reduce `tools/deslop/baseline.json` (default-on rules, counts per file): `call-only-assertions` in tests 321 -> 165 (2026-10-14). The 165 left check specific argument values of a collaborator call (for example an exact window title or exact call arguments); they stay as specific checks, not result checks. Remaining work: a test that checks only "was called" (no argument value, no result) needs a result or state check, not a suppression. Largest left: `tests/test_ui/test_ui_updater.py` 17, `tests/test_ui/test_updaters/test_small_updaters.py` 17, `tests/test_handlers/test_translation/test_glossary_handler.py` 14.
- Test gap found by the rewrite: `AIStatusDialog` teardown can hang a run if a test leaves the dialog open (its closeEvent calls the real `QMessageBox.question`).
- Product `getattr-literal` (20, e.g. `components/ai_status_dialog.py`): plain attribute assignment or access where the attribute always exists. `hasattr` probes are not checked on purpose.
- `poor-substring-tests` (62 -> 0 in tests, 2026-10-14): fixed with exact assertions; single glyph markers, dict-key checks and exact collection elements carry `# deslop: ignore[poor-substring-tests] <reason>`.
- Opt-in rules were measured but are not in the baseline: `any-params-returns` 1153 in product code, `shape-in-names` 424, `renamed-imports` 228, `duplicate-consts` 400. Decide per rule before enabling it in `[tool.deslop]`.
- Ruff candidates on this repo (not selected in `pyproject.toml`): `UP035 deprecated-import` 2126 hits; `RUF006 asyncio-dangling-task` 0; ruff 0.15.15 has no rule for unreachable code or unawaited coroutines.
- After each reduction run `python -m tools.deslop --update-baseline` and commit the lower count.
- Merge check (audit r16, 2026-10-14): no count rose. The baseline lost one entry (`repeated-assert-call`, `tests/test_core/test_translation/test_providers.py`, now suppressed with a reason). Two `module-mocking` findings in `tests/test_plugins/test_manual_3ds/` are suppressed with a reason: they test that sys.modules is restored.
- Audit r19 (2026-10-14): the merge of `fix/deslop-tests` raised no count; `tools/deslop/baseline.json` regenerated and unchanged. Ten behaviour mutations (run on a scratch copy of HEAD) each made their named tests fail, 15+ rewritten tests among them. The companion sync dialog test checks the exact status text, not the check mark alone; a stale "FAILURE EXPECTED HERE" comment in `tests/test_ui/test_glossary_ui_logic.py` was removed.
- Decided (2026-10-14): `call-only-assertions` counts `assert_called_with(...)` checks with real argument values as mock-only. They stay in the count as specific checks, not results. Only "was called" checks without an argument value need a result or state check. `poor-substring-tests` flags a single non-ASCII glyph (e.g. `'Ї'` in font tests), which is a deliberate marker; decide per case. `module-mocking` cannot tell a restore snapshot from a fake module; suppress with a reason.

## Test path hygiene (A14, 2026-10-13)

- Done: real-data tests reach the RomHacking workspace through `romhacking_root.under()` (env `PICORIPI_ROMHACKING`); without it they skip. `tests/test_personal_paths.py` fails on a new hard-coded drive path in `tests/`.
- Not checked any more on the owner's PC: the PPSSPP flash0 font comparison (`test_lunar_ssh`, always skipped); the owner's download-folder NSP checks and the `MG1-2 MC` raw check (relative placeholders, skip); the WP8 proxy tests (set `RQ_WP8_PROXY_ROOT` to run them).
- Jak 2 `atoll.fr3` check reads `PICORIPI_SCRATCH` (default `scratch`), not the owner's scratch folder.
- Guard run (deny-mode audit hook over the owner's emulator, download, game and scratch folders): 601 of 769 write-candidate test items ran, no write denied. The other 104 files (no write site outside tmp by AST triage) were not run under the hook. Owner action: run `python tasks.py test` with `PICORIPI_ROMHACKING` set and confirm the real-data count once.
- Before/after listing (path, size, mtime): the whole owner's workspace tree, 1,821,846 entries, is identical; the download, emulator, game and scratch folders are identical to two levels only.

## Work Together: roles, claims, comments (2026-10-12, D22)
- Tree markers on leaf rows: block items carry presence, claim and comment markers; the row items under a virtual folder do not yet. Resolved comments are not dimmed.
- Offline-first sync: operation log per participant, exchange file and shared-folder reader, with the conflict rules in D22 (next package; the interfaces are named there).
- Folder-level aggregation on virtual and real folder items: only block items get markers so far.
- Journal keeps state, not the operation list (D22 "one deliberate change"); a client that falls behind a window of 5,000 events gets a snapshot.
- Operations made while the room is unreachable wait in memory for the running session only; if Picoripi closes first, they are lost (the offline-first item keeps them on disk).
- Work Together, audit of `feat/collab-claims` (2026-10-12, not built): no quotas per member (comments, claims, requests, keys per scope); a member can fill memory and the journal. Add caps or document them.
- Work Together: the `op_id` dedupe for operations without `seq` is in memory (20,000 ids); a restart forgets them. The client always sends `seq`, so only old or test clients rely on it.
- Work Together: `deleted_comments` and `banned_names` in the journal grow without limit (one entry per delete or removal).
- Work Together: a host restarted on another port gets a new identity (its token is kept per address). The creation-token file restores the host role only on the same token.
- Work Together: a foreign `comments.json` is adopted only when the host or a moderator joins with it; with no host online its comments stay hidden.
- Work Together: the join snapshot (`_apply_state`) is not measured with 5,000 comments; the first read of `collab.json` per process is synchronous (a small file).

## Integration round 10 (2026-10-13)
- Integrated on `integrate/r10` from origin/main 54cc4479 and approved by the audit. `origin/main` is now 0e1cf802 (the round's fixes are on it). Contents: Project Manager Dolphin view and scan process, game icons, Super Metroid, Silent Hill menu language, Oracles, Donkey Kong x3.
- Audit fixes in 0e1cf802: "Built" and "Verified in game" have Ukrainian labels; the icon harvester reports a folder it cannot write and goes on; the story wing test stubs the MemPalace client (a `mempalace_local.db` in a parent folder changed its result; it reproduces on origin/main).
- Follow-up on `fix/pm-followups` (merged in integration round 11): the scan child stops between projects on a `cancel` line, and its stderr goes to the app log; the count signature includes the plugin's Python files, the shared `plugins/common` files and the Picoripi version (D28).
- Open from the audit: `core/project_library/index.py` `merge` locks per process only. The scan child and the window can write `project_index.json` at once; a lost update keeps an old count with a new signature until the next change. A file lock closes it.
- Open: `ScanProcess.shutdown()` waits up to 1.5 s on the UI thread when a rescan replaces a running scan (`ui/project_manager/window.py` `_start_scan`). Kill is fast in practice.
- Open: one `BackgroundJob` (a QThread) per changed icon (`_on_scan_event`, "icon"); a single decode worker would be cleaner.
- Open: PNGs in `pm_icons/` of removed projects are never deleted.
- Open: no test that closing the Project Manager window leaves no child process; no test that a `record_counts` save is followed by a correct scan.
- Open: a change to the core parsers (`core/formats.py`) without a version bump does not recount; the signature covers the plugin folders and the version only (D28).
- Owner to confirm: `plugins/mario_vs_donkey_kong_switch/msbp.json` (4428 lines) is the game's own message project converted to JSON; it may ship publicly only if the owner agrees (D29: game art is never committed).
- Owner: `feat/manual-3ds-plugin` waits for the owner.
- A18 (unpack in Picoripi): phase 1 is in integration round 11; phase 2a runs on `feat/unpack-2a`; phase 2b runs on `feat/unpack-2b`; phase 2c (decryption for 3DS, Switch and Wii) runs on `feat/unpack-2c`, not merged. The open items for 2c are at the end of this file. The owner's run of 2026-10-14 verified 3DS and Switch decryption on real images; Wii is not run yet (no `keys.bin` on the PC).

## Integration round 9 (2026-10-13)
- Merged on `integrate/ready-2026-10-13` from origin/main 670e8b63: `feat/pm-phase2`, `feat/data-folder-guard`, `feat/collab-claims`, `feat/family-projects`, `feat/family-projects-ui`, `feat/family-ww`, `feat/zelda-ladx-dx`, `feat/ladx-family`, `feat/ladx-hd`, `feat/zelda-ds`, `feat/mhp3rd-lang`, `feat/sly-cooper`, `feat/ss-shared`, `docs/roadmap`. Not pushed.
- Skipped: `feat/oot3d-ua` (no commits beyond main), `feat/sh-menu-lang` (its worktree has uncommitted changes), `feat/sm-sh-ua-variants` (an agent still works on it).
- Decision numbers: the family branches used D18 to D20, which main already had. They are now D24 (family projects), D25 (plugin declares the family), D26 (family folders) and D27 (Wind Waker).
- Personal paths in the new real-data tests now come from `PICORIPI_ROMHACKING` and `PICORIPI_SCRATCH`; the defaults are relative paths, so those tests skip until the owner sets the variables.
- `feat/ss-shared` adds only one CHANGELOG line about workspace scripts that are not in this repository. Owner decides whether to keep it.
- Sly Cooper: the option table (1179 entries, from ProjectCane `spaprops.cpp`) left `plugins/sly_cooper/tables.py`; `load_option_schema()` reads it from a local file given by the caller, e.g. `<workspace>\tools\option_schema.json`, outside the repository. The licence of ProjectCane is free (owner confirmed 2026-10-13), so the copy in history is accepted and the table may return to the repository when a reason appears.
- Wind Waker family project: base archive messages count under the `.extracted` folder, not `base` (test adapted).
- Sly Cooper option table (ProjectCane) remains in history at 76d8c5a1; the owner confirmed on 2026-10-13 that its licence is fully free. Closed.

## Integration round 8 (2026-10-12)
- Merged on `integrate/ready-2026-10-12` from origin/main 2eeafa1c: the user's WIP branch (7 commits), `feat/project-manager`, `feat/portable-home`, `feat/ready-wiiu-system`, `feat/ready-mgs23-pc`, `feat/ready-dk`, `feat/oot3d-ua`. Not pushed.
- Test failures seen in the full parallel run, and their classes: a stale `docs/INDEX.md` after the merge (integration, fixed by `docs-index`); the review-pass test expected a kept line break where the user's `layout_class` now typesets a prose string (intentional change, test updated, see its comment). A run that shared the machine with a second pytest run ended with `node down: Not properly terminated` workers (load, not reproduced in a quiet run).
- Final full parallel run on this branch (before the last heuristic fix): 9548 passed, 14 skipped, 2 xfailed, 4 failed. One failure was ours: `test_validate_all` read `plugin.encode` in `handlers/collab_handler.py`; fixed (now `str(plugin).encode`), `test_validate_all` and `test_collab` pass (162).
- OPEN, owner decision: three Super Metroid real-data tests (`tests/test_plugins/test_super_metroid/test_rules.py`, `test_real_text_saves_back_unchanged`, `test_real_intro_fonts_show_every_letter_the_text_uses_as_a_whole_glyph`, `test_an_edited_intro_glyph_lands_in_the_built_rom_and_the_other_intro_font_keeps_its_edit`) read the live workspace `<RomHacking>\Metroid\Super Metroid\source\text.json`, which was rewritten at 14:14:38 on 2026-10-12 by a process outside this repo (block counts now 27,27,29,7,7,77 against 27,27,36,7,7,77). Two fail serially too; the third failed only in parallel. Not weakened: decide whether the expected values follow the workspace or the workspace is pinned.
- `plugins/plain_text/fonts/` (FFNT dumps of a Nintendo game) is not tracked: no free licence. No test reads it; smoke passes without it.
- Collab residual risk: the first fingerprint pass of a project runs on the UI thread at Start or Join (one pass, then cached per project). Measured with plain attribute access: 29 ms for 20,000 rows, 93 ms for 60,000. Move it to a worker if a project grows past about 200,000 rows.
- Collab residual risk: `lan_addresses()` looks up the host name once per process, only after the host allows other computers, and in a background thread (`LanLookup`); a slow DNS shows the invitation a moment later.
- Collab residual risk: the room is plain HTTP with a shared password; the window says so.

## Project Manager phase 3 (2026-10-17, branch `feat/pm-phase3`)

Audit against the owner design of 2026-10-11 and the goal of 2026-10-16. Checked in code (plugin hook table of
every `plugins/*/rules.py`, scratch script outside the repo) and by the 147 Project Manager tests that pass on
`origin/main` 8cfc53e0.

Exists:
- Manager opens with no project open. Only added projects are listed. Folders, group and sort choices are kept.
- Row details: path, lines, translated %, blocks, dates, folder tree (blocks and lines per source folder), needs
  attention (issue codes, count errors, blocks not counted yet), flags Built and Verified in game.
- Build mod, Export mod and Run in emulator are on for the 16 plugins that override `get_build_targets`:
  ffta_gba, plain_text, pokemon_bdsp, pokemon_fr, pokemon_gen1, pokemon_gen4, pokemon_gen5, pokemon_gen6,
  pokemon_gen7, pokemon_gsc, pokemon_md_3ds, pokemon_nx, pokemon_trinity, super_mario_galaxy,
  super_mario_sunshine, zelda_las. The other plugins show the buttons off. Only the dispatch is tested here;
  a real build of each target needs the owner's data.
- Wizard: roles and platforms come from the plugin (`get_source_roles`: 9 plugins; `get_platforms`: 27 plugins)
  and file identity from `identify_source` (30 plugins). Several files; unpack on create with cancel; key files
  asked per console (`unpack_key_consoles`: 8 plugins).

Done on `feat/pm-phase3` (2026-10-17):
- (a) One emulator command per platform: `emulator_command.<platform>` in the registry; Run uses the command of the
  target's platform; the old shared `emulator_command` still applies to platforms with no line of their own. A
  project with no platform (plain text) uses the shared one. Run is off for a target with no command. Test:
  `test_run_starts_the_emulator_of_the_platform_the_build_is_for` (no real emulator starts).
- (b) Row details: the source folder's files by kind (text, font, texture, other), counted on a worker when the row
  opens (`ResourceJob`, cancellable; cached for the window's life, so a file added later shows after a reopen). Needs
  attention lists blocks with no translation file yet (`missing_translations`, counted in the scan). Kinds come from
  the file extension (`core/project_library/resources.py`).
- (c) Wizard: "Use an existing translation folder" (folder projects only; refused for a one-file project). The
  source files and their roles are listed in the row details. The roles still reach `unpack_sources` as before.
- (d) `NewProjectDialog` is removed. The Import block and settings file pickers use `formats.dialog_filter`. The
  wizard and the icon dialogs list all files, as before.
- (e) GameCube reader, shared image helpers and identify layer: `ImageError` texts through `tr()`. See the
  "Audit r17" line in the phase 2c section for the readers still in English.

Found while doing it (not fixed):
- Fixed in phase 3b: `pokemon_bdsp`, `pokemon_nx` and `pokemon_trinity` declare `switch` in `get_platforms()`. `test_plugin_platforms.py` checks that every build target names only declared platforms.
- `super_mario_sunshine`'s `port_pack` target names no platform. It uses the project's platform (`gc`).
- Fixed in phase 3b: `UnpackJob` makes `translation` only when the project keeps its own folder, so a refused one-file create leaves none.
- Real builds of each of the 16 targets are not run here (they need the owner's data). Tests cover the dispatch
  with a fake target. Check each target once on the owner's machine.
- The resource counts are kept for the window's life. A file added to a source folder shows after the window
  reopens.

Missing, outside phase 3 (for the owner's decision):
- Done in phase 3b: the Console keys tab in Settings holds the key file path of each console (paths only). The wizard still asks for a missing key and stores it there.
- Decided 2026-10-17: no opens counter. The design's "opens" is the project-opens flag (last opened time), which the registry already keeps.
- Done in phase 3b: the grid shows the selected project's details under the grid (the list's detail widget, the same code).
- No zip export. Single-file export works (`build.export_build` copies a file).
- macOS `.app` bundles: the emulator command needs the path of the program inside the bundle (no helper yet).
- `metroid_prime_trilogy` has no `identify_source`, so its wizard takes the role from the user.
- Icons changed while the window is open show at the next scan (no file watcher).
- Resource kinds: the plugin hook `classify_resource(path)` names a kind first (done in phase 3b); the extension rule is the default. No plugin overrides it yet, so a font or texture in an unknown format still counts as other for every game.

## Project Manager phase 3b (2026-10-17, branch `feat/pm-phase3`)

Done in this round: the Switch platform of three Pokémon games, the refused one-file create, the emulator lines, the grid
details, the Console keys tab, the `classify_resource` hook, and the `ImageError` texts listed under "ImageError texts" below.
Decisions of the coordinator (2026-10-17): keys live on one settings page per console, paths only; no opens counter.

Open after phase 3b:
- The Console keys tab lists the slots in `core/project_library/console_keys.py` (`CONSOLES`), not the consoles found by
  loading every plugin (that would import all plugins on the UI thread). `test_every_console_a_plugin_names_has_a_slot`
  fails when a plugin names a console without a slot; a new console needs a slot first.
- `classify_resource` is optional. No plugin overrides it yet.
- Real builds of each target are not run here (owner's data), as before.
- Done in phase 3b: every `ImageError` text of `core/containers/` and `plugins/*/unpack.py` goes through `tr()`; `tests/test_core/test_image_error_text.py` keeps it so.
- Done in phase 3b: the unpack and container error texts (`ValueError`, `RuntimeError`, `OSError`) of `core/containers/` and `plugins/*/unpack.py` go through `tr()` (87 messages), with Ukrainian entries.
- Still English: the `OodleError` texts of `core/unreal/oodle.py` (4 f-strings: library not loaded, no `OodleLZ_Decompress`, no `OodleLZ_Compress`, nothing compressed). The Pokémon Switch unpack wraps them as "the Oodle library cannot be used: {0}" (`tr()`), so the English detail still shows inside the Ukrainian line.
- Still English: 9 developer messages that reach the log, not the wizard: `core/containers/wia.py` (2, seek on a closed stream) and `core/project_library/` (7: project file not an object, unknown console, unknown flags, missing entries object). Count with `grep -rn 'raise \(ValueError\|RuntimeError\)(' core/containers core/project_library`.

## Project Manager phase 2 (2026-10-12)

- Owner screenshot of 2026-10-14 showed the Project Manager in English while the menus were Ukrainian. Not reproduced on HEAD: every Project Manager literal has a `locales/uk.json` key (keys dated 2026-10-11 and 2026-10-13), and a freshly built dialog renders in Ukrainian. Check whether the owner's running build predates these keys. The walk test `tests/test_ui/test_project_manager/test_translation_walk.py` guards against regressions.
- Qt's own dialog text ("OK", "Yes", "No") follows the language only where Qt ships the translation (`qtbase_uk.qm` has Cancel and Yes but not OK). Other Qt text stays English.
- Stale (2026-10-17): the 16 build-target plugins and the wizard hooks are in place; see "Project Manager phase 3" above. The Build, Export and Run buttons stay off only for plugins with no target.
- Counts skip archive members (blocks inside containers) and report them as "not counted yet". Counting them needs the load worker's archive path (`handlers/project_action/load_worker.py`).
- Closed in D28: a count is kept while its input signature (project file, plugin config, source and translation files) is unchanged. An edit to a translation file made outside Picoripi is seen at the next scan.
- Closed in D28 for the scan: the scan runs in its own process with its own modules, so a plugin load of the window cannot wait for it. The window's own plugin loads still share `PLUGIN_IMPORT_LOCK` on the UI thread.
- The wizard, with no unpacking and several files, uses the base file as the source. The other files are recorded in the project metadata only.
- One emulator command serves every platform. MacOS `.app` bundles need the path of the program inside the bundle.
- Export copies a folder. A zip or a single-file export is not built.
- ROADMAP entries A9 and A10 are not updated: `docs/ROADMAP.md` is not on `main`. Their state is in the phase 2 commit messages and D23.
- The first scan of 191 projects takes about 4 minutes in the scan process (plugin parsing is CPU work). The window stays responsive; a faster parse would need a plugin-level change.
- Measured 2026-10-15 on the owner's 194 projects (read-only, temp data folder): the cards take 0.5 s, the input signatures 18 to 29 s (a `stat` of every block file on the E: drive; the largest are Yo-kai Watch 2 and 3, about 1 s each), the icons 1.5 s. The scan now sends every card first, so the names and the search are complete after 0.5 s (before: 20 to 32 s). The signatures still come before the counts; making them cheaper needs a per-folder stamp, which NTFS does not give (see `plugin_facts.input_signature`).
- Five projects showed `Plugin missing` before round 10 (`zelda_oracles`, `donkey_kong_tropical_freeze`, `mario_vs_donkey_kong_gba`, `mario_vs_donkey_kong_switch`). Round 10 merges those plugins. Not yet checked in the app.
- Icons changed while the window is open appear at the next scan (open or Reload). There is no file watcher.
- Game icons: `scripts/harvest_project_icons.py` writes `picoripi/icon.png` (dry run by default; `--apply` writes). It is run by hand; the app does not extract icons (D29).
- A scan child needs `sys.executable -m core.project_library.scan_child`. A frozen (PyInstaller) build would need a scan entry point; no frozen build exists.
- A save of an open project writes its counts to the index from the window's process while a scan may be writing the same file from the child. A lost entry only means one recount at the next scan.

## Project Manager phase 1 (2026-10-11)

- Closed in phase 2 (D23): lines and translated % are counted in a worker for a project never opened.
- Closed in phase 2 (D23): the Built and Verified in game flags are stored in `metadata.flags`, set only by the user.
- The platform of an imported project comes from a folder name (3DS, Switch, …). It is a guess; the user can review it in the import checklist. Check it on the real set once.
- The shortcut Ctrl+Shift+M is free; Ctrl+Shift+P is taken by Preview. Confirm the shortcut.
- Opening a project from the manager has the same unsaved-edits behaviour as the Recent Projects menu. No guard was added. Check it with unsaved edits.
- Move to folder is the only way to change a folder. Drag and drop is not built.
- The import of the RomHacking set (`<RomHacking>`) into the owner's real registry is not done. Run Import once from the window.
## Family projects (2026-10-12, branch feat/family-projects-ui)

- [ ] Project and wizard accept several folders or game images per project, each assigned to a member by the plugin (the engine and the TP recognition exist; the UI and image files do not).
- [ ] Wind Waker family: plugin reads both GC BMG (`zelda_tww`) and HD MSBT (`zelda_ww`). Measured 2026-10-17 on the owner's unpacked folders: 3,432 of 5,040 HD messages link (68.1 %). The tag map (`family_tag_map.json`) was already derived, so the old 23 % figure was stale. Of the 4,262 messages paired by id, 3,306 have the same match key, 222 differ only in tags the match key sees, and 734 have different text. Open: the 222 tag gaps are `[Capital]` and `[Size]` the HD text writes and GameCube does not. Leaving them out of the key would link them, but family output takes the GameCube text, which drops those HD tags from the linked HD message (checked in `write_hd_output`). So they stay out of the key until the output re-applies HD-only styling. A rule for the 734 text differences is a scope decision.
- [x] Shared files: `python -m plugins.zelda_bmg.family shared` copied the English GameCube `fontres.arc` (the family's base source), not the translated one the disc ships. Fixed: the family file's `translations` entry for the base is used (`ISO\UA\root\res\Fontus\fontres.arc`, SHA-1 `d01c5de…`, checked with the owner's `_family\family.json` through a scratch copy). The Wii patcher (`GC + Wii\Patcher\patcher.py`, outside the repo, line 406) still copies its own `Patcher\files\Fontus\fontres.arc` (SHA-1 `bbeafe…`), a third file. Open for the owner: copy the translated font over the patcher's own file (an owner step outside the repo), or keep its file. Checked 2026-10-18 on the owner's disc: the Wii `fontres.arc` equals the GC original (SHA-1 `6bd41ec2`, one member), so the Wii copy is the translated GC font (`ISO\UA`, SHA-1 `d01c5de5`). `family shared` with the owner's `_family\family.json` copies that file (checked into a scratch folder).
- [x] Wind Waker font sync (checked 2026-10-18): the two copies are byte-equal (148064 bytes, SHA-1 `36d088df…`); the "28335" size was wrong. Glyph sync by character code is written (`core/font_formats/glyph_sync.py`, linked in `plugins/zelda_tww/font_sources.json`). It is opt-in per pair: the Font Editor asks once, and the "Copy changes to" box turns the pair on. Tests: 18 pass, including the real-data pair (`tests/test_core/test_glyph_sync_real.py`).
- [ ] Family store v1 to v2 migration: the old `_family/family_translations.json` is kept as `.bak_v1_20261012`; the new store is seeded from the translation folders.
- [ ] TP Wii only folder reads the Wii source from `<RomHacking_tmp>`; the family file must point elsewhere once that folder is removed.
## Zelda DS (`plugins/zelda_ds`, 2026-10-12)

- Zelda DS: the fonts and picture files are in `source\`, but the Textures window and the Font Editor have not been checked in the GUI for them. `texture_sources.json` is not written yet.
- Zelda DS 3D textures (`ntfp` / `ntft` / `ntfi` members of `*.bin` NARCs, NSBTX inside BMD0 models) are not opened. One LZ10 stream (`dwc/utility.bin`) gives a back-reference error.
- Zelda DS Download Play children: no BMG, NFTR or readable strings in the child programs (PH `child.srl` has no NitroFS files; the ST child ARM9 has no plain text). Their text format is not identified yet.
- Zelda DS picture edits: the picture module writes top-level NCGR members only; a picture nested one archive down (in the ST child) is rebuilt as a whole file, not edited sheet by sheet.

## Integration round 7 (2026-10-11)

- BIOS Huffman exists twice: `core/containers/level5.py` `_huffman` (Kuriimu tree layout) and `core/containers/layton_ds.py` `_huffman` (BIOS tree layout, Layton DS). Both read MSB-first 32-bit words, but the tree indexing differs. A random-tree comparison proved too little (25 comparable cases of 3000), so both stay. Merge them after a Layton DS stream with a Huffman body is checked on disk, or after a BIOS Huffman encoder test exists.
- Duplicate LZ10 (round 6 item) is still open: `core/containers/level5.py` `_lz10` next to `core/containers/lz10.py`.
- `plugins/pokemon_gen7/rules.py` is a copy of `plugins/pokemon_gen6/rules.py` (33 changed lines: tables, GARC ids, names). Both use `plugins/common/gfmsg`. A shared base for the Game Freak `.dat` plugins is a later refactor.
- Licence notices: `core/texture_formats/xenos.py` carries the full Xenia BSD-3 text (Ben Vanik, 2015); `core/containers/layton_ds.py` carries the full MIT text of bullbin's madhatter (2024), which its pack codec is ported from; `core/containers/romfs_write.py` carries the full MIT text of Peiikai's LAS Recomp (2026), which it is ported from (`runtime/romfs_build.c`); `core/containers/switch_nsz.py` cites nsz (MIT) for format facts only. Jak (`fr3`) cites the OpenGOAL port for format facts only; no OpenGOAL source is copied. The OpenGOAL licence was not checked.
- Zstd: `core/zstd_frame.py` is the one zstd helper (`compression.zstd` or `zstandard`, imported inside the calls). `fr3`, `core/unreal/pak.py`, the RVZ reader (`core/containers/wia.py`) and the NCZ reader (`stdlib()`) use it; `core/containers/sarc.py` imports `compression.zstd` itself for its dictionaries.
- `feat/ready-dk` does not exist; Donkey Kong is not in round 7.
- Ultra boot proof still open (round 6 item); the Sun/Moon plugin has no boot check either.
- Full suite at 6f5a0d89 (`python tasks.py test`, parallel): 9344 passed, 13 skipped, 2 xfailed, 0 failed (601 s). Round 6's xdist worker crashes did not recur in this run.

## Integration round 6 (2026-10-11)

- `jfnt` (One Piece, `JFNT`) and `asw_jfnt` (Dragon Ball Fusions, `jFNT`) are two font readers for two layouts (different magic). Decide later whether one reader can cover both.
- Duplicate LZ10: `core/containers/level5.py` has its own `_lz10` decode and `lz10_encode`; `core/containers/lz10.py` is the shared one. Merge them into one implementation.
- Pret character tables (H3): the gen4 charmaps hold the encoding facts only; provenance is in `plugins/pokemon_gen4/charmaps/README.md`. Keep that note current when a pret table changes.
- Owner paths in test fixtures: the Donkey Kong, Zelda OoT 3D and Super Metroid real-file tests read the root from `PICORIPI_ROMHACKING` (`tests/romhacking_root.py`) and skip when it is unset. The owner must set it to the RomHacking root folder (the owner's own machine) to keep them running. The MGS3 PC check reads `MGS3_PC_LAUNCHER_DATA` the same way. Other older test modules still name the owner's RomHacking folder directly (about 200 lines in the tracked tree, pre-existing): not yet moved to the helper.
- TP preview goldens (`tests/fixtures/review_queue/wp5`) were made with no fonts installed; the pixel check depends on the machine's fonts (`QT_QPA_FONTDIR`).
- Intermittent worker crashes under heavy load (xdist): `test_wwhd_real`, `test_kid_icarus_real`, `test_kingdom_hearts_ddd`. Each passes alone; rerun them with `-p no:xdist`.
- Ultra boot proof open: no emulator boot check is recorded for the Ultra game in round 6.
- `fantasy_life`: a longer text is cut, not moved (moving hung the game after the title screen; `allow_growth` in `plugins/fantasy_life/l5text.py` stays off). 26 `.l5ui` containers (`ui000_*`) gave a black screen at start in Azahar; the breaking one is not found.

## Integration round 5 (2026-10-10)

- `core/unreal/pak.py` (Unreal pak v8) has no plugin user yet; its zstd path needs Python 3.14+ (`compression.zstd`) or the `zstandard` package; otherwise it raises `PakError`. MGS2/3 Master Collection PC text is not read yet (only the PC `.ctxr` pictures).
- `core/texture_formats/sources.resolve()` decodes every picture it lists: Bravely Second's 5,073 ETC1 pictures take about 100 s (its real-data test has a 600 s timeout).

## Pokémon series: same text and series glossary (measured 2026-10-17, round 2 on 2026-10-18, branch feat/pokemon-series-ready)

Measured by `python -I scripts/measure_series_text.py <series root> <out.json>` on the 23 projects of
the owner's Pokémon series folder (read-only, English source text, the Project Manager's parser; no archive member
skipped). Numbers only; the tables are on the Emu Radar page `pokemon-series-ready`.

Round 1 (2026-10-17):
- Strings: 960,820 in 23 projects. Distinct exact texts: 630,769. Strings whose text repeats in the same project: 467,009.
- Repeated texts that span blocks (files): 110,301. Repeated texts inside one block: 26,657. A fold per file misses most repeats.
- Distinct exact texts across all projects: 374,734; in 2+ games: 119,956; in 5+ games: 16,979.
- After the generic tag pattern: 334,037 distinct; 110,087 in 2+ games. Shared in 2+ games: 34,635 are 2 words or fewer; 75,452 longer.
- Closest pairs (generic shared): Sun and Moon / Ultra Sun and Ultra Moon 30,127; HeartGold and SoulSilver / Platinum 29,502;
  Black 2 and White 2 / Black and White 27,765.

Round 2 (2026-10-18), the same measurement with each plugin's own tag kinds (`neutral`): the exact and generic numbers
reproduce round 1 (119,956; 110,087). Neutral: 350,749 distinct; 112,944 in 2+ games (2 words or fewer: 36,951; longer:
75,993). The neutral count is not a superset of the exact count (about 7,000 exact-shared texts are not neutral-shared):
the cause is not explained yet (open below). The per-pair neutral numbers were not recomputed.

Round 2 built:
- Tag kinds across generations (D43): `get_series_tag_map()` on every Pokémon plugin; a translation carries across games
  when the kinds match in order; the tags are written in the target syntax; a tag without a kind or an ambiguous pairing
  blocks it, and the memory bar says why. Same-syntax rows match only with the same tags.
- Seeds (D42 hooks): Sun / Moon labelled by anchor names (the table was empty: 0 terms before); gen 2 (gsc), the
  Ruby / Emerald / FireRed line (English files), gen 4 (DP, Platinum, HGSS banks), BDSP and Trinity seed their name
  tables. Scratch series file, one run (2026-10-18), offered / added / already present: Black 2 and White 2 2022 / 2022 /
  0; Black and White 1979 / 0 / 1979; Brilliant Diamond and Shining Pearl 2786 / 1032 / 1754; Crystal 760 / 69 / 691;
  Diamond and Pearl 1601 / 53 / 1548; Emerald 1252 / 125 / 1127; FireRed and LeafGreen 957 / 13 / 944; Gold and Silver
  755 / 0 / 755; HeartGold and SoulSilver 1689 / 9 / 1680; Legends Arceus 3582 / 631 / 2951; Legends Z-A 5831 / 2554 /
  3277; Mystery Dungeon Gates to Infinity 2350 / 1630 / 720; Omega Ruby and Alpha Sapphire 4035 / 1521 / 2514; Platinum
  1610 / 0 / 1610; Red and Blue 515 / 42 / 473; Ruby and Sapphire 1164 / 3 / 1161; Scarlet and Violet 5474 / 939 / 4535;
  Sun and Moon 2633 / 34 / 2599; Super Mystery Dungeon 3287 / 1127 / 2160; Sword and Shield 3944 / 468 / 3476; Ultra Sun
  and Ultra Moon 0 / 0 / 0; X and Y 3554 / 476 / 3078; Yellow 515 / 0 / 515. Total offered 52,295; added 12,748. The
  whole run takes about 50 s (it took hours before `seed_entries`).
- Editor and prompt (D43 family): a series term the project glossary does not translate is a hit in the translation
  check once a series translation exists; the prompt already carried series rows. Two series glossaries that translate
  one term differently are marked on both tabs of the glossary dialog (glossary level, not a string-level rule; no
  inflection is compared).
- Project Manager details: the series glossaries a project uses, with their term counts; read only.
- Memory with context (D44): File > Update Translation Memory with Context (worker, cancel, backup, restore).

Open:
- Tag kinds are a judgement per codec (D43). The VAR family 01 is `name` in gen 5 and in the Switch codec. Owner decision:
  accept a name pairing across codecs, or only the same variable code.
- Ultra Sun / Ultra Moon: no seed terms. Its `a/0/3/2` archive differs from Sun / Moon's (the labels do not apply); its
  labels are not derived.
- Gen 4 bank numbers (`NAME_BANKS` in `plugins/pokemon_gen4/rules.py`) were found by the names each bank holds; a person
  has not checked every number in game. Natures are not seeded (no section).
- gen 5 hook (existing): Black 2 / White 2 seeds the term "None" from table 0064 (a placeholder in the data). Not fixed in
  this round.
- Mystery Dungeon (3DS) seeds carry the section "Names" (existing hook, not reviewed).
- A seeded term has no translation, so it is no editor hit until a series translation exists.
- The 7,000-text gap between the exact and the neutral count (round 2 above): cause not explained.
- Memory with context: the context of a repeated text is read on the worker (D44); the plugin hooks behind it are not
  audited for thread safety in every plugin. The speaker lookup of the save and restore paths (4.1) is not moved and not
  measured in round 2.
- Project Manager: the count of reusable repeated texts is not built (it needs every memory file of the series).
- Decided 2026-10-18 (D45): a sentence of another game is offered only behind a setting (off by default), one check box per line; a name or a single term comes from the series glossary.

## Pokémon series round 3 (2026-10-18, D45, branch feat/pokemon-series-r3)

- Item 4 (speaker lookup off the interface thread): not moved and not measured. A headless probe of the plugin hook
  (`get_speaker_for_string` on `Sun and Moon`, 41,810 calls) found no speaker at all: the plugin's speaker state is
  built when the window loads. The real cost is `saved_context` in a loaded window. Next: open an offscreen copy of a
  Pokémon project and time `saved_context` over its repeated texts.
- The fill of a glossary term does not yet mark the row in the editor (the source term in the row marker is not built).
- Other projects of the series: the width check does not run (the project is not open). A backup entry takes effect
  only when the project's own Restore is used; its live translation file is never written.
- The open project's conflict rule uses the series entries of the open project's chain for every other project too.
  A project with its own series chain would need its own table (not built).
- The memory bar offers only safe candidates; doubtful ones are listed in the batch dialog only. A toggle in the memory
  bar is not built (the toggle is in Settings, AI page, and the batch dialog).
- The owner's Pokémon series folder has no `_glossary/glossary.json` (not linked). The cross-project fill has not run on
  real series data; it was tested with synthetic projects and the parser on `Sun and Moon` (44,042 strings, equal to the
  Project Manager count).
- Two programs writing the same project's `saved_translations.json` (the owner and a fill run): the last write wins.

## Pokémon generation III-V (`plugins/pokemon_fr`, `pokemon_gen4`, `pokemon_gen5`, 2026-10-10)

- Game text in older tests (before r37, not changed by r43): `test_pokemon_gen1/test_rules.py`, `test_pokemon_gen4/test_gen4_rom.py`, `test_pokemon_gen4/test_rules.py` and `test_pokemon_gen5/test_rules.py` quote full game lines. Use synthetic text, or a facts file under `PICORIPI_ROMHACKING` as the r43 tests do. The lines already exist in git history (for example commits `b1188479`, `e9d9ae0d`); a history rewrite needs the owner's decision.
- Gen 3 (Ruby / Sapphire, FireRed / LeafGreen, Emerald): the WSL build in `zt/pret_gen3.py` (agbcc, libpng built from the cloned sources) was written but not run; `2_build.bat` must be run once to prove it.
- Gen 3: the Ukrainian letters that are not look-alikes sit on the cells of accented Latin letters; their glyphs are not drawn. Width checks use the old JSON font map, not the game's font widths.
- Gen 4 decompilations: no build (Metrowerks mwccarm, Nitro SDK and the ROMs are not on disk); the fonts and pictures are PNG + JSON descriptors the decompilation's tools turn into NFTR/NCGR, not opened yet.
- Gen 5: seen in melonDS 1.1 (private copy, hidden desktop): the edited menu text, a filled `S` glyph and changed pictures (all NCGR, not one chosen picture); NO$GBA stops Pokémon B/W at its save check. `gfl_font.dat` (2,320 bytes) and the NCER / NSCR / NSBTX / NSBMD files are not opened. White and White 2 are not on disk.
- Sun / Moon / Ultra Sun / Ultra Moon: no complete image on disk (the CIA downloads are partial).

## Ikenie no Yoru (`plugins/ikenie_no_yoru`, 2026-10-08)

- Not opened: the channel title in the `opening.bnr` IMET header, TEX0 textures of the BRRES models, text in the
  THP movies. No speakers or window widths yet; `{U0008}`-style codes (debug text) have no names.
- No font has Cyrillic; the Japanese glyph cells (font_game 968) are where Ukrainian letters would go.
- How much a package (`package\*.bin`) may grow before the game's buffer overflows is not measured (a 3.4 KB longer
  `ch04_01` builds; only the title screen was booted).
- The workspace's boot fix (a fresh Wii memory without the patch's save) is proved in Dolphin only, not on a
  real Wii.

## Spore Hero (`plugins/spore_hero`, 2026-10-08)

- The three game fonts (`fntg`) have no Cyrillic: Ukrainian letters need glyphs drawn over unused accented letters
  (the Font Editor's translation map; the plugin then writes the letter as that glyph's character) — `fntg` cannot
  add glyphs (no room on the C4 page).
- The game decodes its RefPack packages with a 16 KiB window; the workspace's `zt/spore.py` keeps every command of the
  original stream except around a change. Its own compressor is ~6 % worse than EA's: a package rebuilt in full grows.
- Not opened: the Apt UI files (`.uix`, their text is `~KEY` references to the LOCBIN strings), the credits names
  (`credits.txt`, names only), the disc banner title (`opening.bnr` header), 3D model and effect textures.
- `main.dol` messages are fallbacks before the text loads; each must fit its own bytes (cp1252, no Cyrillic).

## Castlevania: Circle of the Moon (`plugins/castlevania_cotm`, 2026-10-08)

- The 66 Ukrainian cells (0x29A-0x2DB) are empty: nobody has drawn them; the text shows them only when drawn.
- The menu item names are pre-drawn in the font (0x74-0x299, ten cells a name): translated names are redrawn
  there (Tools -> Textures, "Item names in menus"); the text table's names are a second copy (pick-up messages).
- Texture palettes come from the screens' code; sheets whose bank is not known show the first bank or grey.
- No speakers yet: `{1E xx}` in the story looks like the portrait; not mapped to names.

## Pokémon Scarlet/Violet, Legends: Z-A (`plugins/pokemon_trinity`, 2026-10-09)

- The English HUD pictures of Z-A (`ui/tex/hud_spmg/tga_eng/*.bntx`) are not checked in the game; English layouts
  (`*_eng.arc`) are (the build also writes them as the base `X.arc`, which the game reads from the romfs).
- The scalable fonts (FOT-UDKakugo, FOT-Rodin) lack Ґ Є І Ї ґ є і ї and the Font Editor cannot add a character to
  an OpenType font; the bitmap `.bffnt` fonts, UniversNextPro and `or_font` have no Cyrillic.
- Not opened: the `.tbl` line labels (shown nowhere), `message/sort` and `messagegrammarEnglish.dat` (sort and
  article tables), the font settings `.bfcpx` / `TextFontSetting.bin`; the executable was not searched.

## Raving Rabbids: Party Collection (`plugins/rabbids_party`, 2026-10-09)

- TV Party's Flash movies hold no pictures: 0 bitmap tags and 0 bitmap fills in 31,720 shapes; the menus, logos
  and the title logo are vector art (Dolphin uploads no texture for the title logo). Their `DefineExternalImage`
  key pairs match no file on the disc (the per-movie `Flash_<id>.pk` sound packages are the only `Flash_` files).
  A vector logo cannot be replaced by a PNG in the Textures window.
- The TV Party static captions (`gfx` blocks) take only glyphs the movie's own font has (A-Z and a few symbols);
  other letters need the translation map, like every other font of the game.
- The menu prompt ("Press the A Button…") is drawn with a font that is not on the disc (a filled `e` in both
  `wbf1/wbf2.brfna` did not show there in Dolphin; they are the HOME Menu fonts): its Cyrillic needs a user
  decision (Latin letters or leave English).
- Fonts cannot grow: Jade, BRFNA and Flash fonts take new letters only by redrawing unused glyphs (translation map).
- Rabbids 1/2 textures are listed for the menu worlds only (`_main_*`, `Menu_LD`, `RRR2_Boot`, `Compil`); the same
  key in a smaller size elsewhere gets the edit scaled down (nearest neighbour).

## Infinite Space (`plugins/infinite_space`, 2026-10-09)

- The dialogue font (`Obd/T000OBJ.obd`) has 78 glyphs and no room for more: tiles added at its end make the game
  lose the dialogue window (NO$GBA). The text codes allow 50 more glyphs (`0x80 0x9D`..`0x80 0xFF`); Ukrainian
  letters need either redrawn Latin glyphs or a code change that loads a bigger font. Not decided.
- No text file holds ship, weapon or module names (all text is in `SpaceShip.scx`, which has none of them);
  the menus seen so far are pictures (`.obd` / `.bgd`). Where the shipyard names come from is not checked in the game.
- `[x80NN]` codes beyond the font's list draw nothing.

## Dragon Quest IX (`plugins/dq9`, 2026-10-09)

- Not opened: the debug menus (`data/bin/str_dbg*`, `strdbg*`, `str_debug_en.bin`) and the Japanese kanji font
  subsets of `data/pack/font.gp2` and `pack_lv5/font_lv5.gp2` (the English text never uses them).
- Not opened: one line in the code (overlay 3, BLZ-packed): the greeting of a Japanese visitor in tag mode
  ("Hello! I<1>m from Japan! Nice to meet you!"), next to its four other languages.
- Picture formats not listed: the 3D model textures (`.nsbtx` / `.nsbmd` in `pack_lv5/*.gp2`) and the loose `ani/*.spr`
  icons (no text seen).
- `nat` pointer columns are found by rule (tested against all five languages of this game); a table edited by hand
  with a new layout could fool it.

## Metroid: Other M (`plugins/metroid_other_m`, 2026-10-07)

- Not opened: the disc-error messages in `sys/main.dol` (2_build writes only `files/`) and the channel title in
  the `opening.bnr` IMET header. No speakers, scenes or measured window widths yet.
- No font has Ukrainian letters (the global fonts map codes 32–255 only, the game draws `Œ — ’` through
  CP1252 slots); where Ukrainian letters go (free slots or new codes) is not decided.
- The game reads `message_all.dat` into a buffer of its own ("msg buffer size deficiency"); how much longer the
  file may grow is not measured.
- Not in the Textures window: the TEX0 textures inside the 2,234 BRRES model files (3D scenes and effects; a few
  effect letters such as `EFF_tutorial_target_*_word_*`). Same GX formats as TPL.
- The ICON names C..J and TEXT_END come from the game's tables; no English message uses them.

## Super Metroid (`plugins/super_metroid`, 2026-10-08)

- sm_rewrite's HEAD opens a new window every frame (`main_loop()`, commit e55088a); the workspace build fixes its copy of `src/main.c` (`MAIN_PATCH` in `zt\sm.py`) and fails loudly if the port changes. Boot proof: the file select shows a text, a font and a texture edit.
- Ukrainian letters have cells only in the message-box font (21 unused BG3 tiles). The menu, pause, intro and credits fonts have no free cells; the intro font has 4. Japanese-only glyph cells could be reused if the Japanese text option may go (question to the user).
- The big menu and credits letters are built from shared top/bottom tiles: new letters need new tiles and a pair table; the Font Editor shows only the cells whose halves are a whole letter.
- Text pictures (pause item names, button words, title logo, PLANET ZEBES, SEE YOU NEXT MISSION) are tile graphics in the Textures window, not text. Not opened: the Russian fan patch's changes to level data in banks C2/C3 (not text).
- `FONTS` / `UA_BG3` in the workspace's `zt\sm.py` and `font_sources.json` must agree (regenerate both together).
## A Link to the Past (`plugins/zelda_lttp`, 2026-10-07)

- The Ukrainian letters have empty cells in the workspace font (б–я 95–119, Б–Я 128–148); nobody has drawn them yet. The file-select screen, name entry and credits keep the English font and words.
- Not opened: credits and file-select / name-entry text (tilemaps in the port's C code and ROM tables).
- `font_sources.json` `chars` and `UK_LOWER`/`UK_UPPER` in the workspace's `zt\lttp.py` must agree (`test_font_cells_match_the_workspace_build`).
- Switch port (Alek NX, `nx_ui.txt`): its menu font has only A-Z; Ukrainian menu words need Cyrillic cells in sprite sheets 105-107 and a change to `draw_text` in the port's `second_screen_sdl.c`. The port's in-app updater would replace our NRO with the author's (no escape code 0x86).

## Tingle Tuner (`plugins/zelda_tingle`, 2026-10-04)

- The GBA keeps 67,584 bytes for the unpacked USA text, only ~1,800 more than the English needs; a longer translation needs the client's buffers moved (the 0x02010800 literals in `client_u.bin`, see `WW_UA\reports\tingle_tuner_report.md`).
- Text drawn as graphics on the GBA is not translated: the help screen (tiles 0xA0-0xEF of the font block, editable as glyph cells in the Font Editor), "Call", "Please wait...", N/E/S/W on the main screen (OBJ/BG tiles).
- The Ukrainian glyphs in `WW_UA\translation\files\res\Gba\client_u.bin` are a rough render (Press Start 2P squeezed to 5 px); Б Ґ Ї Й і й need hand drawing.
- European clients (`client_0`..`4.bin`) have other addresses: no font source or program strings for them yet; their accent codes show as `{xNN}`.

## Metroid Prime Trilogy (`plugins/metroid_prime_trilogy`, 2026-10-07)

- Not opened: strings in the executables (`rs5*.dol`), the HOME Menu (`rhbm\homeBtn_ENG.arc` per game), the Wii menu banner (`opening.bnr`), videos (`.thp`).
- No font has Ukrainian letters and `retro_font_gx` cannot add glyphs (no room in the C4 texture): letters go over unused accented glyphs (a translation map) or the texture must grow.
- The workspace LZO packs about 3 % worse than Retro's: a package whose edited resources no longer fit gets the English text of unchanged tables as every language, biggest saving first; the disc has only 232 MB free, so a world package of Prime 3 (up to 743 MB) can never move.
- Seen in Dolphin only for the menu (STRG version 3); shared-language tables of Prime 1 (version 0) and Prime 2 (version 1) are checked by machine, not in the game.
- GameCube Metroid Prime (PC port workspace `Metroid\Prime (GC + PC port)`, 2026-10-10): checked on a USA disc of revision 2 (v1.02; the port takes it with `MP_DISC_ANY_VERSION=1`), not on revision 0; the world-name card (`Tallon Overworld`, from the memory-card world list) did not change with a loose STRG, MLVL or whole-PAK mod, while the intro text card did: unexplained, port side.

## Pokémon X/Y + Omega Ruby/Alpha Sapphire (`plugins/pokemon_gen6`, 2026-10-09)

- Not opened: the name sort-order tables (`a/1/9/4` X/Y, `a/1/7/4` ORAS: u16 arrays per language; a translated Pokédex sort needs them regenerated), strings in `code.bin`, the e-manual (CIA content 1).
- The fonts have no Cyrillic at all (free cells: 3 / 0 / 46 / 1, ORAS large font 10): every Ukrainian letter is a new glyph the Font Editor adds (3DS fonts now grow by sheets; a grown font is checked by machine, not yet in the game).
- The English pictures (title logos, battle buttons, gym names, Pokédex) are checked by machine only: the first boot goes straight to the language screen, which shows no text picture; the title screen needs save data.
- The title updates (X/Y 1.5, ORAS 1.4) are not on disk; their text differences, if any, are unknown.
- Alpha Sapphire's CIA is not on disk; the scripts handle it once it is in `ISO\` (title id 000400000011C500).

## Pokémon Sun/Moon + Ultra Sun/Ultra Moon (`plugins/pokemon_gen7`, 2026-10-11)

- Not opened: the `PC` packs of `a/0/9/4` (10,422 members), `a/0/8/7` and `a/0/9/8`; they are not text, fonts or pictures found so far.
- The picture GARCs hold many languages; the English subset is not separated yet, so the project opens every FLIM picture of the eight GARCs.
- Not checked in the game: a boot with a visible edit in Azahar (no run has been made yet for Gen 7).
- The v1.2 update of each Ultra game is read as an overlay; its title version field reads 0 in the CIA header, so the choice rests on the file content.
- Sun and Moon share every English file; Ultra Sun and Ultra Moon share every English file too (checked by machine on the unpacked images).

## Pokémon Sword/Shield + Legends: Arceus (`plugins/pokemon_nx`, 2026-10-09)

- Not opened: the `grammar/*.dat` and `sort_string` tables (binary, not text), strings in `main`.
- The donor glyphs of `translation_map.json` (Э э Ъ ъ for Є є Ґ ґ) are not redrawn yet; the bitmap fonts (`bmp/*.bffnt`) have no Cyrillic at all (free cells: 25-181 per font, `font_fs_150_bold_00` opens with 2 spare sheets).
- The title screen logos are checked by machine only (the "white screen" after the photo select in Eden is the name
  entry: Eden's own software keyboard window, which an emulator run on a hidden desktop does not show).
- The two Legends: Arceus `*_eng.gfpak` packs (battle menu, HUD) are checked by machine only, not in the game.

## Textures window (`core/texture_formats`, 2026-10-04)

- ASTC decoding is pure Python: Origami King's 8640x8640 ASTC 10x10 sea chart (`ui/event/W4G1_Charts`) takes ~2.5 min to
  open and ~1 min to write back; `museum.bntx` (ASTC 8x8 gallery art) several minutes.
- Not encoded yet: BC6H; ASTC block sizes other than 4x4, 8x8, 10x10 and 12x12 (ASTC encoding writes one RGBA line per
  block with a 4x4 weight grid, BC1-like). TotK layout archives are copied into `source/UI/LayoutArchive` by hand: `zt/nx.py`
  `TOTK_PARTS` does not unpack them yet. Textures inside models (TP title logo in `titlelogo_r.bmd`, WW subtitle in two BDLs, WW HD `Tlogo.bfres`), the Wii channel banner (`opening.bnr`: IMET > U8 > LZ77 > U8 > TPL, LZ77 not handled).
- No container yet: TPHD TMPK/GTX (needs a decrypted dump), MGS `stage.dat` (zlib folders > tex13 packs > TPL: 449 textures; the TPL itself is handled — needs the stage.dat container or loose packs from the workspace unpack), 3DS BCH and SPBD particles (TFH boss cards). Drafts: a private folder.
- 3DS games have no plugin: their textures open with File → Open (BFLIM, CTPK, CTXB; SARC/SZS, ZAR/GAR, LzS archives) and are edited in place; a plugin with `texture_sources.json` (drafts `zelda_albw`, `zelda_tfh`, `zelda_oot3d`, `zelda_mm3d`) would list them. OoT3D title logo letters are in a CMB model (not handled).
- Majora's Mask `yar` archives have no room to grow in the ROM: an edit that compresses worse than the original is fitted by recompressing every block of the archive optimally; if even that does not fit, the save is refused with the file's size.
- An archive around an edited texture is laid out anew by its container code (SARC, RARC); Revert restores the texture file byte for byte, not necessarily the archive.
- Helper to erase the English and render Ukrainian with the game font (later).
- `_backends()` in `core/texture_formats/__init__.py` imports every backend at once: one missing package (numpy before the fix) blanks every texture format in the window. Open: import the backends lazily per format. The message names the package now (`ui/texture_window.py`, `utils/package_check.py`).

## Startup speed (2026-10-04)

Measured offscreen from process start to "open sequence complete"; Twilight Princess 5 s, Minish Cap 1.7 s,
The Wind Waker (GameCube) 1.2 s, Ocarina of Time / Majora's Mask 0.5 s.

- Done (2026-10-17): **Reference languages are parsed on a worker thread** (`ReferenceManager.load_in_background`,
  `plugin_settings.load_reference`). The Twilight Princess plugin gives the worker its own copy of the tag mapping
  (`reference_worker_rules`); the aliases the parse registers are copied back on the window's thread. One parse
  runs at a time and only the latest request is applied. The parser also reads each archive once (on Windows
  `*.arc` and `*.ARC` matched the same files). Measured offscreen on a copy of the owner's project: the parse
  took 2.2 s on the UI thread, now 1.35 s on the worker; the open went from 4.8–6.2 s to 3.1–3.9 s. Output
  identical (same 78,110 strings and aliases; `tests/test_core/test_reference_background.py`).
- **The block tree is built on the UI thread** (`populate_blocks`, Twilight Princess 1.5–2.2 s per open). Measured
  2026-10-18 offscreen on a copy of the owner's project (9,070 speaker rows): the story and projection roots 1.0–1.7 s
  (`_add_story_root`, `_add_projection_roots`, `_add_windows_projection_root`, `_add_story_projection_root`,
  `_set_virtual_folder_mappings`, `_apply_virtual_issue_indicators`); the speaker pool 0.5–0.8 s (`build_speaker_pool`
  → `get_speaker_for_string`, one message decode per row); the MemPalace client import (`core/mempalace/client.py`)
  ~1.0–1.2 s the first time a story folder is built.
  Tried 2026-10-18 and not kept: the speaker pass on a worker (a copy of the Twilight Princess rules with a snapshot of
  the project; the pool equals the synchronous pool, 9,070 rows, no difference), and the tree built once when the pass
  ends. Measured A/B on the same machine state (loaded): the populate sum over the open rose from 2.5–2.7 s to
  4.7–5.4 s, and the settled open from 8.1 s to 8.8–9.8 s. The folders that wait for the pass are rebuilt in one
  more full populate, which costs more than the pool saved. Next step: build the speaker and story roots once, from a
  data step that runs off the UI thread (the mapping work of `_set_virtual_folder_mappings` and `_story_mapping_indices`
  included). The pass also re-reads the message flows on its copy (about 0.7 s of CPU a pass). The parked patch is
  kept outside the repository.
- **Plugin reads on the UI thread, surveyed 2026-10-18 (not yet a ranking of real cost):** the plugin test suite
  (`tests/test_plugins`, 2,325 passed, 868 skipped) was run with a probe on `open`, `Path.read_bytes` and
  `Path.read_text`, counting only reads made on the main thread from a plugin's own code. 999 reads in 55 plugins took
  0.008 s in total; the worst single read took 2.5 ms (`ffta_gba` `rules.py:build_target`). The fixtures are small, so
  this shows the call sites, not the cost on a real game. The reads that matter are the big archives of a real project
  (Twilight Princess reference, 2.1 s on the window's thread before the worker; see above). Open: run the probe on the
  owner's projects, and measure parse time (not only file reads) per hook. Probe script: kept outside the repository.
- **The issue scan runs one whole block per UI-thread step** (`issue_scan_handler._scan_next_batch`): a game
  whose text is one block (N64: 4589 strings) freezes the window for ~2 s at the first open.
- **An enabled spellchecker parses its dictionary in a Python thread on the first start** (pure-Python `spylls`,
  ~1.3 s of CPU, plus ~1 s to write the cache); later starts load `~/.picoripi/cache/spellchecker` in ~0.6 s
  (`core/spellchecker_cache.py`). Parse in a process if the first start matters.
- **A project without its own MemPalace database gets one in the working directory**
  (`mempalace_local.db` next to where the application was started), not in the project folder.
- **`SettingsManager.load_unsaved_session` uses `eval` on keys read from `settings.json`**
  (`core/settings_manager.py`); `ast.literal_eval` is enough.

## Twilight Princess Wii / HD (2026-10-04)

- Build status (2026-10-17): **GameCube disc image** and **Dusklight mod** (`gc_iso`, `dusk_mod`) and the **Wii U
  graphic pack** (`wiiu_mod`) are built by Picoripi. Checked on copies of the owner's files: the GameCube archives
  and fonts equal the owner's `UA` folder; the Wii U pack equals the owner's `zt` build byte for byte except the
  description line. Not verified in an emulator or on a console.
- **Wii disc (RZDE01): no build target.** Its partitions are encrypted; a build needs a partition writer (re-encrypt
  each changed cluster and rebuild the hashes). Open; the owner's `GC + Wii\Patcher` still makes the Wii image.
- **Run in emulator for Wii U is not wired.** The host passes the build folder to the emulator command; Cemu needs the
  game file (`-g <game>`). Leave the Wii U command empty; run the pack with the workspace `3_run.bat`.
- **Project unpacked before 2026-10-17 has no disc record** (`.picoripi_disc.json`). Its build is refused with
  "unpack the disc again". Create the project again in the wizard.
- **HD source needs the owner's `source\content`** (`FileSizeList.txt` and `DecompressedSizeList.txt` two folders
  above `res\Msguk`); Picoripi does not unpack the HD game yet (`1_unpack.bat` still does).

- **No clean English TP HD dump on this PC.** `TPHD_UA\source` is a stand-in: the UK English archives of the
  Kruptar project (compressed again) with the Russian patch's fonts and size tables, matching the installed
  Russian build Cemu runs. A decrypted USA/EUR folder (`tphd_game` in `_tools\zelda_env.ini`) gives the real
  `Msgus`/`Msguk`, `Fontus`/`Fonteu` and size tables. The clean USA disc is now on disk
  (`TPHD_UA\iso\…(USA) (En,Fr,Es) (Rev 2).wux`, WUP-P-AZAE; WW HD: `WWHD_UA\iso\…`, WUP-P-BCZE), but it cannot be
  decrypted here: neither the disc keys nor the Wii U common key (`otp.bin`) are on this PC. Needed from the
  user's own console and discs: `otp.bin` (in `%APPDATA%\Cemu\`) and each disc's `game.key` next to its `.wux`
  (or hex lines in Cemu's `keys.txt`).
- **HD glyph textures live in `res/Font*/*.pack.gz`** (GX2 R8, 2D tiled) and the game draws from them. The
  workspace build redraws them from the BFN sheets; the Font Editor itself only writes the BFN.
- **HD width checks use the GameCube font map** (`zelda_bmg/font_map.json`); HD glyph widths are in 54-px cells.
  Confirm the HD box widths against the game, or measure from the HD font.
- **HD Wii U icon textures**: group 7 (`{U:…}`) previews are vector icons; take the real ones from an HD dump.
- **The last glyph's width in a BFN is not editable**: `WID1` holds `last - first + 1` entries, the editor reads
  `last - first` and keeps the last one as padding (TP HD: `щ` of the Ukrainian map sits on glyph 220).
- **Carry the GameCube translation over**: Wii and HD share message ids with GameCube; 8,915 Wii and 8,111 HD
  English lines are word-for-word the GameCube ones. A one-shot copy of the GameCube Ukrainian lines into the Wii
  and HD projects needs the owner to say which GameCube state is current (the session or `TP_UA\ISO\UA`).

## Castlevania: The Dracula X Chronicles (`plugins/castlevania_dxc`, 2026-10-09)

- The disc is the English Asian release ULKS-46155 (named USA in the workspace). The built image's EBOOT is the
  plain BOOT.BIN ELF when the program changes (as fan translations do): checked in PPSSPP only.
- Symphony of the Night strings are found by pattern (some false hits, e.g. code names) and keep their room;
  growing them needs the overlays' pointers (`.rel` relocation data) moved. Its Ukrainian letters need the 8x8
  font's kana cells and a cell map; the description font of the PSP port was not located.
- Not opened: the PC Engine game data (`DRACX_02.DAT`, the Japanese disc; English parts are pictures),
  `PSP_GIM.BIN` (unknown `GDT` format), Japanese-only TIM2 font sheets (`pce/arc/*font*.tm2`), movies.
- Not seen in the emulator: the dialogue text and the dialogue font (stage 1 needs the prologue boss beaten);
  checked by machine in the built image.

## Lunar: Silver Star Harmony (`plugins/lunar_ssh`, 2026-10-07)

- The built image carries a disc font (Liberation Sans Bold from PPSSPP, not the retail FTT-NewRodin) and a
  decrypted, patched EBOOT (plain ELF). Checked in PPSSPP only; a real PSP needs a custom firmware that runs
  plain EBOOTs. Ukrainian letters use cp1251 codes (script words U+0400-04FF are control codes).
- Not opened: the program's own strings (EBOOT is encrypted; the decrypted dump holds only the save-data titles),
  subtitles burned into the `PMF_US` movies (the Russian build re-encoded 30 of them), Japanese-only tables
  (`PLACE`, `PRESS`, `MAKESHIFTSYSTEM`), sprite and map packs (no text).

## Vagrant Story (2026-10-04)

- The USA disc (SLUS-01040) is the base. The European disc (SLES-02754) is LibCrypt-protected (DuckStation
  refuses it without `Vagrant Story (Europe).sbi`) and its executable is compressed: not supported.
- Balloon sizes are fixed by the scripts' DialogShow opcodes (characters per line, lines). The Russian build
  widened or narrowed 530 balloons; the plugin shows the width as the limit but cannot change it yet.
- Files keep their size except events (6144-byte slots) and rooms (to the end of their last CD sector). Help
  pages, item help and menus have no spare room: Ukrainian has to fit the English bytes (a space is one byte,
  `FA 06` indents can go). Growing them needs the file sizes in the executable's load tables.
- Names in program and zone data are found by their shape (`program.py`) and edited in place; a few short
  fragments of record data may still show as lines.
- The Ukrainian letters in `FONT\VSFONT.FNT` are a rough draft (Arimo, both sets): polish them by hand.
- Text in textures (HUD sheet in `SYSTEM.DAT`, title menu, GIM cards, DIS screens, help pictures) is not
  edited by the plugin: catalogued in `ZELDA\_textures\drafts\vagrant_story.json`.
- No speaker data: a balloon points at a character on screen; scene context gives area and room only.
- Preview: `preview_panel.py` draws the page of the selected string with VSFONT glyphs and the game's window
  places (`windows.py`, decomp `BATTLE/BATTLE.PRG/5BF94.c`). Checked against a real in-game balloon: the same
  line breaks (`MAP213.MPD`, "We need no pretext!" block). The window frame art is not drawn (the game's texture
  files); the text places are.
- Menu windows (decomp): the information box is 24 characters a line (298 px), text at +16, 4 lines by default;
  a menu item row is one line of regular text at +6 (+22 with an icon), no wrap in code; its width `w` is the
  row's own. The editor shows MENU strings as rows; it cannot tell an information-box message from a row, and
  help pages and room names have no window of their own in the preview. In-game check of a row or box: not done.
- Fit checks in the editor: `VGS_LINES_EXCEEDED` (dialogue page above its balloon, `{page}` resets) and
  `VGS_BYTES_EXCEEDED` (in-place name or staff-roll line above its place); refused in repeated and memory
  translations. Table text has no byte budget check here.
- Staff roll: the English credits draw 65 byte values. 48 cells in 0x20-0x8F are never drawn (not "no free cell").
  46 letters need cells (Ukrainian without a Latin look-alike, both cases, Ї and ї, У): `credits_map.json` gives
  39 non-digit bytes and 7 digit bytes (1, 3-8); spare 9 and q. Owner decision: keep the digits, or drop letters
  (for example Ї, ї) or move the staff roll font. The credits font shows ASCII labels in the Font Editor: draw the
  glyph in the cell named by `credits_map.json`.
- Staff roll look-alikes (А В Е І К М Н О Р С Т Х, a e i o p c y x) keep their Latin cells and read back as Latin.
- Staff roll digits: the English credits print only 0 and 2. The reserved digits 1 and 3-8 collide with nothing
  in English; a translator cannot type them in credits (`VGS_CREDITS_RESERVED` flags them with the reason).
- In-game proof (DuckStation, a private DuckStation copy, test disc built from a private
  workspace; owner files untouched): the test disc builds with `{page}` edits to `EVENT/0004.EVT` and
  `EVENT/0005.EVT` and an item name edit. The game boots and shows real balloons. The test text was not reached
  in the session (the scene order was not known); the menu edit was not reached either. Still open.
## Metal Gear Solid, PlayStation (2026-10-07)

- The font `font.res` has only the 96 ASCII glyphs (no free cell): no Ukrainian letter yet. The game draws codes
  `80 xx` above 0x80 from the same table, so the table could grow; not tried.
- A subtitle block may grow only into the rest of its stream's last sector (about 1 KB on average): moving
  streams needs the stream codes in the scripts and codec calls. Program and overlay strings keep their slot.
- Textures: the Textures window lists the PCX of 15 menu, title and briefing stages; the build puts any changed PCX
  back into every stage that holds it. Briefing pictures (`BRF.DAT`, `.pll`) and codec faces (`FACE.DAT`) are not opened.
- Codec call speaker names are character codes (`character 21ca`), not names.
## Yo-kai Watch plugin (`plugins/yokai_watch`, 2026-10-04)

- The fonts' new Ukrainian glyphs: seen in Azahar in the main font (ft_nrm); the small font (ft_sml) grew from 405
  to 417 rows to fit them and no small-font line with Є / Ґ was seen in the game yet.
- 32 % of map NPC lines have no speaker: their talk is started from event scripts (`.xq`), not the talk tables.
- Text textures: 594 listed (`texture_sources.json`), none redrawn yet; 15 skill banners still show Japanese.
- The mod is the whole `yw1_a.fa` (~390 MB); a loose-file override was not tried.
- Yo-kai Watch 3 (EUR): the dump has English only (`yw_lg_en.fa`), so no reference languages; its 3,368 English
  textures are not catalogued (the YW1 `texture_sources.json` globs do not match); no script markup yet;
  15 % of event lines and 27 % of NPC lines have no speaker.
- Yo-kai Watch 1 (Switch, 2026-10-07): the 13,820 lines the English fan mod left Japanese (mostly maps t151g00–t156g00)
  are shown since 2026-10-08 (category "Japanese source"); whether the game reads a Shift-JIS table saved as UTF-8
  (footer byte 1) was not seen in the emulator; the game has no width limits measured yet (`layout.json` has no `ywnx`
  section); the L4 texture format (one effect test texture) is not supported.
- Yo-kai Watch 4++ / Yo-kai Academy Y (Switch, 2026-10-07): no speakers, glossary seed or width limits yet (the
  new `data/common` layout); the lines the English mods left Japanese (Academy Y about 12,300, YW4 551) are shown since 2026-10-08;
  the opening staff roll (`gamedata/staffroll/*.cfg.bin`, RDBN format) and the 200_icon pictures are not in
  the editor (the mod's English staff roll is built as it is); the G4 fonts lack Ґ Є І Ї ґ є і ї.

## Metal Gear Solid: The Twin Snakes (2026-10-04)

- Which strings of a GCX table are English is detected (voice clips settle ~92 % of codec lines, the rest by
  stopwords and run lengths): a few unvoiced menu/briefing strings may be misfiled; check `stage/n_title.gcx`
  and `stage/r_cmmn.gcx` in the editor.
- Text textures (Tools → Textures, `texture_sources.json`): the title/menu pictures of `n_title` are drawn in
  Ukrainian (workspace `tools\menu_textures.py`); still English: credits, intro titles, place-name cards, HUD
  plates (ALERT, EVASION…), game over, the mission results of `ending`, the item-window and photo/memory-card
  labels of the `r_*` packs that differ from `n_title`'s, the pause EXIT of the area stages, the briefing's
  Japanese labels. The HUD font has Ukrainian letters in unused ASCII cells (`rel.HUD_LETTERS`, workspace
  `tools\hud_font.py`; not redrawn in the demo14a copy of the sheet); only LIFE is translated.
- Five speaker hashes are unnamed (`0x663ee3`, `0x28dce6`, `0x1932cc`, and two guessed in
  `plugins/mgs_ts/speakers.json`: `#9331f5` Snake, `#388785` Psycho Mantis).
- The clean ISOs are NKit (DolphinTool cannot undo NKit); patches made against them need the same NKit images.
- Seen in Dolphin 2026-10-04 (input movies, no keyboard): the options help, the first codec call after the
  intro, the codec opened in play (Start + A). Measured: codec rows wrap above 509 font units (509 fits, 514
  wraps), the options help row at the screen edge (711 fits, 725 wraps). The item-description, memory-card,
  briefing and photo windows were not measured: their limit is the widest English row of the neighbouring
  strings (`get_string_layout`), a guess from the English layout. Subtitles keep the block's widest row + 5 %.
- The codec box shows four rows; a fifth row (a long line the game wrapped) is not shown.

## Paper Mario: The Thousand-Year Door (`plugins/paper_mario_gc`, 2026-10-04)

- Window limits are the widest English line of each window kind (`LAYOUTS`), not measured in the game; the
  icon advance (`ICON_WIDTH` 36 × scale) and the placeholder widths (`{ITEM}` 130, `{NUM}` 30) are estimates.
- The game skips the line feed after a tag-only line; the editor still counts such a line as a line.
- Speakers: 3,472 of 13,018 messages (event-script `evt_msg_print` calls); messages chosen at run time by
  a variable, `evt_msg_print_party` and the 431 calls of the other message function (0x800d23c4) carry no
  speaker yet. A few NPCs keep their Japanese internal name (`乱`, `キノシチョフ`, `ダミー`).
- Growth: `global.txt` at +40 % (335 KB) boots to the file menu in Dolphin; the big area files (map heap,
  `gor_02.txt` 129 KB) were not grown in the game.
- The Ukrainian glyphs are drawn from Balsamiq Sans Bold: the game's face is Fontworks PopJoy, and no Cyrillic
  PopJoy exists on this machine (Switch TTYD and Origami King PopJoy have none) nor a Russian fan build.
- 188 text textures are listed (`texture_sources.json`, draft `ZELDA\_textures\drafts\paper_mario_gc.json`);
  which of two English pause-tab sets (`icon.tpl` or `w/us/win.tpl`) and which sign variants the US game
  draws is not confirmed.
- Not opened (2026-10-07): the system messages in `sys/main.dol` (progressive scan, disc cover, disc read
  error) are drawn with the console's ROM font, which has no Cyrillic; the disc banner `opening.bnr` is shown
  only by the console menu. Every TPL on the disc (1,263 files, 8 GX formats) reads and writes back byte-exact.

## Super Paper Mario (`plugins/super_paper_mario`, 2026-10-07)

- Not opened: the disc-error messages in `sys/main.dol` (2_build writes only `files/`) and the channel title
  in the `opening.bnr` IMET header. No speakers, glossary seed or measured window widths yet (the
  Thousand-Year Door widths are the default); no `papermarioset_EU.json` width map until the Font Editor saves one.
- No font has Ukrainian letters: `papermarioset_EU`/`_US` and the HOME Menu font have no Cyrillic,
  `papermarioset_JPN` lacks Ґ Є І Ї ґ є і ї. `translation_map.json` is the Thousand-Year Door one (Latin-1
  slots); the PAL disc's French, German, Spanish and Italian text use those slots too.

## Font editor formats (2026-10-03)

- Ukrainian glyphs drawn and shown on screen 2026-10-04 (Dolphin WW, SoH, 2Ship, Eden HWDE, Azahar for the 3DS
  fonts, Eden for Cadence of Hyrule's `LoveBug.bffnt` with a new sheet of Cyrillic; contact sheets and screenshots
  in each workspace's `reports\fonts\`): the letter shapes are rough, a hand touch-up is the owner's. Not shown in
  ares (keyboard input could not reach OoT's name-entry screen); the ROM font bytes equal the SoH/2Ship textures.
  TotK: Eden shows Ukrainian in the title menu (Rodin, already Cyrillic); the glyphs added to its other fonts are
  not yet seen on screen.
- 3DS fonts: the future text plugins (`zelda_oot3d`, `zelda_mm3d`, `zelda_albw`, `zelda_tfh`) should list them in
  `font_sources.json` (formats `qbf`, `gzf`, `bcfnt`; ALBW/TFH: `EU/RegionBoot.szs` / `Archive/EU/RegionBoot.szs`
  member `EU/Font/MessageFont.bffnt`); until then they open with File → Open. A 3DS font cannot change or drop a
  character it has; adding codes to a CMAP scan list that is not the file's last block leaves its old copy as
  dead bytes (a few hundred per save). Outlined fonts (ALBW/TFH) need the outline drawn by hand or by script:
  Render Font draws the letter only.
- HWDE widths are the executable's `f32` tables (`font_eu` / `font_eu_p`, 224 codes each), patched by
  `translation\exefs\<build id>.ips` for 1.0.0 (`0C869F41…`, what Eden runs from the base NSP) and the update
  (`815A2C19…`); shown in Eden 2026-10-04 (`HWDE_UA\reports\fonts\screen_eden_widths.png`, before:
  `screen_eden_widths_before.png`). Not run on a Switch (Atmosphere `exefs_patches`) or in Ryujinx; another game
  version needs its build id and table address in `font_sources.json`. The Cyrillic advances are ink + the Latin
  median gap (rough, like the shapes).
- The N64 slot maps are confirmed (2026-10-04): no English message, credit, code-printed text, name entry or
  SoH/2Ship text uses a cell a Ukrainian letter takes, and every glyph fits its cell
  (`plugins/zelda_oot64|zelda_mm64/translation_map.md`).
- TotK's fonts are scalable OpenType (`bfotf`): the editor saves widths and redrawn glyphs (traced as squares:
  drafts only); finished outlines are made outside (FontForge on the unscrambled OTF) or by
  `plugins/zelda_totk/font_glyphs.py`. TrueType `.bfttf` takes drawn glyphs the same way (simple glyphs in `glyf`; composite glyphs that use an edited glyph change with it).
- Animal Crossing: New Horizons stopped at start in Eden (crash 3-4 s after the mod loaded) when `Font/ScalableFont.sarc.zs` grew; with text and texture edits only it ran. The font rebuild now keeps the archive's size for a glyph edit (test), a boxed 'e' in the dialogue font was seen in Eden, and the workspace's `2_build` stops when that archive grew. Adding glyphs to these fonts would need the game's buffer size (not known).
- BFFNT (Switch): new characters get a CMAP block and new sheets a texture layer (`min_sheets`); the kerning table
  (KRNG) is kept as it is, and a removed character outside the changed code range still resolves.
- HWDE: the `../romfs/...` candidate assumes the workspace layout `source/` next to `romfs/` and a translation
  folder named `romfs`.
- Opening a font and listing archive members still reads the archive on the UI thread (small files);
  the old BFN paths (`load_bfn`, saving a BFN) are synchronous as before.
- Next formats: Tingle Tuner (GBA), Wii U BFFNT (big endian, GX2 tiling). Cadence of Hyrule's BFFNT already
  opens; the 3DS fonts are done.

## Tri Force Heroes plugin (`plugins/zelda_tfh`, 2026-10-07)

- No speakers or scenes: the file names the NPC (`NpcKing`), the MSBF flows (`Common/Message/FlowChart`) are not
  decoded.
- Layout texts (`Layout*`) have no width limit: the message project's styles name layout panes, not messages.
- Boss title cards (`Telop.ptcl`) and the title logo (`PictureStory_EU.bch`) are listed by fixed offsets (format
  `raw`); a game update that moves them needs new offsets (the real-data test reads them).
- Not opened: the Download Play child (not in the workspace), code.bin (only debug and network strings), the other
  BCH textures (models, the storybook pages without text).
- Azahar takes the foreground when it starts, also when started through WMI.

## A Link Between Worlds plugin (`plugins/zelda_albw`, 2026-10-07)

- No speakers or scenes yet: labels name the NPC (`lgt_NpcSahasrahla_Field1B_00`) and the MSBF flows give
  conversations (`reports/flow_refs.tsv` in the workspace); not used.
- Dialogue width (344 px) is the widest retail English line, not a measured box. 96 layout texts have no style in
  the message project and get no width limit.
- No reference languages: the game's French, German, Italian, Spanish and the Russian build (`RU
omfs`) could be
  matched by archive, file and label.
- Not opened: the Home Menu title (`exefs/icon.bin`, a LayeredFS mod cannot replace it), the e-manual
  (`EU/Manual`), code.bin (only debug strings). BCH model textures and CTPK are language-neutral (the same bytes in
  all five languages), so they hold no text to translate.
- Azahar takes the foreground when it starts; the proof run needs Vulkan for PrintWindow.

## Ocarina of Time 3D plugin (`plugins/zelda_oot3d`, 2026-10-07)

- No speakers or scenes yet: the message ids equal N64 Ocarina of Time, so `plugins/zelda_oot64/context.json`
  could give speakers for about 2,000 of the 2,510 messages.
- Box width (285 px) is the widest retail English line, not a measured box; `{mq}…{mq-else}…` lines count both
  branches. Meanings of `{xpos}`, `{record}`, `{credits}`, `{plural:N}` and box types 6-12 are guesses.
- Not opened: the HOME menu title and banner (`exefs/icon.bin`, `banner.bin`; a LayeredFS mod cannot replace
  them), the re-made hint video `misc/hint/movie/hint183.moflex` (video), the name-entry keyboard textures of the
  German, French, Spanish and Italian menus (shared keyboards; only needed when the console runs in those languages).
- Azahar takes the foreground when it starts even with `SW_SHOWMINNOACTIVE`; the proof run needs Vulkan
  (PrintWindow gives black frames with OpenGL).

## Majora's Mask 3D plugin (`plugins/zelda_mm3d`, 2026-10-07)

- No speakers or scenes yet: 4,472 of the 6,152 message ids equal N64 Majora's Mask, so `plugins/zelda_mm64/context.json`
  could give speakers for most of them; the 3DS-only ids need scene or actor analysis.
- Box width (280 px) is the widest retail English line, not a measured box. Meanings of `{chest-flags}`, `{owl-warp}`,
  `{lottery-code:N}`, `{layout}`, `{ordinal}`, `{event:N}`, the 3DS button numbers of `{btn:N}` and bit 15 of
  `{delay}` are guesses; codes 0x1A, 0x1F and 0x30 never occur and are refused (argument size unknown).
- The retail font `ltn16.gzf` has no Ґ Є І Ї ґ є і ї; the draft `translation\romfs\message\ltn16.gzf` has them (476
  glyphs, not polished).
- Not opened: the HOME menu title and banner (`exefs/icon.bin`, `banner.bin`; a LayeredFS mod cannot replace them).
  Checked and left out as they hold no text: the Sheikah Stone hint videos (`hint/movie/*.moflex`) and slides
  (`hint/slide/*.jslide`, stereo screenshots), the language-neutral layouts (story intro, ocarina, ending images), the
  debug `ascii_8x16.ctxb`; the French, German, Spanish and Italian layouts and title cards (other console languages).

## Castlevania GBA plugin (`plugins/castlevania_gba`, 2026-10-08)

- Text pictures show in grey (palette indices): the palettes are set per screen by the game and are not read yet.
- The text pictures listed are the English ones the Russian fan translation also changed, plus the AoS staff roll
  and the HoD title logo; other sprites with text may exist. The AoS ROM's French and German pictures are left out.
- HoD: the second set of narrow letters (`8566`-`858B`) is not used by the text and shows as `[xHHHH]`; the
  width table of the narrow letters is not edited (the Font Editor shows those widths only).
- Control codes are named from how the English text uses them (`[fx:XX]` meaning unknown).

## Castlevania DS plugin (`plugins/castlevania_ds`, 2026-10-09)

- Order of Ecclesia keeps its French text (overlay 1) as it is; the Ukrainian letters take accented-letter cells,
  so a redrawn letter also changes the French text. The `_e` and `_u` picture sets of OoE are both listed (the US
  game was seen using the `_e` title logo).
- Pictures: colours come from DSVEdit's palettes (one bank per sheet; background sheets whose tiles use several
  banks show some tiles in the wrong colours). Pictures DSVEdit keeps in overlay RAM (DoS/PoR info screen, HUD,
  map backgrounds) are not listed; the 3D model textures (`.nsbtx`) are not opened.
- Dawn of Sorrow: the free-space overlay holds 48 KB; if a translation moves more than that out of the old string
  area, the build stops with a message.
- The fonts advance by a fixed step (8 px); the width check uses that step.
- Done (2026-10-21, owner decision: the release ROM is final): the translation is the UA ROM text. A build of each game equals its release ROM in every string and every NitroFS file (checked after the build), except the 9 capital Ь strings below. The UA CSV project is the reference column "UA CSV"; 46 (DoS), 107 (PoR) and 78 (OoE) strings differ from the release and stay as reference only.
- Done (2026-10-21, owner decision: fix it): 9 strings get the capital Ь (code 40) that the UA CSV reference has and the release lacks (DoS 0x3EA, 0x423; PoR 0x41D, 0x6D8, 0x712; OoE 0x226, 0x46E, 0x6A3, 0x6BB). They are the only string differences from the release ROM, besides the UA CSV reference differences above. The translation fonts draw Ь in cell 40, derived from each font's Б; the earlier backtick is kept as `.bak_capsoft_20261021`. Release fonts stay as they are.
- Open: the release fonts draw the English signs `^` (code 3E), `` ` `` (code 40) and `´` (code 68) in cells 3E, 40 and 68. The Ukrainian letters Ґ and ґ have no glyph of their own yet (Ь is drawn in the translation fonts since 2026-10-21); no text uses cells 3E and 68. The owner draws them in the Font Editor when a translation needs them. The earlier placeholder fonts are kept as `.bak` files next to the translation fonts of each workspace.
- Open: the layout gives Latin letters the codes of Cyrillic look-alikes (byte 0x21 is `А` and `A`). Typing a Latin `n` in a Ukrainian translation shows `п`.
- Open: on-screen proof. DeSmuME 0.9.13 (private copy, hidden desktop, Quick Screenshot) shows Portrait of Ruin's Ukrainian save-warning box. Dawn of Sorrow shows its title and intro; Order of Ecclesia shows its language screen (touch works). No Ukrainian dialogue of DoS or OoE is captured yet. Keyboard input does not reach a DS emulator this way (DirectInput), and the Lua dashboard's Run does not start the script on this build. Font check: `reports\proof\*_ua_font_glyphs.png`.
- Open: the Font Editor shows the English font only; the translation's UA fonts (`translation\<game>\font\`) are not editable in the app yet.

## Final Fantasy XII: Revenant Wings plugin (`plugins/ff12rw`, 2026-10-09)

- Seen in NO$GBA (hidden desktop, keys posted to every emulator window): striped title and company logos, and
  the first event line made 40 characters longer with a filled `e`. The opening scroll edit, the menus and the
  airship talks are proven by machine only (`tools\proof_edits.py`: plugin save, build, read back from the ROM).
- A longer mission objective (`Stage.dpk`) moves the stage member's later sections and fixes their offsets;
  nothing else in those members is known to point into them. Event and airship talk records keep their unknown
  fields (box size?) as they are.
- The fonts are Windows-1252 and have no Cyrillic: Ukrainian letters need codes the English text does not use
  (each font has 117+ such codes, `spare` 72 empty cells for new ones); the mapping is not made yet.
- Sprite sheets show in storage order; colours come from the NCLR of the same name (a guess where an archive
  has several). The 3D model textures (`.nsbmd`) and the videos (`.vx`) are not opened.

## Final Fantasy Tactics A2 plugin (`plugins/ffta2`, 2026-10-09)

- Seen in NO$GBA: striped title logo and the first line of the opening made longer with a filled `e`; the
  menu packs grew and moved to the end of `pc.bin` (the game reads them there).
- Not found: the file with the title menu words (New Game, Load, Continue, Trade, Language, Difficulty); 421
  effect files (`EFX0010`) are in `pc.bin` and only three have known names; the battle title pictures
  (`battle/bt_title/us/*.ebn` / `.obn`) are in a format not read yet.
- A glyph added to the font gets a text code from 0xA9 to 0xBF; whether the game draws codes beyond its 168
  glyphs is not tested. The name-entry keyboard (table 20) holds all accented letters.

## The World Ends with You plugin (`plugins/twewy`, 2026-10-07)

- Seen in NO$GBA (hidden desktop) only up to the title screen: input posted to the emulator window does not
  reach the game, so the text (`UA TEST`) and font (filled `e`) edits are proven by machine only
  (`tools\proof_edits.py` of the workspace: plugin save, build, read back from the ROM).
- Sprites (most text pictures) show as a plain tile sheet in storage order, and a pack's palette is guessed
  (first plain member of whole banks); the cell tables that place the tiles are not read yet.
- Not opened: `Static/Font_Funakosi.bin` and `UsrLib/FontData.bin` (Shift-JIS system/debug fonts with their
  own glyph coding, not used by the message text), `Apl_Suy/staff_font.bin` (credits table), `Apl_Mot/*.nsbtx`
  (3D textures, no text seen). No font has Cyrillic letters.
- Control codes `FFB6`-`FFBE` (colours) and `FFD0`-`FFD2` (values the game fills in) are named from how the
  English text uses them.

## Four Swords Anniversary Edition plugin (`plugins/zelda_fsae`, 2026-10-04)

- Not seen in a game: no DSi emulator on the PC (melonDS + DSi BIOS/firmware/NAND needed; no$gba has no BIOS) and
  no console run yet. Proven by machine only: the workspace's `tools\proof_edits.py` saves a text, manual, texture
  and font edit through the plugin, builds the SRL and CIA and reads the edits back (hashes valid).
- Picture widths (`[icon:N]`, `[button:N]`) are guessed 12 px; the code meanings (`[next:N]`, `[event:N]`,
  `[player:N]`, colours) are read from the English text, not from the game code.
- (2026-10-07) Text picture colours: proven from the game files for the subtask sheets #0-#2 (sprite cells +
  NCLR), the title logo and copyright line (BG maps + palette) and CHOOSE A STAGE; the engine sprites (area
  plates, GAME OVER letters, PLEASE WAIT, player marks, Back, script lettering) and subtask #3/#4 take a bank
  chosen by eye from the palette their screen loads: check them in an emulator (`plugins/zelda_fsae/palettes.py`).
- GAME OVER (block `game_over`, `main.arm9`): the English letter table has 16 entries (7 used) and the letter
  sheet 128 tiles (the eighth 32x32 cell empty, narrow letters as 16x32 / 8x32 free more); the sheet cannot grow
  (the next graphics follow it in VRAM). Ukrainian letter sprites are still to be drawn by a person. The
  name-entry keyboard (`main.arm9` 0xDAC1C) is Latin and not opened (no decision yet).
- The manual is drawn with the console's shared font (`nand:/<sharedFont>`), not a game font: whether it has
  Cyrillic is unknown; manual line widths of new lines are estimated (the font is not on disk).
- `eu.kmsg` may have a size limit in the game (the Russian build shares texts to stay under the original size);
  `2_build` warns when the Ukrainian file is larger than the Russian one.

## Cadence of Hyrule plugin (`plugins/zelda_coh`, 2026-10-04)

- Owner decision: the Ukrainian glyphs of `LoveBug.bffnt` (the menu and text font, no Cyrillic; the second
  sheet is free for them) and the four missing letters Є є Ґ ґ of `ZeldaGlyph`/`ZeldaGlyphSmall` must be drawn
  in the Font Editor. Which screens use ZeldaGlyph and the Asian fonts in English mode was not mapped.
- Text in images: the five pictures with English text (title logo, four pause-menu tab names) open in Tools →
  Textures from `textures_bin/texture_pack.bin` (all 8,700 game and DLC textures are BNTX RGBA8; the boss packs and
  DLC packs hold no text). They still have to be redrawn by a person. `bosses/Vaalni_Splash_Anim` (the word
  "Octavo") is not referenced by the game's executable and is left out. The mp4 videos (intro, victory) are not
  opened. A reverted texture leaves the pack recompressed (same content, other zlib bytes).
- Speakers come from string keys; 20 keys (`mellan`, `gerudo_leader`, `zora_leader`...) stay `npc:<key>` until
  someone names them. Dialogue box limits (lines per page, wrap width) are not known; only short labels get a
  width limit (1.3x / 1.6x the English).
- `credits.xml` opens as the "Credits roll" block (lines with `textKey` take their text from `localization.xml`
  and are not shown). Whether names should be transliterated is the translator's choice.

## Skyward Sword plugin (`plugins/zelda_sshd`, HD and Wii, 2026-10-04)

- Owner decision: the Ukrainian glyphs are machine drafts (HD `special_00` from the official Russian font; every
  Wii font scaled from the HD ones, Wii `normal_02` turned into plain fill; Є mirrored from Э, Ґ an upturn on Г)
  — polish them in the Font Editor; the widths and baselines are already set from the fonts' Latin letters.
- Eleven control tags keep neutral names (`{ctl7}` `{ctl10}`…`{ctl19}`): their effect was not identified from the
  text; they round-trip byte for byte.
- Speakers: 49 % of talk/Fi-window lines; the town files (`100-Town`, `115-Town2`, `118-Town3`…) have many NPCs and
  no speaker data (the flow an NPC starts is chosen in the executable, not in `room.bzs`).
- Line limits: HD windows 0, 27, 29, 31 (options, quest log, system) have English lines the HD wraps itself — no limit
  is set there; lines after `{textSize:-1/-2}` are measured at normal size (they may hold more).
- The fonts `normal_01`/`special_01` the layouts name are mapped by the executable to the `_00` files (seen working on
  the title screen); not traced in the code.

## SkyRecomp target (`plugins/zelda_sshd`, build `skyrecomp`, 2026-10-18)

- Proof on a private build of the SkyRecomp port (v1.0.0 base, not published, no game files in git): a same-length
  edit of one intro line shows in the game; a line 6 characters longer fits the dialogue box; a line 40 characters
  longer wraps in the middle of a word and runs past the box. A Cyrillic word shows with the owner's draft
  `normal_00.brfnt` in the translation folder; with the English font the Cyrillic letters are spaced wrongly
  (the width table does not cover them). The owner draws the glyphs and sets the widths.
- The title screen was not reached: the intro runs for several minutes before the title. The proof used the intro line.
- The target reads the raw `romfs` folder next to `source`; the sshd plugin has no unpack step in the Project Manager.
- The main build id is checked when `exefs\main` exists in that game folder; the owner's workspace has no `exefs`,
  so SkyRecomp checks the id at its own start.
- The port's start-screen build lifts `sdk` at `0x7004000000` (`runtime/gamebuild.c`), but the loader places `sdk` at
  `SDK_BASE` `0x7030000000` (`runtime/rt.h`). A library built that way fails at start with a missing guest function.
  The private proof build lifts `sdk` at `0x7030000000`. The port's `GEN_SRC` also skips `subsdk0` and `subsdk1`, and its
  game-library link line exceeds the command-line limit for a full game. These are port findings, not Picoripi code.

## Review-queue test gaps (agent work; `docs/REVIEW_QUEUE.md` keeps only owner items)

- Real-window tests for single-string translation, variation and the legacy build (the attempt hung on
  teardown); the same for global hotkeys (Alt+Shift+…).
- WP5: a test that reads `settings/effective.json`; selecting a generated plugin (`tools/new_plugin.py`) in the
  real window (5.4).
- `run.bat` itself and `test_all.ps1` (WP7); `tasks.py run` is covered by `test_rq_wp078_app_start.py`.

## Found by the review tests (2026-10-03, not fixed)

- Watch: `tests/test_review/test_rq_wp2_4_run.py::test_a_single_string_request_shows_the_translation_memory_and_a_variation_request_does_not`
  crashed its xdist worker once under `-n 8` (2026-10-03); passed alone and in four parallel reruns.
- `zelda_mc` and `zelda_ww` ship a `glossary.md` that nothing reads.
- ChatMock on loopback is taken for the `web2api` profile (sends `think`, 180 s timeout); there is no UI for
  the profile.
- A settings file saved from the Ukrainian interface may hold `"provider": "вимкнено"` (the provider ids went
  through `tr()` until 2026-10-03); it loads as an unknown provider.

## Age of Calamity plugin (`plugins/zelda_aoc`, 2026-10-04)

- Font work for the owner: the G1N Latin font (`font/latin.g1n`, sizes 0-6) has no Cyrillic; the glyphs have
  to be drawn (Font Editor adds them). `fonts/aoc_latin.json` holds estimated Cyrillic widths until then.
- Speaker ids not tied to a name show as `chara_NNN` (1 mission voice, 14-17 Great Fairies, 20/21, 48+);
  cutscene subtitles carry no speaker. The id -> actor table was not found.
- Which English table (EN or EN2 of the battle dialogue) and which of the six Latin font ids a console
  language uses is unknown; the build writes both tables and all six fonts.
- Line limits are the widest English line per table; the real box widths are not measured.
- Not covered: movies (`movie/*.webm`). The executable has no player text (checked 2026-10-07: only
  zlib/shader debug strings). Text pictures (33 G1T, BC1/BC3, linear) open and build since 2026-10-07; an
  edited picture was not yet seen in the game (the title logo needs a save past the first battle).
- Watch: `tests/test_ui/test_font_editor_formats.py::test_font_jobs_run_in_a_worker_thread_one_after_another`
  crashed its xdist worker (access violation) every time it ran first in a worker while that module had a
  fourth test; the G1N editor test therefore lives in `test_font_editor_g1n.py`. Cause not found.

## Hyrule Warriors DE plugin (`plugins/zelda_hwde`, 2026-10-03)

- Ran in Eden 2026-10-04 (text, redrawn `font_eu*.g1t` and the patched width tables show Ukrainian without
  overlaps); not on a Switch.
- Voice-line speakers for character ids 18-99 are `chara_NNN` (the names table disagrees there); event and
  movie scene ids are not tied to story chapters. The executable has no game text (only debug and shader
  strings, checked 2026-10-07).
- 2026-10-07: Ч з й с moved to the slots 0xDA 0xFA 0xFB 0xFD (× ç é ñ are used by the English text and the
  language list). The workspace's draft fonts were migrated the same day (cells copied block for block, the
  game's × ç é ñ put back).
- Mirroring into the English-EU section (British English consoles) is kept on purpose (decided 2026-10-07); it
  also fills cells that are empty there (e.g. the language list).

## Carried over from the 2026 H1 audit (`docs/history/AUDIT-2026-H1.md`)

- UI command "Create plugin from template" (copy `plugins/default_plugin`, rename, open the prompt file).
  WP5.4 delivers the generator (`tools/new_plugin.py`); the menu entry is still unplanned.

## Found during WP8 (the proxy, gemini-web2api)

- **Nothing in proxy 1.4.0 has met Google.** Tests stub Gemini. Unverified against the real service: the
  `f.req` body with raw UTF-8 instead of escaped text (it is what a browser sends, but it was not tried),
  temporary chats as the default, the 170 s deadline and the gate under real load.
- **`/api/proxy/status` returns the Webshare keys in clear text** (`key` next to `masked`). It is behind the
  API key now; the dashboard only needs the masked form.
- **`README_CN.md` of the proxy is not updated** for 1.4.0.
- **Monolith behaviour that was not ported (8.1):** an unknown model name was a `400` (the package falls back
  to the default model and logs it); the answer was the LAST non-empty text of the reply (the package takes
  the LONGEST). The package's behaviour is what the Docker image always ran.
- **`/v1/responses` still reports `status: "completed"`** for an answer cut at the output ceiling; only
  `/v1/chat/completions` and the Google endpoints tell (`finish_reason: length` / `MAX_TOKENS`).
- **The client-disconnect check runs between attempts**, not during one: an attempt already waiting on Gemini
  (up to `request_timeout_sec`, or what is left of the deadline) finishes before the request is dropped.
- **Three anonymous POSTs went to `gemini.google.com/u/0/app` during WP8**: the old `test_rotation.py` had a
  redirect check that used the real host, and it ran in the baseline runs before the suite was isolated.

- **WP8 is NOT in the proxy's working directory.** That directory had 16 modified, uncommitted files (the
  v1.3.1-1.3.3 work) and the proxy is a live service, so nothing there was touched. WP8 lives on the branch
  `audit/wp8`, checked out as a separate git worktree in gemini-web2api-wp8. Its first commit is a
  snapshot of the uncommitted work (so that WP8 commits can be told apart); the rest are the WP8 tasks.
  Nothing is pushed. To use it: commit your own work on `main`, then `git merge audit/wp8` (the snapshot commit
  holds the same content, so the merge is clean) and delete the worktree with
  `git worktree remove ../gemini-web2api-wp8`. To discard it: remove the worktree and `git branch -D audit/wp8`.
- **A token-like string sits in the uncommitted `gemini_web2api/dashboard.html` of the proxy**: the placeholder
  of the "Proxy API Key(s)" field is a 40-character lowercase string that looks like a real Webshare token,
  not like a dummy. It was replaced with a dummy in the snapshot commit. Check it before that file is committed
  or pushed from `main`; if it is a real token, rotate it.
- **`run.bat` pulls from `upstream main` on every start.** The files WP8 rewrote are all listed in
  `.gitattributes` as `merge=ours`, so upstream changes to them are never merged in — including upstream fixes
  to `gemini_web2api.py`, which is now a shim.

## Found during WP4

- **"Fixed output" is a property of the glossary section, not of an entry (4.4).** The plan spoke of
  `fixed_output: true`; there is no such field. An entry is fixed when its section is listed in
  `fixed_output_sections` (default `UI`). A per-entry switch would need a model field, its serialisation and a
  checkbox in the glossary editor.
- **Nothing in the application puts a term into the `UI` section by itself (4.4).** The user types the section
  name in the glossary editor; the glossary build does not classify interface words into it.
- **Fixed outputs are filled even on Ctrl+click "translate anew" (4.4)** — the glossary is the decision. They
  are not written to the saved translations.
- **WP4 was verified by tests only.** No request was sent to a live model: duplicate folding, the run memory
  section, conversation packing and the new rule sentences have not been seen by a model yet.

- **A message reached by several flow entries is packed with the first one (4.3).** Shared greeting or farewell
  lines therefore travel with the lowest-numbered conversation that uses them; the others get them only as
  `dialogue_flow` context. Entries are deliberately not merged through shared messages (that produced
  hundred-line "conversations").
- **Packing reorders strings inside a scene (4.3):** the members of a conversation are gathered at its first
  member. Rows are applied by id, so nothing depends on the order, but the request no longer lists a block's
  strings strictly by index.
- **How many conversations in Twilight Princess are longer than 12 lines — and are therefore still cut — is measured
  (2026-10-17, the owner's GameCube project on a copy):** 15,622 strings in 1,165 conversation groups; 81 groups have
  more than 12 strings (1,776 strings in all); the largest has 77. A group over 12 is cut into runs of 12
  (`handlers/translation/worker/run_mixin.py::pack_groups`). **Stays as it is:** a larger request size is a cost and
  quality choice for the AI requests, and the owner decides it.

- **Fixed 2026-10-17 (D41): a restore from the translation memory respects who speaks (4.2).** A memory row stores
  speaker, addressee and fold key; a repeated text restores only under the same context, a series row only under the same
  speaker and addressee. The Cached Translation window has a check box per line: an unchecked line is translated anew.
  Rows saved before D41 are not offered for a repeated text until the line is saved again.
- **Translations saved through `save_all_saved_translations` do not reach the memory (4.2)** — import of saved
  translations and the delete actions write the positions file directly. The memory is rebuilt from scratch
  only when its file is missing; an "update memory" pass after an import is not there.
- **Deleting a saved translation leaves its memory row (4.2).**

- **How much duplicate folding saves on the real project is not measured (4.1).** The audit estimated 10–30 %
  exact duplicates; the count depends on speakers and windows (a fold needs them equal). Measure on a copy:
  log line `BatchTranslator: N duplicate strings will take the translation of M others` at the start of a run.
- **The fold key costs a speaker lookup per repeated string (4.1; D41 adds one per saved repeated string, on the interface thread)**, on the interface thread before the run
  starts. Only texts that occur more than once are looked up; if a project-wide run starts noticeably slower,
  cache the speaker pool for the fold (`BlockListUpdater._speaker_pool_cache` already has it).
- **A translation in progress saved before 4.1 resumes without folding (4.1)** — its chunk numbers belong to
  the unfolded plan. Nothing to do; noted so that nobody "fixes" the resume path to fold again.
- **The prompt preview shows the first folded chunk (4.1)**: with the prompt editor on, the JSON lists the
  strings that are really sent, not the duplicates.

## Found during WP6

- **Five places still use a plain `QThread` with a worker object moved into it** (`handlers/ai_chat_handler.py`,
  `handlers/translation/ai_lifecycle_manager.py`, `glossary_builder_handler.py`, two in
  `ui/script_markup/mixins/hierarchy_ai_mixin.py`). Their threads are held by an attribute and stopped through
  `safe_shutdown_thread`, so the "destroyed while running" race of `WorkerThread` does not apply as long as
  nobody sets the attribute to `None` from a result slot; `ai_lifecycle_manager.py:158` does set `self.worker`
  (the object, not the thread). Worth one look.
- **One full run crashed a pytest worker once (2026-10-02)** in `test_search_worker_global_success`, right after
  the conftest heap walk was removed. Cause found and fixed (`WorkerThread`); if a "worker crashed" line shows
  up again, it is a new case, not noise — the test that was running names the thread.

- **Results that were computed and never used (6.5, found by F841).** Removed as dead code, not wired in — each
  may be a feature that was meant to work:
  `core/translation/script_speaker_finder.py` computed whether the previous script line matches the previous
  game string and the word-count difference, and used neither when choosing the speaker;
  `components/editor/paint_event_logic.py` and `handlers/text_operation/edit_mixin.py` computed a
  `max_allowed_width` (the per-string custom width) that nothing read;
  `components/list_item_delegate/paint_mixin.py` fetched the block's colour markers and did not paint them;
  `plugins/common/text_fixer.py` and `problem_rules/registry.py` tracked "changed" flags and returned a
  comparison of the texts instead.
- **`AIWorker` has a dead branch no more (6.5):** the one-request path had a
  `glossary_occurrence_batch_update` case that the chunked path above always handled first; removed.
- **A sequential block translation cancelled during a request ends without `translation_cancelled` (6.5).**
  `_run_chunks_sequential` breaks out of the loop and only `finished` is emitted. Kept as it was; check whether
  the status window relies on it.
- **S110/S112 are gating, not a warning step (6.5).** The plan asked for a warning; with zero findings left in
  product code the rule is in `select`, so `ruff check .` (and `tests/test_static_analysis.py`) fails on a new
  silent broad `except`. Tests, `scripts/` and `tools/i18n-translate/` are exempt.

- **Two more test switches remain in product code (6.4):** `_is_test_mode` on the parent window (17 mentions:
  search and spellcheck dialogs, tag aliases, preview cache, block list, report dialog) and `mw.is_testing`
  (close handler, issue scan, Companion on close). Both are attributes somebody sets, not detection, but they
  duplicate `utils.app_mode.headless`; fold them into it.
- **`headless` is one switch for two things (6.4):** "run background work inline" and "show nothing modal".
  A test of a threaded path switches it off for itself. Split it only if a caller needs one without the other.
- **Mock tolerance in product code (6.4):** `ui/updaters/preview_renderer.py` and
  `handlers/text_operation/preview_mixin.py` wrap `QTextCursor(...)` in `try/except TypeError` and probe with
  `hasattr(cursor, 'beginEditBlock')` only because tests hand them mocks.
- **The compatibility modules still re-export names nobody imports from them** (`Path`, `QMessageBox`, ... in
  `handlers/project_action_handler.py`, `core/project_manager.py` and ten more). Tests patch class attributes
  through some of those paths (`...project_action_handler.QFileDialog.getOpenFileName`). Remove with the shims
  themselves once callers import from the real packages.
- Done (2026-10-17): **`plugins/zelda_bmg/window_frame_loader.py::_KNOWN_DUMP` is gone.** The Layout folder is found from
  the project's `source_path` (absolute, or relative to the project folder) and then from its blocks. A project made
  before has the game folder there, so it needs no setting. Test: `tests/test_plugins/test_zelda_bmg_layout_root.py`.

- **`sync_push_on_close` still syncs on the calling thread when there is no window (6.3)** — headless callers
  and `mw.is_testing` (a test switch in product code; 6.4 removes the `pytest` checks, this attribute stays
  until the close path gets an injected "show dialog" decision).
- **Project close calls `sync_push_on_close` too** (`handlers/project_action/lifecycle_mixin.py`): the sync
  window there is titled "Closing Picoripi" although only the project closes.

- **A parked thread still finishes its network request (6.2).** `requests` cannot be interrupted from another
  thread, so a skipped Companion sync runs until the client's timeout (15 s, 6 s on close) and the process waits
  up to 8 s for it at exit (`utils.thread_utils.wait_for_parked_threads`). Closing the `requests.Session` from
  `cancel()` (as `AIWorker` does since 1.8) would end it at once.
- **`safe_shutdown_thread` has no `allow_terminate` any more (6.2).** No product code used it. The plan kept the
  flag; it is gone because a terminated thread leaves locks held and files half-written.
- **Seven MemPalace workers were renamed too (6.2)**, beyond the four the plan lists: every `QThread` subclass
  that declared its own `finished`. Their `worker.finished.connect(worker.deleteLater)` lines now mean what they
  say (Qt's signal, after the thread ended) instead of deleting a thread that was still inside `run()`.
- **`AliasUpdateWorker` and `SaveWorker` have no caller that cancels them (6.2).** The alias worker checks for
  interruption between blocks; a save is deliberately not cancellable. Nothing asks either to stop on exit.

- **Not atomic on purpose (6.1):** creating a new empty file (`translation_map.json` as `{}`, a new project
  glossary as `[]`), `.bak` copies, the log file, the downloaded dictionary, command-line tools
  (`plugins/zelda_bmg/bmg_tool.py`, `stage_data.py`), MemPalace helper outputs. None overwrites a user's work.
- **Tests bypass `mock_open` now.** `utils.atomic_io` does not go through `builtins.open`, so a test that only
  mocks `open` and passes a path outside `tmp_path` writes a real file. A traced full run (2026-10-02) found
  none left; new tests should save into `tmp_path` or patch `atomic_write_*` in the module under test.

## Found during WP5

- **`ui/main_window/bfn_actions.py` still imports the BMG parser** (`from bmg_tool import BMGFile, BMGMessage`,
  through the root shim) for the "Import / Export BMG JSON" actions and calls `msg_to_editor_text`. These are
  Twilight Princess actions living in the main window; they belong in the plugin's `get_plugin_actions()`.
  Open (2026-10-17, why it stays): the two actions are fixed items (`ui/builders/menu_builder.py` 508–528, wired in
  `ui/main_window/main_window_event_handler.py` 112–115 and 413–414, enabled per project in
  `handlers/project_action/handler.py` `_set_project_actions_enabled`). Plugin actions have no enable state per project,
  so moving them needs a rule for the "no project open" case first. Owner decision: show the message, or disable.
- **`get_preview_window_style` and `get_message_attributes` are still looked for with `hasattr`** in four host
  places instead of being base-class hooks.
- **File dialogs of the project wizard and the settings path picker still list fixed extensions**
  (`components/project_dialogs.py:240,260,594,617`, `ui/settings/path_picker_mixin.py:73`,
  `handlers/list_selection/physical_selection_mixin.py:384`). A plugin's own format is reachable through
  "All Files"; the single-file open/save dialogs already use `core.formats.dialog_filter`.
- **Test leftovers under a private temp folder** (`.extracted/translation/bmgres.arc/zel_unit.bmg`, …): written by
  `tests/test_core/test_data_state_processor_native_packing.py` before WP5.5 (it mocked `Path` but not the
  file writer). The tests no longer write there; the folder can be deleted.
- **Watch: `tests/test_ui/test_bfn_preview_widget.py::test_preview_initial_scale_with_background_fits_viewport_proportionally`**
  failed once under `-n 8` (scale 0.596 vs 0.510) and passed on three reruns alone and in the next full run.
- **`review_enabled`, `review_model` and `max_reference_languages` have no settings-dialog control** (translation
  config keys). The review pass is on by default; a checkbox in the AI Translation settings tab would let it be
  switched off without editing the config.
- **Three scripts in `scratch/` import `plugins.zelda_bmg.text_fixer`** — the reason that module and
  `zelda_bmg/problem_analyzer.py` were kept as named subclasses in WP5.2.

## Found during WP3

- **WP3 exit is not ticked**: no real glossary build was run on a live model (it spends account quota and
  changes the working glossary). The numbers in `walkthrough.md` / `docs/audit/2026-10-01/wp3_glossary_numbers.json`
  are measured on a copy of `translation_prompts/glossary.json` without AI calls. To close: run Prepare
  Glossary with "Reconcile related terms afterwards" on a sample project and record requests, tokens,
  collision groups and diverging families before/after.
- **18 canonical duplicate groups are still in `translation_prompts/glossary.json`** (waiting for a decision,
  see `docs/REVIEW_QUEUE.md`); `KNOWN_CANONICAL_GROUPS` in `tests/test_core/test_glossary_consistency.py`
  goes to 0 after the merge.
- **Deletion records (`deleted_at`) are never pruned** from the glossary file. Drop those older than a few
  months once every device has synced, if the list ever grows.
- **Reconcile does not remember "keep separate" answers**: a pair of spellings the model left apart is asked
  about again on every run. Store the verdict on the entries if the pass is used regularly.
- **Reconcile compares a family only within itself** (`Zora Guard` is in the guards family and is not compared
  with `Zora`). Add the head entries of a member's other words as read-only context if drift shows up there.
## Found during WP0

- **WP0 exit is not ticked**: the suite is green on Windows only; the Linux run has not been done.
- **The intermittent test hang (one `F`, then idle workers) is explained and fixed** (2026-10-02, WP5.8):
  `tests/test_core/test_i18n.py::test_missing_string_stays_english` switched the interface language to
  Ukrainian and left it; later tests on that xdist worker failed on English strings and
  `test_AIStatusDialog_cancel_no_keeps_running` waited on a real message box for ever. `tests/conftest.py`
  now resets the language around every test (`english_interface`). Delete this line after a few clean weeks.
- **JSON fence strippers not yet on `utils.json_extract`** (WP1.3 replaced the three the plan named):
  `core/mempalace/chapter_ai_analyzer.py:102`, `normalized_character_profiler.py:220`,
  `timeline_ai_analyzer.py:176`, `weaver_worker.py:15`, `core/script_markup/hierarchy_ai.py:187`,
  `handlers/translation/translation_ui_handler.py:164`, `handlers/translation/glossary_builder_handler.py:46`.
- **Cancel text in the status dialog is now conservative for translation.** "The current request will stop
  after the active network step" is still true for the glossary pipeline and MemPalace, which share the
  dialog; translation requests stop at once since WP1.8. Give those callers the same cancel hook
  (`provider.enable_retries`/`run_cancellable`), then reword the string (EN + `locales/uk.json`).
- **Streaming and Ollama requests are not retried.** They share timeouts, error classification and the
  breaker with the rest, but `TransportPolicy.run` wraps only non-stream requests — a stream cannot be
  replayed half-way. Retrying the connection phase alone is possible if chat needs it.
- **Provider profile has no settings-dialog control and no `/v1/models` probe** (WP1.5): the host rule plus
  the `"profile"` settings key cover it. Add a combo in `ui/settings/ai_mixin.py` if users need it.
- **A test file depends on this machine's data.** `tests/test_handlers/test_ai_prompt_composer.py` builds
  the composer on a bare `MagicMock` main window; the story-context code then finds and parses the real
  script at zelda_tp_script.txt and queries MemPalace (the file takes
  ~20 s and its "Story Context" sections come from that script). Stub `composer.story_context` in the fixture.
- **Leftovers of the removed translation-session path.** `AIWorker.run` still has `session_info` /
  `session_state` branches that can no longer be reached for translation tasks, the composers still accept
  `session_state`, `_prepare_glossary_for_prompt` is a pass-through stub and `_record_session_exchange` is a
  no-op for them. Remove when `run()` is split (WP6.5).
- **Runtime-name replacement still runs over the whole user message** (WP2.5 left it): besides the item
  text it also turns `{PLAYER}`-style escapes into names in neighbour rows and reference lines, which is
  useful. Applying it per section instead of to the final string would be the tidy version.
- **`max_reference_languages` has no settings-dialog control** (translation config key; default every language, 0 none).
- **Holding folder to delete**: Picoripi_local_cleanup_2026-10-01 (562 MB: `gemini/`, `.grok/`,
  `.tmp_audit/`, 35 `graphify-out` snapshots, `stderr_output.log`, `image.png`, `settings.json.migrated`).
  Task 0.9 moved these out of the workspace instead of deleting them.
- Root `CHANGELOG.md` is ~38 KB after archiving: the last 14 days hold 17 verbose release entries. New
  entries are one line each; consider cutting the window to the current minor at the next release.

## Found during WP7

- `scripts/deploy.py` still runs `git add .` and offers to push; AGENTS.md forbids the first and releases go
  through the deploy skill. The version bump and the changelog insert were fixed in 7.3; the git part was left alone.
- `docs/FEATURES.md` was moved from the README as written (14k tokens), with only the known stale claims fixed.
  Individual bullets (colours, pixel sizes, widget names) were not re-verified against the code.
- `plugins/zelda_mc/translation_prompts/glossary.md` and `plugins/zelda_ww/translation_prompts/glossary.md` are
  read by no code (the glossary is looked up only in the project folder). They are those games' own term
  lists, so 7.4 left them; the `plain_text` copy of the Wind Waker list was deleted.
- The copies of the `update-wiki` skill outside the repository (`~/.claude/skills/update-wiki/`, `.grok/`) were
  not touched; `.agents/skills/update-wiki/SKILL.md` is the one that was brought up to date.
- `docs/MEMPALACE_CONTEXT_MANIFESTO.md` takes the stage statuses from the archived plan (last entry
  2026-07-16); nobody re-checked stages 3 and 4 against the code.

## Majora's Mask N64 plugin (`plugins/zelda_mm64`)

- **Relocated text is unverified in a running game**: a save whose text outgrows its 0x6A000-byte range moves
  `message_data_static` to free address space and rewrites the four `lui`/`addiu` pairs in `z_message.c`
  (checked statically only). Test ROMs: `MM64_UA\rom\test_edit_blue_rupee.z64`, `test_text_grown_40pct.z64`.
- **Characters per text box**: `Font.charBuf` holds 120 glyphs per box (`include/z64font.h`); longer Ukrainian
  boxes may run out. Not checked by the plugin yet.
- **Credits** (`staff_message_data_static`), the code's own strings and PRESS START open since 2026-10-07. The credits draw with their own width table (`sCreditsFontWidths` in `code`), which the Font Editor does not edit. PRESS START can use only the ordered font's cells (digits, Latin, a few accented cells: no Cyrillic slot of `translation_map.json` except the look-alikes).
- **Exports carry the messages and the message font only**: the 2Ship `.o2r` and the Recomp source leave out credits, interface strings, PRESS START and textures.
- **Exports**: a 2Ship2Harkinian `.o2r` (TextMM file) and a Zelda64Recomp `.nrm` (EZ Text Replacer code)
  from the same project; the Ukrainian MM3D table (`translation_majora.csv`) as a seed for the N64 ids.
- **Width of runtime values** (`{rupees-total}`, timers) counts as zero.

## Ocarina of Time N64 plugin (`plugins/zelda_oot64`)

- Same open items as Majora's Mask (exports, characters per box); the credits and the title screen strings
  open since 2026-10-07. The title / file-select font has no Ukrainian letters (free kana cells could take them),
  and the SoH export carries only the messages and the message font (not credits, title strings, textures).
  Relocated text
  rewrites the single `lui`/`addiu` pair that loads the English text on NTSC; untested in a running game
  (`OOT64_UA\rom\test_edit_green_rupee.z64`, `test_text_grown_40pct.z64`).
- Only NTSC-U 1.0 is supported; Europe 1.0 (English/German/French) could serve as reference languages.

## Context mined from the N64 decompilations (`plugins/common/zelda64_context.py`)

- Speaker names are decomp descriptions ("Clock Town - Gate-Blocking Soldier", OoT actor names like `En_Go2`
  where no description exists); a curated name table would read better. Cutscene-only lines, ids computed at
  run time and Bombers' Notebook entries without a placed actor get no speaker. Report:
  context_report.md.

## The Wind Waker HD plugin (`plugins/zelda_ww`, Wii U)

- **Textures**: the Textures window lists ~100 BFLIM images (title logo, boot screen, button and controller
  screens, map / quadrant titles, the sea-chart label). All 1 683 BFLIM of the pack and `Common/Layout` read and
  write back byte for byte, but the other ~1 580 (art, Hylian-only frames) are not listed.
  `Common/Object/Tlogo.szs` (BFRES FTEX: PRESS START, © 2002, ZELDA) has no backend; it is probably the unused
  GameCube 3D title (the HD title is `Layout/Title_00.szs`, proved in Cemu).
- **Box widths by BalloonType** come from two layouts (700 px / 650 px panes) and the English 99th percentile; which
  layout each balloon type uses was not traced in `cking.rpx`.
- **Ukrainian letters in CKingMain / CKingMainL** are rough Rubik Black shapes on a new sheet each (+512 KB of
  texture per font in memory); they showed in Cemu on the title screen, but were not checked in every menu or on a
  console.
- **The entered player name** is typed on a Latin keyboard; `[Name]` shows it undeclined. The Russian translation
  replaced `[Name]` with a fixed «Линк».
- **French/Spanish references come from the user's Cemu `.wua`**, not from the disc: the `.wua`'s English pack has
  the original MD5, so its packs are taken as clean, but the WUX (`WWHD_UA\iso`) stays undecrypted (no keys here).
- **Cemu 2.6 here crashes at boot** (0xc0000409 after "can't initialize tv audio") with Audio API XAudio 2.7, which is
  not installed; Cubeb works. `3_run.bat` leaves Cemu's settings as they are, so the user switches the audio API once.
- **Wizard (2026-10-17)**: a Wind Waker HD project starts from the game folder or from `permanent_2d_UsEnglish.pack`
  (`plugins/zelda_ww/message_pack.py`): `Message/`, `Font/`, `Pack/`, `Layout/`. On the owner's pack: 68 MSBT and 6 BFFNT.
  A `.wua` (Cemu ZArchive, zstd) or `.wux` (Wii U keys) is not read: a ZArchive reader is not in the repo, and the
  `.wux` needs the Wii U key store entry. The wizard refuses them with the pack's error text.
- **Build (2026-10-17)**: the `cemu` target (`plugins/zelda_ww/graphic_pack.py`) repacks each changed message and font into
  the pack and writes `graphicPacks\Picoripi_UA_WWHD\`. The owner's pack with no edits round-trips: 221 members, same
  names and order, same inner data. Not done: the `sdcafiine` and SwitchWakerHD mirrors of the workspace script, and the
  real-game check of an edited pack in Cemu.
- **`glossary.md` (`plugins/zelda_ww/translation_prompts/glossary.md`)**: nothing reads it. Left in place in this
  pass: whether the prompt or the glossary seed should read it is the owner's decision.

## The Wind Waker GameCube plugin (`plugins/zelda_tww`)

- **Runtime suffixes are in the executable**, not in BMG: " Rupee(s)", " bomb(s)", " yard(s)", timers
  (`tag_*` in `f_op_msg_mng.cpp`). A Ukrainian build needs them patched in `main.dol`, or the text rewritten
  around a bare number.
- **No speakers yet**: NPCs pick message ids in code (`getMsg` / `next_msgStatus` per actor), cutscenes through
  `event_list.dat` `msgNo`. TP's flow-based attribution does not apply.
- **No window frames** in the preview (`hukidashi_*.blo` in `res/Msg/msgres.arc`) and no `message_window_preview`.
- **Two copies of the name-entry font**: `nameres.arc` (name entry) and `Stage/Name/Stage.arc` →
  `file_select.arc` (the two player-name panes of the file-select screen keep it; the other 13 panes are switched
  to the message font). The Font Editor lists both; Ukrainian letters drawn in one must be drawn in the other.
- **Tingle Tuner sprites have little room**: the OBJ tile block packs back into 7,468 of its 7,596 bytes, so
  only small redraws fit (a bigger one is refused). More room needs the OBJ palette after it moved.
- **The Tingle Tuner client was checked alone in mGBA** (no-link screen: text, font and sprite edits); inside the
  game with Dolphin's GBA only the text and font were shown (2026-10-04).
- **A session with unsaved edits keeps its old block list** when the folder sync adds project files
  (`SessionMixin._session_misses_project_blocks` falls back to a full load only without unsaved edits).
- **Removed project blocks stay in virtual folders**: `Project.remove_block` (used by the folder sync) leaves the
  block id in its folder, so empty folders remain in the block tree (the WW project was cleaned by hand).
- **Build (2026-10-17)**: `plugins/zelda_tww/disc.py` writes the disc from the unpacked tree (no original image). On the
  owner's data: 2,210 of 2,213 FST files equal the original; the 3 others are the translated files; `main.dol` and the
  apploader are byte-equal; 5.1 s. The `bluewake` target keeps the original `main.dol` (BlueWake checks its SHA-1).
  Boot checked 2026-10-18 in a private muted Dolphin copy (kept outside the repository, portable, no audio):
  the original and the rebuilt image both boot to the game's own screens; the boot DVD reads are identical (15 lines
  each, no read error). A test copy with two shortened lines of `zel_00.bmg` (units 19 and 24, the save prompts) shows
  its text in game. The rebuilt disc needed no layout change. The card prompt differs between runs even for the
  original image (a card-check timing effect, not the disc).
  Not done: BlueWake texture packs (`Load\Textures\GZLE01`), and the `main.dol` text suffixes.
- **BlueWake (checked 2026-10-18, BlueWake 0.7.0 copied to a scratch folder)**: the built `GZLE01.iso` is accepted: BlueWake
  prepares it (main.dol SHA-1 revision 0, 415 RELs) and runs the game loop for 120 s with no crash; the picture was not
  judged. Refused, each with its own message: a header-only 0x440-byte file (the SHA-1 message: the file has no
  executable), a GZLP01 id, a non-GameCube file. BlueWake does not check the image size. The build refuses a source
  `main.dol` that is not revision 0 (`plugins/zelda_tww/rules.py`).
- **Project Manager walk (2026-10-18, scratch copies, `pm\gc` and `pm\hd`)**: the wizard creates and unpacks both
  projects; the open call takes 0.15 s (GC) and 0.12 s (HD); the longest UI-thread gap during the open is 16 ms (GC)
  and 44 ms (HD); the scan that follows takes about 3 s. Builds: GC ISO 1.15 s, GC BlueWake 1.14 s, HD Cemu pack 11.7 s.
  Not walked: the editor's save, the preview.
- **Outside the plugins, not fixed**: (a) `core/project_library/plugin_facts.py` `count_project` skips archive members (its
  own ponytail note). On the GC project the card shows 5 lines and 0 translated; the message archives hold the game's
  text. (b) `handlers/issue_scan_handler.py` `_scan_next_batch` raises `RuntimeError: QTreeWidgetItem has been deleted`
  when a project is opened again while its background scan runs (seen once in the HD walk, which opened it twice).

## Zelda: Tears of the Kingdom plugin (`plugins/zelda_totk`)

Checked on the real 1.4.0 romfs 2026-10-04 (every MSBT round-trips, an edited title menu shown in Eden).
- **Speakers ~69%** of the event lines (22,926 of 33,263): the rest are lines no flow gives one character
  (system flows started by an unknown `Npc_EventStarter`, shared lines). About 1,570 lines keep an actor id as speaker
  (`Npc_UMiiVillage031`, `Npc_ZoraFencer` = Yona, whose name is a `{yonaName}` tag). No addressee yet.
- **Width limits are measured from the English text**, not from the window layout (talk lines reach 993 px,
  cutscene lines 1279 px at Rodin B 45 px); icons count 45 px. A layout-based limit needs the `UI/LayoutArchive`
  BFLYT text panes.
- **Tag `{tag:1:2}`** (no arguments; at the start of shop prompts and the end of shouted lines) has no name.
- **Reference languages load on the UI thread** (the host's reference loading is synchronous): about 0.6 s per
  language, ~8 s for TotK's 14. Done for plugins that give `reference_worker_rules` (Twilight Princess, 2026-10-17;
  `system_3ds` and `manual_3ds`, 2026-10-18): the parse runs on a worker. Other plugins still load synchronously.
- **Added glyphs are unproven in game:** the title menu shown in Eden uses Rodin, which already had Ukrainian;
  the glyphs drawn into RaglanPunch, NTLG-DB and ZeldaGlyphs (titles, small text, location banners) still need a
  screen that uses those fonts, and a hand touch-up.
- **RESTBL** follows the game's own rule (measured on every text and font archive); a translation far longer than
  English has not been played.

## Lunar 2: Eternal Blue Complete plugin (`plugins/lunar_ebc`)

- The font has 94 glyphs and no Ukrainian letters; codes 0x60-0x7F have no glyph yet (the font section can grow).
- Room limits are estimates from the program's buffers: event script + data 0x34000, people file 0x45000,
  system messages 0x80, menu file 2499 its own sectors. Not checked in the game.
- A grown file is written after the end of the disc; the 5,004 free sectors inside DATA.PAK are not reused.
- Not opened: text burned into the FMV movies (`*.STR`), icon glyphs drawn from units 0x3xxx/0x8xxx.
- In-game check of the text and font edits not done (two runs reached the title texture only).

## Found during the series glossary feature

- The series tab shows no occurrences (Count 0): its occurrence index is not built over the open project.
- Fixed 2026-10-17 for the plugin's structural seeds: a seed whose term a series file already translates gets that
  translation (and its status) and is not decided again; the series file is still never written by a build. Open:
  terms the AI pass proposes (not seeds) are not checked against the series file before the model decides them.
- Open (Pokémon, 2026-10-17): the plugins of gsc, fr, gen4, bdsp and trinity have no seed hook, so the series file
  gets no game terms from them. Sun and Moon (gen7) gives no seed terms: its block names are bare numbers (`000.dat`)
  and the hook's `locate()` finds no table for them. Cause not traced further. Found by `scripts/seed_series_glossary.py`.
- Series and project glossary files are read and written on the UI thread, as the project glossary is today.
- Two programs (or two projects open at once) editing the same series file: the last write wins.

## Unpack in Picoripi (phase 1, 2026-10-13)
- Phase 2: the console key file (D30 has the owner's rule). Wii, Wii U, 3DS and Switch images need it. Wii discs need a partition reader too.
- Wii WIA and RVZ images are read as their decrypted discs; a build from one writes a plain ISO first (`core/containers/wii_writer.py`, 2026-10-21). NKit images of other kinds are not read; the zt scripts still convert them with DolphinTool or wit. GameCube WIA and RVZ are read natively since D33 (`core/containers/wia.py`). NKit GameCube discs are read as they are (D30 addendum).
- Phase 2a is wired (D30 addendum). Recorded differences, not fixed (the workspaces are not regenerated):
  - Curious Village (Layton DS): the unpack writes 65 more `.gds` scripts than the workspace has (465 text files against 400 blocks). The plugin gives rows for them, and the current zt agrees.
  - SoulSilver (Gen 4): `a/1/3/3` differs from the HeartGold-based workspace. The HeartGold output matches it.
  - Lost Future (Layton DS): two stale workspace files (`lt3/fnt/font_en1.cbin`, `font_en2.cbin`) are not produced; the current zt takes only `.cfnt`.
  - Gen 4 and Gen 5 workspaces keep the old layout (`files/msgdata/msg`, `res/text`, 623 to 828 files) that the current zt does not write.
- Twilight Princess GameCube: the project source is `files/res/Msgus` (10 archives, equal to the workspace, 10 blocks). The whole-disc block count from the earlier note (17) was not measured. PAL and JP discs are not recognised.
- Eternal Darkness: the unpack takes about 330 s on one thread (zt uses a 7-process pool). Only the USA disc (GEDE01) is recognised.
- Metroid Prime GameCube: no `identify_source`, so the wizard takes the role from the user. The PAL disc (GM8P01) is not supported.
- Metal Gear Twin Snakes: the Europe discs (GGSPA4) are not recognised.
- Eternal Darkness and Metroid Prime real-data results come from the helper's full runs; the Eternal Darkness full run was not repeated in phase 2a review.
- Phantom Hourglass workspace `source` is 4 files behind the current `zt/zelda_ds.py` (three `resChild2nd.bin` files for English, French and Spanish, and `Menu/UI_main/opening.bin`). Owner decides whether to rerun its `1_unpack`.
- Revenant Wings workspace project lists 55 blocks; the same source gives 59 with the current scan (four `.dpk` blocks). Owner decides whether to rebuild that project.

## Unpack in Picoripi (phase 2b, 2026-10-13, partial)
- BLOCKED: decryption of 3DS, Switch and Wii content. `pycryptodome==3.23.0` is pinned in `requirements-dev.txt` but not installed in the project venv: the install was denied by the auto-mode permission check, and the brief forbids a pure-Python AES. Every encrypted read raises `encrypted_error` (`core/containers/console_crypto.py`). Owner runs `install_picoripi_crypto.bat` (in the owner's `_shared\scripts` folder; it installs the pin into the project venv), then phase 2c fills the decrypt bodies at that seam: NCCH CTR and keyscrambler (3DS), NCA XTS and CTR with `prod.keys` (Switch), the common key CBC per sector (Wii).
- Owner step after 2c: `scripts\verify_unpack_keys.py` and its `.bat` (not written here; it has nothing to run until the decrypt bodies exist). It takes the key file path as an argument, unpacks the given images to the unpack_check folder, and prints counts and hash equality per game only.
- Key file formats the store will hold, not read yet: 3DS `aes_keys.txt` (boot9 next to it is used by the workspace tool), Switch `prod.keys`, Wii `keys.bin` (0x400 bytes, common key at 0x114; 0x158 is the NAND AES key that `tools/wii_nand` reads).
- The pin is not in `requirements.txt`. When the decrypt bodies land, decide whether it joins the app's requirements.
- ExeFS `code.bin` is decoded from BLZ when the exheader says so (`nitro.blz_decompress`). Verified against the Update CIA. The base Majora's Mask 3D code differs from the workspace, because the workspace ExeFS is the Update build (D30 addendum). Copy of Princess (text in `code.bin`) is not wired yet.
- No plugin is wired for 3DS, Switch or Wii. Retail `.cia` files are encrypted, and the decrypted dumps are not a plugin input.
- Wii U: not done (no reader, no key).
- Superseded in phase 2c: the wizard asks for a key only when the plugin lists the console in `unpack_key_consoles()` and the file is encrypted (see "Unpack in Picoripi (phase 2c)" at the end of this file).
- 3DS seed crypto (games whose NCCH key comes from a seed: Layton's Mystery Journey (`zt/layton3ds.py`, `seed=True`), Dragon Quest VII/VIII, Corpse Party and others): not in the reader. It needs the seed database too. Professor Layton and the Miracle Mask is not seed crypto: the owner's run of 2026-10-14 decrypted its CIA with the normal keys.

## 3DS manual preview (`manual_3ds`, 2026-10-13)

- Done (phase 3): the page screenshots are drawn from their BCLIM textures (page archive, then `Common_texture.arc`); a texture that cannot be decoded stays a grey box.
- Done (phase 4): window panes (`wnd1`) with a visible fill are drawn as rounded boxes in the average of their four vertex colours (the orange item pills); the page `*_bg` windows are drawn under the page; the title bar shows the page number (file number + 1) in a blue badge and the translated Index entry `index/Index#<page>`; text on a dark fill is white. Checked on one console screenshot (Page 2, Small) only; the badge rule (file number + 1) is taken from that one page.
- Done (phase 5, checks): the check and the preview stop a line before a picture (`pic1`) or a box frame (`wnd1` at least 200 x 40 px) beside it, in the line's vertical band (`BESIDE`, "runs N px into the picture or frame"); the button glyphs of the Russian original must all come back (`ICON`). `geometry.json` holds each line's page position and the pictures and frames of each page; `scripts/build_manual_geometry.py <repo_manual>` rebuilds it from the owner's dumps (the existing fields match the committed file exactly). At owner `702272a` the gate listed two `camera` `PANES` problems; at `a19b98a` it lists none, and the plugin lists none (see the sync note below).
- Sync done (2026-10-14, owner tools at `a19b98a`, branch `feat/manual-3ds-sync`): the plugin follows the owner's current tools. Ported: `pas1` nesting (owner 44be121), the page-reference regex (`\bстр.`, `\bсм.`), the default glyph variant `real` (b31d701, a6a580d; `widths.json` now has the patched letters' donor widths and the `real` substitutions), the pictures and frames attached to every paragraph (a19b98a), and the check exit status. Result: the plugin's problems equal the owner's gate on all 16 dumped manuals (6,034 translated paragraphs); `camera` `PANES` is gone on both sides. The three home-menu screenshot cases are regression tests (`test_home_menu_line_keeps_off_the_picture_or_frame_beside_it`). The preview draws with the owner's live `layout_for`, and `test_the_preview_places_text_and_pictures_where_the_owners_parser_does` pins its pane positions to the owner's parser.
- How to resync: when the owner's tools change, run `python scripts/build_manual_geometry.py <repo_manual folder>` from the repo root. It writes `plugins/manual_3ds/geometry.json` (with `owner_commit`) and `widths.json`, read-only on the owner folder. Then run `pytest tests/test_plugins/test_manual_3ds` with `PICORIPI_ROMHACKING=<romhacking root>`. Until the rebuild, the real-data tests fail with one line: `owner tools at X, geometry built from Y`. Commit both JSON files with the port.
- Open, owner decision: the plugin's own `WORD` rule reports 5 paragraphs the pane model cannot fit (the owner's `OWNER_DECISION` list). The owner's gate does not count them as problems, so the parity test does not compare `WORD`. Keep it as a plugin problem, or drop it to match the gate exactly.
- Not drawn: the window frame textures (the rounded frame edges, the textured frames of the numbered titles), the neighbouring pages at the screen sides (grey strips), and the viewer's own tab text when the heading is not in the selected part (Large or Small). The console shows its title in Russian (the source of that text is not checked); the preview draws the translated Index text in a system font.
- Glyphs come from the system font `cbf_std`, drawn in the console ink (60, 60, 60); the anti-aliasing is the font's own, not the console's.
- Sub-pages K are stacked by their own area heights; checked on one console screenshot (Page 2, Small) only, with a 14 px vertical offset of the viewer's first row. Other pages are not compared.
- Scroll is by pixel steps with no momentum; the Y button is a click target only (no controller input in the panel).
- Untranslated paragraphs (empty `ua`) draw nothing in the preview.

## Unpack in Picoripi (phase 2c, 2026-10-14)
- Real-data results, the owner's run of 2026-10-14 (`verify_unpack_keys_all.bat`, one image per console, unpacked by this branch, compared with the workspace source by sha256):
  - 3DS, Miracle Mask CIA (`00040000000A8600_..._CTR_P_AKKP.cia`) against `Professor Layton\Miracle Mask`: 719 workspace files, 718 equal sha256, 0 missing. Decryption of RomFS and ExeFS is verified. The one difference is `exheader.bin`, 510 bytes: byte `0x0D` (`0x02` SDApplication; the CIA build has it, the cartridge build does not) and `0x400`-`0x5FF` (the RSA-2048 AccessDesc signature and the NCCH public key, which the CIA and cartridge builds sign differently). The workspace came from the decrypted Europe `.cci`, whose exheader equals the workspace copy. Bit `0x01` (CompressExefsCode) is set in both, and the workspace `code.bin` is decoded, as ours is. So our exheader keeps bit `0x01`; no reader change was needed.
  - Switch, Skyward Sword HD base NSP against `Zelda\Skyward Sword\HD - Switch` (`romfs` only): 162 workspace files in `exefs` and `romfs`, 161 equal sha256. The one difference is `romfs\EU\Object\nl_NL\5-CenterField.arc`: workspace 234554 bytes (dated 2026-10-04), ours 234522, which is the size in the RomFS table. The workspace file is most likely edited; not confirmed. The unpack has 720 files the workspace does not hold (the workspace is a subset).
  - Wii: first real-disc run 2026-10-18 (the owner's RZDE01 disc, key file in the console key store). The reader read the common key at 0x158 (the NAND key), so every decrypt failed. Fixed to 0x114. Then the H0 hash test of the first cluster passed 31 of 31, and the disc's `fontres.arc` equals the GC original. Only the first cluster was hash-checked; the rest of the disc is not.
- Built, synthetic tests only before that run: decryption for 3DS (NCCH sections, CIA title key), Switch (NSP: NCA header, key area, CTR sections, ticket title key) and Wii (data partition, cluster IV). Run verify_unpack_keys.bat per image (`--image`, `--source` = the workspace `source` folder, and the key file argument of its console). It prints counts and equality only and unpacks into the unpack_check folder.
- Still not verified on real data: the NCCH version 1 counter (3dbrew; no owner title checked); the NCCH 0x20 "new keyY generator" flag (the reader tries the signature KeyY and reports a wrong key if the tables do not parse); seed titles (refused). The Switch key-area and titlekek derivation (`switch_crypto.py`, from the spec, not from `nsz`, which is not on this PC) and the 3DS keyscrambler are now verified for the titles of the 2026-10-14 run only.
- Refused with a message: Wii Korean and vWii common keys (key index 1 and 2); Switch XCI images; Switch NCA0 and NCA2 headers; Switch XTS sections; Switch personalised tickets; several program NCAs in one package; any other 3DS or Switch crypto method.
- Partly read: a Switch update whose RomFS is a patch (BKTR). `SwitchImage.romfs_is_patch` is True and no RomFS entries are returned; the ExeFS is read. Sparse sections are read as plain: not checked (the sparse-info offset is not confirmed).
- Not read: the 3DS seed database (flag 0x20 titles that need it report a wrong key). Wii U is not read.
- Duplicate code: `core/containers/romfs.py` reads the 3DS RomFS only; `switch_images.py` has its own walker for the Switch RomFS (a 0x50-byte header, UTF-8 names). Merge the two when the next RomFS change lands.
- `core/containers/gcm.py` cannot run on a decrypted Wii partition view. `wii_disc.py` has its own copy of the FST walk with the `<< 2` shifts. A refactor of `gcm.py` that takes a reader and a shift would remove the copy.
- Stale (2026-10-17): plugins now unpack 3DS and Switch images (see phase 2c and phase 3). The 3DS zt scripts that run `ctr3ds.main(... "extract" ...)` (for example `zt/aot3ds.py`, `zt/layton3ds.py`, `zt/mii3ds.py`, `zt/pmd3ds.py`) also copy text or build a CXI, or need the seed database; each needs its own wiring and a check against its workspace. `zelda_mm3d` takes its files from texture and font JSON with globs and archive members; not wired. Candidates are listed in the ROADMAP A18 row.
- The wizard asks for a key only when the chosen plugin lists the console in `unpack_key_consoles()` (new hook, D30 addendum) and the file is encrypted. Stale (2026-10-17): 8 plugins list one (pokemon_bdsp, pokemon_gen6, pokemon_gen7, pokemon_md_3ds, pokemon_nx, pokemon_trinity, super_mario_galaxy, zelda_las); the 3DS, Switch and Wii readers are wired through them.
- `pycryptodome==3.23.0` is in `requirements.txt` (decided in D30 addendum 2c). When the package is missing, an encrypted image gives the pycryptodome message, not a crash.
- Done 2026-10-22: the wiki key pages (EN and UK) follow the default source (D48). The owner section is "Console keys" in `docs/wiki/4_Configuration_Guide.md`. `docs/wiki/3_Plugin_Developer_Guide.md` names the new hook.
- Audit r17 (2026-10-14), fixed: a missing or unreadable 3DS key file or boot9 file no longer chains its OS error, so a logged traceback does not show the key folder (`core/containers/n3ds.py`, two tests in `tests/test_core/test_n3ds_decrypt.py`).
- Audit r17, fixed in audit r18: `tests/test_core/test_unreal_pak.py` no longer opens the real `prod.keys`. Its test that compared the Bravely Default II pak with the extracted files is removed, because the NSP needs the owner's keys. `tests/test_key_file_paths.py` now fails when a test names a real key file or key folder.
- Audit r18, open (owner's choice): the Bravely Default II pak check (NSP, owner's `prod.keys`, extracted English entries) has no test now. Re-add it as a script outside the suite, if wanted.
- Audit r17, reversed in audit r18: the wizard free-space check counts every `images.UNPACK_KINDS` image again, Switch and Wii included. The r17 split `images.SPACE_KINDS` is removed; test `test_switch_and_wii_images_count_toward_the_room_check`.
- Audit r17, open: a packed 3DS code section is decoded whole by the pure-Python BLZ loop (`core/containers/nitro.py`, up to 64 MB). Cancel is checked only between entries, so a cancel waits for that decode.
- Audit r17, partly done (phase 3): the GameCube reader, the shared image helpers and the identify layer use `tr()`. Still English: `core/containers/` `n3ds.py`, `nds.py`, `romfs.py`, `switch_*.py`, `wia.py`, `wii_disc.py`, `gcm_writer.py`, the `console_crypto.py` internal checks and the plugins' `unpack.py` files (about 200 sites). Route them when each reader is next changed.
- Super Mario Sunshine (2026-10-14): the project is registered from the complete RVZ, now at `GameCube\source\Super Mario Sunshine (USA).rvz` in the workspace (same SHA-256 as the older private copy, which is deleted). The project's translation folder is still empty.
- Super Mario Sunshine: Dolphin (private copy) showed a menu string, a subtitle line and the airport0 speech balloon in Latin, and the balloon again with Ukrainian through the code map (D35): every letter one cell, both lines whole, no crash. The cells still hold the Latin-1 letters until the translator draws Cyrillic. The Latin-1 line of airport0 #1 (Toadsworth) did not come up in the 200 s run.
- Super Mario Sunshine: the port overlay matches both ports' loader (`platform/dvd/dvd.cpp` `overlay_dir`, sms-port 9d86575 as pinned by sms-switch b16ef26): `mods/<name>/files`, a folder named after a disc archive replaces members inside it, member paths compared in lower case; on Switch the folder is `sdmc:/switch/sms`.
- Super Mario Sunshine: the executable's English text (11 strings, `dol_text.py`, D32) is editable; the two progressive-scan confirmations with escape codes are not in it yet. Dolphin check of the executable text is still open.
- Super Mario Sunshine: the four `dolpic1.bmg` (Shift-JIS Japanese) save only when every message is replaced (a Japanese character has no code); whether the NA game shows them is unchecked.
- Super Mario Sunshine: the system font and the subtitle font open in the Font Editor (`font_sources.json`); no Cyrillic glyphs are drawn (the translator's job). The two `test_fontex.bfn` (title and common archives) are Shift-JIS fonts (type 2) without the code map's cells and are not listed: which text they draw is not known. No width map (`font_map`) is declared yet, so the width check does not use the game font.
- Super Mario Sunshine: escape tags and the attribute tables are still the Twilight Princess ones; the SMS tag catalogue is not written.
- Super Mario Sunshine reference languages (2026-10-15, D37): the European disc gives English (EU), French, German, Spanish and Italian for 186 of 191 US message files (3193 of 3481 messages, every language). No reference: the four Japanese `dolpic1.bmg`, `title.szs/marisun_stage.bmg` (same file on both discs) and `main_strings.dolstr`. Open: the European English of a few slots says something else (`sys_message` #19 and #21, `pinnaParco5` and `test11/pinnaparco_5` #12, `ricco7` and `test11/ricco_7` #21; `loadmessage` #6 and #22-25 by the text pairing); a reworded slot or a moved message is not told apart.
- Super Mario Sunshine reference, open: the owner's project folder holds `reference_eu`, but `project_settings.json` was not written (the agent's write was blocked); the owner runs the agent's `sms_set_eu_reference.bat` or picks the folder in Settings. A reference path that is still the disc image (Picoripi closed during the unpack) loads nothing at the next open; pick the disc again.

## Final Fantasy Tactics Advance (GBA) plugin (`plugins/ffta_gba`, 2026-10-15)

- Not opened yet: the name-entry keyboard grid (u16 LE codes from about 0xA33F00) and a few text runs outside the known
  tables (0x4B9011, 0x4B658E, 0x4C3006, debug strings near 0x391000 and 0x3C4000).
- The title menu words (New Game, Saved Game, Color Mode) and the intro captions are pictures; texture support is not
  done.
- Single-byte strings of the offset tables are not shown: 5,478 strings, all placeholder codes (5,474 `8D 8A FF` /
  `8A FF` and four short kana strings); the build keeps their bytes.
- The text buffer size is not read from the code (`rom_text.TEXT_LIMIT` = the longest string of the game).
- FFTARecomp: upstream runs a translated ROM "Unpatched" (whole-ROM hash: no widescreen patches). A one-line fork
  (`ffta_rom::eligible` = `verify_hooks`) shows it in 16:9 with the patches on (checked headless, 2026-10-15); the fork
  is local and unpublished, and its installer still checks `KNOWN_SHA1`.

## Skies of Arcadia (GameCube Legends, Dreamcast): script writer (2026-10-17)

- Open: the `*.sct` writer. Text pages sit inside the bytecode, so a longer page moves the bytecode after it.
  The 32-bit words of the script do not point at page starts (4 matches, about 5 by chance on `field/me002a.sct`),
  so relocation needs the bytecode decoder first. The same layout holds on Dreamcast (little endian).
- Open: the GD-ROM image kind is not wired into the Project Manager wizard (`core/containers/gdrom.py` only).
- Open: the other text groups of the GameCube disc (battle, bchara, beff, title, ending) and the AFNT font are not read.
- Skies script analysis (2026-10-17, field/me002a): the Dreamcast and GameCube code streams hold the same 32-bit
  words (GameCube read big endian, Dreamcast little endian). Every `\h(` page starts 4-byte aligned, follows a 0x1d
  byte, and ends with `\c` or `\e` followed by zero bytes. Word 0x0b is followed by 0x98b0 (goto-subscript
  candidate, not yet proven). Instruction boundaries and operand sizes are not yet proven; no re-assembler exists.
- Skies writer proof (2026-10-17, GameCube USA, Dolphin private muted, pad timers): an image with the first 15,000
  marked pages (229 files) boots and reaches dialogue, but no marker line was seen in the sampled dialogue frames.
  Reason: 10,268 of about 25,000 pages have a label inside their text, so the writer refuses them. A label inside a
  text is a second kind of text reference that the writer does not map yet.
- Skies writer blocker: `field/me201a.sct` freezes the game (black screen) once any page grows, while same-length
  edits and growth that keeps every code offset run fine. Literal-only AKLZ and turning off the word relocation did
  not fix it. The cause is a relocation the writer misses in that file (a relative reference or a non-aligned word).
- Skies writer, segments (2026-10-17): `text_segments` splits each page's text at labels inside it; `grow_regions`
  replaces byte regions (padded with spaces to a multiple of 4). All 25,312 pages of 229 files take a marker and pass
  the structural checks. Dolphin run (8 min, pad timers) reaches battles and cutscenes; no marker line was seen in the
  sampled frames yet.
- Skies `field/me201a.sct` (holds the early Aika and Valuan dialogue, excluded from the proof): growth freezes the
  game (black screen, static frames), even when only the last page grows. Control tests with the same file rewritten
  unchanged as literal-only AKLZ, and with 12 bytes appended at the end (decompressed size changed, nothing moved),
  run normally. Relocating only words, or only labels, also freezes. The missed reference is not found.
- Skies plugin (2026-10-17, GameCube USA): `plugins/skies_of_arcadia` identifies GEAE8P, unpacks the disc (field
  scripts decoded), builds a disc copy, and opens field scripts as editor strings (one per text segment). The text
  codec is exact on all 258 field scripts (36,008 segments). Bytes outside printable ASCII show as `{xx}` tokens; most
  are lead bytes 0x81 to 0x83 (punctuation). Their meaning is not mapped yet.
- Skies budget (superseded 2026-10-18): the per-file `FIXED_SIZE` mode is removed. Every script uses the script-level
  budget (see the Dreamcast status block below).
- Skies open: the in-game growth proof. A same-length marker on every script (228 files) ran 7 min in a private muted
  Dolphin. The game reached the title, a cabin and cutscenes. No marker showed in 61 sampled frames. Next: sample every
  frame during a dialogue (slower A presses) to find the first script on screen.
- Skies open: AFNT font `FontData.US` (77,856 bytes). Header: magic, 4 words (0x10 = header size), then 8-byte
  records `(u32 flag|size low16, u32 offset)`, blocks contiguous. Glyph format not decoded. Not opened.
- Skies open: textures `ts*.gvr`, `ea_mc_*.tpl`, `opening.bnr` are AKLZ-compressed on the disc. Not opened.
- Skies open: text groups battle, bchara, beff, title, ending hold no `\h(` pages that match the field format. Weak hits:
  two `battle/*.sml` files and two `field/*.mld` files. Not verified; not opened.

## Skies of Arcadia Dreamcast (USA, MK-51052): status 2026-10-17

- Done: plugin `plugins/skies_of_arcadia_dc` identifies the USA disc (IP.BIN area `U`), unpacks `FIELD/*.SCT`, opens them
  as editor text (LE codec), and builds a GD-ROM set through `core/containers/gdrom_writer.py`.
- Done: text is on the same pages as GameCube. 227 script names exist on both discs; 22,605 of 22,980 pages match the
  GameCube text exactly. The 406 USA scripts (both discs) round trip unchanged.
- Done: in-game marker proof (2026-10-18, private muted Flycast, cold boot, no state). A same-length marker on the
  first segment of `FIELD/ME201A.SCT` shows in the Alfonso dialogue box (frame c014 of the run; schedule
  a schedule file kept outside the repository). Title, New Game (C), Start (Enter), X held 1000 ms, then
  cinematics, the Valuan ship and battles follow with no input stall.
- Done (2026-10-18, scripts analysis): labels are code-relative (label = code start + value; the old writer read them as
  file offsets, so it cut text at fake labels and moved the wrong labels). Branch operands: a word `0x0b` (goto, also
  call id `1d 0b`) and a word `0x90` (dispatch entry: operand, mask) are followed by a branch operand; target =
  operand position + 4 + signed operand; 98 to 99.7 percent of those operands land after a `0x09` word, 1 percent by
  chance. Absolute offsets also exist (`1d 2b <file offset>`, four words in ME201A). `core/containers/skies_script.py`
  moves the labels and the branch operands; it does not move the absolute words.
- Done: growth of `FIELD/ME201A.SCT` still freezes the game on Dreamcast after the fix (2026-10-18). +8 bytes on
  segment 0: black from New Game, cycle 0 to 40. Same with the four absolute words moved too. The writer now keeps
  every script fixed-size (`FIXED_SIZE = ("*",)`). Not decoded: opcode `0x0a` (operand not a branch in general), the
  arity of call ids, and any other operand that points into the code. Cause not found.
- Done: growth of `FIELD/ME355A.SCT` (+8 bytes, segment 0) ran the same schedule with no freeze. Only a boot and run check:
  the grown script's own text was not seen on screen.
- Done (2026-10-18, net-zero model): a script's total text length must not grow. A growing line needs a shorter line in
  the same script; the last edit absorbs the difference in spaces, so the file size and the tail stay put. Freeze
  evidence (Dreamcast ME201A, cold boot, cycle 14): +4, +8 and +16 on segment 0 and +8 on the last segment freeze (black
  from New Game). +8 on segment 0 with -8 on the last segment runs (Alfonso box). +40 on segment 0 with -40 on the last
  segment runs, and +40 with -40 on segment 4 runs (both boxes shown; the longer line is still typing at cycle 14, not
  yet seen in full). The disc build keeps the source size and every other entry offset.
- Done (2026-10-18, full longer line in game, Dreamcast): a net-zero marker disc (ME201A segment 0 from 40 to 80 bytes,
  the last segment from 106 to 66 bytes, file size 60,746 unchanged) boots and types the 80-byte line in the Alfonso
  box in two rows (private muted Flycast, cold boot, no state, no key during the box; frames 10 and 30 of the run). No
  freeze through the 40 frames after cycle 14. The line is a marker, the game text is not shown here.
- Done (2026-10-18, GameCube, in game): the same net-zero model on `field/me201a.sct` (big endian: 40 to 80 bytes on
  segment 0, 98 to 58 on the last segment, file size 64,282 unchanged). Private muted Dolphin (no audio output, volume
  0), GCPad timers, cold boot, 420 s. The full 80-byte line shows in the Alfonso box in two rows; the game goes on to
  later scenes with no freeze (frames 72 to 120).
- Done (2026-10-18, translator budget): the budget is per script (the sum of segment lengths). A changed line takes its
  encoded length padded to the source length mod 4, so each line moves in steps of 4 bytes. A script over its budget
  flags every changed line ("Byte budget exceeded"); the problem tooltip shows bytes used, budget and bytes over. A save
  keeps the typed text. The build refuses an over-budget script and names its lines (both disc builds). The fixed-size
  mode is removed (no script used it). The free bytes figure shows only on a flagged line, not on every line.
- Measured (2026-10-18, read-only, no text): ME201A has 24 text segments on GameCube (pooled budget 1,703 bytes, no
  padding bytes in the source) and 19 on Dreamcast (1,413 bytes). Each changed line costs 1.2 to 2.1 bytes of
  rounding on average. Synthetic ratios (every line set to ratio times its source length, all lines changed):
  0.9 gives 128 bytes free (GameCube); 1.0 gives 0; 1.1 gives 200 bytes over; 1.2 gives 372 over; 1.3 gives 556 over.
  So a translator who writes about 10 to 20 percent longer lines must shorten other lines of the same script by the same
  amount. The ratio is synthetic; the real Ukrainian-to-English ratio is not measured.
- Open: the free bytes figure on lines that are within budget (not shown: the tooltip exists only for a flagged line),
  the cause of the tail freeze (a reference into the tail is not shifted; not found, not needed for the net-zero
  model), other scripts in game (only ME201A is proven).
- Done: labels are code-relative; branch operands after `0x0b` and `0x90` are relocated; the aligned-word heuristic is
  removed. Not decoded: opcode `0x0a` and the four absolute words (`1d 2b <offset>`) were not moved (the tail is fixed
  now, so they are not moved by the net-zero model).
- Open: other text groups (`BATTLE/*.SML`, `FIELD/*.MLD`, `1ST_READ.BIN` with 23 `\h(` pages) are not editor text yet.
- Open: Disc 2 (USA) is identified and extracts the same way; its build is not proven in game.

## Rock N' Roll Racing (SNES, USA) plugin (`plugins/rock_n_roll_racing`, 2026-10-18)

- Not done: the font. The text uses ASCII codes; the 2bpp font tiles are not located (the table at 0xDBD0 looks like a
  list of codes, not a glyph map: not verified). Until it is found, Ukrainian letters have no code and save refuses them.
- Not done: texture sources (the picture codes 0x80-0x8F are tile numbers of the table's pictures, not in a texture source).
- Not done: a boot proof in ares. The shared hidden-desktop launcher has no ares script yet.
- Not done: the Picoripi project (wizard) and the Project Manager open check. `tools/rrr_workspace.py` covers unpack and build.
- PC port (`Junior-Jones/Rock-N-Roll-Racing-SNES-Static-Recomp`, no licence file): the USA SHA-256 pin is at
  `frontend/windows/rnr_app_core.c` line 30 and is checked at 102; snapshots also store it (478, 543). A patched ROM is
  refused. Smallest port patch: a second accepted hash for the patched ROM, or a data-only check in that one function. Not made.

## WWF WrestleMania arcade (`tools/wwf_img_format.py`, 2026-10-18)

- The port reads the public IMG tree from `historicalsource/wwf-wrestlemania` (`tools/fetch_orig.sh`), not the MAME romset.
  Owner decision needed: may the workspace use that tree as input?
- Text in source: 958 active `.STRING` and `.byte "..."` directives (about 24,600 characters) in `*.ASM`. They compile
  into the port; an override PNG cannot replace them.
- Text in images: 267 screen images (`screens` layer) and the HUD and font libraries. The reader reads all 264 libraries
  (17,514 images, 0 errors); indexed PNG export and import round trip is exact (checked on the screens layer).
- Not done: the plugin (no `config.json` or `rules.py`), the build target (override folder), the boot proof (not run).
- The two other zips (`WWF WrestleMania - The Arcade Game (USA).zip` = 32X, `(USA, Europe).zip` = Genesis) are not arcade.
  They are in `WWF WrestleMania\ISO\_not_used\`.

## GameFAQs script transcripts (Pokémon gen1 and gsc, 2026-10-18)

- Done: `plugins/common/gamefaqs_script.py` parses a transcript, matches it to the project strings, writes three local
  files into the project `script` folder, and the gen1 and gsc speaker and scene hooks use the index.
- Measured on the owner's transcripts (counts only): gen1 matched 1,845 of 2,574 records (1,727 exact) and 1,518 of 3,621
  project strings. Dialogue: 477 of 664 lines. gsc matched 2,127 of 4,162 records (1,884 exact) and 2,043 of 7,621
  strings. Dialogue: 1,037 of 1,560 lines. Action lines are author notes and mostly do not match. Not analysed yet:
  why 187 gen1 and 523 gsc dialogue lines do not match (typos, wrapped strings, names, or other text).
- Open: a branch record has no speaker. The index holds one speaker per project string; a string with two speakers
  keeps none.
- Open: the hooks read the index once per project load (`ReadThrough`). Rebuilding the index needs a project reload.
- Open: the build is a command (`python -m plugins.common.gamefaqs_script`), not a menu item.

## Wii Twilight Princess font check (blocked, 2026-10-18)

- The owner's Wii key path is not stored: the Wii slot in `console_keys.json` is empty (the 3DS and Switch slots are
  set). Without it the Wii disc cannot be read, so `res/Fontus/fontres.arc` of the Wii disc is not compared with the GC
  original. Owner action: set the Wii key file in the console key settings.

## Wizard: game images for plugins without an unpack (2026-10-18)

- Done: the wizard refuses a game image that the chosen plugin cannot unpack (`build.run_unpack`), before anything is
  created. Creation is all or nothing; a start-up project that fails or makes no progress for two minutes is given up.
- Done: No More Heroes (`no_more_heroes`, branch `feat/nmh-unpack`) unpacks its Europe disc image (ISO or RVZ) in the
  wizard into `source/` (the owner's `nmh.py` layout, byte for byte) and builds a plain ISO (`wii_iso`). The build
  output matched the owner's script build byte for byte for a visible title edit.
- Done (2026-10-21, `feat/wii-writer`): an RVZ or WIA source builds too. `core/containers/wii_writer.py` writes the
  plain ISO: it copies the raw areas, then seals each partition (hashes H0-H3, the last group's missing clusters as zero
  data, re-encryption with the ticket key); the TMD changes only when H3 changes. Both plugins use this one writer.
  Proof: the MadWorld RVZ, unpacked and built with no edit, gives the owner's original ISO byte for byte.
- Open: a build from an RVZ or WIA takes about 8 minutes (Python hashing and AES of every cluster). Faster sealing only if
  the owner needs quicker builds.
- Open: 16 other plugins with an owner game image have the same gap (3DS, Wii, PS1 games); each needs its own
- Done (2026-10-20, `feat/madworld-unpack`): MadWorld (`madworld`) unpacks in the wizard and builds a Wii ISO copy.
  The owner's `zt/madworld.py` is ported into `plugins/madworld/`. The unpack of the owner's ISO and RVZ matches the
  script's `source\` tree byte for byte (235 files). An unchanged build gives the original ISO byte for byte. A
  visible test edit shows in a private Dolphin copy. Done (2026-10-21): an `.rvz` base builds (see the Wii writer item
  above); the English health-and-safety pictures `strap_*_us.tpl` are unpacked and packed.
- Done (2026-10-21): build warnings (a letter with no picture in the font) are written to `BUILD_WARNINGS.txt` beside
  the result and the Project Manager status line names the first one. Open: a problem-list entry per string.
- Open: other plugins with an owner game image have the same gap (3DS, Wii, PS1 games); each needs its own
  unpacker for the owner's converted source. The baseline in `tests/test_architecture/test_wizard_hooks_declared.py`
  lists them with a reason; a plugin leaves it when it gets a hook.
## Castlevania SotN PS1 fonts (`plugins/castlevania_sotn`, 2026-10-18)

Facts from the USA decomp (`port/sotn-decomp`) and the disc files in `source/`. Offsets are file offsets. No game text.

| Font | File and offset | Format | CLUT (file offset) | VRAM | Drawn by | Editor status |
|---|---|---|---|---|---|---|
| 8x8 menu, names, dialogue | `BIN/F_GAME.BIN` 0x30000 (same bytes in `F_GAME2`, `F_TITLE1`) | CI4 128x128, 16x16 cells | 0x412C0 (index 150) | tpage 0x1E (896,256) | `MenuDrawStr`, cutscene dialogue (`st/cen/cutscene.c`), `BottomCornerText` | registered, round trip exact |
| Damage numbers and words (red) | `BIN/F_GAME.BIN` 0x10000, cells x 32-127, y 64-127 (same bytes in `F_GAME2`) | CI4 128x128, 8x8 cells, 12 x 8 | 0x41640 (index 178) | tpage 0x1A | damage numbers (`dra/7879C.c`) | registered: digit row mapped, word rows free |
| HUD digits (hearts, ST0) | `ST/ST0/ST0.BIN` 0x14448 (cmpgfx `richter_hud`, 128 x 128 4bpp) | CI4, 8x8 cells, u = digit x 8, v 96 | CLUT 0x103 = `BIN/F_GAME2.BIN` 0x40060 | tpage 0x1B | `dra/5F60C.c` `DrawRichterHud`: prims at native (14, 8) and (22, 8) in the fit | preview only (`hud.py`); not editable: a save needs a cmpgfx compressor |
| 12x16 description font (BIOS KROM2) | not on disc: PS1 BIOS ROM at 0xBFC66000 | 1bpp 16x15 source, expanded to 4bpp 12x16 by `func_80106A28` | BIOS data | `LoadTPage` per glyph | item descriptions (`dra/menu.c` `func_800F99B8`), `st/blit_char.h` (pick-up and messages), `st/sel/318CC.c` | not editable; widths need BIOS data |
| 16x16 name entry and file select | `ST/SEL/F_SEL.BIN.pic` (blocks 0 and 16) | 4bpp VRAM blocks | 0x200 | tpage 12 | `DrawString16x16`, UV table `D_8018046C` (`st/sel/318CC.c`) | Textures window only (a picture, not a font) |
| Fallback glyphs (1bpp) | `DRA.BIN` 0xC910 (codes) and 0xC914 (pointers) | 1bpp 16x15 | none | none | `func_80106A28` when the BIOS has no glyph | not registered; glyph data not traced |
| Debug font | `SLUS_000.67` 0x1C218 (128x32 CI4) and `kanjiclut` 0x1C018 | CI4 | 0x1C018 | tpage from `FntLoad(0x380, 0x100)` | `FntPrint` on a CD error only | not in the editor (debug) |
| `font_eu` | PSP and EU builds only (`dra/692E8.c`, `maria/pl_main.c`, `ric/d_18568.c`) | GFX | none | none | not in the USA build | not in the USA build |

- Cutscene bytes are cell + 0x20 (`CS_OFFSET` in `codec.py`); menu bytes are cell numbers. The 8x8 font's chars list is in cell order.
- Copies: 0x30000 is byte-identical in `F_GAME`, `F_GAME2` and `F_TITLE1`. The build (`2_build.bat`, owner-owned) copies the 8x8 font to the other two. The damage page (0x10000) is identical in `F_GAME2` but nothing copies it. Owner decision: copy it or not; verify in game.
- Free room: the 8x8 font has 256 cells, each with a character entry. The 68 `translation_map.json` entries reuse katakana cells (0x66-0x93); those are free only if the US text never draws them (not checked by machine).
- Width checks: the plugin sets no per-line font (`get_string_layout` is not implemented). Lines with the BIOS font are measured with the global map. A fix needs widths from BIOS data, which is not on disc.
- Open: map the damage word rows (string tables); trace the HUD digit `v` table; decide the widths for BIOS-font lines.
- Done (2026-10-18, second round): `copies` writes the 0x30000 font block into F_GAME2 and F_TITLE1, and the 0x10000 damage block into F_GAME2, when the font is saved (`core/font_formats/sources.py`). The owner's `zt/sotn.py` copies only the 0x30000 block; the translation copy carries the damage block to the disc.
- Done: the dialogue window preview (`text_window.py`, `text_preview.py`): 8x8 font, 192 px strip, 12 px line pitch, start x+4 and y+20, four lines, whole-number zoom. Not checked against the game screen.
- Done (third round): each cutscene line records the window place of the last `POS x y` (op 7, `CSOP_SET_POS`) before it (`script.place_before`, `doc.Line.place`). The preview reads the selected line through `main_window.data_store` and the rules (`get_dialogue_place`). Default place (60, 28) is the POS of `ST/CEN/CEN.BIN`.
- Done (sixth round): the ST0 hearts digits are fitted and drawn in the preview (see the HUD row above). The `F_GAME.BIN` 0x38000 row was the Alucard HUD guess, not the ST0 sheet.
- Done (fourth round): the dialogue origin is fitted to `owner_02_dracula_dialog.png` (ST0 line, POS 60, 36): body x = startX + 12, y = startY + 5, 12 px lines. The decomp rule (startX + 4, startY + 20) does not fit that frame. One frame only: confirm with a second dialogue frame. Mismatch on the body region at display scale: 3,476 of 73,500 px (4.73 %: 787 owner-only, 2,689 preview-only; part of the preview-only count is the capture's soft scaling).
- Done (fifth round): the speaker name is drawn in the same 8x8 font. The decomp fixes its x at 0x38 (`src/st/cutscene_actor_name.h`); the fit gives x 56 and y = startY - 12 (decomp: startY + 6). Mismatch on the speaker region: 417 of 7,350 px (5.67 %: 62 owner-only, 355 preview-only).
- Open: the menus. The equip frame (`owner_04`) has 8x8 item names and stats, a console-font description line at the bottom, and large ATT and DEF letters. The system frame (`owner_05`) and status frame (`owner_06`) are similar. Not drawn; no fit yet.
- Done (sixth round): owner_02 shows hearts 30 in the box, not HP. The earlier fit against `F_GAME.BIN` was the wrong sheet. Fit now: `richter_hud` in ST0, 7 of 240 cells differ (2.9 %). The hearts start value is not traced: the preview shows 30.
- Open (sixth round, prologue pictures): both files are `sotn_blocks` 8bpp: 0x2000-byte blocks of 64 x 128, block `i` at column `(i // 4) * 2 + i % 2` and row `(i // 2) % 2` of a 1024 x 256 sheet (`core/texture_formats/sotn.py`). `F_PROLO0.BIN` = VRAM rows 0-255 (castle, moon, CASTLEVANIA letters); `F_PROLO1.BIN` = VRAM rows 256-511 (the bridge; the caption quads read pages 0x98-0x9E there). The CD read at LBA 0x62D6 (0x80000 bytes) is F_PROLO0 then F_PROLO1 (LBA 0x6356). The caption glyphs are not in either file: no glyph of the owner's frame was found in the decoded sheets. Scroll reached in a private DuckStation copy: New Game, name, then `g_GameState = 7` (Game_PrologueEnd) with `g_GameStep = 0` in a save state runs `PrologueScroll` (RAM 0x8003C734, 0x80073060). Not editable yet; the unpack (`zt/sotn.py` `PICTURES`) still lacks `F_PROLO1.BIN`.
- Done (eighth round, caption text source): the scroll text is ST0 data, not pixels. `ST/ST0/ST0.BIN` 0x2C58 holds the English script (the decomp's `prologue_script_en`): ASCII; `01 xx` = line break with an x offset; `02 xx` = page break; `00` = end. `src/st/st0/3101C_psx.c` (`func_801B1298`) draws each glyph with `func_80106A28` (the console BIOS 12x16 font, full-width Latin codes) into VRAM at (startY, nextLineX * 16), so the glyphs are not on the disc and the Font Editor cannot edit them (same as the BIOS font of the menus: `psx_bios` console key). Editable path: a text kind for ST0 `prologue_script_en` in the plugin (same length per line; the BIOS font for the preview). Proof: the scroll state's RAM copy of the text was edited from `Richter mysteriously vanished.` to uppercase (same length); the scroll shows the uppercase line (reports/proof). No disc change, no PICTURES change needed (ST0 is unpacked).
- Open: BIOS widths: not measured. The console font glyphs exist only in the BIOS ROM, not on the disc, so the widths cannot be read from the disc. A measurement needs one screenshot per glyph.
- Out of scope: the prologue text (`owner_03_intro_text_512.png`) is picture text in the 512 mode; the menu frames (`owner_04` to `06`) use the 8x8 names and the console font for the help line. The preview draws no menu yet.
- Not editable: the US build has one fallback glyph (code `'鬱'`, `dra/66590.c` `D_800AC910`, one 30-byte bitmap in code data). The other nine entries are built only for non-US versions.
- Open: DuckStation comparison not done. A private DuckStation copy reaches the Richter opening stage and the pause menu; walking right with a held key did not move Richter. The throne-room dialogue (owner's proof shot) was not reached.
- Open: BIOS-font widths (descriptions, messages) are not measured. Those lines keep the global widths; no screenshot of an item description yet.
- Open: the Alucard HUD digits (`DrawHud`, tpage 0x1F, `DrawHudSubweapon` u = digit x 8 + 0x20) are not registered; no Alucard HUD frame checked yet.
- Done (sixth round): the Shift-JIS menu line (item description, help line) in the 12x16 BIOS font. The KROM2 table starts at BIOS file offset 0x66000 (BFC66000) for the range 0x8140-0x84BF; the glyph index follows the PSP port's index mapper (checked on full-width 'A' and 'a'). `plugins/castlevania_sotn/menu_text.py` ports `func_80106A28` (expansion) and `func_800F99B8` (ink advance: leading empty byte columns trimmed, last ink byte column, +1 for a high-nibble pixel, +1 when under six columns; a byte is two pixels). The BIOS file comes from the Console keys slot `psx_bios`; no BIOS data is shipped.
- Fit at 2x on owner frames (Dice = 2 x overlap / (template + frame ink), 1 is equal): `owner_04` description "Black cape for vampires" at (180, 565): Dice 0.77, 1,019 of 2,273 template ink pixels differ. `owner_05` help line "Sound settings" at (171, 567): Dice 0.76, 727 of 1,594 differ. Ablation on owner_04: without the high-nibble rule Dice 0.50; without the minimum-one rule Dice 0.54; nibble order swapped Dice 0.56. The mismatch counts include the frames' soft scaling.
- Open: the BIOS ranges 0x8540-0x8796 and 0x889F-0x9872 are not in the port (their tables are at other BIOS offsets, not traced). Those codes draw blank and are counted in the preview note.
- Open: the menu screens are not drawn: the equip list, STR / CON / INT / LCK and the large ATT / DEF letters (`owner_04`), the system and popup menus (`owner_05`), the status labels and command box (`owner_06`). Positions come from `menu.c` (`func_800FAD34`, `ShowText` row 2); the on-screen origin of the line is fitted, not traced from the draw call.
- Done (seventh round): `plugins/castlevania_sotn/menu_screens.py` holds the menu layout as the draw calls give it (`MenuDrawStats` for the equipment overview and the status, `MenuSystemDraw`, `MenuSoundConfigDraw`, the US `func_800F8754` command box, `func_800F5AE4` info bar, `func_800F5E68` highlight, `MenuDrawLine` border). The preview draws the first line of a BIOS-font line at its traced place on a menu panel.
- Fit on owner frames (sx 2.000, sy 2.50 on owner_04 and owner_06, sy 2.49 on owner_05; the same display mapping on all three). Each kind scored on its own offset: Dice sharp / blurred / NCC soft, differing pixels (sharp) of template ink. owner_04 equipment overview: stats 0.747 / 0.790 / 0.794 (868 of 1,900); names 0.896 / 0.960 / 0.980 (933 of 4,884); ATT/DEF numbers 0.898 / 0.930 / 0.981 (88 of 472); info bar 0.880 / 0.879 / 0.965 (627 of 2,882). owner_06 status: stats 0.875 / 0.910 / 0.973 (355 of 1,582); ATT/DEF numbers 0.882 / 0.922 / 0.982 (100 of 472); command box 0.580 / 0.612 / 0.625 (1,460 of 2,464, border and highlight not yet fitted); status labels 0.467 / 0.471 / 0.514 (its box also holds the unrendered big letters, command box and portrait edge, so not a clean number). owner_05 system rows 0.782 / 0.823 / 0.817 (989 of 2,470); sound popup 0.881 / 0.958 / 0.969 (165 of 770); info bar 0.868 / 0.868 / 0.962 (454 of 2,042).
- Description Dice: the earlier 0.77 used a vertical scale of 2.0; the line's ink span (35 px for 14 native rows) fits 2.5. Blur does not change the info bar (0.880 to 0.879); it does change the 8x8 text (stats 0.747 to 0.790, system rows 0.782 to 0.823).
- Done (eighth round): the `g_MenuStr` table is `DRA.BIN` file offset 0x8258 (address 0x800A8258; DRA load address 0x800A0000): 110 little-endian pointers. Every pointer equals a layout string offset (110 of 110), and the decoded names match the draw calls (0 ALUCARD, 1 STR, 12 HP, 85-90 the category labels with leading spaces, 92 Equip to 96 Familiars). `menu_strings.py` reads the table from the source DRA.BIN; the preview keys the selected DRA line by its layout offset to its slot and draws the word at the traced place (status, system rows, the popup and command windows with their fitted origins). The preview shows one word on its panel; the other words of a screen are not drawn with the project's text yet.
- Open: the big 12x16 ATT and DEF letters (`func_800F66BC`). Facts: the US strings are `_S2("ＡＴＴ")` and `_S2("ＤＥＦ")` (codes 0,1,1 and 2,3,4); each letter is a 12 x 16 cell at u = (code & 0xF) x 12, v = (code >> 5) x 16 in texture page 6 or 7 (code bit 4), CLUT 0x1A1, drawn with colour 0x40. The texture that holds them is not identified: it is not one of the 8x8 font sheets (`font_sources.json`), so it is not registered. Next: find the VRAM upload of tpage 6/7 for the menu (the same page as the info bar).
- Open: the sound popup origin is fitted (cursor about (170, 114)); the popup's own scoring gave Dice 0.88 sharp, 0.96 blurred, but a joint fit with the system rows scored it only 0.16 and was discarded in favour of the per-kind placement. The popup and command box origins depend on the window state (`ctx->cursorX` and the animated `w`/`h`); they are fitted, not traced.
- Open: the command box highlight width and the window size are fitted (the decomp uses the animated window `cursorW`/`cursorH`).
- Open: BIOS ranges 0x8540-0x9872. The English menu lines use only 0x8140-0x84BF; one line of the file-select block uses 16 kanji from 0x8ABB to 0x97CD. Range 0x8540 is unused. Not traced.
- Done (ninth round, prologue caption): the caption is the last block of `ST/ST0/ST0.BIN` (`prologue_script_en`, PSX branch, script at 0x2C58 to the end byte at 0x3120). `plugins/castlevania_sotn/scroll.py` reads the lines (text, `01 xx` / `02 xx` breaks, `00` end); each editor line keeps its break's x offset (`Line.x`, kept on save); `{PAGE}` at a line end is a page break. The script pointer is read from the draw code (`lui $a0, 0x8018` / `addiu $a0, $a0, 0x2C58` at file 0x312FC), so `parse` follows it. A script that fits the old 1228 bytes is written in place; a longer one moves to the spare range 0x10C30 and the pointer is rewritten. Byte-exact round trip on the real file (test in `test_rules.py`, real-data).
- Done: the lead-byte reader. `func_801B11E8` (file 0x311E8) maps one byte to a Shift-JIS code and is called from both draw loops (0x31380, 0x31640); its first word is replaced by `j` to a 96-byte cave at file 0x1AB30 (spare; the build reserves it). The cave reads a second byte for a lead byte 0x81-0x9F or 0xE0-0xEF from `g_Dialogue.scriptCur` (RAM 0x801C24CC) and tail-calls the BIOS glyph function. Written only when the caption holds a Shift-JIS code. Assembled with keystone (`.set noreorder`), decoded with capstone; the cave bytes are in `scroll.py` (`CAVE_HEX`).
- Done: Ukrainian in the caption. Drawn by the BIOS KROM2 table: all Russian Cyrillic in cp932 (А-Я, а-я), Latin for І and і (`codec.SJ_LATIN`), ASCII. Not drawn: Ї, Є, Ґ (no glyph in the BIOS table; written as `?` with a missing-character warning). The draw spacing is fixed (12 px a glyph, 8 px a space), so Cyrillic and Latin advance the same.
- Done: caption preview (`text_preview.py` `_render_caption`, `scroll.render_page`): the page of the selected line on a 512-pixel panel, the BIOS 12x16 glyphs at 4 px a halfword, a 22 px line pitch, a sprite offset of 32 px, and the game's wrap rule (no glyph starts in [224, 256) px; the cursor moves to 256). Fit to `owner_03_intro_text_512.png` (page 1, seven lines): screen = 32 + 1.4316 x panel x, 93 + 2.5 x panel y, normalised correlation 0.49 (blur 1.0) over the game area; the centred lines and the 22 px pitch match by eye.
- Done (proof, private): the disc build (`zt.py build` on a private workspace with the plugin's `translation/ST/ST0/ST0.BIN`) writes the file; a private DuckStation state (`SLUS-00067_1`, mid-scroll at line 9) was given the new ST0 bytes in RAM (only the changed bytes, the cave and the moved pointer), its `scriptCur` moved to the relocated line 9, and the header's frame size updated. Loading it shows three Ukrainian lines drawn by the game's own routine. Not a cold boot: a normal New Game run plays the flyover and gameplay without the caption text in this session's sampling (every 4 to 6 s).
- Open: `scriptCur` in a save state points into the old script; a state from a different scroll position needs the same mapping (line index, then the new line's offset). Not automated.
- Done (tenth round): Ї Є Ґ ї є ґ in the caption. Six private Shift-JIS codes `0xF040`-`0xF045` (`codec.SJ_PRIVATE`, user area) stand for the letters; the reader (`CAVE`, 228 bytes at file 0x1AB30) takes a lead byte 0xF0-0xF9 too, and for the six codes expands a glyph of the table at file 0x1B210 (6 x 32 bytes, 1 bit a pixel, 16 rows of 16-bit words) into a 96-byte scratch at 0x1A930 in the BIOS 4-bit format, and returns that. The table is not a text region: a save keeps the owner's glyphs when it merges into the translation copy. The default glyphs are placeholders: И, Е and Г with marks (Ї two dots, Є a hook, Ґ a tick); the owner redraws them.
- Done: Font Editor source "Caption letters Ї Є Ґ" (`font_sources.json`, `texture_grid` over `ST/ST0/ST0.BIN` with the texture format `glyph_bits`, cells 12 x 16, chars `ЇЄҐїєґ`).
- Done: width check `SOTN_CAPTION_WIDTH` (`problem_analyzer.py`, rules `caption_too_wide`): a caption line of `advance_px` (12 a glyph, 8 a space) wider than 512 - 4 x its x offset is flagged; a caption line gets only this check (the generic checks use the 8x8 widths). Not checked: the game's wrap rule (a glyph cannot start in [224, 256) px) and the line's place on screen.
- Open: the preview draws the placeholder letters, not the table of the project's file; the owner's redrawn glyphs appear in the game, not yet in the preview.
- Done (proof, private): the state patch of the previous proof, with the line `Їжак, Єнот, Ґанок.` (line 13 of the caption) rebuilt through the shared disc build: the frame shows the three words with the placeholder glyphs (И, Е, Г shapes with the marks).
- Open: the first caption line's x offset (0x16, `func_801B101C`) is in code, not in the script; the translator cannot move it.

## Lunar SSSC voice clips and opening subtitles (`plugins/lunar_sssc/voice.py`, `xa.py`, 2026-10-20, branch `feat/lunar-audio`)

- Done: the opening monologue is XA audio on disc 1 (`_AUDIO.XA` file 1, channel 8, track sectors 18116 to 22516, 276 slots, 29.44 s budget). The game starts it at New Game (`Setmode 0xC8`, `Setfilter File=1 Channel=8`, `ReadS 04:03:33`). No text on screen during the cliff scene (private DuckStation run).
- Done: codec (`xa.py`, filter 0 only, mono 37.8 kHz), slot fit (shorter padded, longer refused with the seconds over), in-place sector write (only slot sectors change), round trip on a disc copy with a synthetic tone.
- Open: the script op or handler that starts the monologue is not identified. `TEXT000.DAT` (boot script, not unpacked) is the first candidate; the interpreter opcodes need a disassembly of the handler at SLUS_006.28.
- Open: subtitles. No subtitle op exists yet. Plan: a message op with `{end}` (no wait) placed at the trigger, one message per clip, or a timed text box if the interpreter has a wait op. Blocked on the trigger op above.
- Done: the voice hooks (`get_voice_clips`, `export_voice_clip`, `import_voice_clip`, `apply_voice_clips`) in `BaseGameRules` and `plugins/spec.py`, the Tools action "Voice clips..." (`voice_dialog.py`, jobs in a `WorkerThread`), the Ukrainian strings, the wiki paragraph (EN, UK). Not yet run in the app window (only the offscreen dialog test).
- Open: the build step does not call `apply_voice_clips` yet: `zt/lunar.py` (outside this repo) must call it on each build .bin.
- Open: `docs/PIPELINE_ROADMAP.md` and the AI plugin prompt Q8 do not mention the voice hooks yet (checklist item 4).
- Open: quality. Filter 0 gives about 1 024 units of error on a 6 000 peak. Release voices need psxavenc (external, official source) or filters 1 to 4.
- Open: Eternal Blue (`V.XA`) and Silver Star Harmony (loose AT3) are not mapped.

## Lunar audio, next steps (2026-10-21, branch `feat/lunar-audio`)

- Open: the start op of the monologue (file 1, channel 8) is not found. PCSX-Redux (official dev build from distrib.app, sha1 checked) does not start in this environment: the process runs, opens no window, runs no Lua and writes no log. Needs another way: a fixed build or machine, or a static MIPS trace of `SLUS_006.28` (CD command write to 0x1F801801, then the callers that reach the script interpreter).
- Open: per-line subtitles depend on that start op. Not built.
- Open: Eternal Blue `V.XA` channel map (which op or table selects channel and offset) not found. The clip model already carries a rate (18900 Hz for `V.XA`).
- Open: Silver Star Harmony AT3 voices: decode only. FFmpeg's ATRAC3plus decoder can read the 401 files (RIFF, format tag 0xFFFE, ATRAC3plus GUID). No open ATRAC3plus encoder is confirmed; the atracdenc sources disagree, so it is not relied on. Leaked Sony tools are not used.
- Known failing test, not from this branch: `tests/test_ui/test_project_manager/test_dialog.py::test_registry_projects_appear_with_last_opened_first` fails on base commit fb1ed707 too.
- Open (2026-10-21, PCSX-Redux CLI): `pcsx-redux.main -cli -portable -debugger -interpreter` (the dynarec CPU never fires breakpoints; `-debugger` alone does not) runs Lua, Exec and Write breakpoints fire, at about 30 fps. The boot reaches the game (CD read at frame 472, `SLUS_006.28` runs) and then spins in a loop at 0x80094B90 that waits for flag 0x800B7970 (BIOS writes it once, frame 1050). Pad overrides (START/UP/CROSS, 10 and 40 frames, from frame 1700 to 6000) do not move the game past that loop, and no further CD command is written. BIOS scph5501 and scph1001 give the same result. The static scan finds no direct store to 0x1F801800-03 in `SLUS_006.28`: the CD registers are reached through a pointer table at file offsets 0xA5AB0 onward.
- Open (2026-10-21, DuckStation GDB, private copy): the GDB stub works (`[Debug] EnableGDBServer = true`, `GDBServerPort = 2345`): `Z0`, `Z2` and `c` answer; stop replies `S05`/`T05watch:1f801801`; `g` gives 73 little-endian words (sp = word 29, ra = 31, pc = 37). The CD command store is at RAM 0x800916C4 (`sb s1`, base r2): it writes command bytes 01, 0A, 0C, 13, 14, 02, 0E, 06, 09, 15, 0B, 1B. Setfilter (0x0D) is not hit yet: with a breakpoint on that store the game stalls after 40 to 60 s (frequent stops during the title poll pause the pad input, so the key presses are lost). Without breakpoints the New Game path runs. Keys: arrow keys need the extended bit; the keys start after the "System booted" line.

## Lunar SSSC opening subtitles (`plugins/lunar_sssc/voice_subtitles.py`, 2026-10-21, branch `feat/lunar-audio`)

- Done: the clip start is script op 0x0053 at TEXT001.DAT offset 0x444E (RAM 0x801DCB80 + 0x444E). The first Setfilter (file 1, channel 8) of a New Game run fires inside that op, with the script cursor at 0x4450 and the clip id 0x3E in gp+0x8AE. The op after it is 0x0052 (argument 0x3F); the voice wait is op 0x0054.
- Done: block "Voice subtitles" (8 lines, one per speech segment). Times in `voice_subtitles.SEGMENTS` come from `voice.speech_spans` on the decoded clip (0.05 s RMS windows, 0.05 fraction, silences under 0.4 s joined, spans under 0.5 s dropped), in 60 Hz frames. Each line is a message with pause controls `{F8:nn}` and `{close}{end}` (no button wait), placed between the clip-start op and op 0x0052. Empty lines add nothing; an unedited file is rebuilt byte for byte. Synthetic tests: `tests/test_plugins/test_lunar_sssc/test_voice_subtitles.py`.
- Done: cold boot of a disc built by the shared `zt.py build` (private workspace copy, same steps as `2_build.bat`). The unchanged control disc reaches the menu and New Game. The disc with the subtitle TEXT001 shows the test lines in order during the cliff monologue, with no RAM patch. Lines appear about 18 s after New Game (the trace shows the clip start inside that window).
- Open: the clip start to first line offset is not measured in game frames. DuckStation has no audio dump, so the speech onset in emulated time is not read. The line starts are relative to op 0x0053; the XA buffering delay (Setloc to first sector) is not modelled.
- Open: the 8 line texts are translator work. `zt/lunar.py` (outside this repo) needs no change: it reads the saved TEXT001 from the translation folder.
- Open: `{F8:nn}` as frames at 60 Hz comes from the proof, not from a full disassembly of the pause control.

## Lunar SSSC subtitle timing (`subtitle_timing.py`, `subtitle_timing_dialog.py`, 2026-10-21, branch `feat/lunar-subtitle-timing`)

- Done: cue times are whole frames (start, end, pauses are the gaps; box closed in the gap); a clip offset in frames; the file `translation\voice\subtitle_timing.json` (missing file = built-in timing). Editor: Tools → Voice subtitles timing... (waveform blocks with drag, table, Play with a game-like box, ±1 frame and ±0.1 s nudges, split and merge, reset to speech spans, save).
- Done: build of the messages: each pause after `{close}` inside the previous message, so the box is shut in the gap. Verified in a private DuckStation copy (muted): intro cues show in order, box closed between cues, Nall's portrait box after the monologue (screenshots kept local; they show game and FAQ text).
- Done: English source lines of the monologue written into the workspace source TEXT001 (8 lines, from the GameFAQs FMV Transcript by Opylex, faqs/48349); "*sigh*" written as "(sigh)" because the game's table has no "*". Credit in the workspace README_UA.txt.
- Open: the default cue split and text are judged by the reading-speed check only (20 characters a second). The last default cue (8) has 140 characters in 4.75 s and is flagged; the owner decides whether to split it (the timing editor's split adds a row, the translator then writes the second half).
- Open: timing problems are shown in the editor's dialog only; they are not yet listed in the main window's problem list (needs a problem definition and an issue scan hook).
- Open: the build step (`zt/lunar.py`, outside this repo) does not apply the translated voice WAV (`apply_voice_clips`) yet; the subtitle lines do work without it.
- Open: the timing file is saved with the project's translation folder; a change needs a project save before the build (the editor says so). The timing dialog's audio playback uses Qt Multimedia; no sound check on the owner's PC yet.
- Open: the emulator arrow-key input in the owner-workspace DuckStation hidden-desktop script sends arrow keys without the extended-key bit (menus ignore Up and Down). A patched copy is in the scratch folder only; the shared script is not changed.
## Lunar SSSC dialogue preview (`plugins/lunar_sssc/dialogue_preview.py`, `dialogue_panel.py`, 2026-10-21, branch `feat/lunar-preview`)

- Done: the message window (rows 160-223, full picture width), the portrait at (7,152) (64x64), the text origin (x 80), the game font (`SLUS_006.28`, 16x16 glyphs), pages (`{page}`, `{clear}`, `{close}`, `{end}`), lines (`\n`, three to a page) and the layout problems (too many lines, a line wider than the window). Measured on one native 1x capture of the USA disc (DuckStation software renderer, uncorrected internal screenshot). Tests: `tests/test_plugins/test_lunar_sssc/test_dialogue_preview.py`, `test_dialogue_panel.py` (synthetic data only).
- Done: portrait mapping. `{FA:xx}` is a face number; the 16 ID bytes of each `FACE_nnn.TIZ` name the frame of each number (frame = position). `{FA:6E}` = `FACE_022.TIZ` frame 4 (exact match on the capture: index-to-colour purity 1.0000, 46 indices, 1976 pixels).
- Done: `FACE` members are raw deflate after a 32-byte header; the preview inflates them. Copies of `FACE_*.TIZ` and `PEO.PAL` are in the workspace `source\LUNADATA`. `zt\lunar.py` (outside this repo) now copies them on unpack (`unpack_raw`); its backup is `zt\lunar.py.bak_lunarpreview_20261021`.
- Done (2026-10-21): portrait colours from a reference sprite sheet, `scripts/lunar_portrait_colours.py` writes the table `plugins/lunar_sssc/face_palettes.json` (owner allowed the table in the plugin, 2026-10-21). 106 of 108 non-empty frames match the sheet; `FACE_017.TIZ` frame 2 and `FACE_024.TIZ` frame 0 are not on the sheet (no match with flips or a 180-degree turn). 3351 of 3364 used indices have a colour; the rest use `PEO.PAL`. The sheet holds 5-bit channels times 8; the table holds the console's widening `(v << 3) | (v >> 2)`. On flat areas of Nall the table matches the native capture within 1 unit (4 indices, 363 pixels). Thin outline pixels still differ from the 2.5x screenshot (blur and sub-pixel offset).
- Open: the thin outline pixels of the portrait still differ from the 2.5x native screenshot (blur and sub-pixel offset).
- Open: the window band is the game's scene under a translucent dark strip. The preview draws black at alpha 128 (about half the scene brightness, estimated from the row means of the native capture: about 155 above the band, about 75 inside) over a neutral grey backdrop, because it has no scene. The scene itself is not drawn. The box edges and the line pitch (16) and right text limit (316) come from one capture; not checked on three-line pages.
- Open: speaker names. Only `{FA:6E}` = Nall is checked on screen (`plugins/lunar_sssc/speaker_names.json`). The party-name table (`SYSTEM.DAT` table 0, slots 1-12: Alex, Nash, Jessica, Mia, Kyle, Luna, Ramus, Ghaleon, Laike, Tempest, Alex, Nall) is not linked to face numbers yet.
- Open: `{FB:xx}` (second speaker, right side of the window) is not drawn. `{FC:xx}` colours and the glyph outline are not drawn.

## Zone of the Enders: The 2nd Runner (PS2, `plugins/zoe2_ps2`, 2026-10-23, branch `plugin-zoe2`)
- Done: `ZOE2/STAGE.DAT` (SLUS_205.45) is read: the header and the stage index are XOR-coded word by word (key from the build time and the stage-name hash `StrCode32`), a group is one zlib stream XOR-coded with a key from its own first word (key schedule from Joy-Division/ArmsDepot `dat-extract_enc.c`); `sound` groups are stored plain. All 110 stages rebuild byte for byte (`stagedat.stage_bytes`); unchanged groups keep their original blobs and padding.
- Done: text = the strings of the 110 stage scripts `<stage>.scx` (byte code with inline NUL strings; the code points at a string with `80 b0 c2 <u32 file offset>`). About 10,000 strings; a longer string is appended to the script's end and every pointer to the old one follows; code never moves. All 110 scripts read and write back byte for byte; an edited line rebuilds and reads back on the owner's disc (one line differs, the other 109 scripts are equal); a no-change build is a byte-identical copy.
- Done: `|` is a line break, `80 7c` a break inside a text, `83 02` / `83 04` button pictures; other control bytes are `{xx}` tags.
- Done (2026-10-23): emulator proof in PCSX2 2.8.2 (portable, PS2 BIOS v1.6 SCPH39001 from `roms/bios`): the rebuilt disc boots and plays the intro and title. On the new-game difficulty screen (`ntitle.scx`, description line under the highlighted level) an in-place line (`EASY` -> `EZ`), a moved line (`NORMAL` -> `NORMAL - PICORIPI TEST`) and, with 9,000 bytes of incompressible text in an unshown debug label, a relocated STAGE.DAT (LBA 1213 -> 1264880, size +2.6 MB, the changed stage appended) all show; the original disc shows `NORMAL` in the same place. The game's own zlib reader takes the level-9 stream with the forced `78 9c` header and finds STAGE.DAT by its directory record. Not shown: a story scene, a mission, the tutorial boxes, memory card messages. The menu labels EASY / NORMAL / HARD themselves are textures, not script text.
- Open: a string is found again by its looks (`scx.is_text`: printable ASCII, a letter, not a resource name). Cyrillic needs a byte code in the game's font first; until then non-ASCII letters are written as `?` and logged.
- Open: the Latin message font is not located. `.fnt` (`1b4d4910`, one per stage, 16 bytes `SLUS` placeholder in 51 stages) is a 2 bpp 24 x 24 kanji set (a 16-byte-free table of 288-byte glyphs, 57-61 glyphs in the stages that have one): Japanese leftovers, not the English font. No 8 x 8 ASCII bitmap is in the ELF (`SLUS_205.45` holds only libc data) or in the stage overlays (`nocache/*.bin`, MIPS code and data, 88 KB - 1.8 MB). Needs a runtime watch of the text draw (PCSX2 debugger or the recomp session's trace).
- Open: film and polygon-demo subtitles are not in the project: `MOVIE.DAT` (14 movies, about 1,420 lines) and `DEMO.DAT` (about 190 lines) hold records `u32 start frame, u32 end frame, i32 speaker id (0xffffeab6, 0xffffbb4b, ...), u32 field, text`; a record occupies 16 + the text with its NUL padded to 4 bytes, and the records follow each other (`80 7c` is a break). The fourth word is not the text size (it differs from it in every sampled record; maybe a display width, unverified) and the third is a speaker id, so the ZOE1 `subtitle-convert.c` layout `(start, end, textLength, textId)` does not apply. A record sits behind a header of 0x14 bytes (`04 00 00 00`, a size, the first start frame, 0, a size) inside the movie or demo data, so a longer text needs the container sizes rebuilt; a text that fits its padded size could be patched in place once the fourth word is understood. A reader and writer are the next step.
- Open: other text not read: `nocache/*.bin` (overlay code; debug strings such as "by Satoyoshi"), `MODULES/` (IRX), `VOX.DAT` (voice, SPU2 audio, out of scope), the `.o2d` and `.tex` UI pictures (the `.tex` layout is documented in `tools-zoe/tex-to_image.c`: 4/8 bpp PS2 palette textures).
- Open: widths and window sizes are not measured; the editor uses default widths.
