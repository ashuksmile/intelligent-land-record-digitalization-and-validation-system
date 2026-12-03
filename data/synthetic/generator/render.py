from __future__ import annotations

from io import BytesIO
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from PIL import Image
from playwright.sync_api import Browser, Page, Playwright, sync_playwright

from data.synthetic.generator.chains import SyntheticDocument
from data.synthetic.generator.entities import LABELS

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


def create_jinja_env() -> Environment:
    """Create Jinja2 environment for synthetic HTML templates."""
    return Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "j2"]),
    )


def render_document_html(doc: SyntheticDocument, env: Environment | None = None) -> str:
    """Render a SyntheticDocument into HTML markup."""
    jinja_env = env or create_jinja_env()
    styles_css = (TEMPLATES_DIR / "styles.css").read_text(encoding="utf-8")
    template = jinja_env.get_template(f"{doc.doc_type}.html.j2")
    return template.render(
        doc_id=doc.doc_id,
        lang_code=doc.script,
        labels=LABELS[doc.script],
        doc=doc,
        styles_css=styles_css,
        overwrite_field=doc.overwrite_field,
        overwrite_old_value=doc.overwrite_old_value,
    )


class PlaywrightRenderer:
    """Reusable headless Chromium renderer for fast batch document rendering."""

    def __init__(self, width: int = 1024, height: int = 1280) -> None:
        self._width = width
        self._height = height
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._page: Page | None = None

    def __enter__(self) -> PlaywrightRenderer:
        self._playwright = sync_playwright().start()
        self._browser = self._launch_browser(self._playwright)
        self._page = self._browser.new_page(
            viewport={"width": self._width, "height": self._height},
            device_scale_factor=1.0,
        )
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        if self._browser is not None:
            self._browser.close()
        if self._playwright is not None:
            self._playwright.stop()

    @staticmethod
    def _launch_browser(pw: Playwright) -> Browser:
        for channel in (None, "msedge", "chrome"):
            try:
                if channel is None:
                    return pw.chromium.launch(headless=True)
                return pw.chromium.launch(headless=True, channel=channel)
            except Exception:
                continue
        raise RuntimeError(
            "No Chromium/Edge/Chrome browser binary available for Playwright rendering."
        )

    def render_png(self, html: str) -> tuple[Image.Image, dict[str, dict[str, float]]]:
        """Render HTML to an RGB PIL Image and extract normalized field bounding boxes."""
        if self._page is None:
            raise RuntimeError("PlaywrightRenderer must be used as a context manager.")

        self._page.set_content(html, wait_until="domcontentloaded")
        frame_box = self._page.evaluate(
            """() => {
                const body = document.body.getBoundingClientRect();
                const fields = {};
                document.querySelectorAll('[data-field]').forEach((el) => {
                    const r = el.getBoundingClientRect();
                    fields[el.getAttribute('data-field')] = {
                        x1: Math.max(0, r.left / body.width),
                        y1: Math.max(0, r.top / body.height),
                        x2: Math.min(1, r.right / body.width),
                        y2: Math.min(1, r.bottom / body.height),
                    };
                });
                return fields;
            }"""
        )
        png_bytes = self._page.screenshot(full_page=True, type="png", animations="disabled")
        image = Image.open(BytesIO(png_bytes)).convert("RGB")
        bboxes: dict[str, dict[str, float]] = {
            str(k): {str(coord): round(float(val), 4) for coord, val in box.items()}
            for k, box in (frame_box or {}).items()
        }
        return image, bboxes
