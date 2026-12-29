// Portfolio images are managed in the admin panel (Portfolyo) and stored in
// portfolio.json. Piercing category photos mirror each area's own photo
// folder (aynı klasörler /piercing/<bölge> sayfalarında da kullanılıyor).
import portfolio from './portfolio.json';

export type GalleryCategory = {
  key: string;
  label: string;
  images: string[];
};

/**
 * Panelden kaydedilen listeler elle düzenleniyor: yarım bırakılmış bir kategoride
 * boş (null) fotoğraf yuvası, ya da aynı fotoğrafın iki kez eklenmesi olabiliyor.
 * Bir boş yuva `thumb(null)`'da derlemeyi çökertip sonraki TÜM panel
 * değişikliklerinin yayına çıkmasını engelleyebilir (6 Ekim 2026'da oldu); o
 * yüzden listeler burada temizleniyor: boşlar atılır, tekrarlar tek kalır.
 */
const cleanImages = (list: unknown): string[] => [
  ...new Set((Array.isArray(list) ? list : []).filter((x): x is string => typeof x === 'string' && x.startsWith('/'))),
];

const cleanGalleries = (cats: { key: string; label: string; images: unknown[] }[]): GalleryCategory[] =>
  cats
    .map((c) => ({ ...c, images: cleanImages(c.images) }))
    // Henüz fotoğrafı olmayan kategori filtre düğmesi olarak hiç görünmez.
    .filter((c) => c.images.length > 0);

/** Dövme portfolio grouped by style — drives the "Dövme" filters on /portfolyo. */
export const dovmeGalleries: GalleryCategory[] = cleanGalleries(portfolio.categories);

/** Piercing portfolio grouped by body area — drives the "Piercing" filters on /portfolyo. */
export const piercingGalleries: GalleryCategory[] = cleanGalleries(portfolio.piercingCategories);

/** Featured set used by the homepage teaser and the top of /portfolyo. */
export const topPortfolio: string[] = cleanImages(portfolio.featured);

export const studioPhotos: string[] = cleanImages(portfolio.studio);

/**
 * Piercing bölge sayfalarının (ve /piercing sayfasındaki kartların) fotoğrafları portfolyodaki
 * bölge kategorisinden geliyor — portfolyo güncellenince bölge sayfaları da güncellenir.
 * Anahtar: bölge içeriğinin `translationKey`i → portfolyo kategori kimliği.
 */
const AREA_TO_CATEGORY: Record<string, string> = {
  ear: 'kulak',
  nose: 'burun',
  lip: 'dudak',
  tongue: 'dil',
  eyebrow: 'kas',
  navel: 'gobek',
  nipple: 'meme-ucu',
  dermal: 'dermal',
  cheek: 'yanak',
};

/** Bölge sayfasındaki nokta şemaları (translationKey → görseller; birden fazlaysa yan yana). Yoksa bölüm gizlenir. */
const D = '/images/piercing/diagram/';
const DIAGRAMS: Record<string, string[]> = {
  ear: [D + 'kulak.jpg'],
  nose: [D + 'burun.jpg'],
  eyebrow: [D + 'yuz.jpg'],
  cheek: [D + 'yuz.jpg'],
  lip: [D + 'dudak.jpg'],
  tongue: [D + 'dil.jpg'],
  navel: [D + 'govde.jpg'],
  nipple: [D + 'govde.jpg'],
  dermal: [D + 'dermal.jpg', D + 'dermal-2.jpg'],
  genital: [D + 'genital.jpg'],
};

/**
 * Piercing yer şemaları (Hüseyin, 29 Aralık 2026). Bölge sayfasında eski nokta şemalarının üstünde görünür.
 * Üzerlerinde piercingland.com.tr yazısı var; 1000 px civarı web kopyalarıdır, asıl dosyalar siteye konmaz.
 */
export type PlacementChart = { src: string; small: string; width: number; height: number; alt: { tr: string; en: string } };
const chart = (name: string, width: number, height: number, tr: string, en: string): PlacementChart => ({
  src: `/images/piercing/semalar/${name}.webp`,
  small: `/images/piercing/semalar/${name}-600.webp`,
  width,
  height,
  alt: { tr, en },
});
const FACE_CHART = chart('kas-ve-yuz-piercing-bolgeleri', 832, 1179,
  'Kaş ve yüz piercing bölgeleri: eyebrow, horizontal eyebrow, bridge, vertical bridge, microdermal, surface (anti-eyebrow) ve cheek',
  'Eyebrow and face piercing placements: eyebrow, horizontal eyebrow, bridge, vertical bridge, microdermal, surface (anti-eyebrow) and cheek');
