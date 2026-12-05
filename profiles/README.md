# Display profiles

A profile describes a specific board and on-device pixel format. A layout is designed for its canvas. The firmware adapter supplies the driver, input handling and boot behavior for that board.

Use [Waveshare 3.97-inch](waveshare-esp32-s3-epaper-397.md) as the reference.

| Field | Meaning |
| --- | --- |
| `id`, `model`, `reference` | The exact board identity and primary vendor source |
| `canvas.width`, `canvas.height` | Dimensions used by the SVG and QR renderer |
| `panel.width`, `panel.height` | Controller memory dimensions |
| `panel.rotation` | Mapping from canvas to panel memory, in degrees |
| `panel.format` | Bit depth, bit order and polarity |
| `minimum_qr_module_px` | Minimum QR module size for the layout on this profile |
| `buttons` | Known input pins used by the adapter |

The current packer takes `mono1-msb-white` frames and handles 0°, 90°, 180° and 270° rotations. Add a separate encoder if a new target uses another format.

For a new board, find its vendor driver, confirm the memory orientation with an asymmetric sample frame, and make the native layout. Build the firmware adapter, then test refresh, controls, white/black polarity, a phone QR scan and a restart on the real device. A newly written profile is a candidate until that check passes.
