# DwemerDynamics

Guide-first website for Dwemer Dynamics projects, covering CHIM, STOBE, and Dialectic.

## CHIM guide

`chim/` covers the new CHIM, from the [Dwemer-Dynamics/CHIM](https://github.com/Dwemer-Dynamics/CHIM) repository: `index.html` (overview), `install.html`, `server-setup.html`, one page per feature under Play (`ingame-menus.html`, `characters.html`, `chat-and-voice.html`, `diaries-and-sentiments.html`, `living-world.html`, `oghma.html`, `skyrim-settings.html`, `plugin-system.html`) and Help pages (`plugin-authors.html`, `two-machines.html`). Every page carries the same static navigation; keep it identical when adding a page. New pages use names that differ from the Legacy ones so old links keep reaching CHIM (Legacy). Its text follows the released beta's `BETA.md`, `README.md` and code. The screenshots in `img/chim/` are mock renders of the release's in-game windows (`client/Data/PrismaUI/views/CHIM`), its installer theme previews and captures of the release server's web pages (`server-*.webp`); recapture them when those windows change.

`chim/legacy/` keeps the full CHIM (Legacy) guide (AIAgent, Nexus mod 126330, [CHIM-Legacy](https://github.com/Dwemer-Dynamics/CHIM-Legacy) and HerikaServer) with its own navigation. Those pages used to live in `chim/`; `MOVED` in `build_site.py` keeps their old addresses forwarding to `chim/legacy/`.

## Reign guide

`reign/` contains The Player's Companion for Reign in Bannerlord, migrated from the supplied November 24, 2026 guide. Reign is released and downloadable from [Nexus Mods](https://www.nexusmods.com/mountandblade2bannerlord/mods/15175?tab=files); `getting-started.html` holds the download, video guide and install steps. The pages use the shared `guide-outline` layout and scoped `css/reign.css`. Keep the qualifications in `reign/edition-notes.html`.

The 24 source chapters are split into reading pages, with the glossary on `topics.html` and acceptance notes on `edition-notes.html`. Topic IDs remain stable across page moves. Keep the static chapter navigation and A–Z links aligned when adding a topic. Screenshots and diagrams live in `img/reign/`; reading-size images link to larger versions. Preserve the distinction between actual game screenshots, layout examples and diagrams.

The build generates `data/reign-search.json` from the HTML topic sections and the aliases in `data/reign-aliases.json`. Keep one alias entry per topic ID, including an empty list when a new topic has no aliases. A topic is a `section.topic` with an ID and an `h2`; The build rejects missing aliases, duplicate IDs and orphaned alias entries. Only the search page fetches the index, when a query is entered. The static A–Z directory and chapter navigation remain available without JavaScript. Preview the built `_site/`, not the authored files, to exercise search and clean URLs together.

Reign's homepage banner and transparent icon come from the DwemerDistro launcher catalog: `Assets/ReignLogo.png` and `Assets/GameCenter/reign-icon.png`. The web copies are `img/reign/banner.webp` and `img/reign/icon.png`, resized without cropping. Use the regular product-guide presentation; keep version-specific feature limitations in their topics and Guide notes rather than repeating development-edition labels across the site.

## ECHOES guide

`echoes/` is the player guide for Mirthwood: Echoes, from the [mirthwood-echoes](https://github.com/Dwemer-Dynamics/mirthwood-echoes) repository. Its 11 pages share the `guide-outline` layout with the `echoes-theme` accent and a grouped static sidebar (Start here, Playing, The ECHOES webpage); keep the sidebar, outline and pager identical across pages when adding one. Page text follows the shipped web UI (`server/wwwroot/app.js`), providers (`server/Providers.cs`), module config (`module/Plugin.cs`) and runtime (`scripts/echoes-runtime.py`); the repository README is the full reference. Installation goes through the DwemerDistro launcher's ECHOES panel, so keep its button names (**Install ECHOES**, **Open ECHOES**, **Update ECHOES to latest Main**) in step with the launcher. `img/echoes/options.webp`, `voices.webp` and `diagnostics.webp` are captures of the 0.9.0 webpage; recapture them when those tabs change. The homepage banner and icon come from the launcher's `Assets/GameCenter/echoes-hero.jpg` and `echoes-icon.png`, copied to `img/echoes/banner.webp` and `img/echoes/icon.png` without cropping.

## KAGRENAC AI Mod Maker Guide

`custom-mods/` is the author guide for KAGRENAC AI Mod Maker, a toolkit for authoring AI NPC mods from the public [Kagrenac](https://github.com/Dwemer-Dynamics/Kagrenac) repository: the KagrenacServer component at the repository root and the KagrenacClient console client in `client/`. The folder name stays `custom-mods/` so existing links keep working. Its pages share `css/custom-mods.css` and the `customMods` sidebar in `js/javascript.js`, selected by the `custom-mods-theme` body class. The repository holds the canonical reference docs, including `docs/getting-started.md` and the staged porting kit (`docs/agent-playbook.md`, `docs/engine-packs/ENGINE_PACK.md`, `docs/feature-recipes/PORT_RECIPES.md`); keep these pages task-focused and link to them.

## Other Projects

`other-projects/` is a small guide for modding tools and experiments outside the AI game mods, linked from the homepage. `index.html` is the overview and each project has its own page, such as `kosmokrator.html`. The pages share the `otherProjects` sidebar in `js/javascript.js`, selected by the `other-projects-theme` body class. Their styles live in `css/other-projects.css`, scoped to that class because the homepage also loads the file for its Other Projects panel. Each project's own README is the reference for setup; keep these pages short and link to it.

## Clean URLs and Build

Pages are authored as plain HTML in place (`chim/installation.html`). `build_site.py` (Python 3, standard library only) builds the deployable site into `_site/`:

- each page is written to a clean directory URL: `/`, `/chim/`, `/chim/installation/`
- internal `href`/`src` values are rewritten to root-relative clean paths, and each page gets a clean canonical link
- every old `.html` address keeps a small page that forwards to the clean URL, keeping the query and hash (a client-side redirect, not an HTTP 301)
- explicit `index.html` visits are tidied to the directory URL in the address bar
- each page gets Open Graph and Twitter card tags from its own `<title>` and meta description, with the guide's homepage tile as the preview image; tags authored in a page win
- `sitemap.xml` and `robots.txt` are generated from the page list; `404.html` stays at the root, unindexed, for GitHub Pages to serve on missing paths
- the build fails if an internal link or asset does not resolve

Authored links can stay relative (`./faq.html`, `../css/guide.css`); root-relative and already-clean links also work. The builder only replaces an output folder that is empty or carries its `.dwemer-site-build` marker. Navigation scripts receive content-based cache versions.

## Local Development

Build and serve `_site/` from the repo root:

```bat
start_server.bat
```

or:

```bash
./start_server.sh
```

Then open:

```text
http://127.0.0.1:8000/
```

## GitHub Pages

The deploy workflow runs `python3 build_site.py` and publishes `_site/`. In the repository Pages settings, set the source to `GitHub Actions`. The published folders and files are listed in `ENTRIES` in `build_site.py`.

## Attribution

This site rebuild used [ModdingLinked/ModdingLinked](https://github.com/ModdingLinked/ModdingLinked) as a structural and styling reference while adapting the site for Dwemer Dynamics content, branding, and page layout.

ModdingLinked is MIT-licensed. Attribution and license notice for that upstream reference are included in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
