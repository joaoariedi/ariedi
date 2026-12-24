import re
from django.test import TestCase, override_settings
from django.utils import translation

# Production uses WhiteNoise's manifest storage, which needs `collectstatic` to have run;
# the test runner has no manifest, so {% static %} would raise. Plain storage keeps the
# templates renderable without changing what the tests assert.
PLAIN_STATIC = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@override_settings(STORAGES=PLAIN_STATIC)
class PublicPagesSmokeTest(TestCase):
    """Every public page renders, and the content brief's removals stay removed."""

    # LocaleMiddleware leaves the last request's language active on the test thread, so a
    # test that hits /pt-br/ would make the next test's reverse() emit Portuguese URLs.
    # Pin English and use literal paths: English is unprefixed, Portuguese is /pt-br/.
    def setUp(self):
        translation.activate("en")

    def tearDown(self):
        translation.deactivate()

    REMOVED_FROM_HOME = ["John Ariedi", "15+ years", "CISSP", "CISO", "9107", "paradigm shift", "Led a FAPESP", "v9.1.3"]

    # The hero headline of the brand design, in both languages.
    HEADLINE_EN = "I build the machine that turns vision into revenue"
    HEADLINE_PT = "Construo a máquina que transforma visão em receita"

    def test_home_renders_with_current_identity(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn("João Ariedi", body)
        self.assertIn('id="section-research"', body)
        self.assertIn('id="section-work"', body)
        self.assertIn('id="section-talks"', body)
        for removed in self.REMOVED_FROM_HOME:
            self.assertNotIn(removed, body, f"{removed!r} must not appear on the home page")

    def test_research_page_lists_meistudies_entry(self):
        response = self.client.get("/research")
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn('id="meistudies-2026"', body)
        self.assertIn("syntagm transition", body)
        self.assertIn("Why the full text is not published here yet", body)
        self.assertIn('id="simpep-2026"', body)
        self.assertIn('id="pucsp-2026"', body)
        self.assertIn("Organizational Maturity Framework", body)

    def test_whyproof_card_links_to_the_project_in_the_site_language(self):
        english = self.client.get("/").content.decode()
        portuguese = self.client.get("/pt-br/").content.decode()
        self.assertIn('href="https://whyproof.com/" target="_blank"', english)
        self.assertIn("Verifiable decision records for companies.", english)
        self.assertIn('href="https://whyproof.com/pt-br/" target="_blank"', portuguese)
        self.assertIn("Registros de decisão verificáveis para empresas.", portuguese)

    def test_forge_card_links_to_the_project_in_the_site_language(self):
        english = self.client.get("/").content.decode()
        portuguese = self.client.get("/pt-br/").content.decode()
        self.assertIn('href="https://forgeinnovationgroup.com/" target="_blank"', english)
        self.assertIn("Virtual Chief AI Officer (vCAIO) for companies built before AI", english)
        self.assertIn('href="https://forgeinnovationgroup.com/pt/" target="_blank"', portuguese)
        self.assertIn("Chief AI Officer virtual (vCAIO) para empresas que nasceram antes da IA", portuguese)

    def test_bio_and_services_invite_the_visitor_to_write(self):
        cases = (("", "Talk to me about your company", "AI%20adoption%20at%20my%20company"),
                 ("/pt-br", "Fale comigo sobre a sua empresa", "Ado%C3%A7%C3%A3o%20de%20IA%20na%20minha%20empresa"))
        for prefix, label, subject in cases:
            for page in ("/", "/advisory"):
                body = self.client.get(prefix + page).content.decode()
                link = f'<a class="btn" href="mailto:joaoariedi@gmail.com?subject={subject}"><span class="lnk">{label}</span></a>'
                self.assertEqual(body.count(link), 2, prefix + page)
                for section in ("section-about", "section-services"):
                    after = body[body.index(f'id="{section}"'):]
                    end = after.find('<div class="section ')
                    self.assertIn(link, after[:end] if end > 0 else after, f"{section} at {prefix + page}")

    def test_skills_lead_with_advisory_before_the_technical_groups(self):
        body = self.client.get("/").content.decode()
        skills = body[body.index('id="section-skills"'):].split('<div class="section ')[0]   # Interests uses the same table
        self.assertEqual(re.findall(r'<h4 class="spec-label">([^<]+)</h4>', skills),
                         ["AI adoption and strategy", "Leadership and governance", "Intelligence",
                          "AI engineering", "Engineering", "Security", "Fabrication"])

    def test_presentations_page_renders(self):
        response = self.client.get("/presentations")
        self.assertEqual(response.status_code, 200)

    DECKS = {
        "harness-software-engineering": "Harness Software Engineering",
        "organizational-intelligence": "Como preparar sua empresa para a IA agêntica",
        "agentic-work-transition": "AI Agentic Work Transition",
    }

    def test_presentations_page_links_every_deck(self):
        for prefix in ("", "/pt-br"):
            body = self.client.get(prefix + "/presentations").content.decode()
            for slug in self.DECKS:
                self.assertIn(f'href="{prefix}/presentations/{slug}"', body, prefix)
            self.assertIn(f'href="{prefix}/presentations/pdf/modern-engineering.pdf">', body, prefix)
            self.assertNotIn("<iframe", body, prefix)

    def test_each_deck_opens_in_the_site_language(self):
        """The deck page is the file as written plus one setLang call in the URL's language."""
        for slug, title in self.DECKS.items():
            for prefix, code in (("", "en"), ("/pt-br", "pt")):
                response = self.client.get(f"{prefix}/presentations/{slug}")
                self.assertEqual(response.status_code, 200, slug)
                self.assertTrue(response["Content-Type"].startswith("text/html"), slug)
                body = response.content.decode()
                self.assertIn(f"<title>{title}", body, slug)
                opener = f'setLang("{code}");</script></body>'
                self.assertIn(opener, body, f"{slug} at {prefix or '/'}")
                self.assertEqual(body.count("typeof setLang"), 1, slug)

    def test_decks_carry_canonical_and_hreflang_links(self):
        for slug in self.DECKS:
            for prefix in ("", "/pt-br"):
                head = self.client.get(f"{prefix}/presentations/{slug}").content.decode().split("</head>")[0]
                self.assertIn(f'<link rel="canonical" href="https://ariedi.com{prefix}/presentations/{slug}">', head)
                self.assertIn(f'hreflang="en" href="https://ariedi.com/presentations/{slug}"', head)
                self.assertIn(f'hreflang="pt-BR" href="https://ariedi.com/pt-br/presentations/{slug}"', head)
                self.assertIn(f'hreflang="x-default" href="https://ariedi.com/presentations/{slug}"', head)
                self.assertEqual(head.count('rel="canonical"'), 1, slug)

    def test_every_deck_declares_its_language(self):
        """Screen readers need <html lang>; each deck's setLang keeps it in step with its toggle."""
        for slug in self.DECKS:
            body = self.client.get(f"/presentations/{slug}").content.decode()
            self.assertRegex(body, r"<html[^>]*\blang=\"(en|pt-BR)\"", slug)
            self.assertIn("document.documentElement.lang", body, slug)

    def test_decks_carry_the_site_favicon(self):
        for slug in self.DECKS:
            head = self.client.get(f"/presentations/{slug}").content.decode().split("</head>")[0]
            self.assertIn('<link rel="icon" href="/static/images/favicons/rings.svg" type="image/svg+xml">', head, slug)
            self.assertIn('<link rel="icon" href="/static/images/favicons/fav2.png" type="image/png">', head, slug)
            self.assertIn('<link rel="apple-touch-icon" href="/static/images/favicons/fav2.png">', head, slug)

    def test_every_deck_title_is_in_its_head(self):
        for slug, title in self.DECKS.items():
            head, body = self.client.get(f"/presentations/{slug}").content.decode().split("</head>", 1)
            self.assertIn(f"<title>{title}", head, slug)
            self.assertNotIn("<title", body, slug)

    def test_every_deck_links_back_to_the_site(self):
        cases = (("", "Presentations", "Home"), ("/pt-br", "Apresentações", "Início"))
        for slug in self.DECKS:
            for prefix, presentations, home in cases:
                body = self.client.get(f"{prefix}/presentations/{slug}").content.decode()
                self.assertIn(f'<a href="{prefix}/presentations"><span aria-hidden="true">&larr; </span>{presentations}</a>', body, slug)
                self.assertIn(f'<a href="{prefix}/">{home}</a></nav>', body, slug)
                self.assertEqual(body.count('id="site-return"'), 1, slug)

    def test_every_deck_can_be_presented(self):
        """Each deck carries the presentation controls, in the page's language, and their assets."""
        cases = (("", "Present", "Next slide", "Slide {n} of {total}"),
                 ("/pt-br", "Apresentar", "Próximo slide", "Slide {n} de {total}"))
        for slug in self.DECKS:
            for prefix, present, following, status in cases:
                head, body = self.client.get(f"{prefix}/presentations/{slug}").content.decode().split("</head>", 1)
                where = f"{slug} at {prefix or '/'}"
                self.assertIn('<link rel="stylesheet" href="/static/css/deck-present.css">', head, where)
                self.assertEqual(body.count('<script src="/static/js/deck-present.js"></script>'), 1, where)
                # the way in sits in the return pill, hidden until the script is there to run it
                self.assertIn(f'<span id="deck-present-entry" hidden><button type="button" title="{present} (P)">', body, where)
                self.assertIn(f'<span class="present-word">{present}</span>', body, where)
                self.assertIn(f'data-act="next" aria-label="{following}"', body, where)
                self.assertIn(f'data-status="{status}" hidden>', body, where)
                for action in ("prev", "next", "theme", "full", "exit"):
                    self.assertEqual(body.count(f'data-act="{action}"'), 1, where)

    def test_presentations_page_offers_to_present_each_deck(self):
        for prefix, present in (("", "Present"), ("/pt-br", "Apresentar")):
            body = self.client.get(prefix + "/presentations").content.decode()
            for slug in self.DECKS:
                self.assertIn(f'<a href="{prefix}/presentations/{slug}?present">{present}</a>', body, prefix)

    def test_only_the_deck_with_the_field_gets_its_motion(self):
        """The cover that carries the site's field is animated by the site's script, planes off."""
        motion = '<script src="/static/js/brand-motion.js" data-planes="off"></script>'
        for slug in self.DECKS:
            body = self.client.get(f"/presentations/{slug}").content.decode()
            has_field = slug == "organizational-intelligence"
            self.assertEqual(body.count(motion), int(has_field), slug)
            self.assertEqual(body.count('class="field field-wide"'), int(has_field), slug)
            self.assertEqual(body.count('class="field field-narrow"'), int(has_field), slug)
        cover = self.client.get("/presentations/organizational-intelligence").content.decode()
        self.assertNotIn("<canvas", cover)   # the old hand-drawn cover is gone
        labels = (("data", "Dados", "Data"), ("intelligence", "Inteligência", "Intelligence"),
                  ("goals", "Metas", "Goals"))
        for name, portuguese, english in labels:
            self.assertRegex(cover, rf'class="field-label field-label-{name}"[^>]*><span data-lang="pt">{portuguese}</span>'
                                    rf'<span data-lang="en">{english}</span></span>', name)

    def test_field_drawings_are_what_the_generator_writes(self):
        """The site's hero and the deck's cover are generated (tools/gen_field.py), never edited."""
        import importlib.util
        from pathlib import Path
        from django.conf import settings
        base = Path(settings.BASE_DIR)
        spec = importlib.util.spec_from_file_location("gen_field", base / "tools" / "gen_field.py")
        gen_field = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen_field)
        hero = (base / "templates" / "includes" / "_hero_field.html").read_text(encoding="utf-8")
        self.assertEqual(hero, gen_field.svg())
        deck = (base / "pages" / "static" / "presentations" / "organizational-intelligence.html").read_text(encoding="utf-8")
        self.assertEqual(deck, gen_field.with_deck_field(deck))
        # the two share the canvases: one drawing, two places
        for canvas in (gen_field.WIDE, gen_field.NARROW):
            drawing = "\n".join(gen_field.canvas_svg(canvas))
            self.assertIn(drawing, hero, canvas["name"])
            self.assertIn(drawing, deck, canvas["name"])

    @staticmethod
    def _tokens(block):
        """{name: value} for the custom properties declared in one CSS block."""
        return dict(re.findall(r"--([\w-]+):\s*([^;]+);", block))

    @staticmethod
    def _contrast(one, other):
        """WCAG contrast ratio of two #RRGGBB colours."""
        def luminance(colour):
            channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            red, green, blue = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
            return 0.2126 * red + 0.7152 * green + 0.0722 * blue
        lighter, darker = sorted((luminance(one), luminance(other)), reverse=True)
        return (lighter + 0.05) / (darker + 0.05)

    def test_agentic_ai_deck_has_a_light_theme(self):
        """Dark is the deck's default; a switch sets data-theme="light", which redefines the colours."""
        body = self.client.get("/presentations/organizational-intelligence").content.decode()
        head = body.split("</head>")[0]
        # a saved light theme is applied before the styles, so the page never flashes dark
        self.assertLess(head.index("localStorage.getItem('d2d-theme')==='light'"), head.index("<style>"))
        self.assertIn('onclick="setTheme(\'dark\')"', body)
        self.assertIn('onclick="setTheme(\'light\')"', body)
        self.assertRegex(body, r'<html lang="[^"]+">')   # no theme attribute as served: dark
        dark = self._tokens(re.search(r":root\{(.*?)\n\}", body, re.S).group(1))
        light = self._tokens(re.search(r'html\[data-theme="light"\]\{(.*?)\n\}', body, re.S).group(1))
        fonts = {"display", "body", "mono"}
        self.assertEqual(set(light), set(dark) - fonts)   # every colour has its light twin
        self.assertEqual(dark["bg"].upper(), "#150A22")   # the night sheet is untouched
        # outside the two token blocks nothing names a colour: styles, script and drawings use tokens
        rest = re.sub(r'(:root|html\[data-theme="light"\])\{.*?\n\}', "", body, flags=re.S)
        rest = re.sub(r'<nav id="site-return".*', "", rest, flags=re.S)   # the site's pill and bar have their own
        rest = re.sub(r"<style>#site-return.*?</style>", "", rest, flags=re.S)
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{6}\b|rgba?\(", rest), [])
        text_on = {   # each text colour with the surfaces it is drawn on
            "ink": ("bg", "bg-soft", "card", "deep", "violet-soft", "orange-soft"),
            "sub": ("bg", "bg-soft", "card", "deep", "violet-soft", "orange-soft"),
            "mut": ("bg", "bg-soft", "card"),
            "violet": ("bg", "bg-soft", "card", "violet-soft"),
            "orange": ("bg", "bg-soft", "card", "orange-soft"),
            "teal": ("bg", "bg-soft", "card"),
            "ochre": ("bg", "bg-soft", "card"),
            "on-violet": ("violet", "orange", "teal", "ochre", "chart-orange"),   # labels on filled marks
        }
        for theme in (dark, light):
            for text, surfaces in text_on.items():
                for surface in surfaces:
                    ratio = self._contrast(theme[text], theme[surface])
                    self.assertGreaterEqual(ratio, 4.5, f"{text} on {surface}: {ratio:.2f}")

    def test_menu_is_on_every_page_and_leads_back_to_home_sections(self):
        for prefix in ("", "/pt-br"):
            for path in ("/presentations", "/research"):
                body = self.client.get(prefix + path).content.decode()
                for section in ("services", "history", "research", "work", "skills"):
                    self.assertIn(f'href="{prefix}/#section-{section}"', body, prefix + path)
                # Contact is the footer, on the page you are on
                self.assertIn('<a href="#section-contacts">', body, prefix + path)
                self.assertIn('id="section-contacts"', body, prefix + path)
                self.assertIn(f'href="{prefix}/presentations"', body, prefix + path)
            here = self.client.get(prefix + "/presentations").content.decode()
            self.assertIn(f'href="{prefix}/presentations" aria-current="page"', here, prefix)
            home = self.client.get(prefix + "/").content.decode()
            self.assertIn('href="#section-services"', home, prefix)
            self.assertIn(f'<a href="{prefix}/presentations">', home, prefix)

    def test_every_deck_uses_the_site_palette_and_typefaces(self):
        """The decks share the site's night palette (violet on #150A22) and its typefaces."""
        for slug in self.DECKS:
            body = self.client.get(f"/presentations/{slug}").content.decode()
            self.assertIn("#150A22", body.upper(), slug)
            self.assertIn("family=Chakra+Petch", body, slug)
            self.assertIn("family=IBM+Plex+Sans", body, slug)
            for old in ("#3BDD8F", "#0B0E0C", "59,221,143"):
                self.assertNotIn(old, body.upper().replace(" ", ""), f"{old} left in {slug}")
            for font in ("family=Sora", '"Sora"', "family=Manrope", '"Manrope"'):
                self.assertNotIn(font, body, f"{font} left in {slug}")

    def test_share_card_in_the_page_language(self):
        """Open Graph and Twitter point, with absolute URLs, at a 1200x630 card in the page's language."""
        from pathlib import Path
        from django.conf import settings
        from PIL import Image
        for prefix, code in (("", "en"), ("/pt-br", "pt-br")):
            head = self.client.get(prefix + "/").content.decode().split("</head>")[0]
            url = f"https://ariedi.com/static/images/brand/share-{code}.png"
            self.assertIn(f'<meta property="og:image" content="{url}" />', head, prefix)
            self.assertIn(f'<meta name="twitter:image" content="{url}" />', head, prefix)
            card = Path(settings.BASE_DIR) / "pages" / "static" / "images" / "brand" / f"share-{code}.png"
            with Image.open(card) as im:
                self.assertEqual(im.size, (1200, 630), code)

    VERSIONS = {
        # slug: (answer EN, answer PT, profile text, focus title, a group of its experience, a bullet only it has)
        "engineering": ("Scale an engineering team", "Escalar uma equipe de engenharia", "Engineering leader with 16 years",
                        "Core skills", "Advisory, data and founding", "thousands of concurrent connections"),
        "security": ("Secure a product", "Proteger um produto", "Security engineering on the defensive side",
                     "Focus areas", "Security engineering", "SOC automation and implementation"),
        "advisory": ("Advise my company", "Assessorar minha empresa", "I am also co-founder and shareholder",
                     "What I bring", "Advisory and founding experience", "Bridge executive vision and engineering strategy"),
        "ai-agents": ("Put AI agents into production", "Colocar agentes de IA em produção", "I embed with a team",
                      "What I deploy", "Customer deployments", "Translated technical constraints into roadmap changes"),
    }

    def section_order(self, body):
        return re.findall(r'<div class="section [^"]*" id="(section-[a-z-]+)"', body)

    def test_the_default_page_asks_what_the_visitor_needs_and_loads_no_version(self):
        """The blend ("Just exploring" selected): a dock with a link per answer, none of the versions' own text."""
        for prefix, column in (("", 0), ("/pt-br", 1)):
            body = self.client.get(prefix + "/").content.decode()
            for slug, words in self.VERSIONS.items():
                self.assertIn(f'<a class="need-a" href="{prefix}/{slug}">{words[column]}</a>', body, prefix)
            self.assertIn(f'<a class="need-a" href="{prefix}/" aria-current="page">', body, prefix)
            self.assertIn('data-profile="all"', body)
            self.assertEqual(body.count('<nav class="need need-dock"'), 1, prefix)
            self.assertEqual(body.count('class="need-a"'), 5, prefix)
        blend = self.client.get("/").content.decode()
        for slug, words in self.VERSIONS.items():
            for own in (words[2], words[4], words[5]):
                self.assertNotIn(own, blend, f"{slug} text is in the default page")
        self.assertIn("js/brand-profile", blend)
        self.assertIn("Leadership, advisory and teaching", blend)

    def test_each_version_follows_its_resume(self):
        """Profile, focus table and experience change; headline, education and the rest do not."""
        blend = self.client.get("/").content.decode()
        for slug, words in self.VERSIONS.items():
            for prefix in ("", "/pt-br"):
                response = self.client.get(f"{prefix}/{slug}")
                self.assertEqual(response.status_code, 200, slug)
                body = response.content.decode()
                self.assertIn(f'data-profile="{slug}"', body)
                self.assertIn(f'href="{prefix}/{slug}" aria-current="page"', body)
                # the blend is the canonical; the language switch stays on the version
                self.assertIn(f'<link rel="canonical" href="https://ariedi.com{prefix}/" />', body, slug)
                self.assertIn('<link rel="alternate" hreflang="pt-BR" href="https://ariedi.com/pt-br/" />', body, slug)
                self.assertIn(f'href="/pt-br/{slug}" hreflang="pt-BR"', body, slug)
            english = self.client.get(f"/{slug}").content.decode()
            for own in words[2:]:
                self.assertIn(own, english, slug)
            self.assertIn(f'<h2 class="title_inner">{words[3]}</h2>', english, slug)
            self.assertNotIn("Leadership, advisory and teaching", english, slug)
            # one order for every version, so choosing another moves nothing
            self.assertEqual(self.section_order(english)[:5],
                             ["section-started", "section-about", "section-skills", "section-history", "section-services"], slug)
            self.assertEqual(sorted(self.section_order(english)), sorted(self.section_order(blend)), slug)
            self.assertEqual(self.section_order(english), self.section_order(self.client.get("/engineering").content.decode()), slug)
            # one identity: same headline, same education, same facts
            self.assertEqual(english.count(self.HEADLINE_EN), blend.count(self.HEADLINE_EN), slug)
            for fact in ("Technologist in Cyber Defense", "flugel.it", "1M+ devices per enterprise customer"):
                self.assertIn(fact, english, slug)
            for banned in ("Led a FAPESP", "Main researcher", "CrowdStrike", "Forward Deployed Engineer"):
                self.assertNotIn(banned, english, slug)
        self.assertEqual(self.client.get("/marketing").status_code, 404)

    def test_a_version_features_the_work_its_need_calls_for(self):
        featured = r'content-box featured">\s*<div class="name">([^<]+)<'
        self.assertEqual(re.search(featured, self.client.get("/security").content.decode()).group(1), "Safesphere")
        self.assertEqual(re.search(featured, self.client.get("/advisory").content.decode()).group(1), "WhyProof")
        self.assertEqual(re.search(featured, self.client.get("/").content.decode()).group(1), "Forge Innovation")
        self.assertIn("Hefesto", re.search(featured, self.client.get("/ai-agents").content.decode()).group(1))
        for path in ("/", "/security", "/presentations", "/pt-br/"):
            self.assertNotRegex(self.client.get(path).content.decode(), r"FIG\. \d", path)

    def test_deck_urls_name_only_known_decks(self):
        for path in ("/presentations/unknown-deck", "/presentations/modern-engineering",
                     "/presentations/..%2Fviews.py", "/presentations/organizational-intelligence.html"):
            self.assertEqual(self.client.get(path).status_code, 404, path)

    def test_pdf_route_serves_only_pdfs(self):
        self.assertEqual(self.client.get("/presentations/pdf/modern-engineering.pdf").status_code, 200)
        self.assertEqual(self.client.get("/presentations/pdf/organizational-intelligence.html").status_code, 404)
        self.assertIn("Disallow: /static/presentations/", self.client.get("/robots.txt").content.decode())

    def test_hefesto_card_links_to_the_hosted_presentation(self):
        body = self.client.get("/").content.decode()
        self.assertIn('href="/presentations/harness-software-engineering"', body)
        self.assertNotIn("blob/main/hefesto-sdlc.html", body)

    def test_seo_files_render(self):
        self.assertEqual(self.client.get("/robots.txt").status_code, 200)
        sitemap = self.client.get("/sitemap.xml")
        self.assertEqual(sitemap.status_code, 200)
        self.assertIn("https://ariedi.com/research", sitemap.content.decode())

    def test_portuguese_version_lives_under_pt_br_prefix(self):
        response = self.client.get("/pt-br/")
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn('<html lang="pt-BR">', body)
        self.assertIn(self.HEADLINE_PT, body)
        self.assertIn("Pesquisa e publicações", body)
        self.assertIn("Palestras e painéis", body)
        self.assertNotIn(self.HEADLINE_EN, body)
        # names are never translated
        self.assertIn("João Ariedi", body)
        self.assertIn("Frons Educação", body)

    def test_english_is_default_and_unprefixed(self):
        body = self.client.get("/").content.decode()
        self.assertIn('<html lang="en">', body)
        self.assertIn(self.HEADLINE_EN, body)
        self.assertNotIn(self.HEADLINE_PT, body)
        # the English page must not leak Portuguese prose (names and work titles excepted)
        self.assertNotIn("Um estudo de caso em um", body)

    def test_language_switcher_links_to_the_same_page(self):
        en = self.client.get("/research").content.decode()
        pt = self.client.get("/pt-br/research").content.decode()
        self.assertIn('href="/pt-br/research" hreflang="pt-BR"', en)
        self.assertIn('href="/research" hreflang="en"', pt)
        self.assertIn('hreflang="x-default" href="https://ariedi.com/research"', en)
        self.assertIn("Síntese estendida", pt)
        self.assertIn('id="simpep-2026"', pt)

    def test_unused_theme_plugins_are_not_loaded(self):
        """The brand pages use none of the theme's jQuery plugins; loading them cost ~124 KB."""
        # Asset paths, not bare names: "grained-off" is a body class scripts.js reads.
        unused = ("js/swiper", "js/isotope", "js/jarallax", "js/magnific-popup",
                  "js/jquery.validate", "js/simpleParallax", "js/imagesloaded", "js/grained",
                  "css/magnific-popup", "css/animate", "css/jarallax", "css/swiper")
        for path in ("/", "/pt-br/", "/research", "/presentations"):
            body = self.client.get(path).content.decode()
            self.assertIn("js/jquery.min", body, path)
            self.assertIn("js/scripts", body, path)
            for asset in unused:
                self.assertNotIn(asset, body, f"{asset!r} still loaded on {path}")

    def test_hero_field_carries_the_motion_parameters(self):
        """The static drawing is frame zero of brand-motion.js; it needs each line's parameters."""
        body = self.client.get("/").content.decode()
        self.assertIn("js/brand-motion", body)
        for attr in ('data-cx="', 'data-cy="', 'data-xc="', 'data-ymin="', 'data-ymax="'):
            self.assertIn(attr, body)
        # two canvases, wide (tablet, desktop) and narrow (phones): 20 and 14 incoming lines
        self.assertEqual(body.count('class="field field-wide"'), 1)
        self.assertEqual(body.count('class="field field-narrow"'), 1)
        self.assertEqual(body.count('class="field-depth"'), 6)
        self.assertEqual(body.count("data-w="), 34)
        wide = body[body.index('field-wide'):body.index('field-narrow')]
        self.assertEqual(wide.count("data-w="), 20)
        self.assertIn('viewBox="0 0 440 248"', body)
        # each canvas clips to itself: the ids must not collide
        self.assertEqual(body.count('id="field-clip-wide"'), 1)
        self.assertEqual(body.count('id="field-clip-narrow"'), 1)
        # rings, decision line and output lines carry no motion data: they stay still
        self.assertEqual(body.count('class="field-out"'), 2)
        self.assertEqual(body.count('class="decision"'), 2)

    def test_hero_labels_name_the_flow_in_order(self):
        """Each label on its element, in the order the field flows, in the page's language."""
        for prefix, words in (("", ("Stakeholders Vision", "Divergent Intelligence", "The Machine", "Products and Services")),
                              ("/pt-br", ("Visão dos stakeholders", "Inteligência divergente", "A máquina", "Produtos e serviços"))):
            body = self.client.get(prefix + "/").content.decode()
            spots = [body.index(f'aria-hidden="true">{w}</span>') for w in words]
            self.assertEqual(spots, sorted(spots), prefix)
            # the divergent intelligence and the machine share the decision line's right side
            sides = re.findall(r'class="field-label field-label-(?:divergent|machine)" style="(left:[^;]+);', body)
            self.assertEqual(len(set(sides)), 1, prefix)

    def test_signal_layer_is_wired(self):
        """Noise to signal: the decoder is loaded and the hero label carries its look-away phrases."""
        body = self.client.get("/").content.decode()
        self.assertIn("js/brand-decode", body)
        self.assertRegex(body, r'class="field-label field-label-in"[^>]*data-variants="[^"]+\|[^"]+\|[^"]+"')
        pt = self.client.get("/pt-br/").content.decode()
        self.assertIn("A eletricidade é o novo fogo", pt)

    def test_night_sheet_only_no_switcher(self):
        """The brand ships one sheet (night); the experiment's switcher and its ?sheet= script are gone."""
        for path in ("/", "/pt-br/", "/research", "/presentations"):
            body = self.client.get(path).content.decode()
            self.assertIn("brand-tokens.css", body, path)
            for leftover in ("data-sheet", "sheet-switch", "brand-sheet", "localStorage"):
                self.assertNotIn(leftover, body, f"{leftover!r} on {path}")

    def test_certifications_are_grouped_by_field_and_languages_stand_apart(self):
        """Certifications: field title, then the entity, then the list; Languages is its own block."""
        cases = (("/", ("Certifications", "Cybersecurity", "Cloud", "Languages")),
                 ("/pt-br/", ("Certificações", "Cibersegurança", "Nuvem", "Idiomas")))
        for path, (certs, cyber, cloud, langs) in cases:
            body = self.client.get(path).content.decode()
            self.assertIn(f'<h2 class="title_inner">{certs}</h2>', body, path)
            self.assertIn(f'<h2 class="title_inner">{langs}</h2>', body, path)
            self.assertRegex(body, rf"{cyber}<br>\s*<small>FIAP</small>", path)
            self.assertRegex(body, rf"{cloud}<br>\s*<small>Amazon Web Services</small>", path)
            self.assertIn("<li>Penetration Testing</li>", body, path)
            self.assertNotIn("Certifications and languages", body, path)
            self.assertNotIn("Certificações e idiomas", body, path)

    def test_each_language_shows_only_its_own_titles(self):
        """No translation in parentheses: each language carries its own titles, not both."""
        en = self.client.get("/").content.decode() + self.client.get("/research").content.decode()
        for leak in ("Gerente de Engenharia", "Mesa 6", "(anais)", "Simpósio de Engenharia"):
            self.assertNotIn(leak, en, f"Portuguese {leak!r} on the English pages")
        pt = self.client.get("/pt-br/").content.decode() + self.client.get("/pt-br/research").content.decode()
        for leak in ("Software Engineering Manager", "Principal Software Engineer", "Senior Software Engineer",
                     "Technologist in Cyber Defense", "session 6", "Production Engineering Symposium"):
            self.assertNotIn(leak, pt, f"English {leak!r} on the Portuguese pages")




@override_settings(STORAGES=PLAIN_STATIC, ALLOWED_HOSTS=["ariedi.com", "www.ariedi.com", "ariedi.herokuapp.com", "testserver"])
class CanonicalHostRedirectTest(TestCase):
    """The custom-domain cut-over: other hosts 301 to https://ariedi.com, canonical host is served."""

    def setUp(self):
        translation.activate("en")

    def tearDown(self):
        translation.deactivate()

    @override_settings(CANONICAL_HOST="ariedi.com")
    def test_other_hosts_redirect_to_canonical_https_keeping_path_and_query(self):
        for host in ("www.ariedi.com", "ariedi.herokuapp.com"):
            response = self.client.get("/research?x=1", HTTP_HOST=host)
            self.assertEqual(response.status_code, 301, host)
            self.assertEqual(response["Location"], "https://ariedi.com/research?x=1")

    @override_settings(CANONICAL_HOST="ariedi.com")
    def test_canonical_host_is_served(self):
        response = self.client.get("/", HTTP_HOST="ariedi.com")
        self.assertEqual(response.status_code, 200)

    @override_settings(CANONICAL_HOST="")
    def test_no_redirect_while_unset(self):
        response = self.client.get("/", HTTP_HOST="ariedi.herokuapp.com")
        self.assertEqual(response.status_code, 200)

    def test_custom_domain_is_an_allowed_host_by_default(self):
        import core.settings as defaults
        self.assertIn("ariedi.com", defaults.ALLOWED_HOSTS)
        self.assertIn("www.ariedi.com", defaults.ALLOWED_HOSTS)
        self.assertEqual(defaults.SECURE_PROXY_SSL_HEADER, ("HTTP_X_FORWARDED_PROTO", "https"))
        self.assertIn("https://ariedi.com", defaults.CSRF_TRUSTED_ORIGINS)
