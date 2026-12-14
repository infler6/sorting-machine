# Sorting Machine

An eleven-chapter WebGL tour of the Windows 11 file organizer at sortmyfile.app. The tour follows an example invoice, photo, and video through a sort. It never reads or changes a visitor’s files.

## Preview and publish

Open `Sorting-Machine.html` directly for the offline version. To work from source, run these commands from the project folder with Node.js. No package installation is needed.

| Command | Result |
| --- | --- |
| `node tools/preview.mjs` | Serves the editable [local preview](http://127.0.0.1:4186/). Stop it with Ctrl+C. |
| `node tools/bundle.mjs` | Rebuilds `Sorting-Machine.html` with all scripts, styles, images, fonts, and licenses embedded. |

For static hosting, publish a copy of the rebuilt standalone file as `index.html`. To host the separate files, publish every source file in the table below and the entire `assets/` folder. Keep the script order in `index.html`.

## Controls

- Scroll or swipe to move the camera. Move the pointer to shift perspective. Select a chapter directly or use the arrow keys, Page Up, Page Down, Home, or End.
- **Play tour** gives each chapter 15 seconds of reading time after the camera settles. The full tour takes about three minutes. **Pause** and **Resume** preserve the time left. Escape, manual navigation, and leaving the tab pause autoplay.
- **Pause motion** freezes the 3D scene independently of autoplay. The site honors the system’s reduced-motion preference.
- **Sound off** enables optional ambient audio when clicked. Sound starts muted and fades out when the tab is hidden.

## Source files

| Files | Purpose |
| --- | --- |
| `index.html`, `styles.css` | Chapter copy, navigation, typography, and responsive layout |
| `scene.js`, `scene.css`, `textures.js` | Three.js scene, camera, background, file textures, and CSS fallback when WebGL is unavailable |
| `story.js` | Scroll position, tour timing, motion controls, and download availability |
| `audio.js` | Locally synthesized Web Audio soundscape |
| `assets/` | Three.js, fonts, license texts, and the Alpine and cosmos images |

The download page shows **Coming soon**. Once the installer is available, set `RELEASE.live` to `true` and `RELEASE.url` to the installer address in `story.js`, then rebuild the standalone file.

## Performance

The scene animates continuously while the tab is visible and motion is enabled. The scheduler targets up to 120 updates per second. Display refresh, browser scheduling, GPU speed, and resolution can limit performance below 90 FPS.

With the server running, open the [diagnostic preview](http://127.0.0.1:4186/?perf) to compare browser callbacks and scene updates per second. These software counters cannot measure frames physically displayed.

## Licenses

Three.js ships under the [MIT License](assets/THREE-LICENSE.txt). [Bodoni Moda](assets/fonts/BodoniModa-OFL.txt) and [DM Sans](assets/fonts/DMSans-OFL.txt) ship under the SIL Open Font License 1.1. Keep these notices with redistributed copies.
