# Byte — a living desktop hamster for Windows 11

A tiny nerdy hamster lives on your taskbar. He walks around, turns around when he
reaches the edge, changes his mind halfway down the taskbar, sleeps when you
leave your desk, reads whatever you copy and complains about it, and can be
picked up and thrown.

![Byte](build/contact_sheet.png)

## Run it

```
pip install -r requirements.txt
python main.py
```

There is no build step — it runs straight from the source tree on Windows 11.
The app is fully offline: no network calls, no API keys, nothing to configure.

Quit it from the tray icon (right-click the hamster in the notification area →
**Quit**).

### Requirements

* Windows 11
* Python 3.10+ and `PySide6` (`pip install -r requirements.txt`)

## What he does

| Behaviour | How |
|---|---|
| Lives on the desktop | Frameless, transparent, always-on-top `Qt.Tool` window; `WS_EX_NOACTIVATE` so he never takes focus or interrupts typing |
| Clicks pass through the empty space | `WS_EX_TRANSPARENT` is toggled from a 25 ms timer based on whether the cursor is over an opaque sprite pixel — the hamster stays grabbable, the corners of his window don't exist |
| Walks the taskbar | Taskbar geometry comes from `SHAppBarMessage(ABM_GETTASKBARPOS)`, so a side-docked taskbar works too. He idles, walks, turns at the edges, and reverses direction at random |
| Drag and throw | Grab him and move the mouse; he follows. On release he falls with gravity, keeps the throw momentum, bounces once on a hard landing, squashes, and gets back up |
| Notices you are away | `GetLastInputInfo` — after 60 s with no keyboard or mouse input anywhere in the system he curls up and dozes. After 22 s asleep he sleep-walks to a new spot. Any input wakes him up |
| Reacts to the clipboard | Watches `QClipboard.dataChanged`, classifies what you copied (URL, email, file path, code, a lone number, a wall of text, one word, nothing) and reacts in character. Local logic only |
| Tray menu | Feed · Sleep / Wake up · Quit |
| Lightweight | The animation timer drops from 33 ms to 90 ms while standing still; idle CPU measured at **0.0 %** of one core over 10 s |

Double-click him to give him a seed too.

## How the sprites were made

Every pixel of Byte was generated through the **kie.ai** API using
**GPT Image 2.5 Flare**, once, during development. The finished app never calls
kie.ai and works offline.

1. One **text-to-image** call (`gpt-image-2-5-flare-text-to-image`, 1:1, 1K,
   transparent background) produced a master reference of the character.
2. Every pose was then generated with **image-to-image**
   (`gpt-image-2-5-flare-image-to-image`) using that master as `input_urls`, with
   a fixed character description (same fur colours, same glasses, same
   proportions) repeated in every prompt.
3. `tools/prepare_sprites.py` cleans the results: the model returns art on an
   opaque white canvas even when asked for transparency, so the background is
   flood-filled away from the border, the 2 px boundary band is rebuilt as a soft
   alpha edge, the white halo is removed by un-premultiplying it, and every
   sprite is trimmed and re-seated onto the same 256×256 canvas with a common
   feet line so the animation does not jitter.

The scripts are `tools/kie.js`, `tools/sprites.js` and `tools/prepare_sprites.py`.
They read `KIE_API_KEY` from a `.env` file (gitignored) and are not needed to
run the app.

### Cost

| | |
|---|---|
| Images generated | 14 (1 probe, 2 masters, 11 poses) |
| Credits used | 84 |
| **Spend** | **≈ $0.42** (GPT Image 2.5 Flare 1K = 6 credits = $0.03) |

Budget was $1.

## Tests

```
python tests/test_all.py        # 96 checks, headless (offscreen Qt)
python tests/live_check.py      # 22 checks against the real desktop
```

`tests/test_all.py` covers the sprite pipeline, the clipboard classifier, the
physics (gravity, momentum, bounce, landing), the state machine, walk
edge-turning and change-of-mind, the idle/sleep/wake path, feed and read
transitions, and per-frame cost.

`tests/live_check.py` starts the real app on this machine and drives it with
real Win32 input (`SendInput`, so `GetLastInputInfo` counts it): it checks that
the window sits on the taskbar, that it walks, that the hamster is clickable
while the empty space around it is not, that it can be grabbed and thrown and
lands again, that a clipboard copy produces a speech bubble above his head, that
he falls asleep after 60 s of real system idleness and wakes on input, and that
idle CPU stays under 3 %. It writes screenshots to `build/shots/`, and it
identifies which sprite is on screen by matching the screenshot against the
sprite files, so "the hamster is showing the sleeping sprite" is a real check.

**Note:** `live_check.py` moves the mouse cursor and clicks during the run.

## Layout

```
main.py              entry point
pet/
  app.py             tray menu, clipboard watcher, wiring
  pet_window.py      the hamster: state machine, physics, hit testing, painting
  bubble_window.py   the speech bubble window
  bubble.py          bubble drawing
  personality.py     what he says, and to what
  sprites.py         sprite loading, alpha masks, animations
  winapi.py          taskbar geometry, idle timer, extended window styles
assets/sprites/      the 11 generated PNGs
tools/               kie.ai generation + sprite processing (dev-time only)
tests/               headless and live tests
```

## Design notes

* **Why the click-through is a timer and not `WM_NCHITTEST`.** `HTTRANSPARENT`
  only falls through to windows in the *same thread*, so it does not give
  click-through against other applications. Toggling `WS_EX_TRANSPARENT` from a
  25 ms timer does, and costs one `GetCursorPos` per tick. A press is also
  checked against the sprite's own alpha in `mousePressEvent`, so a click that
  lands inside that 25 ms window can never grab the hamster from thin air.
* **Why the topmost flag is re-asserted.** Other topmost windows (a task
  manager, a full-screen game) can cover him, so `SetWindowPos(HWND_TOPMOST)`
  runs every 1.5 s. It is a single syscall.
* **Why the tray icon is drawn with QPainter.** A 184 px hamster scaled into a
  16 px tray slot turns to mush. The icon is drawn per size instead.