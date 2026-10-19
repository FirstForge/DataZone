import sharp from "sharp";
import fs from "node:fs/promises";
import { execFileSync } from "node:child_process";
const source = "desktop/icon.svg";
const directory = ".runtime/DataZone.iconset";
await fs.mkdir(directory, { recursive: true });
await sharp(source).png().toFile("desktop/icon.png");
for (const size of [16, 32, 128, 256, 512]) {
  await sharp(source)
    .resize(size, size)
    .png()
    .toFile(`${directory}/icon_${size}x${size}.png`);
  await sharp(source)
    .resize(size * 2, size * 2)
    .png()
    .toFile(`${directory}/icon_${size}x${size}@2x.png`);
}
execFileSync("iconutil", ["-c", "icns", directory, "-o", "desktop/icon.icns"]);
