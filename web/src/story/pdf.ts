// A small PDF writer: one JPEG picture per page, each page the picture's size.
// PDF can hold a JPEG as it is, so nothing needs decoding or compressing here.

export interface PdfPage {
  jpeg: Uint8Array<ArrayBuffer>;
  /** Picture size in pixels. */
  width: number;
  height: number;
  /** Page size in points. */
  pageWidth: number;
  pageHeight: number;
}

export function makePdf(pages: PdfPage[]): Blob {
  const enc = new TextEncoder();
  const parts: Uint8Array<ArrayBuffer>[] = [];
  const offsets: number[] = [];
  let size = 0;
  const add = (b: Uint8Array<ArrayBuffer> | string) => {
    const bytes = typeof b === "string" ? new Uint8Array(enc.encode(b)) : b;
    parts.push(bytes);
    size += bytes.length;
  };
  const obj = (id: number, body: string, stream?: Uint8Array<ArrayBuffer>) => {
    offsets[id] = size;
    add(`${id} 0 obj\n${body}\n`);
    if (stream) {
      add("stream\n");
      add(stream);
      add("\nendstream\n");
    }
    add("endobj\n");
  };

  add("%PDF-1.4\n");
  // Objects: 1 catalog, 2 page list, then three per page: page, its drawing, its picture.
  const pageId = (i: number) => 3 + i * 3;
  obj(1, "<< /Type /Catalog /Pages 2 0 R >>");
  obj(2, `<< /Type /Pages /Kids [${pages.map((_, i) => `${pageId(i)} 0 R`).join(" ")}] /Count ${pages.length} >>`);
  pages.forEach((p, i) => {
    const id = pageId(i);
    const draw = new Uint8Array(enc.encode(`q ${p.pageWidth} 0 0 ${p.pageHeight} 0 0 cm /Im Do Q`));
    obj(id, `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${p.pageWidth} ${p.pageHeight}] /Resources << /XObject << /Im ${id + 2} 0 R >> >> /Contents ${id + 1} 0 R >>`);
    obj(id + 1, `<< /Length ${draw.length} >>`, draw);
    obj(id + 2, `<< /Type /XObject /Subtype /Image /Width ${p.width} /Height ${p.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${p.jpeg.length} >>`, p.jpeg);
  });

  const count = 3 + pages.length * 3;
  const xref = size;
  add(`xref\n0 ${count}\n0000000000 65535 f \n`);
  for (let id = 1; id < count; id++) add(`${String(offsets[id]).padStart(10, "0")} 00000 n \n`);
  add(`trailer\n<< /Size ${count} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
  return new Blob(parts, { type: "application/pdf" });
}
