// src/lib/titles.ts
// ── Video titles as the site shows them ──────────────────────────────────
// Shorts carry their hashtags in the YouTube title ("Odette's Theme ❄️
// #genshinimpact #snezhnaya #piano"). They help on YouTube but read as
// clutter in a page title, a heading or a card, so the site cuts the title
// at the first hashtag. videos.json and scores.json keep the full YouTube
// title (the daily sync rewrites them anyway), and slugs are not touched,
// so no page moves.
//
// A title that is nothing but hashtags is left as it is: there is no caption
// to fall back on, and those videos have no description either.

// A hashtag starts at the beginning or after whitespace (so "C# minor" is
// safe) and begins with a letter (so "Op. 27 #2" is safe too).
const HASHTAG = /(?:^|\s)#(?=\p{L})/u;

/** The YouTube title without its trailing hashtags. */
export function displayTitle(title: string): string {
  const at = title.search(HASHTAG);
  if (at === -1) return title;
  const caption = title
    .slice(0, at)
    .replace(/\s+/g, " ")
    .replace(/[\s:–-]+$/u, "")
    .trim();
  return caption || title;
}
