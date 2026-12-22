# Five Star Auto Tint & Glass: concept website

A concept redesign made by Web Studio to show the owner. It is **not** the company's live site, and a yellow
banner at the top of the page says so on every screen size.

Every fact on the page comes from fivestarautotint.com or their two Google listings, read on 2026-09-19:
the four film prices ($179 / $279 / $379 / $599), both shop addresses, the phone number, and the booking links, which point at their real vcita scheduler. Anything their site does not
state — how long a job takes, whether you can wait, cure time — is deliberately absent rather than guessed.

**Taken off on 2026-12-22, after the legal and access audit, because no proof is on file:** the 4.9 rating and review counts,
"up to 99% of harmful UV", the lifetime warranty, "15 years of combined experience", and the $79.99 and Tesla $99 offers (no terms
or end date). Their spaces say the owner's own words go there: search the page for `PLACEHOLDER`. The tint-law summary is our draft
and no lawyer has read it. `noindex` stays until a signed client goes live.

**The hero car film is AI-generated and labelled so on the page, with a pause button.** Before this is ever used as their
real site, it should be replaced with a photo of a real car from their bay. The shade picker is a drawing
(inline SVG in `index.html`, our own), also captioned "Illustration": only its rear side window takes the film,
because California restricts tint on the windshield and front side windows.

The logo is a concept the owner has not approved. The top strip and the footer both say it is our idea.

## Files

| File | What it is |
|---|---|
| `index.html` | The whole page |
| `styles.css` | The look |
| `site.js` | The hero film and its pause button, shade picker, section reveals, sticky-header measurement |
| `hero-clean.mp4` · `hero-poster.jpg` · `hero-still.jpg` | The hero clip, its poster and its final frame (site.js swaps to it if autoplay is refused) |
| `icon.svg` | Browser tab icon |
| `sora-*` · `syncopate-*` | The two fonts and their licences, kept here so the page loads nothing from Google |

Everything sits at the top level on purpose: GitHub's drag-and-drop uploader silently drops folders, which
breaks every image path. No build step, no server code, nothing to install.

The hero animation is pure CSS — the dirty car cleans itself left to right on load. The page works fine
without JavaScript: if `site.js` never arrives, everything still renders.

## Putting it on GitHub Pages

1. Make a new repository with a **lowercase** name, e.g. `five-star-auto-tint`. Pages URLs are
   case-sensitive, and a capital letter is what caused the 404 on iPhone last time.
2. Tick **Add a README file** so the repo is not empty, then **Add file → Upload files**.
3. Drag in **every file from this folder at once**, including this README. Do not drag the folder itself.
4. Commit.
5. **Settings → Pages →** Source `Deploy from a branch`, Branch `main`, folder `/ (root)`. Save.
6. Wait two or three minutes for the first build, then open
   `https://<your-username>.github.io/<repo-name>/`. If it 404s, give it another minute and check the
   capitalisation of the URL matches the repo name exactly.
