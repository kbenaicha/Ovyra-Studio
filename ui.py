"""Présentation d’Ovyra. Illustrations locales et commandes Streamlit natives."""

from base64 import b64encode
from datetime import date
from html import escape
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).parent / "assets"
PAGES = {
    "Accueil": "home",
    "Assistant IA": "chat",
    "Explorer": "search",
    "Comparateur": "balance",
    "Composeur de repas": "bowl",
    "Favoris": "heart",
    "Laboratoire IA": "lab",
}

# Traits communs au menu et aux repères des différentes pages.
ICONS = {
    "home": '<path d="M3 10 12 3l9 7v9a2 2 0 0 1-2 2h-4v-7H9v7H5a2 2 0 0 1-2-2Z"/>',
    "chat": '<path d="M4.6 16.4A9 8.7 0 1 1 8 19.8L3 21Z"/><path d="M8 11.6h.1m3.9 0h.1m3.9 0h.1" stroke-width="2.8"/>',
    "search": '<circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/>',
    "balance": '<path d="M12 3v18M7 21h10M3 7l18-2M5 7l-4 9h8ZM19 6l-4 9h8Z"/><path d="M1 16q4 5 8 0m6-1q4 5 8 0"/>',
    "bowl": '<path d="M2 12h20c-1 6-5 9-10 9S3 18 2 12ZM4 12Q2 6 8 7q1-6 7-3l1 2M8 12q-1-3 3-4m2 4a4 4 0 0 1 8 0M18 8l4-6"/>',
    "heart": '<path d="M12 21C9 18 2 14 2 8.5 2 3 8 1 12 6c4-5 10-3 10 2.5C22 14 15 18 12 21Z"/>',
    "lab": '<path d="M8 3h8M9 3v7L3 19a1.5 1.5 0 0 0 1.4 2h15.2a1.5 1.5 0 0 0 1.4-2l-6-9V3M7 14h10"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4m8-4v4M3 10h18M8 14h.1m3.9 0h.1m3.9 0h.1M8 17.5h.1m3.9 0h.1"/>',
    "spark": '<path d="M10 3c1.5 7.5 2 8.1 9 10-7 1.6-7.5 2.3-9 10-1.6-7.7-2-8.4-9-10 7-2 7.4-2.5 9-10Zm9-2v6m-3-3h6"/>',
    "arrow": '<path d="M4 12h16m-6-6 6 6-6 6"/>',
    "pulse": '<path d="M3.3 13Q0 7 4.5 4c3-2 6-.6 7.5 2 1.5-2.6 4.5-4 7.5-2Q24 7 20.7 13M6 16l6 5 6-5M1.5 13h6l2-4 3.5 7 2-5 1 2h6.5"/>',
    "apple": '<path d="M12 8C1 3 1 18 8 21l4-1 4 1c7-3 7-18-4-13ZM12 8c0-4 2-6 6-6q0 5-6 6Zm0 0L9 4"/>',
    "grid": '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
    "book": '<path d="M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1Zm0 0v14"/>',
    "shield": '<path d="m12 2 8 3v6q0 7-8 11-8-4-8-11V5Zm-4 9 3 3 5-5"/>',
    "leaf": '<path d="M3 21 15 9M6 18C-2 4 14 6 21 2c1 16-6 18-15 16Z"/>',
}


def data_uri(content, kind="svg+xml"):
    return "data:image/" + kind + ";base64," + b64encode(content).decode("ascii")


def asset(name):
    kind = "webp" if name.endswith(".webp") else "svg+xml"
    return data_uri((ASSETS / name).read_bytes(), kind)


def theme():
    rules = []
    variables = []
    for key, path in ICONS.items():
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
            'stroke="black" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            + path
            + "</svg>"
        )
        variables.append(f'--{key}:url("{data_uri(svg.encode())}")')
    for pos, key in enumerate(PAGES.values(), 1):
        rules.append(f".st-key-nav label:nth-child({pos}){{--icon:var(--{key})}}")
    css = (ASSETS / "theme.css").read_text(encoding="utf-8")
    # Noms partagés par les icônes de navigation et les éléments de contenu.
    variables.extend(
        f'--{name}:url("{asset(name+".svg")}")'
        for name in ("lotus", "explorer", "compare", "meal")
    )
    st.html(
        "<style>:root{" + ";".join(variables) + "}" + "".join(rules) + css + "</style>"
    )


def icon(key):
    return f'<i aria-hidden="true" class="ov-icon" style="--icon:var(--{key})"></i>'


def brand():
    st.html(
        '<div class="ov-brand"><span>Ovyra<small>STUDIO</small></span></div>'
        '<div class="ov-nav-label">Mon espace</div>'
    )


def sidebar_info(mode, count):
    status = "Catalogue réel" if mode == "real" else "Origine à vérifier"
    st.html(
        f'<div class="ov-source"><strong>{icon("leaf")}{status}</strong>'
        f"<span>{count:,} produits</span></div>".replace(",", " ")
    )


def goto(target):
    st.session_state.nav = target


