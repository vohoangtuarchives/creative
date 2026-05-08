import type { APIRoute } from 'astro';
import { getCollection } from 'astro:content';
import rss from '@astrojs/rss';

export const GET: APIRoute = async (context) => {
  const articles = await getCollection('articles');
  const sorted = articles.sort((a, b) => new Date(b.data.created_at || 0).getTime() - new Date(a.data.created_at || 0).getTime());

  return rss({
    title: 'Creative House',
    description: 'Nơi ý tưởng được sinh ra tự động',
    site: context.site?.toString() || 'https://tuzy.vn',
    items: sorted.map(article => ({
      title: article.data.title,
      pubDate: new Date(article.data.created_at || Date.now()),
      description: article.data.excerpt,
      link: `/bai-viet/${article.data.slug}`,
    })),
  });
};
