// docx -> pdf，走 DSH 自带的 LibreOffice Kit（或系统 LibreOffice）
// 用法: node docx2pdf.mjs <kit入口lib/index.js> <输入.docx> <输出.pdf>
import { pathToFileURL } from "node:url";
import { existsSync } from "node:fs";

const [kitLib, inPath, outPath] = process.argv.slice(2);
if (!kitLib || !inPath || !outPath) {
  console.error("usage: node docx2pdf.mjs <kit-lib-index.js> <in.docx> <out.pdf>");
  process.exit(2);
}
if (!existsSync(kitLib)) {
  console.error(`LibreOffice Kit 入口不存在: ${kitLib}`);
  process.exit(3);
}

const mod = await import(pathToFileURL(kitLib).href);
const createConverter = mod.createConverter ?? mod.default?.createConverter;
if (typeof createConverter !== "function") {
  console.error("这个 LibreOffice Kit 版本没有导出 createConverter");
  process.exit(3);
}

const converter = await createConverter({ timeoutMs: 300000 });
try {
  const r = await converter.convert({ inputPath: inPath, outputPath: outPath });
  const missing = r?.missingFonts ?? [];
  process.stdout.write(
    JSON.stringify({ ok: true, backend: r?.backend ?? "", missingFonts: missing }) + "\n",
  );
  if (missing.length) {
    process.stderr.write(`缺少字体(已替换): ${missing.join(", ")}\n`);
  }
} catch (err) {
  console.error(String(err && err.message ? err.message : err));
  process.exitCode = 1;
} finally {
  await converter.dispose();
}