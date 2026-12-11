# AGENTS.md

Windows-only PyQt6 serial-port assistant with a waveform viewer. All application code is in `main.py` (~1.9k lines); there is no package layout, test suite, linter, or CI config. UI text is Simplified Chinese — keep new labels/messages consistent.

## Commands

```bat
pip install -r requirements.txt
python main.py                                :: run (blocks until window closed)
python -m py_compile main.py                  :: only available "test"; no test suite exists
```

Build the exe with `build_exe.bat`. PyInstaller is **not** in `requirements.txt`; install it first (`pip install pyinstaller`). The bat sets `QT_API=pyqt6` because PyQt5/PySide6 are also installed in this environment and PyInstaller otherwise aborts on multiple Qt bindings. It runs PyInstaller directly, which regenerates/overwrites `HcomUart.spec`; add new bundled files to its `--add-data` lines, or PyInstaller will drop the hand-written `datas` entries.

## Architecture

- `SerialWorker(QThread)` is the only code allowed to touch the port. UI writes, RTS/DTR changes, and close requests go through its `_commands` queue (`write()`, `set_rts()`, `set_dtr()`, `stop()`), never direct calls.
- `PortScanner(QThread)` polls ports once a second; `MainWindow.on_ports_changed` defers updates while the port is open or the combo is dropped down.
- Receive path: `on_data_received` -> queues (`receive_display_queue`, `wave_rx_queue`) -> `flush_receive_display` timer (30 ms) and `update_wave_plots` timer (`WAVE_TIMER_MS`, 20 ms). Parsing runs on the GUI thread when the timer fires; don't add blocking work there. The serial worker coalesces reads before emitting (`SERIAL_BATCH_BYTES`/`SERIAL_BATCH_SECONDS`), and `process_wave_queue` consumes at most `WAVE_QUEUE_CHUNK` per tick.
- Plot repaints are capped by `WAVE_REFRESH_MS` (18 ms, ~50 fps) and only happen while a plot tab is active. Keep the threshold below `WAVE_TIMER_MS` or timer jitter silently halves the frame rate. Each frame is min/max-downsampled to roughly the plot width (`WaveBuffer.rolling_pixels`, `downsample_minmax`) and auto-axis ranges update at most every `WAVE_AUTO_AXIS_INTERVAL` — keep this model when touching the plotting code; the naive "redraw all points every tick" approach saturates the GUI thread.
- Wave parsers are independent and both fed from the same bytes: `BinaryFrameParser` (fixed-length frames ending `FF FF`) and `WaveParser` (text lines). Text parsing is gated by `looks_like_text_wave_data`.
- The app builds all widgets in code; there are no `.ui`/`.qrc` files. `pg.setConfigOption("useOpenGL", True)` is best-effort (wrapped in try/except).

## Config and data files

- Runtime state lives in `USER_CONFIG_DIR` (`~/.hcom`): `CONFIG_PATH` and `COMMANDS_PATH` are read at startup and rewritten in `closeEvent`. `prepare_user_config()` creates the directory and copies any `hcom_uart_config.json`/`quick_commands.json` found next to the app (`APP_DIR`) into it once, so old settings survive the move; the repo-root JSONs are now only migration sources, not the live files.
- `load_json` merges defaults over the file (`default | data`). Adding a setting means editing `DEFAULT_CONFIG` plus `restore_config()` and `collect_config()` — otherwise it silently won't persist.
- `normalize_commands` rebuilds each command with only `name/content/hex/crlf`; extra keys are dropped on load/save.
- Encoding names mix UI Chinese and logic: `"原始字节"` -> `repr(bytes)`; everything else maps through `resolve_encoding` (GBK unless UTF-8/ASCII). Theme is stored as `light`/`dark` but displayed as `浅色`/`深色`.

## Packaging paths

`sys.frozen` selects `APP_DIR` (exe directory) vs `RESOURCE_DIR` (`_MEIPASS`, read-only). Config/commands are read and written in `USER_CONFIG_DIR` (`~/.hcom`), never `APP_DIR`; icon and `wave_protocol_demo.c` come from `RESOURCE_DIR`. Any new bundled resource needs a `RESOURCE_DIR` lookup and a `--add-data` entry in `build_exe.bat`.

## Waveform protocol

- `S,ch0,...,ch7\n` — rolling 8-channel sample; bare 8-token comma lines also accepted.
- `F,ch,x0,dx,y0,y1,...\n` — full-frame refresh (`;` also accepted as a separator).
- Binary FFT frame: 128-byte payload + `FF FF` terminator; frame length/type/endianness are configurable in the UI.
- `wave_protocol_demo.c` is both the user-facing protocol doc (shown in the "C Demo" tab) and the build-embedded sample; keep it accurate when changing parsing.

Treat `dist/`, `build/`, `__pycache__/`, and `_move_test/` as generated artifacts; never hand-edit them.
