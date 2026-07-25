import { glob } from 'astro/loaders'
import { defineCollection, z } from 'astro:content'

/*
 * Schema-validated frontmatter. A malformed post fails `astro check` and the
 * build rather than rendering a half-empty card — which is the whole reason to
 * use a collection instead of a folder of files.
 */
const blog = defineCollection({
  loader: glob({ base: './src/content/blog', pattern: '**/*.md' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    pubDate: z.coerce.date(),
    author: z.string(),
    tags: z.array(z.string()).default([]),
    draft: z.boolean().default(false),
  }),
})

const resources = defineCollection({
  loader: glob({ base: './src/content/resources', pattern: '**/*.md' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    category: z.string(),
    order: z.number().default(0),
    draft: z.boolean().default(false),
  }),
})

export const collections = { blog, resources }
