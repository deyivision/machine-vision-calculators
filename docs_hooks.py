
import html
import json

def on_post_page(output, page, config):
    url = page.canonical_url
    title = page.meta.get("title") or page.title
    desc = page.meta.get("description") or config["site_description"]
    article = {
        "@context": "https://schema.org",
        "@type": "TechArticle",
        "headline": title,
        "description": desc,
        "url": url,
        "license": "https://opensource.org/license/mit",
        "author": {"@type": "Organization", "name": "Deyi Vision"},
    }
    tags = {"og:type": "article", "og:title": title, "og:description": desc, "og:url": url}
    extra = "".join(
        '<meta property="' + k + '" content="' + html.escape(v or "", quote=True) + '">'
        for k, v in tags.items()
    )
    data = json.dumps(article, ensure_ascii=False).replace("<", chr(92) + "u003c")
    extra += '<script type="application/ld+json">' + data + "</" + "script>"
    return output.replace("</head>", extra + "</head>", 1)