def greeting():
    days = "Lundi Mardi Mercredi Jeudi Vendredi Samedi Dimanche".split()
    months = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
    now = date.today()
    stamp = f"{days[now.weekday()]} {now.day} {months[now.month-1]} {now.year}"
    st.html(
        f'<div class="ov-greeting"><h1>Bonjour <span class="ov-bloom" aria-hidden="true"></span></h1>'
        f'<time datetime="{now.isoformat()}">{icon("calendar")}{stamp}</time></div>'
    )


def home(products, categories, passages, favorites):
    greeting()
    with st.container(key="welcome", gap=None):
        st.html(
            f'<div class="ov-hero-copy"><div class="ov-kicker">{icon("pulse")}Nutrition &amp; SOPK</div>'
            "<h2>Bien manger,<br><em>à votre rythme.</em></h2></div>"
            f'<img class="ov-portrait" src="{asset("ovyra.webp")}" alt="">'
        )
        st.button(
            "Parler à Ovyra",
            key="home_chat",
            type="primary",
            on_click=goto,
            args=("Assistant IA",),
        )
    st.html('<h2 class="ov-heading">Mes outils</h2>')
    tools = [
        (
            "explorer",
            "Explorer les aliments",
            "Parcourez le catalogue selon vos critères.",
            "Explorer",
        ),
        (
            "compare",
            "Comparer",
            "Comparez jusqu’à trois produits par portion.",
            "Comparateur",
        ),
        (
            "meal",
            "Composer un repas",
            "Calculez les apports de votre assiette.",
            "Composeur de repas",
        ),
    ]
    with st.container(key="tools", gap=None):
        for col, (key, title, description, target) in zip(st.columns(3), tools):
            col.button(
                f"**{title}**  \n{description}",
                on_click=goto,
                args=(target,),
                key="tool_" + key,
                width="stretch",
            )
    st.html('<h2 class="ov-heading">En un coup d’œil</h2>')
    numbers = [
        ("apple", products, "Produits"),
        ("grid", categories, "Catégories"),
        ("book", passages, "Fiches scientifiques"),
        ("heart", favorites, "Favoris"),
    ]
    st.html(
        '<div class="ov-numbers">'
        + "".join(
            f"<div>{icon(key)}<span><b>{num:,}</b>{label}</span></div>".replace(
                ",", "\u202f"
            )
            for key, num, label in numbers
        )
        + "</div>"
    )


def page_heading(page, title, summary):
    key = PAGES[page]
    label = {
        "lab": "Étude des modèles",
        "heart": "Ma sélection",
        "bowl": "Mon assiette",
    }.get(key, page)
    st.html(
        f'<div class="ov-banner ov-{key}"><div><div class="ov-kicker">{icon(key)}{escape(label)}</div>'
        f'<h1>{escape(title)}</h1><p>{escape(summary)}</p></div><div class="ov-sketch" aria-hidden="true">'
        + (f'<img src="{asset("ovyra.webp")}" alt="">' if key == "chat" else icon(key))
        + "</div></div>"
    )


def notice():
    st.html(
        f'<div class="ov-notice">{icon("shield")}<span>Prototype universitaire. Information générale, sans diagnostic ni prescription. '
        "Ne saisissez aucune information médicale personnelle.</span></div>"
    )


def empty(title, details):
    with st.container(key="empty"):
        st.html(
            f'<div class="ov-empty">{icon("leaf")}<h3>{escape(title)}</h3><p>{escape(details)}</p></div>'
        )
        st.button(
            "Explorer les aliments",
            key="empty_explore",
            on_click=goto,
            args=("Explorer",),
        )


def levels(labels):
    descriptions = [
        "Sans données ni outils",
        "Recherche de passages",
        "Recherche et calcul",
        "Reclassement des passages",
    ]
    st.html(
        '<div class="ov-levels">'
        + "".join(
            f"<div><small>Niveau {i}</small><strong>{escape(label)}</strong>{description}</div>"
            for i, (label, description) in enumerate(zip(labels, descriptions))
        )
        + "</div>"
    )


def hint(text):
    st.html(f'<div class="ov-hint">{icon("leaf")}{escape(text)}</div>')


def product(title, brand, category, unit, score, nutrients):
    grade = str(score).upper()
    label = (
        grade
        if grade in ("A", "B", "C", "D", "E")
        else ("Non applicable" if grade == "NOT-APPLICABLE" else "Non renseigné")
    )
    st.html(
        f'<div class="ov-product"><div class="ov-kicker">{icon("apple")}{escape(category)}</div>'
        f"<h3>{escape(title)}</h3><div>{escape(brand)} · pour {escape(unit)}</div>"
        '<div class="ov-nutrients">'
        + "".join(
            f"<div><small>{escape(k)}</small><b>{escape(v)}</b></div>"
            for k, v in nutrients
        )
        + f"</div><div>Nutri-Score <strong>{label}</strong></div></div>"
    )


def response_stats(result):
    latency = f"{result['latency']:.2f}".replace(".", ",")
    st.html(
        '<div class="ov-stats">'
        + "".join(
            f"<span>{key} <b>{value}</b></span>"
            for key, value in (
                ("Latence", latency + " s"),
                ("Tokens", int(result["tokens"])),
                ("Passages", len(result["retrieved"])),
                ("Outils", len(result["trace"])),
            )
        )
        + "</div>"
    )
