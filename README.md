# HcomUart

PyQt6 serial assistant for Windows.

## Run

```bat
pip install -r requirements.txt
python main.py
```

or double-click `run.bat`.

Config and quick commands are stored in `~/.hcom` (on Windows: `C:\Users\<name>\.hcom`).

## Features

- Serial parameters: port, baudrate, data bits, stop bits, parity, flow control.
- Receive view: text, HEX, HEX + text, timestamp, auto scroll, clear and save.
- Send view: normal text, HEX, CRLF append, send-after-clear.
- Timed send: independent timed content and interval.
- Quick commands: grouped commands, text/HEX, CRLF, import/export JSON.
- Control lines: RTS, DTR, CTS, DSR, DCD status display.
- Light and dark themes with config persistence.
- High-performance waveform display through pyqtgraph:
  - Rolling 8-channel samples: `S,ch0,ch1,ch2,ch3,ch4,ch5,ch6,ch7`
  - Full-frame refresh: `F,ch,x0,dx,y0,y1,y2,...`
  - Binary full-frame FFT: `128 payload bytes + FF FF`, selectable as `u8/s8/u16/s16/u32/s32`.