const BODY_CHART = chart('vucut-surface-dermal-piercing-bolgeleri', 1400, 1985,
  'Vücut piercing bölgeleri: göbek, meme ucu, köprücük kemiği, göğüs, kalça, ense ve bel için surface ve microdermal noktaları',
  'Body piercing placements: navel, nipple, collarbone, sternum, hip, nape and back dimple surface and microdermal points');
const CHARTS: Record<string, PlacementChart[]> = {
  ear: [chart('kulak-piercing-bolgeleri', 923, 1152,
    'Kulak piercing bölgeleri: helix, forward helix, mid helix, flat, industrial, rook, daith, conch, snug, tragus, anti tragus, surface, lobe, stacked lobe ve transverse lobe',
    'Ear piercing placements: helix, forward helix, mid helix, flat, industrial, rook, daith, conch, snug, tragus, anti-tragus, surface, lobe, stacked lobe and transverse lobe')],
  nose: [chart('burun-piercing-bolgeleri', 831, 1178,
    'Burun piercing bölgeleri: nostril, high nostril, septum, nasallang, mantis, austin bar, bridge, rhino, vertical bridge ve septril',
    'Nose piercing placements: nostril, high nostril, septum, nasallang, mantis, austin bar, bridge, rhino, vertical bridge and septril')],
  lip: [
    chart('dudak-piercing-isimleri-1', 842, 1264,
      'Dudak piercing isimleri: Monroe, Medusa, Ashley ve spider bites',
      'Lip piercing names: Monroe, Medusa, Ashley and spider bites'),
    chart('dudak-piercing-isimleri-2', 842, 1264,
      'Dudak piercing isimleri: Jestrum, Madonna, labret ve snake bites',
      'Lip piercing names: Jestrum, Madonna, labret and snake bites'),
    chart('dudak-piercing-cesitleri-bites', 831, 1178,
      'Dudak piercing çeşitleri: dolphin, angel, canine, cyber, shark, dahlia, viper, triangle ve T-rex bites, vertical labret, side labret ve horizontal lip',
      'Lip piercing types: dolphin, angel, canine, cyber, shark, dahlia, viper, triangle and T-rex bites, vertical labret, side labret and horizontal lip'),
  ],
  tongue: [chart('dil-piercing-cesitleri', 1000, 1415,
    'Dil ve ağız içi piercing çeşitleri: central tongue, venom, snake eyes, marley, uvula, smiley, double tongue, tongue tip, diamond, gum, triangle ve frowny',
    'Tongue and oral piercing types: central tongue, venom, snake eyes, marley, uvula, smiley, double tongue, tongue tip, diamond, gum, triangle and frowny')],
  eyebrow: [FACE_CHART],
  cheek: [FACE_CHART],
  navel: [BODY_CHART],
  nipple: [BODY_CHART],
  dermal: [BODY_CHART],
  genital: [chart('kadin-genital-piercing-cesitleri', 1000, 1415,
    'Kadın genital piercing çeşitleri çizimi: vertical hood, horizontal hood, inner ve outer labia, Princess Albertina, Christina ve fourchette',
    'Illustration of female genital piercing types: vertical hood, horizontal hood, inner and outer labia, Princess Albertina, Christina and fourchette')],
};

export function areaCharts(translationKey: string | undefined): PlacementChart[] {
  return (translationKey && CHARTS[translationKey]) || [];
}

export function areaDiagrams(translationKey: string | undefined): string[] {
  return (translationKey && DIAGRAMS[translationKey]) || [];
}

export function areaCategoryKey(translationKey: string | undefined): string | undefined {
  return translationKey ? AREA_TO_CATEGORY[translationKey] : undefined;
}

/** Bölgenin portfolyodaki fotoğrafları; kategori yoksa `fallback` (bölge içeriğindeki liste). */
export function areaPhotos(translationKey: string | undefined, fallback: string[] = []): string[] {
  const key = areaCategoryKey(translationKey);
  const found = piercingGalleries.find((g) => g.key === key);
  return found && found.images.length ? found.images : fallback;
}
