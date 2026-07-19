#!/usr/bin/env python3
"""
Mac Pikanäppäimet – AI-assistentti & Muistipeli.

GitHub-versio käynnistyy turvalliseen demotilaan. Demotila käyttää ainoastaan
selvästi merkittyä valesala-avainta ja muodostaa vastauksen paikallisesti ilman
ulkoista API-kutsua. Oikeat verkkopalvelut voi ottaa erikseen käyttöön
ympäristömuuttujalla PIKANAPPAIMET_ENABLE_LIVE_API=1.

Korjaukset v3.8:
• Korjattu autocomplete-ehdotukset: ne näytetään nyt omassa kelluvassa Toplevel-ikkunassa
• Ehdotukset eivät enää jää pyöristetyn hakupaneelin sisään piiloon
• Autocomplete sijoittuu hakukentän alle ja seuraa kentän leveyttä
• Tab, nuolinäppäin ja hiirivalinta toimivat edelleen
• v3.7:n asettelukorjaukset säilytetty
• Säilyttää:
  - paikallinen Gemma / Gemini / Claude / ChatGPT
  - API-avainkenttä
  - autocomplete
  - viralliset lähteet
  - muistipeli
"""

import base64
import html as html_lib
import json
import os
import random
import re
import ssl
import threading
import unicodedata
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Optional
import tkinter as tk


# ============================================================
# APPLE ROUNDED GLASS -TEEMA
# ============================================================

BG_COLOR = "#EAF0F7"
SIDEBAR_COLOR = "#F6FAFF"
TEXT_COLOR = "#1D1D1F"
TITLE_COLOR = "#0B0B0C"
ACCENT_COLOR = "#007AFF"
ACTION_BG = "#007AFF"
ACTION_HOVER = "#005FCC"
ACTION_FG = "#FFFFFF"

QUESTION_COLOR = "#007AFF"
CARD_HIDDEN = "#FFFFFF"
CARD_VISIBLE = "#DCEBFF"
CARD_MATCHED = "#DFF5E7"

GLASS_BG = "#FFFFFF"
GLASS_SOFT = "#F7FBFF"
GLASS_BORDER = "#CBD8E6"
MUTED_TEXT = "#6E6E73"
FIELD_BG = "#FFFFFF"
FIELD_BORDER = "#D0D7DE"
HOVER_BG = "#EAF4FF"
SUCCESS_COLOR = "#34C759"
WARNING_COLOR = "#FF9500"

PLACEHOLDER_TXT = "Miten poistan taustahälyn videosta CapCutissa?"

LOCAL_API_URL = "http://localhost:1234/v1/chat/completions"
LOCAL_MODEL = "gemma-3-12b-it"
DEMO_MODEL_NAME = "Demo (simuloitu)"
DEMO_API_KEY = "demo-api-avain-ei-oikea"
LIVE_API_ENABLED = os.getenv("PIKANAPPAIMET_ENABLE_LIVE_API", "0").strip() == "1"

AI_MODELS = {
    DEMO_MODEL_NAME: {
        "url": None,
        "model": "github-demo-mock",
        "key_env": None,
        "needs_key": True,
        "mock": True,
    },
    "Paikallinen": {
        "url": LOCAL_API_URL,
        "model": LOCAL_MODEL,
        "key_env": None,
        "needs_key": False,
        "mock": False,
    },
}

if LIVE_API_ENABLED:
    AI_MODELS.update({
        "Gemini": {
            "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            "model": "gemini-1.5-flash",
            "key_env": "GEMINI_API_KEY",
            "needs_key": True,
            "mock": False,
        },
        "Claude": {
            "url": "https://api.anthropic.com/v1/messages",
            "model": "claude-3-5-sonnet-latest",
            "key_env": "ANTHROPIC_API_KEY",
            "needs_key": True,
            "mock": False,
        },
        "ChatGPT": {
            "url": "https://api.openai.com/v1/chat/completions",
            "model": "gpt-4o-mini",
            "key_env": "OPENAI_API_KEY",
            "needs_key": True,
            "mock": False,
        },
    })


def demo_api_avain_kelvollinen(api_avain: Optional[str]) -> bool:
    """Hyväksyy vain julkisen, vaarattoman GitHub-demoavaimen."""
    return (api_avain or "").strip() == DEMO_API_KEY


def peita_api_avain(api_avain: Optional[str]) -> str:
    """Palauttaa käyttöliittymään turvallisesti peitetyn avaimen."""
    arvo = (api_avain or "").strip()
    if len(arvo) < 8:
        return "••••"
    return f"{arvo[:4]}…{arvo[-4:]}"


OFFICIAL_URLS = {
    "Mac Perusteet": "https://support.apple.com/fi-fi/102650",
    "CapCut": "https://www.capcut.com/resource/keyboard-shortcuts",
    "Photoshop": "https://helpx.adobe.com/photoshop/using/default-keyboard-shortcuts.html",
    "Lightroom": "https://helpx.adobe.com/lightroom-classic/help/keyboard-shortcuts.html",
    "Final Cut Pro": "https://support.apple.com/guide/final-cut-pro/keyboard-shortcuts-ver90ba5929/mac",
    "Logic Pro": "https://support.apple.com/guide/logicpro/keyboard-shortcuts-lgce728d2d6/mac",
    "Word": "https://support.microsoft.com/en-us/office/keyboard-shortcuts-in-word-95ef89dd-7142-4b50-afb2-f762f663ceb2",
    "Excel": "https://support.microsoft.com/en-us/office/keyboard-shortcuts-in-excel-1798d9d5-842a-42b8-9c99-9b7213f0040f",
    "PowerPoint": "https://support.microsoft.com/en-us/office/use-keyboard-shortcuts-to-deliver-powerpoint-presentations-1524ffce-bd2a-45f4-9a7f-f18b992b93a0",
}

# Hakukysymys sidotaan aina oikeaan ohjelmaan.
# Jos käyttäjä mainitsee ohjelman hakukentässä, se ohittaa sivupalkin valinnan.
# Muuten käytetään sivupalkista valittua ohjelmaa.
OHJELMA_ALIAKSET = {
    "Mac Perusteet": [
        "mac", "macos", "mac os", "finder", "spotlight", "apple", "järjestelmä",
        "kuvankaappaus", "pakkolopetus", "pikanäppäimet"
    ],
    "CapCut": ["capcut", "cap cut"],
    "Photoshop": ["photoshop", "ps", "adobe photoshop"],
    "Lightroom": ["lightroom", "lr", "adobe lightroom"],
    "Final Cut Pro": ["final cut", "final cut pro", "fcp", "fcpx"],
    "Logic Pro": ["logic", "logic pro"],
    "Word": ["word", "microsoft word"],
    "Excel": ["excel", "microsoft excel"],
    "PowerPoint": ["powerpoint", "power point", "ppt", "microsoft powerpoint"],
}

APP_ICON_URLS = {
    "Mac Perusteet": "https://img.icons8.com/color/48/mac-os.png",
    "CapCut": "https://img.icons8.com/color/48/capcut.png",
    "Photoshop": "https://img.icons8.com/color/48/adobe-photoshop.png",
    "Lightroom": "https://img.icons8.com/color/48/adobe-lightroom.png",
    "Final Cut Pro": "https://img.icons8.com/color/48/final-cut-pro-x.png",
    "Logic Pro": "https://img.icons8.com/color/48/logic-pro-x.png",
    "Word": "https://img.icons8.com/color/48/microsoft-word-2019.png",
    "Excel": "https://img.icons8.com/color/48/microsoft-excel-2019.png",
    "PowerPoint": "https://img.icons8.com/color/48/microsoft-powerpoint-2019.png",
}

EMOJI_FALLBACK = {
    "Mac Perusteet": "🍎",
    "CapCut": "✂️",
    "Photoshop": "🎨",
    "Lightroom": "📸",
    "Final Cut Pro": "🎬",
    "Logic Pro": "🎵",
    "Word": "📄",
    "Excel": "📊",
    "PowerPoint": "📽️",
}

CAPCUT_LOGO_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAABwElEQVR4nO1byxLDIAjETv"
    "//l+2lZibGB4JCRPbSQ4hhV0B0bAAcItLubQhcg12J56jyrD2wQjzHg++nYGSVPECBWy6A"
    "ZfIJN46f2gPjuLiWUuAoJAFOmv2ECOARAAHOnP0L3xWDxtjXNIRukyaCqRGAIf5wQFmIKQ"
    "JQiD8cIQrBjTZWCswgno8lHRHkVWAmeYlxayAJsNpJSRGGBZByTuo7QwJIh6cE0EVwlHyr"
    "mPXGkiyE0xshjPPJpiTEK1cB7OyPOp/bazRF0zZDVOfTe1odYVcAib5esx1mR4B2L89FUw"
    "CLy14OVgTsPvsAfiLkAlQFeFO3thJLjsQkwZ0ITwFtB7ThAmg7oA0XQNsBbWy/DHJ3q9UI"
    "6K2vVjZKx6eAC8B52UIaNAWwsuFpgZ0Cu0dBVwBMFHBF0BRxWhGkkkjvaYmAEgBbC0ZJ5P"
    "YaIkxfBmOMXSItG2kRhq7IiDs3qf6QWmGqQ7thOAWkRJD6DqkGrHZOMtLIRXCVk9JpxjoP"
    "aF10oI4lDb8pCgsuS+92Vxjg3BvjwQ9E/r/viEdZBAA/ErsJcFIUXFzzCDhBhBvHUgpYFu"
    "HBzf88jRxgVyG6/H5yIJJ3+Kay+gAAAABJRU5ErkJggg=="
)

EMBEDDED_LOGOS = {
    "CapCut": CAPCUT_LOGO_B64,
}

SALLITUT_DOMAINIT = frozenset({
    "support.apple.com",
    "helpx.adobe.com",
    "support.microsoft.com",
    "www.capcut.com",
    "img.icons8.com",
    "generativelanguage.googleapis.com",
    "api.anthropic.com",
    "api.openai.com",
})

CACHE_FILE = Path.home() / ".mac_shortcuts_cache.json"
CACHE_TTL = timedelta(days=7)
ACTIVE_SHORTCUTS_CACHE_PREFIX = "active_shortcuts_v1"
VANHAT_VIRHETEKSTIT = (
    "Automaattinen haku viralliselta sivulta ei juuri nyt onnistunut",
    "Tietojen haku epäonnistui",
)


# ============================================================
# PYÖRISTETYT UI-APULUOKAT
# ============================================================

def rounded_rect(canvas, x1, y1, x2, y2, radius=24, **kwargs):
    points = [
        x1 + radius, y1,
        x2 - radius, y1,
        x2, y1,
        x2, y1 + radius,
        x2, y2 - radius,
        x2, y2,
        x2 - radius, y2,
        x1 + radius, y2,
        x1, y2,
        x1, y2 - radius,
        x1, y1 + radius,
        x1, y1,
    ]

    return canvas.create_polygon(
        points,
        smooth=True,
        splinesteps=28,
        **kwargs,
    )


class RoundedButton(tk.Canvas):
    def __init__(
        self,
        parent,
        text,
        command=None,
        width=150,
        height=42,
        radius=21,
        bg_color=ACTION_BG,
        hover_color=ACTION_HOVER,
        fg_color=ACTION_FG,
        font=("Helvetica", 12, "bold"),
        parent_bg=BG_COLOR,
        align="center",
        padx=0,
        **kwargs,
    ):
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            **kwargs,
        )

        self.text = text
        self.command = command
        self.radius = radius
        self.bg_color = bg_color
        self.hover_color = hover_color
        self.fg_color = fg_color
        self.font = font
        self.current_bg = bg_color
        self.align = align
        self.padx = padx

        self._draw()

        self.bind("<Enter>", self._hover_in)
        self.bind("<Leave>", self._hover_out)
        self.bind("<Button-1>", self._click)

    def _draw(self):
        self.delete("all")

        w = int(self["width"])
        h = int(self["height"])

        rounded_rect(
            self,
            4,
            6,
            w - 3,
            h - 2,
            self.radius,
            fill="#C8D4E1",
            outline="",
        )

        rounded_rect(
            self,
            1,
            1,
            w - 6,
            h - 7,
            self.radius,
            fill=self.current_bg,
            outline="",
        )

        x = w // 2 - 2
        anchor = "center"

        if self.align == "left":
            x = self.padx
            anchor = "w"

        self.create_text(
            x,
            h // 2 - 3,
            text=self.text,
            fill=self.fg_color,
            font=self.font,
            anchor=anchor,
        )

    def _hover_in(self, event=None):
        self.current_bg = self.hover_color
        self._draw()

    def _hover_out(self, event=None):
        self.current_bg = self.bg_color
        self._draw()

    def _click(self, event=None):
        if self.command:
            self.command()



