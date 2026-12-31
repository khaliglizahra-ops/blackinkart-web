/**
 * Hazır dövme tasarımlarını üretir: siyah mürekkep + şeffaf zemin PNG, küçük resim ve templates.json.
 *
 *   python3 tools/tattoo-designs/draw.py <svg klasörü>
 *   node tools/tattoo-designs/build.mjs <svg klasörü> <gravür klasörü>
 *
 * Gravürler: Pearson Scott Foresman arşivi, kamu malı (Wikimedia Commons, "… (PSF).png").
 * Not: templates.json baştan yazılır; panelden eklenen tasarım varsa önce listeye alın.
 */
import fs from 'node:fs';
import path from 'node:path';
import sharp from 'sharp';
import { DESIGNS } from './designs.mjs';

const [, , svgDir, engDir] = process.argv;
const OUT = 'public/images/tattoo-templates';
fs.mkdirSync(`${OUT}/kucuk`, { recursive: true });
const SIZE = 1000;
const list = [];
for (const d of DESIGNS) {
  const src = d.svg ? path.join(svgDir, `${d.svg}.svg`) : path.join(engDir, d.png);
  let img = sharp(src).flatten({ background: '#fff' }).greyscale();
  if (d.crop) {
    const m = await sharp(src).metadata();
    const [x, y, w, h] = d.crop;
    img = img.extract({ left: Math.round(x * m.width), top: Math.round(y * m.height), width: Math.round(w * m.width), height: Math.round(h * m.height) });
  }
  let buf = await img.png().toBuffer();
  if (d.rotate) buf = await sharp(buf).rotate(d.rotate, { background: '#fff' }).toBuffer();
  buf = await sharp(buf).trim({ background: '#fff', threshold: 40 }).resize(SIZE - 40, SIZE - 40, { fit: 'inside' }).toBuffer();
  if (d.erase) {
    // etiket vb. temizliği: kırpılmış görsele oransal dikdörtgenler beyaza boyanır
    const m = await sharp(buf).metadata();
    const r = d.erase.map(([x, y, w, h]) => `<rect x="${x * m.width}" y="${y * m.height}" width="${w * m.width}" height="${h * m.height}" fill="#fff"/>`).join('');
    buf = await sharp(buf).composite([{ input: Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${m.width}" height="${m.height}">${r}</svg>`) }]).png().toBuffer();
  }
  if (d.erase) buf = await sharp(buf).trim({ background: '#fff', threshold: 40 }).resize(SIZE - 40, SIZE - 40, { fit: 'inside' }).toBuffer();
  const { data, info } = await sharp(buf).greyscale().raw().toBuffer({ resolveWithObject: true });
  // parlaklık -> mürekkep yoğunluğu; kâğıt grisi silinir, çizgi dolu siyah olur
  const [lo, hi] = d.svg ? [10, 245] : [70, 225];
  const [fl, ft, fr, fb] = d.fade ?? [0, 0, 0, 0];
  const ramp = (t, f) => (f ? Math.min(1, Math.max(0, t / f)) : 1);
  const rgba = Buffer.alloc(info.width * info.height * 4);
  for (let i = 0; i < info.width * info.height; i++) {
    const x = (i % info.width) / info.width, y = Math.floor(i / info.width) / info.height;
    const k = ramp(x, fl) * ramp(1 - x, fr) * ramp(y, ft) * ramp(1 - y, fb);
    const a = Math.max(0, Math.min(1, (hi - data[i * info.channels]) / (hi - lo))) * k;
    rgba.set([17, 17, 17, Math.round(a * 255)], i * 4);
  }
  const png = await sharp(rgba, { raw: { width: info.width, height: info.height, channels: 4 } })
    .resize(SIZE, SIZE, { fit: 'contain', background: { r: 17, g: 17, b: 17, alpha: 0 } })
    .png({ palette: true, colours: 32, dither: 0, compressionLevel: 9 })
    .toBuffer();
  fs.writeFileSync(`${OUT}/${d.id}.png`, png);
  await sharp(png).resize(200, 200).webp({ quality: 82 }).toFile(`${OUT}/kucuk/${d.id}.webp`);
  list.push({ image: `/images/tattoo-templates/${d.id}.png`, label: d.tr, labelEn: d.en, category: d.cat });
}
fs.writeFileSync('src/data/templates.json', JSON.stringify({ templates: list }, null, 2) + '\n');
console.log(`${list.length} tasarım`);
