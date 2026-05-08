import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';
import { novelLoader } from './src/content/loaders/novelLoader';

const articles = defineCollection({
  loader: glob({ pattern: '*.json', base: './src/content/articles' }),
  schema: z.object({
    topic: z.string(),
    title: z.string(),
    tags: z.array(z.string()),
    language: z.string().default('vi'),
    created_at: z.string().optional(),
    edited_at: z.string().optional(),
    content: z.string(),
    word_count: z.number().default(0),
    excerpt: z.string(),
    slug: z.string(),
    read_time: z.number().default(0),
    thumbnail: z.string().optional(),
    ab_test: z.record(z.any()).optional(),
  }),
});

const novels = defineCollection({
  loader: novelLoader(),
  schema: z.object({
    slug: z.string(),
    title: z.string(),
    genre: z.array(z.string()),
    total_chapters_planned: z.number(),
    chapters_written: z.number().default(0),
    status: z.string(),
    characters: z.array(z.record(z.any())).default([]),
    chapters: z.array(z.record(z.any())).default([]),
  }),
});

export const collections = { articles, novels };
