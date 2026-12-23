# TestMation Web Site (Vercel)

Multi-page static website for **TestMation**, styled with the color palette, blue wave accents, and bundled typography (`Space Grotesk` + `Space Mono`) of the TestMation Dashboard.

## Pages

Vercel serves each `.html` file natively, and `cleanUrls: true` in `vercel.json` provides clean URLs automatically:

| File | Vercel URL | Content |
|---|---|---|
| `index.html` | `/` | **Giới thiệu (Overview):** Hero, benefits, stats, Way B vs Way A comparison, and plugin architecture |
| `features.html` | `/features` | **Tính năng (Features):** Word & Testywhere spotlights, Dashboard gallery, 11-skill explorer, and output formats |
| `guide.html` | `/guide` | **Hướng dẫn (Guide):** Way A (`cloud-template/`), Way B (Plugin), and FAQ (`#cloud`, `#plugin`, `#faq`) |
| `supportme.html` | `/supportme` | **Ủng hộ (Support):** Donate QR poster, free ways to help, and direct contact links |

## Preview Locally

No build step or dependencies are required:

```powershell
python -m http.server 4173 --directory vercel
```

Then open `http://localhost:4173`.

## Deploy to Vercel

1. Import the repository in Vercel.
2. Set **Root Directory** to `vercel`.
3. Leave **Build Command** empty and **Output Directory** empty (static site).
4. Deploy.

## Contact

- Email: [xxorleans0@gmail.com](mailto:xxorleans0@gmail.com)
