import type { APIRoute } from 'astro';
import { getCollection } from 'astro:content';

export const GET: APIRoute = async () => {
  const articles = await getCollection('articles');
  const allNovels = await getCollection('novels');
  const novels = allNovels.filter(n => !n.id.includes('/chuong/'));

  const urls = [
    { loc: 'https://tuzy.vn/', lastmod: new Date().toISOString() },
    { loc: 'https://tuzy.vn/truyen', lastmod: new Date().toISOString() },
    { loc: 'https://tuzy.vn/tac-gia', lastmod: new Date().toISOString() },
    ...articles.map(a => ({
      loc: `https://tuzy.vn/bai-viet/${a.data.slug}`,
      lastmod: new Date(a.data.edited_at || a.data.created_at || Date.now()).toISOString(),
    })),
    ...novels.map(n => ({
      loc: `https://tuzy.vn/truyen/${n.data.slug}`,
      lastmod: new Date().toISOString(),
    })),
  ];

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls.map(u => `  <url>
    <loc>${u.loc}</loc>
    <lastmod>${u.lastmod}</lastmod>
  </url>`).join('\n')}
</urlset>`;

  return new Response(xml, {
    headers: { 'Content-Type': 'application/xml' },
  });
};
