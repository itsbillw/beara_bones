"""Tests of the home app: site files."""

import re
from datetime import UTC, datetime
from pathlib import Path

from django.test import TestCase, override_settings
from django.urls import reverse


class SiteFilesTests(TestCase):
    """Error pages, link previews and the small well-known files."""

    def test_404_page_uses_site_design(self) -> None:
        response = self.client.get("/no-such-page")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "This page wandered off.", status_code=404)
        self.assertContains(response, "/no-such-page", status_code=404)
        self.assertContains(response, 'id="site-header"', status_code=404)

    def test_500_page_renders_without_request_context(self) -> None:
        from django.template import loader

        html = loader.get_template("500.html").render({})
        self.assertIn("Something broke on the Pi.", html)
        self.assertIn("home/css/site.css", html)

    def test_pages_have_title_description_and_link_preview(self) -> None:
        response = self.client.get(reverse("data:data") + "?league=39")
        self.assertContains(response, "<title>itsbillw - Football data</title>")
        self.assertContains(response, 'name="description"', count=1)
        # Canonical and og:url drop the query string.
        self.assertContains(response, '<link rel="canonical" href="http://testserver/data" />')
        self.assertContains(response, '<meta property="og:url" content="http://testserver/data" />')
        self.assertContains(response, 'content="http://testserver/static/home/images/og-card.png"')
        self.assertContains(response, 'name="twitter:card" content="summary_large_image"')
        self.assertContains(response, f'rel="manifest" href="{reverse("home:webmanifest")}"')
        self.assertNotContains(response, 'name="robots"')

    def test_robots_txt(self) -> None:
        response = self.client.get("/robots.txt")
        self.assertEqual(response["Content-Type"], "text/plain; charset=utf-8")
        body = response.content.decode()
        self.assertIn("Disallow: /admin/", body)
        self.assertIn("Sitemap: http://testserver/sitemap.xml", body)

    def test_sitemap_lists_public_pages_only(self) -> None:
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        for path in ("/", "/about", "/data"):
            self.assertIn(f"<loc>http://testserver{path}</loc>", body)
        self.assertNotIn("/admin/", body)
        self.assertNotIn("/if-", body)  # the poem stays a homepage secret

    @override_settings(CONTACT_EMAIL="hello@example.com")
    def test_security_txt(self) -> None:
        from datetime import timedelta

        response = self.client.get("/.well-known/security.txt")
        body = response.content.decode()
        self.assertIn("Contact: mailto:hello@example.com", body)
        self.assertIn("Canonical: http://testserver/.well-known/security.txt", body)
        expires = next(line for line in body.splitlines() if line.startswith("Expires: "))
        when = datetime.fromisoformat(expires.removeprefix("Expires: ").replace("Z", "+00:00"))
        self.assertLess(when - datetime.now(UTC), timedelta(days=365))

    @override_settings(CONTACT_EMAIL="")
    def test_no_security_txt_without_a_contact(self) -> None:
        # The standard requires a contact, so without one there is no file.
        self.assertEqual(self.client.get("/.well-known/security.txt").status_code, 404)

    def test_webmanifest(self) -> None:
        response = self.client.get("/site.webmanifest")
        self.assertEqual(response["Content-Type"], "application/manifest+json")
        manifest = response.json()
        self.assertEqual(manifest["start_url"], "/")
        sizes = {(icon["sizes"], icon.get("purpose", "any")) for icon in manifest["icons"]}
        self.assertEqual(sizes, {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")})

    def test_the_sites_descriptions_name_no_notes(self) -> None:
        html = self.client.get("/").content.decode()
        description = re.search(r'name="description"\s+content="([^"]+)"', html)
        lede = re.search(r'<p class="hero-lede">(.*?)</p>', html, re.DOTALL)
        assert description and lede
        for text in (description[1], lede[1], self.client.get("/site.webmanifest").json()["description"]):
            with self.subTest(text):
                self.assertIn("football", text)
                self.assertNotIn("notes", text)

    def test_favicon_ico_redirects_to_png(self) -> None:
        response = self.client.get("/favicon.ico")
        self.assertRedirects(response, "/static/home/images/tukibill-64.png", fetch_redirect_response=False)

    def test_icon_and_preview_files_exist(self) -> None:
        static_dir = Path(__file__).resolve().parents[1] / "static" / "home"
        for name in (
            "images/og-card.png",
            "icons/apple-touch-icon.png",
            "icons/icon-192.png",
            "icons/icon-512.png",
            "icons/icon-maskable-512.png",
            "images/tukibill-604.webp",
            "images/tukibill-420.webp",
            "images/tukibill-104.webp",
            "images/tukibill-64.png",
            "images/itsbillw-logo-106.webp",
        ):
            with self.subTest(name=name):
                self.assertTrue((static_dir / name).is_file())