class RoundedTabButton(tk.Canvas):
    def __init__(
        self,
        parent,
        text,
        command=None,
        width=230,
        height=42,
        radius=21,
        parent_bg=BG_COLOR,
        **kwargs,
    ):
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            **kwargs,
        )

        self.text = text
        self.command = command
        self.width_value = width
        self.height_value = height
        self.radius = radius
        self.selected = False
        self.hovered = False

        self._draw()

        self.bind("<Enter>", self._hover_in)
        self.bind("<Leave>", self._hover_out)
        self.bind("<Button-1>", self._click)

    def set_selected(self, selected: bool):
        self.selected = selected
        self._draw()

    def _draw(self):
        self.delete("all")

        if self.selected:
            fill = GLASS_BG
            outline = ACCENT_COLOR
            text_fill = ACCENT_COLOR
        elif self.hovered:
            fill = HOVER_BG
            outline = "#D8E7F7"
            text_fill = ACCENT_COLOR
        else:
            fill = GLASS_SOFT
            outline = "#D8E4F0"
            text_fill = TEXT_COLOR

        rounded_rect(
            self,
            2,
            2,
            self.width_value - 4,
            self.height_value - 4,
            self.radius,
            fill=fill,
            outline=outline,
            width=1,
        )

        self.create_text(
            self.width_value // 2,
            self.height_value // 2,
            text=self.text,
            anchor="center",
            fill=text_fill,
            font=("Helvetica", 12, "bold"),
        )

    def _hover_in(self, event=None):
        self.hovered = True
        self._draw()

    def _hover_out(self, event=None):
        self.hovered = False
        self._draw()

    def _click(self, event=None):
        if self.command:
            self.command()


class RoundedPanel(tk.Frame):
    def __init__(
        self,
        parent,
        radius=30,
        bg_color=GLASS_BG,
        border_color=GLASS_BORDER,
        parent_bg=BG_COLOR,
        shadow=True,
        gloss=True,
        padding=18,
        **kwargs,
    ):
        super().__init__(parent, bg=parent_bg, **kwargs)

        self.radius = radius
        self.bg_color = bg_color
        self.border_color = border_color
        self.parent_bg = parent_bg
        self.shadow = shadow
        self.gloss = gloss
        self.padding = padding

        self.canvas = tk.Canvas(
            self,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)

        self.inner = tk.Frame(
            self.canvas,
            bg=bg_color,
            bd=0,
            highlightthickness=0,
        )

        self.window_id = self.canvas.create_window(
            self.padding,
            self.padding,
            anchor="nw",
            window=self.inner,
        )

        self.canvas.bind("<Configure>", self._resize)
        self.canvas.bind("<Map>", self._resize)

    def _resize(self, event=None):
        self.canvas.delete("shape")

        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()

        if w < 20 or h < 20:
            return

        if self.shadow:
            rounded_rect(
                self.canvas,
                8,
                10,
                w - 4,
                h - 3,
                self.radius,
                fill="#D6E0EA",
                outline="",
                tags="shape",
            )

        rounded_rect(
            self.canvas,
            2,
            2,
            w - 10,
            h - 10,
            self.radius,
            fill=self.bg_color,
            outline=self.border_color,
            width=1,
            tags="shape",
        )

        if self.gloss:
            rounded_rect(
                self.canvas,
                14,
                12,
                w - 26,
                min(44, max(30, h // 2)),
                max(12, self.radius // 2),
                fill="#FFFFFF",
                outline="",
                tags="shape",
            )

        self.canvas.tag_lower("shape")

        inner_w = max(100, w - self.padding * 2 - 8)
        inner_h = max(24, h - self.padding * 2 - 4)

        self.canvas.coords(self.window_id, self.padding, self.padding)
        self.canvas.itemconfig(
            self.window_id,
            width=inner_w,
            height=inner_h,
        )


class RoundedSidebarButton(tk.Canvas):
    def __init__(
        self,
        parent,
        text,
        command=None,
        image=None,
        fallback_emoji="•",
        width=220,
        height=46,
        radius=23,
        parent_bg=SIDEBAR_COLOR,
        **kwargs,
    ):
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            **kwargs,
        )

        self.text = text
        self.command = command
        self.image = image
        self.image_ref = image
        self.fallback_emoji = fallback_emoji
        self.width_value = width
        self.height_value = height
        self.radius = radius
        self.selected = False
        self.hovered = False

        self._draw()

        self.bind("<Enter>", self._hover_in)
        self.bind("<Leave>", self._hover_out)
        self.bind("<Button-1>", self._click)

    def set_image(self, image):
        self.image = image
        self.image_ref = image
        self._draw()

    def set_selected(self, selected: bool):
        self.selected = selected
        self._draw()

    def _draw(self):
        self.delete("all")

        if self.selected:
            fill = HOVER_BG
            outline = ACCENT_COLOR
            text_fill = ACCENT_COLOR
        elif self.hovered:
            fill = "#EEF7FF"
            outline = "#D8E7F7"
            text_fill = ACCENT_COLOR
        else:
            fill = SIDEBAR_COLOR
            outline = SIDEBAR_COLOR
            text_fill = TEXT_COLOR

        rounded_rect(
            self,
            2,
            2,
            self.width_value - 4,
            self.height_value - 4,
            self.radius,
            fill=fill,
            outline=outline,
            width=1,
        )

        x_text = 50

        if self.image:
            self.create_image(
                25,
                self.height_value // 2,
                image=self.image,
                anchor="center",
            )
        else:
            self.create_text(
                25,
                self.height_value // 2,
                text=self.fallback_emoji,
                anchor="center",
                fill=text_fill,
                font=("Helvetica", 15),
            )

        self.create_text(
            x_text,
            self.height_value // 2,
            text=self.text,
            anchor="w",
            fill=text_fill,
            font=("Helvetica", 13, "bold"),
        )

    def _hover_in(self, event=None):
        self.hovered = True
        self._draw()

    def _hover_out(self, event=None):
        self.hovered = False
        self._draw()

    def _click(self, event=None):
        if self.command:
            self.command()


# ============================================================
# VERKKO JA CACHE
# ============================================================

def luo_ssl() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED
    return ctx


SSL_CONTEXT = luo_ssl()


def domain_ok(url: str) -> bool:
    try:
        from urllib.parse import urlparse
        return urlparse(url).netloc in SALLITUT_DOMAINIT
    except Exception:
        return False


def turvallinen_get(url: str, timeout: int = 10) -> Optional[bytes]:
    if url.startswith("http://localhost"):
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(2 * 1024 * 1024)
        except Exception:
            return None

    if not url.startswith("https://"):
        return None

    if not domain_ok(url):
        return None

    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/126.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "fi-FI,fi;q=0.9,en-US;q=0.8,en;q=0.7",
            },
        )
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as r:
            if r.status != 200:
                return None
            return r.read(2 * 1024 * 1024)
    except Exception:
        return None


