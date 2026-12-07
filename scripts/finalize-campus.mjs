import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
const path = new URL("../web/assets/campus/", import.meta.url);
const bytes = readFileSync(new URL("utc-campus.glb", path));
if (
  bytes.readUInt32LE(0) !== 0x46546c67 ||
  bytes.readUInt32LE(4) !== 2 ||
  bytes.readUInt32LE(8) !== bytes.length
)
  throw new Error("Invalid GLB");
const gltf = JSON.parse(
  bytes.subarray(20, 20 + bytes.readUInt32LE(12)).toString(),
);
if ([...(gltf.images ?? []), ...(gltf.buffers ?? [])].some((item) => item.uri))
  throw new Error("Campus must be self-contained");
const metadataPath = new URL("metadata.json", path);
const metadata = JSON.parse(readFileSync(metadataPath));
metadata.glb_bytes = bytes.length;
metadata.glb_sha256 = createHash("sha256").update(bytes).digest("hex");
metadata.web_export = {
  optimizer: "@gltf-transform/cli 4.5.1",
  meshes: gltf.meshes.length,
  primitives: gltf.meshes.reduce((n, m) => n + m.primitives.length, 0),
  materials: gltf.materials.length,
  images: gltf.images.length,
  geometry_simplified: false,
  texture_max_size: 2048,
  notes:
    "Dedup, palette, flatten, join, weld, prune; Draco quantization. Source Blender remains editable.",
};
writeFileSync(metadataPath, JSON.stringify(metadata, null, 2) + "\n");
console.log(metadata.web_export, {
  bytes: bytes.length,
  sha256: metadata.glb_sha256,
});
