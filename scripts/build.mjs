import "./publish-schema.mjs";
import "./export-campus-core.mjs";
import {
  cpSync,
  mkdirSync,
  readFileSync,
  writeFileSync,
  rmSync,
} from "node:fs";
import { dirname, resolve, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createDemoRun } from "../web/data/demoRun.js";
const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const output = resolve(root, "dist");
if (dirname(output) !== root || output !== join(root, "dist"))
  throw new Error("Invalid build directory");
rmSync(output, { recursive: true, force: true });
mkdirSync(output, { recursive: true });
cpSync(join(root, "web"), output, {
  recursive: true,
  filter: (source) =>
    !source.endsWith("run.json") && !source.endsWith("README.md"),
});
cpSync(
  join(root, "node_modules/cesium/Build/Cesium"),
  join(output, "vendor/cesium"),
  { recursive: true },
);
const html = readFileSync(join(output, "index.html"), "utf8").replaceAll(
  "../node_modules/cesium/Build/Cesium/",
  "./vendor/cesium/",
);
writeFileSync(join(output, "index.html"), html);
writeFileSync(join(output, "run.json"), JSON.stringify(createDemoRun()));
console.log("Built public demo in dist/ with local Cesium assets.");