class Valimuisti:
    def __init__(self):
        self._data = {}
        self._lataa()

    def _lataa(self):
        try:
            if CACHE_FILE.exists():
                self._data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        except Exception:
            self._data = {}

    def _tallenna(self):
        try:
            CACHE_FILE.write_text(
                json.dumps(self._data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    def hae(self, avain: str) -> Optional[str]:
        merkinta = self._data.get(avain)

        if not merkinta:
            return None

        try:
            ts = datetime.fromisoformat(merkinta["ts"])
            if datetime.now() - ts > CACHE_TTL:
                return None
            return merkinta["v"]
        except Exception:
            return None

    def hae_pysyva(self, avain: str) -> Optional[str]:
        merkinta = self._data.get(avain)

        if not merkinta:
            return None

        try:
            return merkinta["v"]
        except Exception:
            return None

    def aseta(self, avain: str, arvo: str):
        self._data[avain] = {"v": arvo, "ts": datetime.now().isoformat()}
        self._tallenna()


cache = Valimuisti()


def hae_logo(ohjelma: str) -> Optional[tk.PhotoImage]:
    b64 = EMBEDDED_LOGOS.get(ohjelma)

    if b64:
        try:
            img = tk.PhotoImage(data=b64)
            # 64 px -> 32 px. Tämä estää CapCut-logoa rikkomasta sivuvalikon asettelua.
            return img.subsample(2, 2)
        except tk.TclError:
            pass

    url = APP_ICON_URLS.get(ohjelma)

    if not url:
        return None

    data = turvallinen_get(url, timeout=5)

    if not data:
        return None

    try:
        img = tk.PhotoImage(data=base64.b64encode(data).decode("ascii"))
        # icons8-logot ovat yleensä 48 px. 24 px näyttää Tkinter-sivuvalikossa siistimmältä.
        return img.subsample(2, 2)
    except Exception:
        return None


SHORTCUT_RE = re.compile(
    r'(?:(?:⌘|⌥|⇧|⌃|Cmd|Command|Ctrl|Control|Option|Shift|Alt)\s*[\+\-]\s*)+'
    r'(?:[A-Z0-9\[\];,.\/`\\]|F\d{1,2}|Delete|Return|Escape|Space|Tab|Backspace)',
    re.IGNORECASE,
)


def puhdista_html(html: str) -> str:
    html = re.sub(
        r'<(?:script|style)[^>]*>.*?</(?:script|style)>',
        '',
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )

    html = re.sub(
        r'<(?:br|p|div|li|tr|h[1-6])[^>]*>',
        '\n',
        html,
        flags=re.IGNORECASE,
    )

    text = re.sub(r'<[^>]+>', '', html)
    text = html_lib.unescape(text)
    text = text.replace("\xa0", " ").replace("\u202f", " ")

    replacements = {
        "&amp;": "&",
        "&lt;": "<",
        "&gt;": ">",
        "&nbsp;": " ",
        "&quot;": '"',
        "&#8984;": "⌘",
        "&#8997;": "⌥",
        "&#8679;": "⇧",
        "&#8963;": "⌃",
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    return text


def hae_viralliset_pikanapit(ohjelma: str) -> Optional[str]:
    cache_key = f"shortcuts_v3_8_{ohjelma}"
    cached = cache.hae(cache_key)

    if cached:
        return cached

    url = OFFICIAL_URLS.get(ohjelma)

    if not url:
        return None

    data = turvallinen_get(url, timeout=20)

    if not data:
        return None

    try:
        html = data.decode("utf-8", errors="replace")
        text = puhdista_html(html)

        rows = []

        for line in text.splitlines():
            line = line.strip()

            if not line or len(line) > 250:
                continue

            if SHORTCUT_RE.search(line) or any(s in line for s in ("⌘", "⌥", "⇧", "⌃")):
                rows.append(line)

        if len(rows) < 3:
            return None

        result = (
            f"📡 {ohjelma.upper()} – VIRALLINEN LÄHDE\n"
            f"🔗 {url}\n"
            f"📅 Haettu: {datetime.now().strftime('%d.%m.%Y %H:%M')}\n"
            + "─" * 60
            + "\n\n"
            + "\n".join(rows[:120])
        )

        cache.aseta(cache_key, result)
        return result

    except Exception:
        return None


# ============================================================
# PÄÄSOVELLUS
# ============================================================

class ShortcutApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Mac Pikanäppäimet – AI-assistentti & Muistipeli")
        self.root.geometry("1220x880")
        self.root.minsize(1050, 760)
        self.root.configure(bg=BG_COLOR)

        self.logos = {}
        self.sidebar_buttons = {}
        self.nykyinen_ohjelma = ""
        self.ac_timer = None
        self.placeholder_active = True
        self.ac_corpus = []
        self.suggestion_box = None
        self.ai_model_var = tk.StringVar(value=DEMO_MODEL_NAME)
        self.api_key_var = tk.StringVar(value="")

        self.maarittele_tyyli()
        self.rakenna_notebook()
        self.ohjelmat_data = self.lataa_data()
        self.lisaa_ukk_ja_edistyneet_kysymykset()
        self.lataa_upotetut_logot_heti()
        self.rakenna_ac_korpus()
        self.rakenna_main_ui()
        self.rakenna_peli_ui()
        self.paivita_api_kentan_tila()
        self.valitse_ohjelma("Mac Perusteet")

        threading.Thread(target=self.lataa_logot_taustalla, daemon=True).start()

    # ============================================================
    # TYYLIT
    # ============================================================

    def maarittele_tyyli(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "TNotebook",
            background=BG_COLOR,
            borderwidth=0,
            tabmargins=[12, 8, 12, 0],
        )

        style.configure(
            "TNotebook.Tab",
            background=GLASS_SOFT,
            foreground=TEXT_COLOR,
            padding=[20, 10],
            font=("Helvetica", 12, "bold"),
            borderwidth=0,
        )

        style.map(
            "TNotebook.Tab",
            background=[
                ("selected", GLASS_BG),
                ("active", HOVER_BG),
            ],
            foreground=[
                ("selected", ACCENT_COLOR),
                ("active", ACCENT_COLOR),
            ],
        )

        style.configure(
            "TCombobox",
            fieldbackground=FIELD_BG,
            background=FIELD_BG,
            foreground=TEXT_COLOR,
            arrowcolor=ACCENT_COLOR,
            bordercolor=FIELD_BORDER,
            lightcolor=FIELD_BORDER,
            darkcolor=FIELD_BORDER,
            padding=5,
            font=("Helvetica", 12),
        )

        style.map(
            "TCombobox",
            fieldbackground=[("readonly", FIELD_BG)],
            foreground=[("readonly", TEXT_COLOR)],
            bordercolor=[("focus", ACCENT_COLOR)],
        )

        style.configure(
            "Vertical.TScrollbar",
            background=GLASS_SOFT,
            troughcolor=GLASS_BG,
            bordercolor=GLASS_BORDER,
            arrowcolor=ACCENT_COLOR,
        )

    def rakenna_notebook(self):
        # Oma välilehtipalkki, koska macOS:n natiivi ttk.Notebook näyttää vanhalta
        # eikä tottele kunnolla pyöristettyä tyyliä.
        #
        # Tärkeä muutos v3.7:
        # Molemmat näkymät pidetään place-geometrialla samassa pinossa ja nostetaan
        # näkyviin tkraise()-komennolla. Näin myös piilossa rakennettujen RoundedPanel-
        # elementtien sisäinen asettelu pysyy ehjänä.
        self.tab_bar = tk.Frame(self.root, bg=BG_COLOR)
        self.tab_bar.pack(side="top", fill="x", padx=18, pady=(10, 0))

        self.tab_main_btn = RoundedTabButton(
            self.tab_bar,
            text="📚 Oppaat & Tekoäly",
            command=lambda: self.nayta_tab("main"),
            width=210,
            height=42,
            radius=21,
            parent_bg=BG_COLOR,
        )
        self.tab_main_btn.pack(side="left", padx=(0, 8))

        self.tab_game_btn = RoundedTabButton(
            self.tab_bar,
            text="🎮 Pikanäppäin-muistipeli",
            command=lambda: self.nayta_tab("game"),
            width=250,
            height=42,
            radius=21,
            parent_bg=BG_COLOR,
        )
        self.tab_game_btn.pack(side="left")

        self.content_container = tk.Frame(self.root, bg=BG_COLOR)
        self.content_container.pack(fill="both", expand=True)

        self.main_frame = tk.Frame(self.content_container, bg=BG_COLOR)
        self.game_frame = tk.Frame(self.content_container, bg=BG_COLOR)

        self.main_frame.place(x=0, y=0, relwidth=1, relheight=1)
        self.game_frame.place(x=0, y=0, relwidth=1, relheight=1)

        self.active_tab = None
        self.nayta_tab("main")

    def nayta_tab(self, tab_name: str):
        if tab_name == "main":
            self.main_frame.tkraise()
            self.tab_main_btn.set_selected(True)
            self.tab_game_btn.set_selected(False)
        else:
            self.game_frame.tkraise()
            self.tab_main_btn.set_selected(False)
            self.tab_game_btn.set_selected(True)

        self.active_tab = tab_name
        self.root.after(20, self.root.update_idletasks)

    # ============================================================
    # LOGOT
    # ============================================================

    def lataa_upotetut_logot_heti(self):
        for name, b64 in EMBEDDED_LOGOS.items():
            try:
                self.logos[name] = tk.PhotoImage(data=b64).subsample(2, 2)
            except tk.TclError:
                pass

    def lataa_logot_taustalla(self):
        for name in self.ohjelmat_data:
            threading.Thread(target=self.lataa_ja_paivita_logo, args=(name,), daemon=True).start()

    def lataa_ja_paivita_logo(self, name: str):
        logo = hae_logo(name)

        if logo:
            self.logos[name] = logo
            self.root.after(0, self.paivita_sidebar_logo, name)

    def paivita_sidebar_logo(self, name: str):
        btn = self.sidebar_buttons.get(name)
        logo = self.logos.get(name)

        if btn and logo:
            btn.set_image(logo)

    # ============================================================
    # DATA
    # ============================================================

    def lataa_data(self):
        return {
            "Mac Perusteet": {
                "sisalto": (
                    "🍎 MAC OS – JÄRJESTELMÄN TÄRKEIMMÄT PIKANÄPPÄIMET\n\n"
                    "Yleiset toiminnot:\n"
                    "• ⌘ + C = Kopioi\n"
                    "• ⌘ + V = Liitä\n"
                    "• ⌘ + X = Leikkaa\n"
                    "• ⌘ + Z = Peruuta\n"
                    "• ⌘ + ⇧ + Z = Tee uudelleen\n"
                    "• ⌘ + A = Valitse kaikki\n\n"
                    "Navigointi:\n"
                    "• ⌘ + Välilyönti = Spotlight-haku\n"
                    "• ⌘ + Tab = Vaihda avoimien ohjelmien välillä\n"
                    "• ⌘ + Q = Sulje ohjelma kokonaan\n"
                    "• ⌘ + W = Sulje nykyinen ikkuna\n"
                    "• ⌘ + ⌥ + Esc = Pakota ohjelman lopetus\n\n"
                    "Kuvankaappaukset:\n"
                    "• ⌘ + ⇧ + 3 = Koko ruudun kuvankaappaus\n"
                    "• ⌘ + ⇧ + 4 = Valitse alue\n"
                    "• ⌘ + ⇧ + 5 = Kuvankaappaus- ja videotallennustyökalu\n"
                ),
                "peli_parit": [
                    ("⌘ + Välilyönti", "Spotlight-haku"),
                    ("⌘ + Q", "Sulje ohjelma"),
                    ("⌘ + ⌥ + Esc", "Pakota lopetus"),
                    ("⌘ + ⇧ + 4", "Kuvankaappaus alueesta"),
                    ("⌘ + Tab", "Vaihda ohjelmaa"),
                    ("⌘ + W", "Sulje ikkuna"),
                    ("⌘ + C", "Kopioi"),
                    ("⌘ + V", "Liitä"),
                ],
            },
            "CapCut": {
                "sisalto": (
                    "✂️ CAPCUT – NOPEA SOMEVIDEOTUOTANTO\n\n"
                    "Navigointi ja toisto:\n"
                    "• Välilyönti = Toista / Pysäytä\n"
                    "• ⌘ + + = Zoomaa aikajanaa sisään\n"
                    "• ⌘ + - = Zoomaa aikajanaa ulos\n"
                    "• ⇧ + Z = Sovita aikajana näytölle\n\n"
                    "Leikkaaminen:\n"
                    "• ⌘ + B = Leikkaa klippi\n"
                    "• Q = Trimmaa klipin alku\n"
                    "• W = Trimmaa klipin loppu\n"
                    "• Backspace = Poista valittu klippi\n\n"
                    "Ääni ja tekstit:\n"
                    "• ⌘ + ⇧ + S = Irrota ääni videosta\n"
                    "• ⌘ + T = Lisää teksti\n\n"
                    "Tekoäly:\n"
                    "• Auto Captions = Luo tekstitykset automaattisesti\n"
                    "• Auto Cutout = Poista tausta\n"
                    "• Vocal Isolation = Poista tai erota ääntä\n"
                ),
                "peli_parit": [
                    ("⌘ + B", "Leikkaa klippi"),
                    ("Välilyönti", "Toista / Pysäytä"),
                    ("Q / W", "Trimmaa alku / loppu"),
                    ("Backspace", "Poista klippi"),
                    ("⌘ + +", "Zoomaa aikajanaa"),
                    ("⇧ + Z", "Sovita aikajana"),
                    ("⌘ + ⇧ + S", "Irrota ääni"),
                    ("⌘ + T", "Lisää teksti"),
                ],
            },
            "Photoshop": {
                "sisalto": (
                    "🎨 PHOTOSHOP – AMMATTILAISEN PIKANÄPPÄIMET\n\n"
                    "Työkalut:\n"
                    "• V = Siirtotyökalu\n"
                    "• M = Valintatyökalu\n"
                    "• L = Lassotyökalu\n"
                    "• W = Pikavalinta / Taikasauva\n"
                    "• B = Sivellin\n"
                    "• [ = Pienennä sivellintä / siveltimen kokoa\n"
                    "• ] = Suurenna sivellintä / siveltimen kokoa\n"
                    "• S = Leimasin\n"
                    "• C = Rajaus\n"
                    "• T = Tekstityökalu\n\n"
                    "Tasot:\n"
                    "• ⌘ + J = Monista taso\n"
                    "• ⌘ + ⇧ + N = Uusi taso\n"
                    "• ⌘ + E = Yhdistä taso alaspäin\n"
                    "• ⌘ + T = Vapaa muunnos\n\n"
                    "Tekoäly:\n"
                    "• Generative Fill = poista, laajenna tai korvaa alue tekoälyllä\n"
                ),
                "peli_parit": [
                    ("V", "Siirtotyökalu"),
                    ("B", "Sivellin"),
                    ("[", "Pienennä sivellintä"),
                    ("]", "Suurenna sivellintä"),
                    ("M", "Valintatyökalu"),
                    ("⌘ + J", "Monista taso"),
                    ("⌘ + T", "Vapaa muunnos"),
                    ("T", "Tekstityökalu"),
                    ("C", "Rajaus"),
                    ("⌘ + E", "Yhdistä taso"),
                ],
            },
            "Lightroom": {
                "sisalto": (
                    "📸 LIGHTROOM – MASSASÄÄTÖJEN HALLINTA\n\n"
                    "• G = Ruudukkonäkymä\n"
                    "• E = Yksittäisen kuvan näkymä\n"
                    "• D = Kehitystila\n"
                    "• Tab = Piilota / näytä sivupaneelit\n"
                    "• L = Himmennä tausta\n"
                    "• \\ = Ennen / jälkeen\n"
                    "• J = Leikkautumisen varoitus\n"
                    "• 1–5 = Tähtiluokitus\n"
                    "• P = Merkitse valituksi\n"
                    "• X = Hylkää\n"
                    "• ⌘ + ⇧ + C = Kopioi asetukset\n"
                    "• ⌘ + ⇧ + V = Liitä asetukset\n"
                    "• ⇧ + M = AI-maskit\n"
                ),
                "peli_parit": [
                    ("G", "Ruudukkonäkymä"),
                    ("D", "Kehitystila"),
                    ("\\", "Ennen / jälkeen"),
                    ("⌘ + ⇧ + C", "Kopioi asetukset"),
                    ("P / X", "Valitse / hylkää"),
                    ("J", "Leikkautumisen varoitus"),
                    ("L", "Himmennä tausta"),
                    ("Tab", "Piilota paneelit"),
                ],
            },
            "Final Cut Pro": {
                "sisalto": (
                    "🎬 FINAL CUT PRO – LEIKKAA KOSKEMATTA HIIREEN\n\n"
                    "• J, K, L = Taakse / pysäytä / eteen\n"
                    "• I / O = Alku- ja loppupiste\n"
                    "• N = Snapping päälle / pois\n"
                    "• S = Skimming päälle / pois\n"
                    "• Q = Connect\n"
                    "• W = Insert\n"
                    "• E = Append\n"
                    "• ⌘ + B = Leikkaa playheadin kohdalta\n"
                    "• ⌥ + [ / ] = Trimmaa alku / loppu\n"
                    "• ⌘ + T = Pehmeä siirtymä / Cross Dissolve\n"
                    "• ⌘ + E = Vie video\n"
                    "• Voice Isolation = Poista taustahäly\n"
                ),
                "peli_parit": [
                    ("J, K, L", "Taakse / stop / eteen"),
                    ("I / O", "Alku / loppupiste"),
                    ("Q / W / E", "Connect / Insert / Append"),
                    ("⌘ + B", "Leikkaa"),
                    ("⌥ + [", "Trimmaa alku"),
                    ("⌘ + T", "Siirtymä"),
                    ("⌘ + E", "Vie video"),
                    ("N / S", "Snapping / Skimming"),
                ],
            },
            "Logic Pro": {
                "sisalto": (
                    "🎵 LOGIC PRO – TUOTANNON NOPEUTTAMINEN\n\n"
                    "• X = Mikseri\n"
                    "• P = Piano Roll\n"
                    "• Y = Kirjasto\n"
                    "• Z = Zoomaa valinta\n"
                    "• C = Cycle päälle / pois\n"
                    "• R = Äänitä\n"
                    "• K = Metronomi\n"
                    "• T = Työkalut\n"
                    "• ⌘ + U = Cycle valinnan mukaan\n"
                    "• ⌘ + J = Yhdistä audiot\n"
                    "• A = Automaatiot\n"
                    "• Stem Splitter = erottele raidat tekoälyllä\n"
                ),
                "peli_parit": [
                    ("X", "Mikseri"),
                    ("P", "Piano Roll"),
                    ("C", "Cycle"),
                    ("R", "Äänitä"),
                    ("K", "Metronomi"),
                    ("T", "Työkalut"),
                    ("Z", "Zoomaa valinta"),
                    ("A", "Automaatiot"),
                ],
            },
            "Word": {
                "sisalto": (
                    "📄 WORD – TEHOKAS TEKSTINKÄSITTELY\n\n"
                    "• ⌘ + B = Lihavointi\n"
                    "• ⌘ + I = Kursivointi\n"
                    "• ⌘ + U = Alleviivaus\n"
                    "• ⌘ + K = Lisää hyperlinkki\n"
                    "• ⌘ + Enter = Sivunvaihto\n"
                    "• ⌘ + F = Etsi\n"
                    "• ⌘ + H = Etsi ja korvaa\n"
                    "• ⌥ + Nuoli = Sana kerrallaan\n"
                ),
                "peli_parit": [
                    ("⌘ + B", "Lihavointi"),
                    ("⌘ + I", "Kursivointi"),
                    ("⌘ + U", "Alleviivaus"),
                    ("⌘ + Enter", "Sivunvaihto"),
                    ("⌘ + K", "Lisää linkki"),
                    ("⌘ + F", "Etsi"),
                    ("⌘ + H", "Etsi ja korvaa"),
                    ("⌥ + Nuoli", "Sana kerrallaan"),
                ],
            },
            "Excel": {
                "sisalto": (
                    "📊 EXCEL – DATAN HALLINTA\n\n"
                    "• ⌘ + Nuolet = Hyppää data-alueen reunaan\n"
                    "• ⌃ + ⇧ + Nuolet = Valitse data-alue\n"
                    "• ⌥ + Enter = Rivinvaihto solussa\n"
                    "• F2 / ⌃ + U = Muokkaa solua\n"
                    "• ⌘ + D = Täytä alas\n"
                    "• ⌘ + R = Täytä oikealle\n"
                    "• ⌘ + T = Luo älykäs taulukko\n"
                    "• ⌘ + ⇧ + T = AutoSum\n"
                ),
                "peli_parit": [
                    ("⌘ + Nuolet", "Data-alueen reunaan"),
                    ("⌃ + ⇧ + Nuolet", "Valitse data-alue"),
                    ("⌥ + Enter", "Rivinvaihto"),
                    ("F2", "Muokkaa solua"),
                    ("⌘ + D", "Täytä alas"),
                    ("⌘ + T", "Älykäs taulukko"),
                    ("⌘ + R", "Täytä oikealle"),
                    ("⌘ + ⇧ + T", "AutoSum"),
                ],
            },
            "PowerPoint": {
                "sisalto": (
                    "📽️ POWERPOINT – VISUAALINEN SUUNNITTELU\n\n"
                    "• ⌘ + ⇧ + Enter = Aloita esitys alusta\n"
                    "• ⌘ + Enter = Aloita nykyisestä diasta\n"
                    "• B = Musta ruutu\n"
                    "• W = Valkoinen ruutu\n"
                    "• ⌘ + D = Monista objekti tai dia\n"
                    "• ⌘ + G = Ryhmitä\n"
                    "• ⌘ + ⇧ + G = Pura ryhmitys\n"
                    "• Designer = Automaattinen asettelu\n"
                ),
                "peli_parit": [
                    ("⌘ + ⇧ + Enter", "Esitys alusta"),
                    ("⌘ + Enter", "Esitys nykyisestä"),
                    ("B / W", "Musta / valkoinen ruutu"),
                    ("⌘ + D", "Monista"),
                    ("⌘ + G", "Ryhmitä"),
                    ("⌘ + ⇧ + G", "Pura ryhmitys"),
                    ("Designer", "Automaattinen asettelu"),
                    ("W", "Valkoinen ruutu"),
                ],
            },
        }

    def lisaa_ukk_ja_edistyneet_kysymykset(self):
        """Lisää jokaiselle ohjelmalle sisäiset yleis- ja edistyneet kysymykset.

        Paikallinen AI saa nämä rivit omaksi lähdeaineistokseen. Vastaus saa nojata
        vain näihin tietoihin ja ohjelman pikanäppäinriveihin. Tavoite: AI osaa
        vastata arkikielisiin kysymyksiin ilman, että se arvaa väärää ohjelmaa tai
        keksii ominaisuuksia.
        """
        ukk = {
            "Mac Perusteet": [
                ("Miten kopioin ja liitän Macilla?", "Kopioi ⌘ + C ja liitä ⌘ + V."),
                ("Miten leikkaan tekstin tai tiedoston?", "Leikkaa ⌘ + X. Liitä sen jälkeen ⌘ + V."),
                ("Miten perun virheen?", "Peruuta ⌘ + Z. Tee uudelleen ⌘ + ⇧ + Z."),
                ("Miten valitsen kaiken?", "Valitse kaikki ⌘ + A."),
                ("Miten avaan Spotlight-haun?", "Paina ⌘ + Välilyönti."),
                ("Miten vaihdan ohjelmasta toiseen?", "Paina ⌘ + Tab."),
                ("Miten suljen ohjelman kokonaan?", "Paina ⌘ + Q."),
                ("Miten suljen vain nykyisen ikkunan?", "Paina ⌘ + W."),
                ("Miten pakkolopetan jumittuneen ohjelman?", "Paina ⌘ + ⌥ + Esc ja valitse ohjelma."),
                ("Miten otan kuvankaappauksen koko ruudusta?", "Paina ⌘ + ⇧ + 3."),
                ("Miten otan kuvankaappauksen alueesta?", "Paina ⌘ + ⇧ + 4 ja rajaa alue."),
                ("Miten avaan kuvankaappaus- ja videotallennustyökalun?", "Paina ⌘ + ⇧ + 5."),
                ("Edistynyt: milloin käytän ⌘ + W ja milloin ⌘ + Q?", "⌘ + W sulkee nykyisen ikkunan. ⌘ + Q sulkee koko ohjelman."),
            ],
            "CapCut": [
                ("Miten toistan tai pysäytän videon?", "Paina Välilyönti."),
                ("Miten leikkaan klipin CapCutissa?", "Valitse kohta aikajanalla ja paina ⌘ + B."),
                ("Miten trimmaan klipin alun?", "Paina Q."),
                ("Miten trimmaan klipin lopun?", "Paina W."),
                ("Miten poistan valitun klipin?", "Paina Backspace."),
                ("Miten zoomaan aikajanaa sisään?", "Paina ⌘ + +."),
                ("Miten zoomaan aikajanaa ulos?", "Paina ⌘ + -."),
                ("Miten sovitan aikajanan näytölle?", "Paina ⇧ + Z."),
                ("Miten irrotan äänen videosta?", "Paina ⌘ + ⇧ + S."),
                ("Miten lisään tekstin videoon?", "Paina ⌘ + T."),
                ("Miten teen automaattiset tekstitykset?", "Käytä Auto Captions -toimintoa."),
                ("Miten poistan taustan CapCutissa?", "Käytä Auto Cutout -toimintoa."),
                ("Miten poistan tai erotan ääntä?", "Käytä Vocal Isolation -toimintoa."),
                ("Miten poistan taustahälyn CapCutissa?", "Tallennetuissa tiedoissa CapCutin ääneen liittyvä AI-toiminto on Vocal Isolation. Se voi poistaa tai erottaa ääntä."),
                ("Edistynyt: mikä on nopea leikkausrytmi CapCutissa?", "Käytä toistoa Välilyönnillä, leikkaa ⌘ + B:llä ja trimmaa alku/loppu Q- ja W-näppäimillä."),
                ("Edistynyt: miten teen somevideon nopeasti?", "Leikkaa klipit ⌘ + B:llä, lisää teksti ⌘ + T:llä, tee Auto Captions ja viimeistele ääni Vocal Isolationilla."),
            ],
            "Photoshop": [
                ("Miten siirrän objektia?", "Paina V ja käytä Siirtotyökalua."),
                ("Miten teen valinnan?", "Paina M valintatyökalulle, L lassolle tai W pikavalinnalle/taikasauvalle."),
                ("Miten käytän sivellintä?", "Paina B."),
                ("Miten pienennän sivellintä Photoshopissa?", "Paina [ . Tämä pienentää siveltimen kokoa."),
                ("Miten suurennan sivellintä Photoshopissa?", "Paina ] . Tämä suurentaa siveltimen kokoa."),
                ("Miten vaihdan siveltimen kokoa nopeasti?", "Paina [ pienentääksesi sivellintä ja ] suurentaaksesi sivellintä."),
                ("Miten käytän leimasinta?", "Paina S."),
                ("Miten rajaan kuvan?", "Paina C."),
                ("Miten lisään tekstiä?", "Paina T."),
                ("Miten monistan tason?", "Paina ⌘ + J."),
                ("Miten teen uuden tason?", "Paina ⌘ + ⇧ + N."),
                ("Miten yhdistän tason alaspäin?", "Paina ⌘ + E."),
                ("Miten muunnan kokoa tai asentoa vapaasti?", "Paina ⌘ + T."),
                ("Miten käytän Generative Filliä?", "Tallennetuissa tiedoissa Generative Fill = poista, laajenna tai korvaa alue tekoälyllä."),
                ("Miten poistan objektin Photoshopissa?", "Tallennetuissa tiedoissa tähän liittyy Generative Fill: poista, laajenna tai korvaa alue tekoälyllä."),
                ("Miten laajennan kuvaa tekoälyllä?", "Tallennetuissa tiedoissa tähän liittyy Generative Fill: poista, laajenna tai korvaa alue tekoälyllä."),
                ("Miten poistan taustan Photoshopissa?", "Näissä tallennetuissa tiedoissa ei ole erillistä Remove Background / Poista tausta -pikanäppäintä. Älä väitä sellaista, ellei se näy virallisessa lähteessä."),
                ("Edistynyt: mikä on nopea tasotyönkulku?", "Monista taso ⌘ + J, muunna ⌘ + T, tee uusi taso ⌘ + ⇧ + N ja yhdistä tarvittaessa ⌘ + E."),
                ("Edistynyt: mikä valintatyökalu kannattaa valita?", "M = perusvalinta, L = vapaa lasso, W = pikavalinta/taikasauva."),
            ],
            "Lightroom": [
                ("Miten avaan ruudukkonäkymän?", "Paina G."),
                ("Miten avaan yksittäisen kuvan näkymän?", "Paina E."),
                ("Miten menen kehitystilaan?", "Paina D."),
                ("Miten piilotan sivupaneelit?", "Paina Tab."),
                ("Miten himmennän taustan?", "Paina L."),
                ("Miten näen ennen/jälkeen?", "Paina \\."),
                ("Miten näen leikkautumisen varoituksen?", "Paina J."),
                ("Miten annan tähtiluokituksen?", "Paina 1–5."),
                ("Miten merkitsen kuvan valituksi?", "Paina P."),
                ("Miten hylkään kuvan?", "Paina X."),
                ("Miten kopioin asetukset?", "Paina ⌘ + ⇧ + C."),
                ("Miten liitän asetukset?", "Paina ⌘ + ⇧ + V."),
                ("Miten käytän AI-maskeja Lightroomissa?", "Paina ⇧ + M."),
                ("Edistynyt: miten teen nopean kuvankarsinnan?", "Käytä G/E-näkymiä, merkitse P:llä valitut, X:llä hylätyt ja anna 1–5 tähteä."),
                ("Edistynyt: miten siirrän saman säädön useaan kuvaan?", "Kopioi asetukset ⌘ + ⇧ + C ja liitä ⌘ + ⇧ + V."),
            ],
            "Final Cut Pro": [
                ("Miten toistan taakse, pysäytän ja toistan eteen?", "Käytä J, K, L."),
                ("Miten merkitsen alku- ja loppupisteen?", "Käytä I ja O."),
                ("Miten laitan snappingin päälle tai pois?", "Paina N."),
                ("Miten laitan skimmingin päälle tai pois?", "Paina S."),
                ("Miten teen connect-editin?", "Paina Q."),
                ("Miten teen insert-editin?", "Paina W."),
                ("Miten teen append-editin?", "Paina E."),
                ("Miten leikkaan playheadin kohdalta?", "Paina ⌘ + B."),
                ("Miten trimmaan klipin alkua tai loppua?", "Paina ⌥ + [ tai ⌥ + ]."),
                ("Miten teen pehmeän siirtymän Final Cut Prossa?", "Paina ⌘ + T. Tämä lisää pehmeän siirtymän eli Cross Dissolven valittuun leikkauskohtaan."),
                ("Miten lisään Cross Dissolven?", "Paina ⌘ + T."),
                ("Miten lisään siirtymän kahden klipin väliin?", "Valitse leikkauskohta ja paina ⌘ + T."),
                ("Miten vien videon Final Cut Prosta?", "Paina ⌘ + E."),
                ("Miten poistan taustahälyn Final Cut Prossa?", "Käytä Voice Isolation -toimintoa."),
                ("Edistynyt: mikä on nopea editointirunko?", "Käytä J/K/L toistoon, I/O valintaan, Q/W/E editointiin ja ⌘ + B leikkaukseen."),
                ("Edistynyt: milloin käytän Q, W ja E?", "Q = Connect, W = Insert, E = Append."),
            ],
            "Logic Pro": [
                ("Miten avaan mikserin?", "Paina X."),
                ("Miten avaan Piano Rollin?", "Paina P."),
                ("Miten avaan kirjaston?", "Paina Y."),
                ("Miten zoomaan valintaan?", "Paina Z."),
                ("Miten laitan cyclen päälle tai pois?", "Paina C."),
                ("Miten äänitän Logic Prossa?", "Paina R."),
                ("Miten laitan metronomin päälle tai pois?", "Paina K."),
                ("Miten avaan työkalut?", "Paina T."),
                ("Miten teen cyclen valinnan mukaan?", "Paina ⌘ + U."),
                ("Miten yhdistän audiot?", "Paina ⌘ + J."),
                ("Miten näytän automaatiot?", "Paina A."),
                ("Miten erotan raidat tekoälyllä?", "Käytä Stem Splitter -toimintoa."),
                ("Edistynyt: mikä on nopea äänitystyönkulku?", "Avaa mikseri X, laita metronomi K, cycle C tai ⌘ + U ja aloita äänitys R."),
                ("Edistynyt: miten muokkaan MIDIä nopeasti?", "Avaa Piano Roll P ja käytä tarvittaessa Z zoomaukseen."),
            ],
            "Word": [
                ("Miten lihavoin tekstin?", "Paina ⌘ + B."),
                ("Miten kursivoin tekstin?", "Paina ⌘ + I."),
                ("Miten alleviivaan tekstin?", "Paina ⌘ + U."),
                ("Miten lisään hyperlinkin?", "Paina ⌘ + K."),
                ("Miten teen sivunvaihdon?", "Paina ⌘ + Enter."),
                ("Miten etsin tekstistä?", "Paina ⌘ + F."),
                ("Miten etsin ja korvaan?", "Paina ⌘ + H."),
                ("Miten liikun sana kerrallaan?", "Paina ⌥ + Nuoli."),
                ("Edistynyt: miten editoin pitkää tekstiä nopeasti?", "Käytä ⌘ + F etsimiseen, ⌘ + H korvaamiseen ja ⌥ + Nuoli sana kerrallaan liikkumiseen."),
                ("Edistynyt: miten rakennan dokumentin rakenteen nopeasti?", "Lisää sivunvaihto ⌘ + Enter ja käytä perusmuotoiluja ⌘ + B, ⌘ + I ja ⌘ + U."),
            ],
            "Excel": [
                ("Miten hyppään data-alueen reunaan?", "Paina ⌘ + Nuoli."),
                ("Miten valitsen data-alueen?", "Paina ⌃ + ⇧ + Nuoli."),
                ("Miten teen rivinvaihdon solussa?", "Paina ⌥ + Enter."),
                ("Miten muokkaan solua?", "Paina F2 tai ⌃ + U."),
                ("Miten täytän alas?", "Paina ⌘ + D."),
                ("Miten täytän oikealle?", "Paina ⌘ + R."),
                ("Miten luon älykkään taulukon?", "Paina ⌘ + T."),
                ("Miten teen AutoSumin?", "Paina ⌘ + ⇧ + T."),
                ("Edistynyt: miten liikun isossa taulukossa nopeasti?", "Käytä ⌘ + Nuolia data-alueen reunoihin ja ⌃ + ⇧ + Nuolia alueen valintaan."),
                ("Edistynyt: miten nopeutan taulukon rakentamista?", "Luo taulukko ⌘ + T, täytä alas ⌘ + D, täytä oikealle ⌘ + R ja tee AutoSum ⌘ + ⇧ + T."),
            ],
            "PowerPoint": [
                ("Miten aloitan esityksen alusta?", "Paina ⌘ + ⇧ + Enter."),
                ("Miten aloitan esityksen nykyisestä diasta?", "Paina ⌘ + Enter."),
                ("Miten näytän mustan ruudun esityksessä?", "Paina B."),
                ("Miten näytän valkoisen ruudun esityksessä?", "Paina W."),
                ("Miten monistan objektin tai dian?", "Paina ⌘ + D."),
                ("Miten ryhmitän objektit?", "Paina ⌘ + G."),
                ("Miten puran ryhmityksen?", "Paina ⌘ + ⇧ + G."),
                ("Miten saan automaattisen asettelun?", "Käytä Designer-toimintoa."),
                ("Edistynyt: miten viimeistelen esityksen nopeasti?", "Monista elementtejä ⌘ + D, ryhmitä ⌘ + G, pura ⌘ + ⇧ + G ja käytä Designeria asetteluun."),
                ("Edistynyt: miten hallitsen esitystilannetta?", "Aloita esitys ⌘ + ⇧ + Enter tai nykyisestä diasta ⌘ + Enter. B näyttää mustan ruudun ja W valkoisen ruudun."),
            ],
        }

        for ohjelma, kysymykset in ukk.items():
            if ohjelma not in self.ohjelmat_data:
                continue

            # UKK-aineisto pidetään piilossa normaalista ohjelmanäkymästä.
            # Sitä käytetään vain haussa / paikallisen AI:n kontekstina.
            # Näin sivupalkista ohjelmaa klikatessa näkyvät vain varsinaiset pikanäppäimet,
            # eivät kaikki sisäiset kysymys-vastaus-rivit.
            lisays = ["SISÄINEN HAKU- JA AI-AINEISTO:"]
            for kysymys, vastaus in kysymykset:
                lisays.append(f"• Kysymys: {kysymys} | Vastaus: {vastaus}")
            self.ohjelmat_data[ohjelma]["ai_ukk"] = "\n".join(lisays)

    # ============================================================
    # AUTOCOMPLETE
    # ============================================================

    def rakenna_ac_korpus(self):
        questions = [
            "Miten leikkaan videon CapCutissa?",
            "Miten poistan taustahälyn CapCutissa?",
            "Miten lisään tekstin videoon CapCutissa?",
            "Miten käytän Auto Captionsia CapCutissa?",
            "Miten irrotan äänen videosta CapCutissa?",
            "Miten zoomaan aikajanaa CapCutissa?",
            "Miten otan kuvankaappauksen Macilla?",
            "Miten pakkolopetan ohjelman Macilla?",
            "Miten käytän Spotlight-hakua Macilla?",
            "Miten poistan taustan Photoshopissa?",
            "Miten monistan tason Photoshopissa?",
            "Miten käytän Generative Filliä Photoshopissa?",
            "Miten käytän AI-maskeja Lightroomissa?",
            "Miten lisään siirtymän Final Cut Prossa?",
            "Miten vien videon Final Cut Prosta?",
            "Miten poistan taustahälyn Final Cut Prossa?",
            "Miten äänitän Logic Prossa?",
            "Miten käytän Piano Rollia Logic Prossa?",
            "Miten teen AutoSumin Excelissä?",
            "Miten luon älykkään taulukon Excelissä?",
            "Miten teen sivunvaihdon Wordissa?",
            "Miten aloitan esityksen PowerPointissa?",
            "Miten ryhmitän objektit PowerPointissa?",
        ]

        for data in self.ohjelmat_data.values():
            for line in data["sisalto"].splitlines():
                line = line.strip().lstrip("• ")

                if "=" in line:
                    right = line.split("=", 1)[1].strip()

                    if len(right) > 3:
                        questions.append(f"Miten käytän toimintoa: {right}?")
                        questions.append(right)

        self.ac_corpus = sorted(set(q for q in questions if q.strip()))

    def etsi_ehdotukset(self, text: str, limit: int = 6):
        text = text.strip().lower()

        if len(text) < 2:
            return []

        starts = []
        contains = []

        for suggestion in self.ac_corpus:
            s = suggestion.lower()

            if s.startswith(text):
                starts.append(suggestion)
            elif text in s:
                contains.append(suggestion)

        return (starts + contains)[:limit]

    def destroy_suggestions(self):
        if self.suggestion_box:
            try:
                top = getattr(self, "suggestion_popup", None)
                if top:
                    top.destroy()
            except Exception:
                pass

            self.suggestion_box = None
            self.suggestion_popup = None

    def nayta_autocomplete(self, text: str):
        self.destroy_suggestions()

        suggestions = self.etsi_ehdotukset(text)

        if not suggestions:
            return

        # v3.8:
        # Ehdotuslista ei saa olla hakukentän RoundedPanelin sisällä, koska paneeli
        # leikkaa ylimääräisen sisällön piiloon. Siksi lista näytetään omassa
        # reunattomassa Toplevel-ikkunassa hakukentän alapuolella.
        self.root.update_idletasks()

        x = self.search_entry.winfo_rootx()
        y = self.search_entry.winfo_rooty() + self.search_entry.winfo_height() + 8
        width = max(360, self.search_entry.winfo_width())
        row_height = 28
        height = min(len(suggestions), 6) * row_height + 6

        self.suggestion_popup = tk.Toplevel(self.root)
        self.suggestion_popup.withdraw()
        self.suggestion_popup.overrideredirect(True)
        self.suggestion_popup.attributes("-topmost", True)
        self.suggestion_popup.configure(bg=GLASS_BORDER)

        try:
            # macOS: pidä popup samassa appissa, mutta ilman normaalia ikkunakoristelua.
            self.suggestion_popup.transient(self.root)
        except Exception:
            pass

        outer = tk.Frame(
            self.suggestion_popup,
            bg=GLASS_BORDER,
            bd=0,
            highlightthickness=0,
        )
        outer.pack(fill="both", expand=True, padx=1, pady=1)

        self.suggestion_box = tk.Listbox(
            outer,
            bg=GLASS_BG,
            fg=TEXT_COLOR,
            selectbackground=HOVER_BG,
            selectforeground=ACCENT_COLOR,
            highlightthickness=0,
            font=("Helvetica", 12),
            height=min(len(suggestions), 6),
            activestyle="none",
            relief="flat",
            exportselection=False,
        )

        for item in suggestions:
            self.suggestion_box.insert(tk.END, item)

        self.suggestion_box.pack(fill="both", expand=True)
        self.suggestion_box.select_set(0)

        self.suggestion_box.bind("<ButtonRelease-1>", self.valitse_ehdotus)
        self.suggestion_box.bind("<Return>", self.valitse_ehdotus)
        self.suggestion_box.bind("<Escape>", lambda e: self.destroy_suggestions())

        self.suggestion_popup.geometry(f"{width}x{height}+{x}+{y}")
        self.suggestion_popup.deiconify()
        self.suggestion_popup.lift()

    def valitse_ehdotus(self, event=None):
        if not self.suggestion_box:
            return "break"

        selection = self.suggestion_box.curselection()

        if not selection:
            return "break"

        value = self.suggestion_box.get(selection[0])

        self.search_entry.delete(0, tk.END)
        self.search_entry.insert(0, value)
        self.search_entry.icursor(tk.END)
        self.search_entry.focus_set()

        self.destroy_suggestions()
        return "break"

    def kasittele_nappain(self, event):
        if event.keysym in ("Tab", "Right", "Left", "Up", "Down", "Escape", "Return", "KP_Enter"):
            return

        if self.placeholder_active:
            return

        if self.ac_timer:
            self.root.after_cancel(self.ac_timer)
            self.ac_timer = None

        text = self.search_entry.get().strip()

        if len(text) >= 2:
            self.ac_timer = self.root.after(120, self.nayta_autocomplete, text)
        else:
            self.destroy_suggestions()

    def hyvaksy_tab(self, event):
        if self.suggestion_box:
            return self.valitse_ehdotus()
        return "break"

    def hyvaksy_oikea(self, event):
        if self.suggestion_box:
            return self.valitse_ehdotus()
        return None

    def tyhjenna_placeholder(self, event=None):
        if self.placeholder_active:
            self.search_entry.delete(0, tk.END)
            self.search_entry.config(fg=TEXT_COLOR)
            self.placeholder_active = False

    def palauta_placeholder(self, event=None):
        if not self.search_entry.get().strip():
            self.search_entry.config(fg=MUTED_TEXT)
            self.search_entry.insert(0, PLACEHOLDER_TXT)
            self.placeholder_active = True
            self.destroy_suggestions()

    # ============================================================
    # API
    # ============================================================

    def paivita_api_kentan_tila(self, event=None):
        model_name = self.ai_model_var.get()
        settings = AI_MODELS[model_name]

        if settings.get("mock"):
            self.api_entry.config(state="normal", fg=TEXT_COLOR)
            self.api_entry.delete(0, tk.END)
            self.api_entry.insert(0, DEMO_API_KEY)
            self.api_status.config(
                text="Simuloitu avain – ei oikea, ei AI-API-kutsua",
                fg=SUCCESS_COLOR,
            )
            return

        if settings["needs_key"]:
            env_key = os.getenv(settings["key_env"] or "")
            self.api_entry.config(state="normal")
            self.api_entry.config(fg=TEXT_COLOR)
            self.api_entry.delete(0, tk.END)

            if env_key:
                self.api_entry.insert(0, env_key)
                self.api_status.config(
                    text=f"API-avain: ladattu muuttujasta {settings['key_env']}",
                    fg=SUCCESS_COLOR,
                )
            else:
                self.api_entry.insert(0, "")
                self.api_status.config(
                    text=f"API-avain tarvitaan: {settings['key_env']}",
                    fg=WARNING_COLOR,
                )
        else:
            self.api_entry.delete(0, tk.END)
            self.api_entry.config(state="disabled")
            self.api_status.config(
                text="Paikallinen malli ei tarvitse API-avainta",
                fg=MUTED_TEXT,
            )

    def hae_api_avain(self, settings) -> Optional[str]:
        ui_key = self.api_key_var.get().strip()

        if ui_key:
            return ui_key

        env_name = settings.get("key_env")

        if env_name:
            return os.getenv(env_name)

        return None

    # ============================================================
    # PÄÄKÄYTTÖLIITTYMÄ
    # ============================================================

    def rakenna_main_ui(self):
        top_shell = RoundedPanel(
            self.main_frame,
            radius=30,
            bg_color=GLASS_SOFT,
            border_color="#D8E4F0",
            parent_bg=BG_COLOR,
            padding=14,
            shadow=True,
            gloss=True,
            height=126,
        )
        top_shell.pack(side="top", fill="x", padx=18, pady=(10, 8))
        top_shell.pack_propagate(False)

        top = top_shell.inner

        first_row = tk.Frame(top, bg=GLASS_SOFT)
        first_row.pack(fill="x")

        tk.Label(
            first_row,
            text="🤖 AI-Agentti:",
            bg=GLASS_SOFT,
            fg=ACCENT_COLOR,
            font=("Helvetica", 14, "bold"),
        ).pack(side="left")

        self.ai_combo = ttk.Combobox(
            first_row,
            textvariable=self.ai_model_var,
            values=list(AI_MODELS.keys()),
            state="readonly",
            width=13,
            font=("Helvetica", 12),
        )
        self.ai_combo.pack(side="left", padx=(10, 10))
        self.ai_combo.bind("<<ComboboxSelected>>", self.paivita_api_kentan_tila)

        tk.Label(
            first_row,
            text="API-avain:",
            bg=GLASS_SOFT,
            fg=TEXT_COLOR,
            font=("Helvetica", 11, "bold"),
        ).pack(side="left", padx=(0, 6))

        self.api_entry = tk.Entry(
            first_row,
            textvariable=self.api_key_var,
            bg=FIELD_BG,
            fg=TEXT_COLOR,
            insertbackground=TEXT_COLOR,
            show="•",
            width=34,
            font=("Helvetica", 11),
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=FIELD_BORDER,
            highlightcolor=ACCENT_COLOR,
            relief="flat",
        )
        self.api_entry.pack(side="left", padx=(0, 8), ipady=4)

        self.api_status = tk.Label(
            first_row,
            text="",
            bg=GLASS_SOFT,
            fg=MUTED_TEXT,
            font=("Helvetica", 10),
        )
        self.api_status.pack(side="left", padx=(0, 10))

        second_row = tk.Frame(top, bg=GLASS_SOFT)
        second_row.pack(fill="x", pady=(9, 0))

        search_card = RoundedPanel(
            second_row,
            radius=23,
            bg_color=FIELD_BG,
            border_color=FIELD_BORDER,
            parent_bg=GLASS_SOFT,
            padding=10,
            shadow=False,
            gloss=False,
            height=50,
        )
        search_card.pack(side="left", fill="x", expand=True, padx=(0, 12))
        search_card.pack_propagate(False)

        search_wrapper = search_card.inner

        self.search_entry = tk.Entry(
            search_wrapper,
            bg=FIELD_BG,
            fg=MUTED_TEXT,
            insertbackground=TEXT_COLOR,
            font=("Helvetica", 13),
            borderwidth=0,
            highlightthickness=0,
            relief="flat",
        )
        self.search_entry.pack(fill="both", expand=True, padx=6, pady=0)
        self.search_entry.insert(0, PLACEHOLDER_TXT)

        self.search_entry.bind("<FocusIn>", self.tyhjenna_placeholder)
        self.search_entry.bind("<FocusOut>", self.palauta_placeholder)
        self.search_entry.bind("<KeyRelease>", self.kasittele_nappain)
        self.search_entry.bind("<Return>", lambda e: self.kaynnista_ai_haku())
        self.search_entry.bind("<KP_Enter>", lambda e: self.kaynnista_ai_haku())
        self.search_entry.bind("<Tab>", self.hyvaksy_tab)
        self.search_entry.bind("<Right>", self.hyvaksy_oikea)
        self.search_entry.bind("<Escape>", lambda e: self.destroy_suggestions())

        search_btn = RoundedButton(
            second_row,
            text="Etsi ratkaisu",
            command=self.kaynnista_ai_haku,
            width=148,
            height=44,
            radius=22,
            parent_bg=GLASS_SOFT,
            font=("Helvetica", 13, "bold"),
        )
        search_btn.pack(side="left")

        body = tk.Frame(self.main_frame, bg=BG_COLOR)
        body.pack(fill="both", expand=True)

        sidebar_shell = RoundedPanel(
            body,
            radius=34,
            bg_color=SIDEBAR_COLOR,
            border_color="#D8E4F0",
            parent_bg=BG_COLOR,
            padding=14,
            shadow=True,
            gloss=True,
            width=265,
        )
        sidebar_shell.pack(side="left", fill="y", padx=(18, 8), pady=(8, 18))
        sidebar_shell.pack_propagate(False)

        sidebar = sidebar_shell.inner

        tk.Label(
            sidebar,
            text="VALIKKO",
            bg=SIDEBAR_COLOR,
            fg=MUTED_TEXT,
            font=("Helvetica", 10, "bold"),
        ).pack(pady=(10, 12))

        for ohjelma in self.ohjelmat_data:
            btn = RoundedSidebarButton(
                sidebar,
                text=ohjelma,
                command=lambda o=ohjelma: self.valitse_ohjelma(o),
                image=self.logos.get(ohjelma),
                fallback_emoji=EMOJI_FALLBACK.get(ohjelma, "•"),
                width=225,
                height=44,
                radius=22,
                parent_bg=SIDEBAR_COLOR,
            )

            btn.pack(fill="x", padx=2, pady=2)
            self.sidebar_buttons[ohjelma] = btn

        content = tk.Frame(body, bg=BG_COLOR, padx=24, pady=18)
        content.pack(side="right", fill="both", expand=True)

        header = tk.Frame(content, bg=BG_COLOR)
        header.pack(fill="x", pady=(0, 14))

        self.title_label = tk.Label(
            header,
            text="",
            bg=BG_COLOR,
            fg=TITLE_COLOR,
            font=("Helvetica", 27, "bold"),
            anchor="w",
        )
        self.title_label.pack(side="left")

        update_btn = RoundedButton(
            header,
            text="📡 Päivitä virallisesta lähteestä",
            command=self.paivita_virallisilta,
            width=260,
            height=40,
            radius=21,
            parent_bg=BG_COLOR,
            font=("Helvetica", 11, "bold"),
        )
        update_btn.pack(side="right")

        text_shell = RoundedPanel(
            content,
            radius=34,
            bg_color=GLASS_BG,
            border_color=GLASS_BORDER,
            parent_bg=BG_COLOR,
            padding=20,
            shadow=True,
            gloss=True,
        )
        text_shell.pack(fill="both", expand=True)

        text_frame = tk.Frame(
            text_shell.inner,
            bg=GLASS_BG,
            bd=0,
            highlightthickness=0,
        )
        text_frame.pack(fill="both", expand=True, padx=4, pady=8)

        scrollbar = ttk.Scrollbar(text_frame, orient="vertical", style="Vertical.TScrollbar")
        scrollbar.pack(side="right", fill="y")

        self.text_widget = tk.Text(
            text_frame,
            bg=GLASS_BG,
            fg=TEXT_COLOR,
            font=("Helvetica", 16),
            wrap="word",
            borderwidth=0,
            highlightthickness=0,
            yscrollcommand=scrollbar.set,
            padx=18,
            pady=18,
            relief="flat",
        )
        self.text_widget.pack(fill="both", expand=True)
        scrollbar.config(command=self.text_widget.yview)

    def valitse_ohjelma(self, ohjelma: str):
        self.nykyinen_ohjelma = ohjelma
        self.title_label.config(text=ohjelma.upper())
        self.nayta_teksti_widgetissa(self.hae_aktiivinen_sisalto(ohjelma))

        for name, btn in self.sidebar_buttons.items():
            btn.set_selected(name == ohjelma)

    def aktiivinen_cache_avain(self, ohjelma: str) -> str:
        return f"{ACTIVE_SHORTCUTS_CACHE_PREFIX}_{ohjelma}"

    def hae_tallennettu_aktiivinen_sisalto(self, ohjelma: str) -> Optional[str]:
        sisalto = cache.hae_pysyva(self.aktiivinen_cache_avain(ohjelma))

        if sisalto and any(teksti in sisalto for teksti in VANHAT_VIRHETEKSTIT):
            return None

        return sisalto

    def tallenna_aktiivinen_sisalto(self, ohjelma: str, sisalto: str):
        if sisalto and sisalto.strip() and not any(teksti in sisalto for teksti in VANHAT_VIRHETEKSTIT):
            cache.aseta(self.aktiivinen_cache_avain(ohjelma), sisalto)

    def hae_aktiivinen_sisalto(self, ohjelma: str) -> str:
        tallennettu = self.hae_tallennettu_aktiivinen_sisalto(ohjelma)

        if tallennettu:
            return tallennettu

        viimeisin_virallinen = cache.hae(f"shortcuts_v3_8_{ohjelma}")

        if viimeisin_virallinen:
            self.tallenna_aktiivinen_sisalto(ohjelma, viimeisin_virallinen)
            return viimeisin_virallinen

        return self.ohjelmat_data.get(ohjelma, {}).get("sisalto", "")

    def rakenna_kaytossa_oleva_lahdetulos(self, ohjelma: str, url: str) -> str:
        tallennettu = self.hae_tallennettu_aktiivinen_sisalto(ohjelma)
        sisalto = (tallennettu or self.ohjelmat_data.get(ohjelma, {}).get("sisalto", "")).strip()

        if not sisalto:
            sisalto = "Tallennettuja pikanäppäimiä ei löytynyt tästä tiedostosta."

        lahde_selite = (
            "Käytössä on viimeksi onnistuneesti tallennettu aktiivinen versio."
            if tallennettu
            else "Käytössä on sovelluksen mukana tuleva varma pikanäppäinlista."
        )

        return (
            f"📌 {ohjelma.upper()} – KÄYTÖSSÄ OLEVAT PIKANÄPPÄIMET\n"
            f"🔗 Virallinen lähde:\n{url}\n"
            f"📅 Näytetty: {datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n"
            f"{lahde_selite} Kun viralliselta sivulta saadaan uusi versio, "
            "sovellus tallentaa sen automaattisesti aktiiviseksi versioksi.\n\n"
            + "─" * 60
            + "\n\n"
            + sisalto
        )

    def paivita_virallisilta(self):
        ohjelma = self.nykyinen_ohjelma
        url = OFFICIAL_URLS.get(ohjelma, "")

        self.title_label.config(text="HAETAAN...")
        self.nayta_teksti_widgetissa(
            f"⏳ Haetaan {ohjelma}-pikanäppäimiä viralliselta sivulta...\n\n{url}"
        )

        def fetch():
            result = hae_viralliset_pikanapit(ohjelma)
            title = f"{ohjelma.upper()} – VIRALLINEN"

            if not result:
                result = self.rakenna_kaytossa_oleva_lahdetulos(ohjelma, url)
                title = f"{ohjelma.upper()} – KÄYTÖSSÄ"
            else:
                self.tallenna_aktiivinen_sisalto(ohjelma, result)

            self.root.after(0, self.nayta_teksti, title, result)

        threading.Thread(target=fetch, daemon=True).start()

    # ============================================================
    # AI-HAKU
    # ============================================================

    def tunnista_ohjelma_kysymyksesta(self, kysymys: str) -> str:
        """Palauttaa kysymykseen liittyvän ohjelman deterministisesti.

        1) Jos kysymys mainitsee ohjelman nimellä tai aliaksella, käytetään sitä.
        2) Muuten käytetään sivupalkista valittua ohjelmaa.
        3) Viimeisenä varmistuksena palataan Mac Perusteet -osioon.
        """
        q = kysymys.lower()

        # Pidemmät aliakset ensin, jotta esimerkiksi "final cut pro" voittaa lyhyemmät osumat.
        alias_osumat = []
        for ohjelma, aliakset in OHJELMA_ALIAKSET.items():
            for alias in aliakset:
                pattern = r"(?<!\w)" + re.escape(alias.lower()) + r"(?!\w)"
                if re.search(pattern, q):
                    alias_osumat.append((len(alias), ohjelma))

        if alias_osumat:
            alias_osumat.sort(reverse=True)
            return alias_osumat[0][1]

        if self.nykyinen_ohjelma in self.ohjelmat_data:
            return self.nykyinen_ohjelma

        return "Mac Perusteet"

    def rakenna_ohjelma_konteksti(self, ohjelma: str) -> str:
        data = self.ohjelmat_data.get(ohjelma, {})
        sisalto = data.get("sisalto", "").strip()
        ai_ukk = data.get("ai_ukk", "").strip()
        url = OFFICIAL_URLS.get(ohjelma, "Ei virallista lähdelinkkiä ohjelmalle.")

        return (
            f"OHJELMA: {ohjelma}\n"
            f"VIRALLINEN LÄHDE: {url}\n\n"
            "OHJELMAN TALLENNETUT TIEDOT JA PIKANÄPPÄIMET:\n"
            f"{sisalto}\n\n"
            "OHJELMAN PIILOTETTU HAKU- JA AI-AINEISTO:\n"
            f"{ai_ukk}"
        )


    def normalisoi_hakuteksti(self, teksti: str) -> str:
        """Normalisoi haun: pienet kirjaimet, ääkkösten poisto ja välilyöntien siivous."""
        teksti = teksti.lower().strip()
        teksti = unicodedata.normalize("NFKD", teksti)
        teksti = "".join(ch for ch in teksti if not unicodedata.combining(ch))
        return re.sub(r"\s+", " ", teksti)

    def hae_osuvat_rivit(self, ohjelma: str, kysymys: str):
        """Palauttaa vain valitun ohjelman tallennetuista tiedoista löytyvät osumat.

        Tämä on tarkoituksella deterministinen haku, ei tekoälyvastaus.
        Lyhyetkin hakusanat kuten 'raj' löytävät rivin 'C = Rajaus', mutta
        hakua ei laajenneta toisiin ohjelmiin eikä puuttuvia toimintoja keksitä.
        """
        data = self.ohjelmat_data.get(ohjelma, {})
        sisalto = data.get("sisalto", "")
        ai_ukk = data.get("ai_ukk", "")
        q = self.normalisoi_hakuteksti(kysymys)

        # Haku saa käyttää sekä näkyviä pikanäppäimiä että piilotettua UKK-aineistoa.
        # Normaali ohjelmanäkymä näyttää silti vain sisalto-kentän.
        rivit = [r.strip("• ").strip() for r in (sisalto + "\n" + ai_ukk).splitlines() if r.strip().startswith("•")]

        termiryhmat = [
            ["poista tausta", "taustan poisto", "tausta pois", "remove background", "auto cutout", "cutout"],
            ["taustahaly", "taustamelu", "melu", "haly", "voice isolation", "vocal isolation", "aanen erott"],
            ["sumenn", "blur", "sume", "bokeh"],
            ["raja", "raj", "rajaus", "rajaa", "crop"],
            ["tekstitys", "caption", "subtitles", "auto captions", "teksti"],
            ["leikkaa", "split", "trim", "klippi"],
            ["siirtyma", "siirtymä", "pehmea", "pehmeä", "cross dissolve", "dissolve", "transition"],
            ["vie", "export", "tallenna"],
            ["monista", "duplicate", "kopioi", "taso"],
            ["valinta", "select", "lasso", "taikasauva", "pikavalinta"],
        ]

        aktiiviset_termit = []
        for ryhma in termiryhmat:
            ryhma_norm = [self.normalisoi_hakuteksti(t) for t in ryhma]
            if any(t in q for t in ryhma_norm):
                aktiiviset_termit.extend(ryhma_norm)

        # Yksittäiset käyttäjän sanat mukaan jo 3 merkistä, jotta esim. 'raj' löytää Rajauksen.
        sanat = [w for w in re.findall(r"[a-z0-9]+", q) if len(w) >= 3]
        aktiiviset_termit.extend(sanat)

        def rivi_osuu(rivi: str) -> bool:
            nr = self.normalisoi_hakuteksti(rivi)
            rivi_sanat = re.findall(r"[a-z0-9]+", nr)
            for termi in aktiiviset_termit:
                if not termi:
                    continue
                if termi in nr:
                    return True
                # Prefix-osuma: 'raj' -> 'rajaus', 'mon' -> 'monista'.
                if len(termi) >= 3 and any(sana.startswith(termi) for sana in rivi_sanat):
                    return True
            return False

        osumat = [rivi for rivi in rivit if rivi_osuu(rivi)]

        # Erityistapaukset: arkikielinen kysymys sidotaan vain valitun ohjelman omiin riveihin.
        if any(t in q for t in ["poista tausta", "taustan poisto", "tausta pois", "remove background"]):
            if ohjelma == "CapCut":
                osumat = [r for r in rivit if "auto cutout" in self.normalisoi_hakuteksti(r)]
            elif ohjelma == "Photoshop":
                # Ei väitetä Generative Filliä automaattisesti 'Poista tausta' -toiminnoksi.
                osumat = [
                    r for r in rivit
                    if any(x in self.normalisoi_hakuteksti(r) for x in ["remove background", "poista tausta", "taustan poisto"])
                ]

        if any(t in q for t in ["taustahaly", "taustamelu", "haly", "melu"]):
            osumat = [
                r for r in rivit
                if any(x in self.normalisoi_hakuteksti(r) for x in ["voice isolation", "vocal isolation", "taustahaly", "taustamelu"])
            ]

        if any(t in q for t in ["sumenn", "blur", "sume"]):
            osumat = [
                r for r in rivit
                if any(x in self.normalisoi_hakuteksti(r) for x in ["blur", "sumenn", "sume"])
            ]


        if ohjelma == "Photoshop" and any(t in q for t in ["sivellin", "sivellinta", "siveltimen", "brush", "pienenn", "suuren", "isonn", "koko"]):
            brush_terms = ["sivellin", "sivellinta", "siveltimen", "brush", "pienenn", "suuren", "isonn", "["]
            osumat = [
                r for r in rivit
                if any(x in self.normalisoi_hakuteksti(r) for x in brush_terms) or "]" in r
            ] or osumat

        if any(t in q for t in ["siirtyma", "siirtymä", "pehmea", "pehmeä", "cross dissolve", "dissolve", "transition"]):
            osumat = [
                r for r in rivit
                if any(x in self.normalisoi_hakuteksti(r) for x in ["siirtyma", "pehmea", "cross dissolve", "dissolve", "transition"])
            ]

        # Poista duplikaatit säilyttäen järjestys.
        uniikit = []
        for o in osumat:
            if o not in uniikit:
                uniikit.append(o)
        return uniikit

    def rakenna_deterministinen_vastaus(self, ohjelma: str, kysymys: str) -> str:
        """Lähdekurillinen paikallinen vastaus. Ei käytä kielimallia eikä keksi puuttuvia tietoja."""
        osumat = self.hae_osuvat_rivit(ohjelma, kysymys)
        q = self.normalisoi_hakuteksti(kysymys)
        url = OFFICIAL_URLS.get(ohjelma, "")

        if osumat:
            teksti = f"Ohjelma: {ohjelma}\n\n"

            if ohjelma == "Photoshop" and any(t in q for t in ["poista tausta", "taustan poisto", "tausta pois", "remove background"]):
                teksti += (
                    "En löydä tämän ohjelman tallennetuista tiedoista erillistä 'Poista tausta' -toimintoa.\n\n"
                    "Tallennetuista Photoshop-tiedoista löytyy kuitenkin tämä asiaan liittyvä rivi:\n"
                )
            else:
                teksti += "Löysin tämän valitun ohjelman tallennetuista tiedoista:\n"

            for rivi in osumat:
                teksti += f"• {rivi}\n"

            teksti += "\nEn lisää tähän valikkopolkuja tai pikanäppäimiä, elleivät ne näy tallennetuissa tiedoissa."
            if url:
                teksti += f"\n\nVirallinen lähde ohjelmalle:\n{url}"
            return teksti

        return (
            f"Ohjelma: {ohjelma}\n\n"
            "En löydä tätä toimintoa tämän ohjelman tallennetuista tiedoista.\n\n"
            "Siksi en väitä, että toiminto, valikkopolku tai pikanäppäin olisi olemassa tässä ohjelmassa. "
            "Paina tarvittaessa 'Päivitä virallisesta lähteestä', jotta ohjelman oma dokumentaatio haetaan uudelleen."
            + (f"\n\nVirallinen lähde ohjelmalle:\n{url}" if url else "")
        )

    def kaynnista_ai_haku(self):
        if self.placeholder_active:
            return

        kysymys = self.search_entry.get().strip()

        if not kysymys or kysymys == PLACEHOLDER_TXT:
            return

        if len(kysymys) > 500:
            messagebox.showwarning("Liian pitkä syöte", "Hakukysymys saa olla enintään 500 merkkiä.")
            return

        self.destroy_suggestions()

        valittu = self.ai_model_var.get()
        settings = AI_MODELS[valittu]
        api_avain = self.hae_api_avain(settings)

        if settings.get("mock") and not demo_api_avain_kelvollinen(api_avain):
            messagebox.showwarning(
                "Virheellinen demoavain",
                "GitHub-demo hyväksyy vain mukana tulevan valesala-avaimen. "
                "Valitse AI-malliksi uudelleen 'Demo (simuloitu)', jolloin avain palautuu.",
            )
            return

        if settings["needs_key"] and not api_avain:
            messagebox.showwarning(
                "API-avain puuttuu",
                f"{valittu} tarvitsee API-avaimen.\n\n"
                f"Liitä avain yläpalkin API-avain-kenttään tai aseta ympäristömuuttuja:\n"
                f"{settings['key_env']}"
            )
            return

        ohjelma = self.tunnista_ohjelma_kysymyksesta(kysymys)
        ohjelma_konteksti = self.rakenna_ohjelma_konteksti(ohjelma)

        paikallinen_vastaus = self.rakenna_deterministinen_vastaus(ohjelma, kysymys)

        # Paikallinen tila EI kutsu kielimallia ollenkaan.
        # Se kirjoittaa vastauksen heti tekstialueelle valitun ohjelman omista riveistä.
        # Tämä estää tyhjät vastaukset, pitkän "miettimisen" ja hallusinaatiot.
        if valittu == "Paikallinen":
            self.title_label.config(text=f"💡 RATKAISU – PAIKALLINEN TIETOKANTA – {ohjelma.upper()}")
            self.nayta_teksti_widgetissa(paikallinen_vastaus)
            self.text_widget.see("1.0")
            self.root.update_idletasks()
            return

        if settings.get("mock"):
            demo_vastaus = (
                "🧪 GITHUB-DEMO – SIMULOITU API-VASTAUS\n\n"
                f"Simuloitu avain hyväksyttiin: {peita_api_avain(api_avain)}\n"
                "AI-API-pyyntöä ei tehty eikä mitään avainta lähetetty sovelluksen ulkopuolelle.\n\n"
                + paikallinen_vastaus
            )
            self.title_label.config(text=f"💡 RATKAISU – SIMULOITU AI – {ohjelma.upper()}")
            self.nayta_teksti_widgetissa(demo_vastaus)
            self.text_widget.see("1.0")
            self.root.update_idletasks()
            return

        self.title_label.config(text=f"{valittu.upper()} AI RATKAISEE – {ohjelma.upper()}")
        self.nayta_teksti_widgetissa(
            f"⏳ Lähetetään kysymys mallille: {valittu}\n"
            f"Malli: {settings['model']}\n"
            f"Ohjelma: {ohjelma}\n\n"
            f"Kysymys: {kysymys}"
        )

        system_prompt = (
            "Olet ohjelmakohtainen Mac-pikanäppäin- ja luovan työn assistentti. "
            "Vastaa aina suomeksi. Jos käytössä on Paikallinen malli, toimi silti täsmälleen näiden sääntöjen mukaan. "
            "Sinun tärkein sääntösi on lähdekuri: älä keksi toimintoja, "
            "pikanäppäimiä, valikkopolkuja tai ohjelman ominaisuuksia, jos niitä ei ole annetussa "
            "ohjelmakohtaisessa kontekstissa. Käsittele kysymys vain annetun OHJELMA-kentän "
            "näkökulmasta. Älä vaihda ohjelmaa toiseen ohjelmaan. Jos käyttäjän pyytämää toimintoa "
            "ei löydy kontekstista, sano selvästi: 'En löydä tätä toimintoa tämän ohjelman "
            "tallennetuista tiedoista.' Voit sen jälkeen antaa varovaisen yleisohjeen vain, jos "
            "merkitset sen näin: 'Yleinen, ei vahvistettu ohjelmakohtainen ohje'. "
            "Jos annat pikanäppäimiä, käytä Mac-symboleja: ⌘, ⌥, ⇧, ⌃."
        )

        kysymys_ai: str = (
            f"{ohjelma_konteksti}\n\n"
            "KÄYTTÄJÄN KYSYMYS:\n"
            f"{kysymys}\n\n"
            "VASTAUSOHJE:\n"
            "- Vastaa vain yllä olevan ohjelman perusteella.\n"
            "- Jos kysytty toiminto ei näy ohjelman tiedoissa, kerro se suoraan.\n"
            "- Älä hallusinoi taustan sumennusta, taustahälyn poistoa, valikkopolkuja tai "
            "pikanäppäimiä, elleivät ne näy kontekstissa.\n"
        )

        def fetch():
            try:
                if valittu == "Claude":
                    vastaus = self.kysy_claudelta(settings, system_prompt, kysymys_ai)
                else:
                    vastaus = self.kysy_openai_yhteensopivalta(settings, valittu, system_prompt, kysymys_ai)

                if not vastaus or not str(vastaus).strip():
                    vastaus = paikallinen_vastaus

            except Exception as exc:
                vastaus = (
                    f"⚠️ Virhe mallilla {valittu}\n\n"
                    f"{type(exc).__name__}: {exc}\n\n"
                    "Tarkista API-avain, internet-yhteys tai paikallisen mallin käynnissäolo."
                )

            self.root.after(0, self.nayta_teksti, f"💡 RATKAISU – {valittu}", vastaus)

        threading.Thread(target=fetch, daemon=True).start()

    def kysy_openai_yhteensopivalta(self, settings, nimi, system_prompt, kysymys):
        headers = {"Content-Type": "application/json"}

        if settings["needs_key"]:
            key = self.hae_api_avain(settings)

            if not key:
                raise RuntimeError(f"{settings['key_env']} puuttuu.")

            headers["Authorization"] = f"Bearer {key}"

        payload = {
            "model": settings["model"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": kysymys},
            ],
            "temperature": 0.0,
            "max_tokens": 800,
            "stream": False,
        }

        req = urllib.request.Request(
            settings["url"],
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        if nimi == "Paikallinen":
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        else:
            with urllib.request.urlopen(req, timeout=60, context=SSL_CONTEXT) as resp:
                data = json.loads(resp.read().decode("utf-8"))

        return data["choices"][0]["message"]["content"]

    def kysy_claudelta(self, settings, system_prompt, kysymys):
        key = self.hae_api_avain(settings)

        if not key:
            raise RuntimeError("ANTHROPIC_API_KEY puuttuu.")

        payload = {
            "model": settings["model"],
            "max_tokens": 800,
            "temperature": 0.0,
            "system": system_prompt,
            "messages": [{"role": "user", "content": kysymys}],
        }

        headers = {
            "Content-Type": "application/json",
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
        }

        req = urllib.request.Request(
            settings["url"],
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=60, context=SSL_CONTEXT) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        return data["content"][0]["text"]

    def nayta_teksti(self, title: str, text: str):
        self.title_label.config(text=title)
        self.nayta_teksti_widgetissa(text)

    def nayta_teksti_widgetissa(self, text: str):
        if text is None:
            text = "⚠️ Ei vastaustekstiä."
        text = str(text)
        if not text.strip():
            text = "⚠️ Haku ei palauttanut sisältöä. Tämä on virhetilanne, ei ohjelman vastaus."
        self.text_widget.config(state="normal")
        self.text_widget.delete("1.0", tk.END)
        self.text_widget.insert("1.0", text)
        self.text_widget.see("1.0")
        self.text_widget.config(state="disabled")
        self.root.update_idletasks()

    # ============================================================
    # MUISTIPELI
    # ============================================================

    def rakenna_peli_ui(self):
        header = tk.Frame(self.game_frame, bg=BG_COLOR)
        header.pack(fill="x", pady=(18, 4), padx=40)

        tk.Label(
            header,
            text="🎮 Pikanäppäin-muistipeli",
            bg=BG_COLOR,
            fg=TITLE_COLOR,
            font=("Helvetica", 24, "bold"),
        ).pack(side="left")

        controls = tk.Frame(self.game_frame, bg=BG_COLOR)
        controls.pack(fill="x", padx=40, pady=(0, 12))

        control_shell = RoundedPanel(
            controls,
            radius=30,
            bg_color=GLASS_BG,
            border_color=GLASS_BORDER,
            parent_bg=BG_COLOR,
            padding=14,
            shadow=True,
            gloss=True,
            height=78,
        )
        control_shell.pack(fill="x")
        control_shell.pack_propagate(False)

        control_card = control_shell.inner

        tk.Label(
            control_card,
            text="Valitse ohjelma:",
            bg=GLASS_BG,
            fg=TEXT_COLOR,
            font=("Helvetica", 14),
        ).pack(side="left", padx=(12, 8))

        values = list(self.ohjelmat_data.keys())

        self.ohjelma_var = tk.StringVar(value=values[0])
        self.combo = ttk.Combobox(
            control_card,
            textvariable=self.ohjelma_var,
            values=values,
            state="readonly",
            font=("Helvetica", 14),
            width=18,
        )
        self.combo.pack(side="left", padx=(0, 16))
        self.combo.bind("<<ComboboxSelected>>", lambda e: self.alusta_peli())

        new_btn = RoundedButton(
            control_card,
            text="🔄 Uusi peli",
            command=self.alusta_peli,
            width=126,
            height=38,
            radius=20,
            parent_bg=GLASS_BG,
            font=("Helvetica", 12, "bold"),
        )
        new_btn.pack(side="left", padx=15)

        self.score_label = tk.Label(
            control_card,
            text="Siirrot: 0 | Löydetty: 0 / 0",
            bg=GLASS_BG,
            fg=ACCENT_COLOR,
            font=("Helvetica", 15, "bold"),
        )
        self.score_label.pack(side="right", padx=20)

        self.game_board = tk.Frame(self.game_frame, bg=BG_COLOR)
        self.game_board.pack(expand=True, pady=(0, 0))

        self.kortti_widgetit = []
        self.nykyiset_parit = []
        self.eka = None
        self.toka = None
        self.lukko = False
        self.osumat = 0
        self.siirrot = 0

        self.alusta_peli()

    def glass_card_canvas(
        self,
        parent,
        width=150,
        height=102,
        radius=30,
        bg="#FFFFFF",
        border="#D6E0EA",
        parent_bg=BG_COLOR,
    ):
        canvas = tk.Canvas(
            parent,
            width=width,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
        )

        canvas.shadow = rounded_rect(
            canvas,
            7,
            8,
            width - 4,
            height - 2,
            radius=radius,
            fill="#D7E0EA",
            outline="",
        )

        canvas.card_bg = rounded_rect(
            canvas,
            2,
            2,
            width - 8,
            height - 8,
            radius=radius,
            fill=bg,
            outline=border,
            width=1,
        )

        canvas.gloss = rounded_rect(
            canvas,
            11,
            9,
            width - 18,
            38,
            radius=max(13, radius // 2),
            fill="#FFFFFF",
            outline="",
        )

        return canvas

    def alusta_peli(self):
        for w in self.game_board.winfo_children():
            w.destroy()

        selected = self.ohjelma_var.get()
        self.nykyiset_parit = self.ohjelmat_data[selected]["peli_parit"]

        cards = []

        for shortcut, description in self.nykyiset_parit:
            cards.append({"teksti": shortcut, "pari_id": shortcut})
            cards.append({"teksti": description, "pari_id": shortcut})

        random.shuffle(cards)

        self.kortti_widgetit.clear()
        self.eka = None
        self.toka = None
        self.lukko = False
        self.osumat = 0
        self.siirrot = 0
        self.paivita_score()

        cols = 4

        for i, data in enumerate(cards):
            widget = self.luo_kortti(data["teksti"], i)
            widget["pari_id"] = data["pari_id"]
            widget["ratkaistu"] = False
            widget["frame"].grid(row=i // cols, column=i % cols, padx=9, pady=8)
            self.kortti_widgetit.append(widget)

    def luo_kortti(self, text: str, idx: int):
        width = 150
        height = 102

        canvas = self.glass_card_canvas(
            self.game_board,
            width=width,
            height=height,
            radius=30,
            bg=CARD_HIDDEN,
            border=GLASS_BORDER,
            parent_bg=BG_COLOR,
        )

        label_id = canvas.create_text(
            width // 2,
            height // 2,
            text="?",
            fill=QUESTION_COLOR,
            font=("Helvetica", 30, "bold"),
            width=122,
            justify="center",
        )

        canvas.active = False

        def click(event=None, i=idx):
            self.kaanna_kortti(i)

        def hover_in(event=None):
            if not canvas.active:
                canvas.itemconfig(canvas.card_bg, outline=ACCENT_COLOR, fill="#F7FBFF")
                canvas.itemconfig(canvas.gloss, fill="#FFFFFF")

        def hover_out(event=None):
            if not canvas.active:
                canvas.itemconfig(canvas.card_bg, outline=GLASS_BORDER, fill=CARD_HIDDEN)
                canvas.itemconfig(canvas.gloss, fill="#FFFFFF")

        canvas.bind("<Button-1>", click)
        canvas.bind("<Enter>", hover_in)
        canvas.bind("<Leave>", hover_out)

        return {
            "frame": canvas,
            "label": label_id,
            "teksti": text,
        }

    def paivita_score(self):
        self.score_label.config(
            text=f"Siirrot: {self.siirrot} | Löydetty: {self.osumat} / {len(self.nykyiset_parit)}"
        )

    def kaanna_kortti(self, idx: int):
        card = self.kortti_widgetit[idx]

        if self.lukko or card["ratkaistu"] or self.eka == idx:
            return

        canvas = card["frame"]

        canvas.itemconfig(
            card["label"],
            text=card["teksti"],
            fill=TITLE_COLOR,
            font=("Helvetica", 14, "bold"),
        )

        canvas.itemconfig(canvas.card_bg, fill=CARD_VISIBLE, outline=ACCENT_COLOR)
        canvas.itemconfig(canvas.gloss, fill="#F7FBFF")
        canvas.active = True

        if self.eka is None:
            self.eka = idx
        else:
            self.toka = idx
            self.lukko = True
            self.siirrot += 1
            self.paivita_score()
            self.root.after(900, self.tarkista_pari)

    def tarkista_pari(self):
        card1 = self.kortti_widgetit[self.eka]
        card2 = self.kortti_widgetit[self.toka]

        if card1["pari_id"] == card2["pari_id"]:
            for card in (card1, card2):
                canvas = card["frame"]
                card["ratkaistu"] = True

                canvas.itemconfig(canvas.card_bg, fill=CARD_MATCHED, outline=SUCCESS_COLOR)
                canvas.itemconfig(canvas.gloss, fill="#F5FFF8")
                canvas.itemconfig(card["label"], fill=TITLE_COLOR)
                canvas.active = True

            self.osumat += 1
            self.paivita_score()

            if self.osumat == len(self.nykyiset_parit):
                messagebox.showinfo("Voitto! 🎉", f"Ratkaisit pelin {self.siirrot} siirrolla.")

        else:
            for card in (card1, card2):
                canvas = card["frame"]

                canvas.itemconfig(
                    card["label"],
                    text="?",
                    fill=QUESTION_COLOR,
                    font=("Helvetica", 30, "bold"),
                )

                canvas.itemconfig(canvas.card_bg, fill=CARD_HIDDEN, outline=GLASS_BORDER)
                canvas.itemconfig(canvas.gloss, fill="#FFFFFF")
                canvas.active = False

        self.eka = None
        self.toka = None
        self.lukko = False


if __name__ == "__main__":
    root = tk.Tk()

    try:
        root.tk.call("tk", "scaling", 1.15)
    except Exception:
        pass

    app = ShortcutApp(root)
    root.mainloop()
