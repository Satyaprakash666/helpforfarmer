import json
import os
import re
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from unittest.mock import patch
from urllib.parse import urlparse

from PIL import Image

import app as flask_app


class HTMLSEOInspector(HTMLParser):
    """Lightweight HTML parser to inspect meta tags, Open Graph, Twitter, JSON-LD, breadcrumbs, and headings."""

    def __init__(self):
        super().__init__()
        self.titles = []
        self._in_title = False
        self._current_title = []

        self.descriptions = []
        self.canonicals = []
        self.robots = []
        self.og = {}
        self.twitter = {}
        self.links = []
        self.link_attrs = []
        self.images = []
        self.main_count = 0
        self._main_depth = 0
        self.nested_main = False

        self.headings = []
        self._current_heading_level = None
        self._current_heading_text = []

        self.json_ld = []
        self._in_json_ld = False
        self._current_json_ld = []

        self.has_breadcrumb_nav = False
        self._in_breadcrumb_nav = False
        self.breadcrumb_items = []
        self._in_breadcrumb_item = False
        self._current_bc_href = None
        self._current_bc_aria_current = None
        self._current_bc_text = []

    def handle_starttag(self, tag, attrs):
        attr_dict = {k.lower(): v for k, v in attrs}
        tag_lower = tag.lower()

        if tag_lower == "title":
            self._in_title = True
            self._current_title = []
        elif tag_lower == "meta":
            name = (attr_dict.get("name") or "").lower()
            prop = (attr_dict.get("property") or "").lower()
            content = attr_dict.get("content", "")
            if name == "description":
                self.descriptions.append(content)
            elif name == "robots":
                self.robots.append(content.lower())
            elif name.startswith("twitter:"):
                self.twitter[name] = content
            if prop.startswith("og:"):
                self.og[prop] = content
        elif tag_lower == "link":
            rel_values = (attr_dict.get("rel") or "").lower().split()
            if "canonical" in rel_values:
                self.canonicals.append(attr_dict.get("href", ""))
        elif tag_lower == "script" and (attr_dict.get("type") or "").lower() == "application/ld+json":
            self._in_json_ld = True
            self._current_json_ld = []
        elif tag_lower == "nav" and "breadcrumb-nav" in (attr_dict.get("class") or "").split():
            self.has_breadcrumb_nav = True
            self._in_breadcrumb_nav = True
        elif self._in_breadcrumb_nav and tag_lower == "li":
            self._in_breadcrumb_item = True
            self._current_bc_href = None
            self._current_bc_aria_current = None
            self._current_bc_text = []
        elif self._in_breadcrumb_item and tag_lower == "a":
            self._current_bc_href = attr_dict.get("href")
        elif self._in_breadcrumb_item and tag_lower == "span":
            self._current_bc_aria_current = attr_dict.get("aria-current")
        elif tag_lower == "a":
            href = attr_dict.get("href")
            if href is not None:
                self.links.append(href)
                self.link_attrs.append({"href": href, "rel": (attr_dict.get("rel") or "").lower()})
        elif tag_lower == "img":
            self.images.append(
                {
                    "src": attr_dict.get("src"),
                    "alt": attr_dict.get("alt"),
                    "loading": attr_dict.get("loading"),
                }
            )
        elif tag_lower == "main":
            if self._main_depth > 0:
                self.nested_main = True
            self.main_count += 1
            self._main_depth += 1
        elif tag_lower in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._current_heading_level = int(tag_lower[1])
            self._current_heading_text = []

        if not self._in_breadcrumb_item and tag_lower == "a":
            pass

    def handle_data(self, data):
        if self._in_title:
            self._current_title.append(data)
        if self._in_json_ld:
            self._current_json_ld.append(data)
        if self._in_breadcrumb_item:
            self._current_bc_text.append(data)
        if self._current_heading_level is not None:
            self._current_heading_text.append(data)

    def handle_endtag(self, tag):
        tag_lower = tag.lower()
        if tag_lower == "title" and self._in_title:
            self.titles.append("".join(self._current_title).strip())
            self._in_title = False
        elif tag_lower == "script" and self._in_json_ld:
            raw = "".join(self._current_json_ld).strip()
            self.json_ld.append(json.loads(raw))
            self._in_json_ld = False
        elif self._in_breadcrumb_nav and tag_lower == "nav":
            self._in_breadcrumb_nav = False
        elif self._in_breadcrumb_item and tag_lower == "li":
            text = " ".join("".join(self._current_bc_text).split())
            self.breadcrumb_items.append(
                {
                    "name": text,
                    "href": self._current_bc_href,
                    "aria_current": self._current_bc_aria_current,
                }
            )
            self._in_breadcrumb_item = False
        elif tag_lower == "main":
            if self._main_depth > 0:
                self._main_depth -= 1
        elif (
            tag_lower in {"h1", "h2", "h3", "h4", "h5", "h6"}
            and self._current_heading_level == int(tag_lower[1])
        ):
            text = " ".join("".join(self._current_heading_text).split())
            self.headings.append((self._current_heading_level, text))
            self._current_heading_level = None


