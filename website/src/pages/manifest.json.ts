import type { APIRoute } from 'astro';

export const GET: APIRoute = () => {
  const manifest = {
    name: 'Creative House',
    short_name: 'CreativeHouse',
    description: 'Thư viện truyện được viết bởi AI',
    start_url: '/',
    display: 'standalone',
    background_color: '#0D0D1A',
    theme_color: '#1A237E',
    orientation: 'portrait',
    scope: '/',
    icons: [
      {
        src: '/icon-192x192.png',
        sizes: '192x192',
        type: 'image/png',
      },
      {
        src: '/icon-512x512.png',
        sizes: '512x512',
        type: 'image/png',
      },
    ],
  };

  return new Response(JSON.stringify(manifest), {
    headers: {
      'Content-Type': 'application/manifest+json',
      'Cache-Control': 'max-age=3600',
    },
  });
};
