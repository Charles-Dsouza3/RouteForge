import React, { useState } from "react";
import { Download, FileScan, ImagePlus } from "lucide-react";

async function pagesFor(file, start) {
  if (file.size > 20000000) throw Error("Choose a file under 20 MB.");
  const pdf = file.type === "application/pdf";
  if (!pdf && !["image/jpeg", "image/png", "image/webp"].includes(file.type))
    throw Error("Choose a PDF, PNG, JPEG or WebP.");
  let doc, bitmap;
  const pages = [];
  try {
    if (pdf) {
      const [lib, worker] = await Promise.all([
        import("pdfjs-dist"),
        import("pdfjs-dist/build/pdf.worker.min.mjs?url"),
      ]);
      lib.GlobalWorkerOptions.workerSrc = worker.default;
      doc = await lib.getDocument({
        data: await file.arrayBuffer(),
        isEvalSupported: false,
        useSystemFonts: true,
      }).promise;
      if (!Number.isInteger(start) || start < 1 || start > doc.numPages)
        throw Error("Choose a valid starting page.");
    } else bitmap = await createImageBitmap(file);
    const canvas = document.createElement("canvas"),
      ctx = canvas.getContext("2d", { alpha: false });
    for (let i = start; i <= Math.min(start + 3, doc?.numPages || 1); i++) {
      const page = doc && (await doc.getPage(i));
      const { width, height } = page ? page.getViewport({ scale: 1 }) : bitmap;
      const scale = Math.min(page ? 3 : 1, 1700 / Math.max(width, height));
      canvas.width = Math.ceil(width * scale);
      canvas.height = Math.ceil(height * scale);
      ctx.fillStyle = "#fff";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      if (page)
        await page.render({
          canvasContext: ctx,
          viewport: page.getViewport({ scale }),
        }).promise;
      else ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      pages.push(canvas.toDataURL("image/jpeg", 0.82));
    }
    if (pages.join("").length > 3750000)
      throw Error(
        "Pages are too large. Split the PDF or upload a smaller image.",
      );
    return pages;
  } finally {
    bitmap?.close();
    await doc?.destroy();
  }
}

export default function Media({ image, available, api, initial, save }) {
  const [prompt, edit] = useState(
      initial ||
        (!image
          ? "Extract the visible text, keeping tables and headings. Mark anything unreadable."
          : ""),
    ),
    [file, pick] = useState(null),
    [start, page] = useState(1),
    [result, show] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  async function run() {
    wait(true);
    fail("");
    try {
      if (image) show((await api("image", { question: prompt })).image);
      else
        await save(
          await api("vision", {
            model: "vision",
            mode: "chat",
            question: prompt,
            pages: await pagesFor(
              file,
              file.type === "application/pdf" ? start : 1,
            ),
          }),
        );
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  return (
    <section className="desk">
      <small>
        {image
          ? "Cloudflare Workers AI · FLUX.1 Schnell. Download your image before closing. Images are not saved in history."
          : "Nemotron 3.5 Super VL · OpenRouter. Upload an image or up to four PDF pages per run. Only rendered pages and your prompt are sent. Extracted text is saved in a new chat."}
      </small>
      {!image && (
        <>
          <input
            aria-label="Image or PDF"
            type="file"
            accept="application/pdf,image/png,image/jpeg,image/webp"
            disabled={busy}
            onChange={(e) => {
              pick(e.target.files[0]);
              page(1);
            }}
          />
          {file?.type === "application/pdf" && (
            <label>
              First page
              <input
                type="number"
                min="1"
                value={start}
                onChange={(e) => page(Number(e.target.value))}
              />
            </label>
          )}
        </>
      )}
      <label>
        {image ? "Describe your image" : "Instructions"}
        <textarea
          rows={4}
          maxLength={5000}
          value={prompt}
          disabled={busy}
          onChange={(e) => edit(e.target.value)}
        />
      </label>
      {!available && <small>Provider setup is required on Render.</small>}
      <button
        className="solid"
        disabled={busy || !available || !prompt.trim() || (!image && !file)}
        onClick={run}
      >
        {image ? <ImagePlus /> : <FileScan />}
        {busy ? "Working…" : image ? "Generate image" : "Analyze document"}
      </button>
      {error && <small role="alert">{error}</small>}
      {result && (
        <>
          <img
            style={{ width: "100%", borderRadius: 12 }}
            src={result}
            alt="Generated image"
          />
          <a
            href={result}
            download={
              "routeforge." +
              (result.startsWith("data:image/png") ? "png" : "jpg")
            }
          >
            <Download />
            Download image
          </a>
        </>
      )}
    </section>
  );
}