class SEOFundamentalsTestCase(unittest.TestCase):
    PUBLIC_ROUTES = [
        ("/", "https://helpforfarmer.app/"),
        ("/tools", "https://helpforfarmer.app/tools"),
        ("/disease", "https://helpforfarmer.app/disease"),
        ("/storage", "https://helpforfarmer.app/storage"),
        ("/weather", "https://helpforfarmer.app/weather"),
        ("/ask-ai", "https://helpforfarmer.app/ask-ai"),
        ("/about", "https://helpforfarmer.app/about"),
        ("/blog/", "https://helpforfarmer.app/blog/"),
        (
            "/blog/how-to-identify-plant-diseases-from-leaf-pictures/",
            "https://helpforfarmer.app/blog/how-to-identify-plant-diseases-from-leaf-pictures/",
        ),
        (
            "/blog/weather-forecast-for-farmers/",
            "https://helpforfarmer.app/blog/weather-forecast-for-farmers/",
        ),
        (
            "/blog/ai-farming-assistant/",
            "https://helpforfarmer.app/blog/ai-farming-assistant/",
        ),
    ]

    BLOG_ARTICLE_ROUTES = [
        "/blog/how-to-identify-plant-diseases-from-leaf-pictures/",
        "/blog/weather-forecast-for-farmers/",
        "/blog/ai-farming-assistant/",
    ]

    INNER_BREADCRUMBS = {
        "/tools": [("Home", "/"), ("Agricultural Tools", None)],
        "/disease": [("Home", "/"), ("Disease Prediction", None)],
        "/storage": [("Home", "/"), ("Cold Storage Locator", None)],
        "/weather": [("Home", "/"), ("Weather Forecast", None)],
        "/ask-ai": [("Home", "/"), ("Ask AI", None)],
        "/about": [("Home", "/"), ("About", None)],
        "/blog/": [("Home", "/"), ("Blog", None)],
        "/blog/how-to-identify-plant-diseases-from-leaf-pictures/": [
            ("Home", "/"),
            ("Blog", "/blog/"),
            ("Identify Plant Diseases from Leaves", None),
        ],
        "/blog/weather-forecast-for-farmers/": [
            ("Home", "/"),
            ("Blog", "/blog/"),
            ("Weather Forecast for Farmers", None),
        ],
        "/blog/ai-farming-assistant/": [
            ("Home", "/"),
            ("Blog", "/blog/"),
            ("How Ask-AI Helps Farmers", None),
        ],
    }

    LEGACY_REDIRECTS = [
        ("/home", "/"),
        ("/index", "/"),
        ("/ask-AI", "/ask-ai"),
        ("/blog", "/blog/"),
        (
            "/blog/how-to-identify-plant-diseases-from-leaf-pictures",
            "/blog/how-to-identify-plant-diseases-from-leaf-pictures/",
        ),
        ("/blog/weather-forecast-for-farmers", "/blog/weather-forecast-for-farmers/"),
        ("/blog/ai-farming-assistant", "/blog/ai-farming-assistant/"),
    ]

    def setUp(self):
        flask_app.app.config["TESTING"] = True
        self.client = flask_app.app.test_client()

    def _inspect_route(self, route):
        response = self.client.get(route)
        self.assertEqual(response.status_code, 200, f"{route} did not return 200")
        html = response.get_data(as_text=True)
        parser = HTMLSEOInspector()
        parser.feed(html)
        return html, parser

    def test_unique_titles_and_meta_descriptions(self):
        seen_titles = {}
        seen_descriptions = {}

        for route, _ in self.PUBLIC_ROUTES:
            _, parser = self._inspect_route(route)
            self.assertEqual(len(parser.titles), 1, f"{route} should have exactly 1 <title>")
            title = parser.titles[0]
            self.assertTrue(title, f"{route} title must not be empty")
            self.assertNotIn(title, seen_titles, f"Duplicate title on {route} and {seen_titles.get(title)}")
            seen_titles[title] = route

            self.assertEqual(
                len(parser.descriptions),
                1,
                f"{route} should have exactly 1 meta description",
            )
            description = parser.descriptions[0].strip()
            self.assertTrue(description, f"{route} meta description must not be empty")
            self.assertNotIn(
                description,
                seen_descriptions,
                f"Duplicate description on {route} and {seen_descriptions.get(description)}",
            )
            seen_descriptions[description] = route

    def test_canonical_urls_and_no_noindex(self):
        seen_canonicals = {}

        for route, expected_canonical in self.PUBLIC_ROUTES:
            _, parser = self._inspect_route(route)
            self.assertEqual(len(parser.canonicals), 1, f"{route} should have exactly 1 canonical link")
            canonical = parser.canonicals[0]
            self.assertEqual(canonical, expected_canonical)
            self.assertTrue(canonical.startswith("https://helpforfarmer.app"))
            self.assertNotIn(
                canonical,
                seen_canonicals,
                f"Duplicate canonical {canonical} on {route} and {seen_canonicals.get(canonical)}",
            )
            seen_canonicals[canonical] = route

            for robots_content in parser.robots:
                self.assertNotIn("noindex", robots_content, f"{route} must not be noindex")

    def test_open_graph_and_twitter_cards(self):
        required_og = {"og:title", "og:description", "og:type", "og:url", "og:image", "og:site_name"}
        required_twitter = {"twitter:card", "twitter:title", "twitter:description", "twitter:image"}

        expected_page_images = {
            "/": "https://helpforfarmer.app/static/images/og-default.jpg",
            "/tools": "https://helpforfarmer.app/static/images/drone-700.jpg",
            "/disease": "https://helpforfarmer.app/static/images/Keep_Garden-Header-700.jpg",
            "/storage": "https://helpforfarmer.app/static/images/NE-Cold-Storage-Rendering-700.jpg",
            "/weather": "https://helpforfarmer.app/static/images/cloud-weather-with-sun-and-rain-vector-17952012-700.jpg",
            "/ask-ai": "https://helpforfarmer.app/static/images/close-up-700.jpg",
            "/about": "https://helpforfarmer.app/static/images/about.png",
            "/blog/": "https://helpforfarmer.app/static/images/og-default.jpg",
        }

        og_default_path = os.path.join(flask_app.app.static_folder, "images", "og-default.jpg")
        self.assertTrue(os.path.isfile(og_default_path), "static/images/og-default.jpg must exist")
        with Image.open(og_default_path) as og_img:
            self.assertEqual(og_img.format, "JPEG")
            self.assertEqual(og_img.size, (1200, 630))

        for route, expected_canonical in self.PUBLIC_ROUTES:
            _, parser = self._inspect_route(route)
            self.assertTrue(required_og.issubset(parser.og.keys()), f"Missing OG tags on {route}: {parser.og}")
            self.assertTrue(
                required_twitter.issubset(parser.twitter.keys()),
                f"Missing Twitter tags on {route}: {parser.twitter}",
            )
            self.assertNotIn("twitter:site", parser.twitter, "Do not invent twitter:site")

            self.assertEqual(parser.og["og:title"], parser.titles[0])
            self.assertEqual(parser.og["og:description"], parser.descriptions[0])
            expected_og_type = "article" if route in self.BLOG_ARTICLE_ROUTES else "website"
            self.assertEqual(parser.og["og:type"], expected_og_type)
            self.assertEqual(parser.og["og:url"], expected_canonical)
            self.assertEqual(parser.og["og:site_name"], "HelpForFarmer")

            self.assertEqual(parser.twitter["twitter:card"], "summary_large_image")
            self.assertEqual(parser.twitter["twitter:title"], parser.og["og:title"])
            self.assertEqual(parser.twitter["twitter:description"], parser.og["og:description"])
            self.assertEqual(parser.twitter["twitter:image"], parser.og["og:image"])

            image_url = parser.og["og:image"]
            self.assertTrue(image_url.startswith("https://helpforfarmer.app/static/images/"))
            if route in expected_page_images:
                self.assertEqual(image_url, expected_page_images[route])
            image_path = urlparse(image_url).path
            img_res = self.client.get(image_path)
            self.assertEqual(img_res.status_code, 200, f"Social image {image_path} must be accessible")
            img_res.close()

    def test_breadcrumbs_and_json_ld(self):
        expected_page_types = {
            "/": "WebPage",
            "/tools": "CollectionPage",
            "/disease": "WebPage",
            "/storage": "WebPage",
            "/weather": "WebPage",
            "/ask-ai": "WebPage",
            "/about": "AboutPage",
            "/blog/": "CollectionPage",
        }

        _, home_parser = self._inspect_route("/")
        self.assertFalse(home_parser.has_breadcrumb_nav, "Homepage must not display breadcrumbs")
        self.assertEqual(len(home_parser.json_ld), 1, "Homepage should have 1 unified JSON-LD @graph block")
        self.assertEqual(home_parser.json_ld[0]["@context"], "https://schema.org")
        home_graph = home_parser.json_ld[0]["@graph"]
        home_types = [node["@type"] for node in home_graph]
        self.assertEqual(home_types, ["Organization", "WebSite", "WebPage"])
        self.assertNotIn("BreadcrumbList", home_types)
        self.assertNotIn("BlogPosting", home_types)
        self.assertNotIn("Article", home_types)

        home_page_node = home_graph[2]
        self.assertEqual(home_page_node["@id"], "https://helpforfarmer.app/")
        self.assertEqual(home_page_node["url"], "https://helpforfarmer.app/")
        self.assertEqual(home_page_node["isPartOf"], {"@id": "https://helpforfarmer.app/#website"})
        self.assertEqual(home_page_node["about"], {"@id": "https://helpforfarmer.app/#organization"})

        for route, expected_items in self.INNER_BREADCRUMBS.items():
            _, parser = self._inspect_route(route)
            self.assertTrue(parser.has_breadcrumb_nav, f"{route} must display breadcrumbs")
            self.assertEqual(len(parser.breadcrumb_items), len(expected_items))

            for idx, (item, (exp_name, exp_href)) in enumerate(zip(parser.breadcrumb_items, expected_items)):
                self.assertEqual(item["name"], exp_name)
                self.assertEqual(item["href"], exp_href)
                if idx == len(expected_items) - 1:
                    self.assertEqual(item["aria_current"], "page")
                else:
                    self.assertIsNone(item["aria_current"])
                    link_res = self.client.get(item["href"])
                    self.assertEqual(link_res.status_code, 200)

            self.assertEqual(len(parser.json_ld), 1, f"{route} should have exactly 1 JSON-LD block")
            doc = parser.json_ld[0]
            self.assertEqual(doc["@context"], "https://schema.org")
            graph = doc["@graph"]
            node_ids = [node.get("@id") for node in graph if node.get("@id")]
            self.assertEqual(len(node_ids), len(set(node_ids)), f"Duplicate @id values in {route} graph: {node_ids}")

            types = [node["@type"] for node in graph]
            expected_page_type = expected_page_types.get(route, "WebPage")
            expected_canonical = f"https://helpforfarmer.app{route}"

            if route in self.BLOG_ARTICLE_ROUTES:
                self.assertEqual(types, ["Organization", "WebSite", "WebPage", "BreadcrumbList", "BlogPosting"])
                page_node = next(node for node in graph if node["@type"] == "WebPage")
                bp = next(node for node in graph if node["@type"] == "BlogPosting")
                self.assertEqual(page_node["@id"], expected_canonical)
                self.assertEqual(page_node["url"], expected_canonical)
                self.assertEqual(page_node["isPartOf"], {"@id": "https://helpforfarmer.app/#website"})
                self.assertEqual(page_node["breadcrumb"], {"@id": f"{expected_canonical}#breadcrumb"})
                self.assertEqual(page_node["mainEntity"], {"@id": bp["@id"]})

                self.assertTrue(bp["headline"])
                self.assertTrue(bp["datePublished"])
                self.assertRegex(bp["datePublished"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}([+-]\d{2}:\d{2}|Z)$")
                self.assertTrue(bp["dateModified"])
                self.assertRegex(bp["dateModified"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}([+-]\d{2}:\d{2}|Z)$")
                self.assertEqual(bp["author"], {"@id": "https://helpforfarmer.app/#organization"})
                self.assertEqual(bp["url"], expected_canonical)
                self.assertEqual(bp["mainEntityOfPage"]["@id"], bp["url"])
                self.assertEqual(bp["publisher"], {"@id": "https://helpforfarmer.app/#organization"})

                images = bp["image"] if isinstance(bp["image"], list) else [bp["image"]]
                self.assertGreaterEqual(len(images), 1)
                for img_item in images:
                    img_url = img_item["url"] if isinstance(img_item, dict) else img_item
                    self.assertTrue(img_url.startswith("https://helpforfarmer.app/static/images/"))
                    img_res = self.client.get(urlparse(img_url).path)
                    self.assertEqual(img_res.status_code, 200, f"Article image {img_url} must return 200")
                    if isinstance(img_item, dict):
                        with Image.open(
                            os.path.join(flask_app.app.static_folder, urlparse(img_url).path.replace("/static/", "", 1))
                        ) as pil_img:
                            self.assertEqual((img_item["width"], img_item["height"]), pil_img.size)
                    img_res.close()
            else:
                self.assertEqual(types, ["Organization", "WebSite", expected_page_type, "BreadcrumbList"])
                self.assertNotIn("BlogPosting", types)
                self.assertNotIn("Article", types)
                page_node = next(node for node in graph if node["@type"] == expected_page_type)
                self.assertEqual(page_node["@id"], expected_canonical)
                self.assertEqual(page_node["url"], expected_canonical)
                self.assertEqual(page_node["isPartOf"], {"@id": "https://helpforfarmer.app/#website"})
                self.assertEqual(page_node["breadcrumb"], {"@id": f"{expected_canonical}#breadcrumb"})
                if route == "/about":
                    self.assertEqual(page_node["mainEntity"], {"@id": "https://helpforfarmer.app/#organization"})
                else:
                    self.assertEqual(page_node["about"], {"@id": "https://helpforfarmer.app/#organization"})

            for disallowed_type in ("WebApplication", "SoftwareApplication", "FAQPage", "HowTo", "Product", "LocalBusiness"):
                self.assertNotIn(disallowed_type, types)

            schema = next(node for node in graph if node["@type"] == "BreadcrumbList")
            elements = schema["itemListElement"]
            self.assertEqual(len(elements), len(expected_items))
            for idx, (exp_name, exp_href) in enumerate(expected_items, start=1):
                item_url = f"https://helpforfarmer.app{exp_href if exp_href else route}"
                self.assertEqual(
                    elements[idx - 1],
                    {
                        "@type": "ListItem",
                        "position": idx,
                        "name": exp_name,
                        "item": item_url,
                    },
                )

    def test_organization_and_website_schemas(self):
        for route, _ in self.PUBLIC_ROUTES:
            _, parser = self._inspect_route(route)
            self.assertEqual(len(parser.json_ld), 1)
            doc = parser.json_ld[0]
            self.assertEqual(doc["@context"], "https://schema.org")
            graph = doc["@graph"]

            orgs = [n for n in graph if n.get("@type") == "Organization"]
            sites = [n for n in graph if n.get("@type") == "WebSite"]
            self.assertEqual(len(orgs), 1, f"{route} must have exactly 1 Organization entity")
            self.assertEqual(len(sites), 1, f"{route} must have exactly 1 WebSite entity")

            org = orgs[0]
            self.assertEqual(org["@id"], "https://helpforfarmer.app/#organization")
            self.assertEqual(org["name"], "HelpForFarmer")
            self.assertEqual(org["alternateName"], "Help For Farmer")
            self.assertEqual(org["email"], "helpforfarmer04@gmail.com")
            self.assertEqual(org["url"], "https://helpforfarmer.app/")
            self.assertTrue(org["description"])
            self.assertEqual(
                org["logo"],
                {
                    "@type": "ImageObject",
                    "url": "https://helpforfarmer.app/static/images/helpforfarmer-logo-1.webp",
                    "width": 361,
                    "height": 361,
                },
            )
            self.assertNotIn("helpforfarmer-logo.webp", json.dumps(doc))
            logo_res = self.client.get(urlparse(org["logo"]["url"]).path)
            self.assertEqual(logo_res.status_code, 200)
            logo_res.close()
            for unverified in (
                "sameAs",
                "address",
                "telephone",
                "contactPoint",
                "legalName",
                "foundingDate",
                "founder",
                "numberOfEmployees",
                "aggregateRating",
                "review",
            ):
                self.assertNotIn(unverified, org)

            site = sites[0]
            self.assertEqual(site["@id"], "https://helpforfarmer.app/#website")
            self.assertEqual(site["name"], "HelpForFarmer")
            self.assertEqual(site["url"], "https://helpforfarmer.app/")
            self.assertEqual(site["publisher"], {"@id": org["@id"]})
            self.assertNotIn("potentialAction", site)

    def test_blog_posting_schema_helper_and_escaping(self):
        with flask_app.app.test_request_context("/tools"):
            minimal_ctx = flask_app.build_seo_context(
                "tools",
                article={"headline": 'Crop Guide: "Soil" & <Water>'},
            )
            minimal_graph = minimal_ctx["structured_data"]["@graph"]
            articles = [n for n in minimal_graph if n.get("@type") == "BlogPosting"]
            self.assertEqual(len(articles), 1)
            art = articles[0]
            self.assertEqual(art["headline"], 'Crop Guide: "Soil" & <Water>')
            self.assertEqual(art["publisher"], {"@id": "https://helpforfarmer.app/#organization"})
            self.assertEqual(art["mainEntityOfPage"]["@id"], minimal_ctx["canonical_url"])
            for omitted in ("author", "datePublished", "dateModified", "image", "articleBody"):
                self.assertNotIn(omitted, art)

            full_ctx = flask_app.build_seo_context(
                "tools",
                article={
                    "headline": "Seasonal Care",
                    "image": "images/drone-700.jpg",
                    "datePublished": "2026-01-15",
                    "dateModified": "2026-02-01",
                    "author": "Satya Prakash Shrivastava",
                    "articleBody": "Sample verified article text.",
                },
            )
            full_art = next(
                n for n in full_ctx["structured_data"]["@graph"] if n.get("@type") == "BlogPosting"
            )
            self.assertEqual(full_art["datePublished"], "2026-01-15")
            self.assertEqual(full_art["dateModified"], "2026-02-01")
            self.assertEqual(full_art["author"], {"@type": "Person", "name": "Satya Prakash Shrivastava"})
            self.assertEqual(
                full_art["image"],
                "https://helpforfarmer.app/static/images/drone-700.jpg",
            )
            rendered = flask_app.render_template("partials/seo_head.html", seo=minimal_ctx)
            parser = HTMLSEOInspector()
            parser.feed(rendered)
            self.assertEqual(len(parser.json_ld), 1)

    def test_legacy_urls_return_301_without_chains(self):
        for old_path, expected_path in self.LEGACY_REDIRECTS:
            res = self.client.get(old_path, follow_redirects=False)
            self.assertEqual(res.status_code, 301, f"{old_path} should return HTTP 301")
            location_path = urlparse(res.headers["Location"]).path
            self.assertEqual(location_path, expected_path)

            final_res = self.client.get(location_path, follow_redirects=False)
            self.assertEqual(final_res.status_code, 200, f"Redirect target {location_path} should return 200")

            res_with_query = self.client.get(f"{old_path}?utm_source=test", follow_redirects=False)
            self.assertEqual(res_with_query.status_code, 301)
            parsed = urlparse(res_with_query.headers["Location"])
            self.assertEqual(parsed.path, expected_path)
            self.assertEqual(parsed.query, "utm_source=test")

    def test_trailing_slash_consistency(self):
        for route, _ in self.PUBLIC_ROUTES:
            if route == "/" or route.startswith("/blog"):
                continue
            res = self.client.get(f"{route}/", follow_redirects=False)
            self.assertEqual(res.status_code, 404, f"{route}/ should not create duplicate 200 content")

    def test_canonical_strips_query_parameters(self):
        for route, expected_canonical in self.PUBLIC_ROUTES:
            _, parser = self._inspect_route(f"{route}?utm_source=test&ref=123")
            self.assertEqual(parser.canonicals, [expected_canonical])
            self.assertEqual(parser.og["og:url"], expected_canonical)

    def test_heading_hierarchy_on_every_public_page(self):
        for route, _ in self.PUBLIC_ROUTES:
            _, parser = self._inspect_route(route)
            h1s = [text for level, text in parser.headings if level == 1]
            self.assertEqual(len(h1s), 1, f"{route} must have exactly 1 H1, found {h1s}")
            self.assertTrue(h1s[0], f"{route} H1 must not be empty")

            prev_level = 0
            for level, _ in parser.headings:
                if prev_level == 0:
                    self.assertEqual(level, 1, f"{route} first heading must be H1, got H{level}")
                else:
                    self.assertLessEqual(
                        level,
                        prev_level + 1,
                        f"{route} skips heading level from H{prev_level} to H{level}",
                    )
                prev_level = level

    def test_internal_links_use_canonical_urls(self):
        expected_canonical_paths = {route for route, _ in self.PUBLIC_ROUTES if not route.startswith("/blog/")}
        expected_canonical_paths.add("/blog/")
        legacy_or_broken_paths = {"/home", "/index", "/ask-AI", "/blog"}

        _, nav_parser = self._inspect_route("/navbar")
        self.assertEqual(set(nav_parser.links), expected_canonical_paths)

        _, footer_parser = self._inspect_route("/footer")
        footer_internal_links = {
            href for href in footer_parser.links if href.startswith("/") and not href.startswith("//")
        }
        self.assertEqual(footer_internal_links, expected_canonical_paths)
        self.assertIn("mailto:helpforfarmer04@gmail.com", footer_parser.links)

        for route, _ in self.PUBLIC_ROUTES:
            html, parser = self._inspect_route(route)
            internal_links = {
                href for href in parser.links if href.startswith("/") and not href.startswith("//")
            }
            self.assertTrue(
                expected_canonical_paths.issubset(internal_links),
                f"{route} should expose all top-level canonical pages via ordinary HTML links; got {internal_links}",
            )
            self.assertTrue(
                internal_links.isdisjoint(legacy_or_broken_paths),
                f"{route} contains legacy/redirect internal links: {internal_links & legacy_or_broken_paths}",
            )
            for link in internal_links:
                res = self.client.get(link, follow_redirects=False)
                self.assertEqual(res.status_code, 200, f"Internal link {link} on {route} returned {res.status_code}")

            if route != "/":
                self.assertIn("css/breadcrumbs.css", html)
                self.assertIn('class="site-breadcrumb-shell"', html)
                self.assertIn('class="related-resources"', html)
            else:
                self.assertNotIn("css/breadcrumbs.css", html)
                self.assertNotIn("css/blog.css", html)
                self.assertNotIn('class="site-breadcrumb-shell"', html)
                self.assertNotIn("onclick=\"window.location.href", html)

    def test_blog_listing_articles_ask_ai_and_outbound_links(self):
        _, blog_parser = self._inspect_route("/blog/")
        self.assertIn("/ask-ai", blog_parser.links)
        for article_route in self.BLOG_ARTICLE_ROUTES:
            self.assertIn(article_route, blog_parser.links)

        expected_feature_links = {
            "/blog/how-to-identify-plant-diseases-from-leaf-pictures/": "/disease",
            "/blog/weather-forecast-for-farmers/": "/weather",
            "/blog/ai-farming-assistant/": "/ask-ai",
        }
        for article_route, feature_link in expected_feature_links.items():
            html, parser = self._inspect_route(article_route)
            self.assertIn("/ask-ai", parser.links)
            self.assertIn(feature_link, parser.links)
            if article_route == "/blog/ai-farming-assistant/":
                self.assertIn("Ask Your Farming Question", html)

        _, art1_parser = self._inspect_route("/blog/how-to-identify-plant-diseases-from-leaf-pictures/")
        outbound = {a["href"]: a["rel"] for a in art1_parser.link_attrs if a["href"].startswith("https://")}
        self.assertIn("https://seonalabs.com", outbound)
        self.assertIn("https://www.fao.org/plant-production-protection/en/", outbound)
        for url in ("https://seonalabs.com", "https://www.fao.org/plant-production-protection/en/"):
            rel_tokens = set(outbound[url].split())
            self.assertTrue(rel_tokens.isdisjoint({"nofollow", "sponsored", "ugc"}))

        _, art2_parser = self._inspect_route("/blog/weather-forecast-for-farmers/")
        outbound2 = {a["href"]: a["rel"] for a in art2_parser.link_attrs if a["href"].startswith("https://")}
        self.assertIn("https://wmo.int/", outbound2)
        self.assertTrue(set(outbound2["https://wmo.int/"].split()).isdisjoint({"nofollow", "sponsored", "ugc"}))

    def test_sitemap_xml_valid_and_matches_canonicals(self):
        res = self.client.get("/sitemap.xml")
        self.assertEqual(res.status_code, 200)
        self.assertIn("application/xml", res.content_type)

        root = ET.fromstring(res.data)
        self.assertEqual(root.tag, "{http://www.sitemaps.org/schemas/sitemap/0.9}urlset")

        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [el.text for el in root.findall("sm:url/sm:loc", ns)]
        expected_locs = [canonical for _, canonical in self.PUBLIC_ROUTES]

        self.assertEqual(len(locs), len(expected_locs))
        self.assertEqual(set(locs), set(expected_locs))
        lastmods = root.findall("sm:url/sm:lastmod", ns)
        self.assertEqual(len(lastmods), len(self.BLOG_ARTICLE_ROUTES))

        for loc in locs:
            self.assertTrue(loc.startswith("https://helpforfarmer.app"))
            path = urlparse(loc).path or "/"
            _, parser = self._inspect_route(path)
            self.assertEqual(parser.canonicals, [loc])

        for excluded in [
            "/home",
            "/index",
            "/ask-AI",
            "/navbar",
            "/footer",
            "/predict",
            "/get-tools",
            "/get-api-key",
            "/tools/",
            "/disease/",
            "/storage/",
            "/weather/",
            "/ask-ai/",
            "/about/",
        ]:
            self.assertNotIn(f"https://helpforfarmer.app{excluded}", locs)

    def test_robots_txt_valid_and_allows_public_and_rendering_assets(self):
        res = self.client.get("/robots.txt")
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/plain", res.content_type)

        body = res.get_data(as_text=True)
        lines = [line.strip() for line in body.splitlines() if line.strip()]

        self.assertIn("User-agent: *", lines)
        self.assertIn("Allow: /", lines)
        self.assertNotIn("Disallow: /", lines)
        self.assertIn("Sitemap: https://helpforfarmer.app/sitemap.xml", lines)

        for must_not_block in ["/static", "/navbar", "/footer", "/get-tools"]:
            self.assertNotIn(f"Disallow: {must_not_block}", lines)

        for must_block in ["/predict", "/get-cold-storage", "/get_crop_info", "/get-api-key"]:
            self.assertIn(f"Disallow: {must_block}", lines)

        static_robots_path = os.path.join(flask_app.BASE_DIR, "robots.txt")
        self.assertTrue(os.path.isfile(static_robots_path))
        with open(static_robots_path, "r", encoding="utf-8") as f:
            static_body = f.read()
        self.assertEqual(body.replace("\r\n", "\n"), static_body.replace("\r\n", "\n"))

    def test_brand_logo_original_preserved_and_compressed_asset_valid(self):
        original_logo = os.path.join(flask_app.app.static_folder, "images", "Original", "Brand_Logo.png")
        square_logo = os.path.join(flask_app.app.static_folder, "images", "helpforfarmer-logo-1.webp")
        self.assertTrue(os.path.isfile(original_logo), "Original Brand_Logo.png must remain untouched")
        self.assertTrue(os.path.isfile(square_logo), "Square helpforfarmer-logo-1.webp must exist")

        with Image.open(original_logo) as orig_img:
            self.assertEqual(orig_img.format, "PNG")
            self.assertEqual(orig_img.size, (1493, 640))
        with Image.open(square_logo) as sq_img:
            self.assertEqual(sq_img.format, "WEBP")
            self.assertEqual(sq_img.size, (361, 361))

        res = self.client.get("/static/images/helpforfarmer-logo-1.webp")
        self.assertEqual(res.status_code, 200)
        res.close()

    def test_homepage_card_container_includes_blogs_card_in_order(self):
        html, _ = self._inspect_route("/")
        section_match = re.search(
            r'<section class="card-container">(.*?)</section>',
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(section_match, "Homepage must contain <section class='card-container'>")
        section_html = section_match.group(1)

        cards = re.findall(
            r'<a href="([^"]+)" class="card">(.*?)</a>',
            section_html,
            re.DOTALL,
        )
        expected_cards = [
            ("/tools", "New Farming Tools"),
            ("/disease", "AI Disease Detection"),
            ("/storage", "Cold Storage Locator"),
            ("/weather", "Weather Forecast"),
            ("/ask-ai", "Ask From AI"),
            ("/blog/", "Farming Blogs"),
            ("/about", "About HelpForFarmer"),
        ]
        self.assertEqual(len(cards), len(expected_cards))

        for (href, body), (exp_href, exp_heading) in zip(cards, expected_cards):
            self.assertEqual(href, exp_href)
            h2_match = re.search(r"<h2>(.*?)</h2>", body, re.DOTALL)
            self.assertIsNotNone(h2_match)
            self.assertEqual(h2_match.group(1).strip(), exp_heading)
            p_match = re.search(r"<p>(.*?)</p>", body, re.DOTALL)
            self.assertIsNotNone(p_match)
            self.assertTrue(p_match.group(1).strip())

        blogs_cards = [(href, body) for href, body in cards if href == "/blog/"]
        self.assertEqual(len(blogs_cards), 1, "Homepage must contain exactly one Blogs card")
        blogs_body = blogs_cards[0][1]
        self.assertIn("/static/images/farming-blogs-card-700.jpg", blogs_body)
        self.assertIn("/static/images/farming-blogs-card-400.webp", blogs_body)
        self.assertIn("/static/images/farming-blogs-card-1200.webp", blogs_body)
        self.assertNotIn("field.jpg", blogs_body)
        self.assertNotIn("field2-686", blogs_body)
        for asset_url in re.findall(r'/static/images/[^\s"\']+', blogs_body):
            asset_res = self.client.get(asset_url)
            self.assertEqual(asset_res.status_code, 200, f"Blogs card asset {asset_url} must return 200")
            asset_res.close()

        blog_res = self.client.get("/blog/")
        self.assertEqual(blog_res.status_code, 200)
        blog_res.close()

    def test_about_page_team_metadata_preserved_unchanged(self):
        _, parser = self._inspect_route("/about")
        self.assertEqual(parser.titles[0], "About HelpForFarmer — Agricultural Mission & Team")
        self.assertIn("and the team behind the platform", parser.descriptions[0])

    def test_seo_context_image_fallback_and_overrides(self):
        with flask_app.app.test_request_context("/tools"):
            ctx = flask_app.build_seo_context(
                "tools",
                og_type="article",
                image="images/does-not-exist.jpg",
                og_title="Custom Social Title",
            )
            self.assertEqual(ctx["og_type"], "article")
            self.assertEqual(ctx["og_title"], "Custom Social Title")
            self.assertEqual(
                ctx["og_image"],
                "https://helpforfarmer.app/static/images/og-default.jpg",
            )
            self.assertEqual(ctx["twitter_image"], ctx["og_image"])

    def test_fragment_routes_still_work(self):
        for route in ["/navbar", "/footer"]:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200)

    def test_nonexistent_routes_return_404(self):
        for missing_route in ["/nonexistent-page", "/blog/sample-post", "/blog/sample-post/", "/login"]:
            res = self.client.get(missing_route)
            self.assertEqual(res.status_code, 404, f"{missing_route} should return 404")

    def test_images_have_alt_text_and_valid_sources(self):
        for route, _ in self.PUBLIC_ROUTES:
            _, parser = self._inspect_route(route)
            for img in parser.images:
                self.assertIsNotNone(img["alt"], f"Missing alt attribute on {route}: {img}")
                self.assertTrue(img["alt"].strip(), f"Empty alt text on {route}: {img}")
                self.assertTrue(img["src"], f"Empty image src on {route}: {img}")
                if img["src"].startswith("/static/"):
                    img_res = self.client.get(img["src"])
                    self.assertEqual(img_res.status_code, 200, f"Image {img['src']} on {route} returned {img_res.status_code}")
                    img_res.close()

    def test_api_endpoints_basic_behavior(self):
        res_key = self.client.get("/get-api-key")
        self.assertEqual(res_key.status_code, 200)
        self.assertIn("apiKey", res_key.get_json())

        res_predict = self.client.post("/predict")
        self.assertEqual(res_predict.status_code, 200)
        self.assertEqual(res_predict.get_json(), {"error": "No image uploaded"})

        res_crop = self.client.post("/get_crop_info", json={})
        self.assertEqual(res_crop.status_code, 400)
        self.assertEqual(res_crop.get_json(), {"error": "No crop name provided"})

    def test_site_url_normalization(self):
        with patch.dict(os.environ, {"SITE_URL": "http://helpforfarmer.app/"}):
            self.assertEqual(flask_app.get_site_url(), "https://helpforfarmer.app")

    def test_single_main_landmark_on_every_page(self):
        for route, _ in self.PUBLIC_ROUTES:
            _, parser = self._inspect_route(route)
            self.assertEqual(parser.main_count, 1, f"{route} must have exactly 1 <main> landmark")
            self.assertFalse(parser.nested_main, f"{route} must not contain nested <main> landmarks")

        res_404 = self.client.get("/nonexistent-page")
        self.assertEqual(res_404.status_code, 404)
        parser_404 = HTMLSEOInspector()
        parser_404.feed(res_404.get_data(as_text=True))
        self.assertEqual(parser_404.main_count, 1, "404 page must have exactly 1 <main> landmark")
        self.assertFalse(parser_404.nested_main, "404 page must not contain nested <main> landmarks")

    def test_optimized_brand_logo_and_blog_card_images(self):
        logo_268 = os.path.join(flask_app.app.static_folder, "images", "helpforfarmer-logo-268.webp")
        logo_430 = os.path.join(flask_app.app.static_folder, "images", "helpforfarmer-logo-430.webp")
        self.assertTrue(os.path.isfile(logo_268))
        self.assertTrue(os.path.isfile(logo_430))
        with Image.open(logo_268) as im268:
            self.assertEqual(im268.format, "WEBP")
            self.assertEqual(im268.size, (268, 115))
        with Image.open(logo_430) as im430:
            self.assertEqual(im430.format, "WEBP")
            self.assertEqual(im430.size, (430, 184))

        for obsolete in ("helpforfarmer-logo.webp", "helpforfarmer-logo-desktop.webp", "helpforfarmer-logo-3.webp"):
            self.assertFalse(
                os.path.isfile(os.path.join(flask_app.app.static_folder, "images", obsolete)),
                f"Obsolete logo {obsolete} should be removed",
            )

        nav_html, _ = self._inspect_route("/navbar")
        self.assertIn("/static/images/helpforfarmer-logo-268.webp", nav_html)
        self.assertIn("/static/images/helpforfarmer-logo-430.webp 430w", nav_html)
        self.assertIn('width="268"', nav_html)
        self.assertIn('height="115"', nav_html)
        self.assertIn('alt="Help For Farmer"', nav_html)

        blogs_400 = os.path.join(flask_app.app.static_folder, "images", "farming-blogs-card-400.webp")
        self.assertTrue(os.path.isfile(blogs_400))
        with Image.open(blogs_400) as im_blog:
            self.assertEqual(im_blog.size, (400, 225))
        self.assertLess(os.path.getsize(blogs_400), 12500)

    def test_homepage_critical_path_and_asset_loading(self):
        home_html, _ = self._inspect_route("/")
        self.assertIn("GTM-N6NQSFPW", home_html)
        self.assertIn("poppins-400-latin.woff2", home_html)
        self.assertIn("poppins-700-latin.woff2", home_html)
        self.assertIn('rel="preload" as="image" type="image/avif"', home_html)
        self.assertIn('fetchpriority="high"', home_html)
        self.assertIn('media="print" onload="this.media=\'all\'"', home_html)
        self.assertNotIn("css/breadcrumbs.css", home_html)
        self.assertNotIn("css/blog.css", home_html)
        self.assertNotIn("js/script.js", home_html)
        self.assertIn('src="/static/js/navbar.js" defer', home_html)

        for route, _ in self.PUBLIC_ROUTES:
            html, _ = self._inspect_route(route)
            if route.startswith("/blog/"):
                self.assertIn("css/blog.css", html)
            else:
                self.assertNotIn("css/blog.css", html, f"{route} should not load blog.css")

    def test_static_cache_headers_and_dynamic_html(self):
        font_res = self.client.get("/static/fonts/poppins-400-latin.woff2")
        self.assertEqual(font_res.status_code, 200)
        self.assertIn("max-age=31536000", font_res.headers.get("Cache-Control", ""))
        self.assertIn("immutable", font_res.headers.get("Cache-Control", ""))
        font_res.close()

        img_res = self.client.get("/static/images/helpforfarmer-logo-268.webp")
        self.assertEqual(img_res.status_code, 200)
        self.assertIn("max-age=2592000", img_res.headers.get("Cache-Control", ""))
        img_res.close()

        css_res = self.client.get("/static/css/style.css")
        self.assertEqual(css_res.status_code, 200)
        self.assertIn("max-age=86400", css_res.headers.get("Cache-Control", ""))
        css_res.close()

        home_res = self.client.get("/")
        self.assertEqual(home_res.status_code, 200)
        self.assertNotIn("immutable", home_res.headers.get("Cache-Control", ""))
        home_res.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
