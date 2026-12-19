"""Ovyra Studio · Interface et laboratoire de comparaison."""

import json
from html import unescape

import pandas as pd
import streamlit as st

import ui
from engine import Engine, ROOT
from lab import results_panel
from responses import TechnicalError

st.set_page_config(
    page_title="Ovyra Studio · Nutrition & SOPK", page_icon="🌸", layout="wide"
)
ui.theme()

LABELS = ["LLM seul", "RAG", "Agent IA", "Agent + reranking"]
NUTRI = {
    "sucres": "Sucres",
    "fibres": "Fibres",
    "proteines": "Protéines",
    "sel": "Sel",
    "calories": "Énergie",
    "graisses": "Lipides",
    "glucides": "Glucides",
    "satures": "Acides gras saturés",
}
CATS = {
    "breakfast-cereals": "Céréales",
    "breads": "Pains",
    "pastas": "Pâtes",
    "rices": "Riz",
    "legumes": "Légumineuses",
    "yogurts": "Yaourts",
    "plant-based-beverages": "Boissons végétales",
    "fruits": "Fruits",
    "vegetables": "Légumes",
    "meats": "Viandes",
    "fish": "Poissons",
    "eggs": "Œufs",
    "nuts": "Oléagineux",
    "oils": "Huiles",
    "biscuits": "Biscuits",
    "beverages": "Boissons",
    "meals": "Plats préparés",
}
DATA = ROOT / "data" / "products.json"
if not DATA.exists():
    st.title("Bienvenue sur Ovyra Studio")
    st.info(
        "Le catalogue est absent. Lancez python prepare.py dans le terminal, puis actualisez cette page."
    )
    st.stop()


@st.cache_resource(show_spinner=False)
def get_engine(version):
    return Engine(mode="strict")


e = get_engine(
    (DATA.stat().st_mtime_ns, (ROOT / "data/guidelines.json").stat().st_mtime_ns)
)
if not e.products:
    st.error("Le catalogue est vide.")
    st.stop()
modefile = ROOT / "data" / "mode.txt"
mode = modefile.read_text().strip() if modefile.exists() else "inconnu"


@st.cache_data(show_spinner=False)
def get_frame(version, _products):
    frame = pd.DataFrame(_products)
    for k in NUTRI:
        frame[k] = (
            pd.to_numeric(frame[k], errors="coerce") if k in frame else float("nan")
        )
    for k in [
        "nom",
        "marque",
        "categorie",
        "base",
        "nutriscore",
        "source",
        "ingredients",
    ]:
        if k not in frame:
            frame[k] = ""
    frame["base"] = frame["base"].fillna("100g").replace("", "100g")
    frame["categorie_label"] = frame["categorie"].map(CATS).fillna(frame["categorie"])
    frame["search_text"] = (
        frame["nom"].fillna("").astype(str)
        + " "
        + frame["marque"].fillna("").astype(str)
        + " "
        + frame["id"].astype(str)
    ).str.casefold()
    return frame


frame = get_frame(DATA.stat().st_mtime_ns, e.products)
ids = list(e.byid)
for k, v in {
    "messages": [],
    "favorites": [],
    "meal": {},
    "queued_question": None,
}.items():
    if k not in st.session_state:
        st.session_state[k] = v


def name(i):
    p = e.byid[i]
    return f"{p['nom']} · {p.get('marque') or 'Sans marque'} · {i}"


def unit(p):
    return "100 ml" if p.get("base") == "100ml" else "100 g"


def val(p, k):
    v = p.get(k)
    return (
        "—"
        if v is None or pd.isna(v)
        else f"{v:g} " + ("kcal" if k == "calories" else "g")
    )


def save(i):
    if i not in st.session_state.favorites:
        st.session_state.favorites.append(i)


def queue(q):
    st.session_state.queued_question = q
    st.session_state.nav = "Assistant IA"


def columns_for(f):
    cols = [
        "nom",
        "marque",
        "categorie_label",
        "base",
        "sucres",
        "fibres",
        "proteines",
        "calories",
        "nutriscore",
        "id",
    ]
    return f[cols].rename(
        columns={
            "nom": "Produit",
            "marque": "Marque",
            "categorie_label": "Catégorie",
            "base": "Base",
            "sucres": "Sucres (g)",
            "fibres": "Fibres (g)",
            "proteines": "Protéines (g)",
            "calories": "Énergie (kcal)",
            "nutriscore": "Nutri-Score",
            "id": "Identifiant",
        }
    )


def product_card(p):
    ui.product(
        unescape(str(p["nom"])),
        unescape(str(p.get("marque") or "Sans marque")),
        CATS.get(p["categorie"], p["categorie"]),
        unit(p),
        p.get("nutriscore"),
        [
            (NUTRI[k], val(p, k).replace(".", ","))
            for k in ("sucres", "fibres", "proteines")
        ],
    )
    st.caption("Base déduite de la catégorie. Vérifiez la portion sur l’étiquette.")


def display_result(r, level):
    st.markdown(r["answer"])
    ui.response_stats(r)
    if r.get("status") == "unknown":
        st.info("Information insuffisante : abstention du système.")
    elif r.get("status") == "clarify":
        st.info("Précision demandée.")
    with st.expander("Sources et preuves", expanded=False):
        if not r["citations"]:
            st.caption("Aucune citation retournée.")
        for i in dict.fromkeys(r["citations"]):
            doc = e.docmap.get(i)
            if doc:
                from metrics import evidence_ids

                if i not in evidence_ids(
                    dict(
                        retrieved=json.dumps(r["retrieved"]),
                        trace=json.dumps(r["trace"]),
                    )
                ):
                    st.warning("Source non transmise au modèle · " + i)
                st.write(i, doc["source"])
                st.caption(doc["text"][:600])
            else:
                st.warning("Citation non reconnue : " + str(i))
    with st.expander("Trace technique et documents récupérés"):
        st.write("Architecture : N" + str(level) + " · " + LABELS[level])
        st.json(
            {
                "retrieved": r["retrieved"],
                "trace": r["trace"],
                "status": r.get("status"),
            }
        )


with st.sidebar:
    ui.brand()
    page = st.radio(
        "Navigation",
        list(ui.PAGES),
        key="nav",
        label_visibility="collapsed",
    )
    st.divider()
    level = st.selectbox(
        "Architecture expérimentale",
        [0, 1, 2, 3],
        format_func=lambda x: f"N{x} · {LABELS[x]}",
        index=3,
        help="Le même modèle GPT-6 Luna est utilisé aux quatre niveaux.",
        key="architecture",
    )
    st.caption("GPT-6 Luna")
    ui.sidebar_info(mode, len(frame))
    with st.expander("Données et confidentialité"):
        st.caption(
            "Les favoris et repas restent dans cette session. Les questions IA sont envoyées à l’API du projet. Ne saisissez aucune information médicale personnelle."
        )

if mode != "real":
    st.warning(
        "Catalogue de démonstration ou origine non confirmée. Ne pas utiliser pour des décisions alimentaires réelles."
    )
if page == "Accueil":
    ui.home(
        len(frame),
        frame.categorie.nunique(),
        len(e.docs) - len(frame),
        len(st.session_state.favorites),
    )
    with st.expander(
        "Répartition des produits par catégorie", icon=":material/bar_chart:"
    ):
        st.bar_chart(
            frame.categorie_label.value_counts().rename("Produits"), color="#B65377"
        )
        st.caption(
            "Les filtres décrivent les produits. Ils ne correspondent pas à des seuils médicaux pour le SOPK."
        )

elif page == "Assistant IA":
    ui.page_heading(
        page,
        "Votre assistant nutritionnel",
        "Posez une question sur le SOPK ou sur un produit du catalogue.",
    )
    st.caption(
        "Chaque question est indépendante. Pensez à préciser le produit et la quantité à chaque demande."
    )
    p0 = e.products[0]
    p1 = next(
        (p for p in e.products[1:] if p.get("base", "100g") == p0.get("base", "100g")),
        p0,
    )
    prompts = [
        "Que disent les recommandations de 2023 sur les régimes alimentaires et le SOPK ?",
        f"Compare les sucres de {p0['nom']} ({p0['id']}) et {p1['nom']} ({p1['id']}).",
        "Trouve cinq céréales peu sucrées et riches en fibres selon des critères explicites.",
    ]
    first = not st.session_state.messages
    if first:
        with st.container(key="first_chat"):
            typed = st.chat_input("Posez une question à Ovyra…", key="first_request")
    with st.container(key="suggestions"):
        if st.session_state.messages:
            group = st.expander("Suggestions de questions")
        else:
            st.subheader("Quelques idées de questions", anchor=False)
            group = st.container()
        for i, q in enumerate(prompts):
            group.button(
                (
                    f"Compare les sucres de {p0['nom']} et de {p1['nom']}."
                    if i == 1
                    else q
                ),
                key=f"prompt_{i}",
                on_click=lambda q=q: st.session_state.update(queued_question=q),
                width="stretch",
            )
        if st.session_state.messages:
            st.button(
                "Effacer l’historique",
                icon=":material/delete_outline:",
                on_click=lambda: st.session_state.update(
                    messages=[], queued_question=None
                ),
            )
    ui.notice()
    for msg in st.session_state.messages:
        with st.chat_message("user"):
            st.write(msg["question"])
        with st.chat_message("assistant", avatar="🌸"):
            st.caption("N" + str(msg["level"]) + " · " + LABELS[msg["level"]])
            display_result(msg["result"], msg["level"])
    if not first:
        typed = st.chat_input("Posez une question à Ovyra…", key="next_request")
    queued = st.session_state.pop("queued_question", None)
    question = typed or queued
    if question:
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant", avatar="🌸"):
            try:
                with st.spinner("Recherche et analyse en cours…"):
                    r = e.ask(question, level)
                st.session_state.messages.append(
                    {"question": question, "level": level, "result": r}
                )
                if first:
                    # Le champ de saisie se place ensuite au bas du fil.
                    st.rerun()
                display_result(r, level)
            except TechnicalError as ex:
                st.error("Échec technique · " + ex.kind)
            except Exception as ex:
                st.error(
                    "Requête interrompue. Vérifiez la connexion, la configuration API, le quota et les modèles locaux. Type : "
                    + type(ex).__name__
                )

elif page == "Explorer":
    ui.page_heading(
        page,
        "Explorer les aliments",
        "Recherchez un produit et affinez la sélection selon vos critères.",
    )
    search = st.text_input(
        "Rechercher par nom, marque ou identifiant",
        placeholder="Ex. flocons, yaourt, P…",
    )
    a, b, c = st.columns(3)
    cats = a.multiselect(
        "Catégories",
        sorted(frame.categorie_label.unique()),
        placeholder="Toutes les catégories",
    )
    bases = b.selectbox("Base nutritionnelle", ["Toutes", "100g", "100ml"])
    grades = c.multiselect(
        "Nutri-Score", ["A", "B", "C", "D", "E"], placeholder="Toutes les notes"
    )
    with st.expander("Filtres nutritionnels", expanded=False, icon=":material/tune:"):
        st.caption(
            "Les valeurs absentes sont exclues uniquement lorsqu’un filtre correspondant est actif."
        )
        a, b, c = st.columns(3)
        sugar_on = a.checkbox("Limiter les sucres")
        fiber_on = b.checkbox("Minimum de fibres")
        protein_on = c.checkbox("Minimum de protéines")
        sugar = a.slider("Sucres max (g)", 0.0, 100.0, 15.0, disabled=not sugar_on)
        fiber = b.slider("Fibres min (g)", 0.0, 30.0, 3.0, disabled=not fiber_on)
        protein = c.slider(
            "Protéines min (g)", 0.0, 100.0, 5.0, disabled=not protein_on
        )
    f = frame
    if search:
        f = f[f.search_text.str.contains(search.casefold(), regex=False)]
    if cats:
        f = f[f.categorie_label.isin(cats)]
    if bases != "Toutes":
        f = f[f.base == bases]
    if grades:
        f = f[f.nutriscore.fillna("").astype(str).str.upper().isin(grades)]
    if sugar_on:
        f = f[f.sucres <= sugar]
    if fiber_on:
        f = f[f.fibres >= fiber]
    if protein_on:
        f = f[f.proteines >= protein]
    with st.container(key="catalog_bar"):
        count, a, b, pages = st.columns([1.1, 1.3, 1.2, 1], vertical_alignment="center")
    sort = a.selectbox(
        "Trier par",
        ["nom", "sucres", "fibres", "proteines", "calories", "sel"],
        format_func=lambda k: NUTRI.get(k, "Nom"),
    )
    ascending = b.toggle("Ordre croissant", value=True, key="catalog_order")
    f = f.sort_values([sort, "id"], ascending=[ascending, True], na_position="last")
    count.metric("Résultats", f"{len(f):,}".replace(",", " "))
    if f.empty:
        ui.hint("Aucun produit ne correspond. Essayez des critères plus larges.")
    else:
        maxpages = (len(f) + 19) // 20
        page_number = pages.number_input(
            f"Page sur {maxpages}", 1, maxpages, 1, key="catalog_page_" + str(maxpages)
        )
        subset = f.iloc[(page_number - 1) * 20 : page_number * 20]
        view = columns_for(subset)
        for column in ("Produit", "Marque"):
            view[column] = view[column].map(
                lambda v: unescape(v) if isinstance(v, str) else v
            )
        st.dataframe(
            view,
            hide_index=True,
            width="stretch",
            column_config={
                "Produit": st.column_config.TextColumn(width="medium"),
                "Marque": st.column_config.TextColumn(width="medium"),
            },
        )
        st.download_button(
            "Exporter toute la sélection CSV",
            columns_for(f).to_csv(index=False).encode("utf-8-sig"),
            "ovyra-selection.csv",
            "text/csv",
        )
        i = st.selectbox(
            "Consulter un produit de cette page",
            list(subset.id),
            format_func=name,
            key="explore_product",
        )
        p = e.byid[i]
        with st.container(border=True):
            product_card(p)
            st.write("Ingrédients : " + str(p.get("ingredients") or "Non renseignés"))
            if str(p.get("source", "")).startswith("https://"):
                st.markdown("[Consulter la fiche source](" + p["source"] + ")")
            a, b = st.columns(2)
            saved = i in st.session_state.favorites
            a.button(
                "Dans les favoris" if saved else "Ajouter aux favoris",
                on_click=save,
                args=(i,),
                key="explore_fav",
                disabled=saved,
                icon=":material/favorite:",
                type="primary",
            )
            b.button(
                "Demander une analyse IA",
                on_click=queue,
                args=(
                    f"Explique les informations nutritionnelles de {p['nom']} ({i}) sans inventer de données.",
                ),
            )

elif page == "Comparateur":
    ui.page_heading(
        page,
        "Comparer les produits",
        "Choisissez vos aliments, puis ajustez la portion pour comparer leurs valeurs nutritionnelles.",
    )
    selected = st.multiselect(
        "Sélectionnez jusqu’à trois produits",
        ids,
        format_func=name,
        max_selections=3,
        placeholder="Rechercher un aliment ou une marque",
        default=[i for i in st.session_state.favorites if i in e.byid][:3],
    )
    if selected:
        ps = [e.byid[i] for i in selected]
        for col, p in zip(st.columns(len(ps)), ps):
            with col:
                with st.container(border=True):
                    product_card(p)
                    saved = p["id"] in st.session_state.favorites
                    st.button(
                        "Dans les favoris" if saved else "Ajouter aux favoris",
                        key="cmp_" + p["id"],
                        on_click=save,
                        args=(p["id"],),
                        icon=":material/favorite:",
                        disabled=saved,
                    )
        if len({unit(p) for p in ps}) > 1:
            st.warning(
                "Les bases 100 g et 100 ml sont différentes : pas de graphique comparatif direct."
            )
        else:
            st.caption("Comparaison pour " + unit(ps[0]))
            fields = st.multiselect(
                "Indicateurs",
                [
                    "sucres",
                    "fibres",
                    "proteines",
                    "sel",
                    "graisses",
                    "glucides",
                    "satures",
                ],
                default=["sucres", "fibres", "proteines"],
                placeholder="Choisir les indicateurs",
                format_func=lambda k: NUTRI[k],
            )
            if fields:
                st.bar_chart(
                    pd.DataFrame(
                        {p["id"]: {NUTRI[k]: p.get(k) for k in fields} for p in ps},
                        dtype=float,
                    )
                )
            portion = st.slider(
                "Portion (" + ("ml" if unit(ps[0]) == "100 ml" else "g") + ")",
                1,
                500,
                40,
            )
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Produit": p["nom"],
                            **{
                                NUTRI[k]
                                + (" (kcal)" if k == "calories" else " (g)"): (
                                    round(p[k] * portion / 100, 2)
                                    if p.get(k) is not None
                                    else None
                                )
                                for k in NUTRI
                            },
                        }
                        for p in ps
                    ]
                ),
                hide_index=True,
                width="stretch",
            )
        st.subheader("Alternatives dans la même catégorie")
        reference = st.selectbox("Produit de référence", selected, format_func=name)
        alternatives = e.tool("alternatives", {"id": reference})
        if alternatives:
            st.dataframe(
                columns_for(frame[frame.id.isin([p["id"] for p in alternatives])]),
                hide_index=True,
                width="stretch",
            )
        else:
            st.info(
                "Aucune alternative simultanément moins sucrée et plus riche en fibres trouvée dans le catalogue."
            )
        st.button(
            "Expliquer cette comparaison avec l’IA",
            on_click=queue,
            args=(
                "Compare les valeurs nutritionnelles de "
                + ", ".join(name(i) for i in selected)
                + ".",
            ),
        )
    else:
        ui.empty(
            "Votre sélection est vide",
            "Choisissez un produit dans la liste ou ajoutez vos favoris depuis le catalogue.",
        )

elif page == "Composeur de repas":
    ui.page_heading(
        page,
        "Composer un repas",
        "Ajustez les portions et retrouvez le total des apports. Les valeurs manquantes restent signalées.",
    )
    with st.form("add_meal", clear_on_submit=False):
        i = st.selectbox("Aliment", ids, format_func=name)
        amount = st.number_input(
            "Quantité (g pour un solide, ml pour un liquide)", 1, 2000, 40
        )
        add = st.form_submit_button("Ajouter / modifier", type="primary")
        if add:
            st.session_state.meal[i] = amount
    if st.session_state.meal:
        entries = [
            (e.byid[i], n) for i, n in st.session_state.meal.items() if i in e.byid
        ]
        rows = [
            {
                "Produit": p["nom"],
                "Quantité": n,
                "Unité": "ml" if unit(p) == "100 ml" else "g",
                **{
                    NUTRI[k]: round(p[k] * n / 100, 2) if p.get(k) is not None else None
                    for k in NUTRI
                },
            }
            for p, n in entries
        ]
        if rows:
            table = pd.DataFrame(rows)
            st.dataframe(table, hide_index=True, width="stretch")
            a, b, c, d = st.columns(4)
            for col, k in zip(
                [a, b, c, d], ["calories", "sucres", "fibres", "proteines"]
            ):
                values = table[NUTRI[k]]
                total = values.sum(min_count=len(values))
                col.metric(
                    NUTRI[k],
                    (
                        "Incomplet"
                        if pd.isna(total)
                        else f"{total:.1f} " + ("kcal" if k == "calories" else "g")
                    ),
                )
            st.caption(
                "Un total est affiché uniquement si toutes les portions ont une valeur renseignée pour cet indicateur."
            )
            st.download_button(
                "Exporter mon repas",
                table.to_csv(index=False).encode("utf-8-sig"),
                "ovyra-repas.csv",
                "text/csv",
            )
        remove = st.selectbox(
            "Retirer un aliment",
            list(st.session_state.meal),
            format_func=lambda i: name(i) if i in e.byid else i,
        )
        a, b = st.columns(2)
        a.button("Retirer", on_click=lambda: st.session_state.meal.pop(remove, None))
        b.button("Vider le repas", on_click=lambda: st.session_state.meal.clear())
    else:
        ui.hint("Ajoutez un premier aliment pour afficher les apports du repas.")

elif page == "Favoris":
    ui.page_heading(
        page, "Mes favoris", "Retrouvez les produits enregistrés pendant cette session."
    )
    fav = [i for i in st.session_state.favorites if i in e.byid]
    if not fav:
        ui.empty(
            "Vos favoris vous attendent",
            "Ajoutez des produits au fil de vos recherches pour les retrouver ici.",
        )
    else:
        st.dataframe(
            columns_for(frame[frame.id.isin(fav)]), hide_index=True, width="stretch"
        )
        for i in fav:
            with st.container(border=True):
                a, b = st.columns([4, 1])
                a.write(name(i))
                b.button(
                    "Retirer",
                    key="remove_" + i,
                    on_click=lambda i=i: st.session_state.favorites.remove(i),
                )
        st.download_button(
            "Exporter les favoris",
            columns_for(frame[frame.id.isin(fav)])
            .to_csv(index=False)
            .encode("utf-8-sig"),
            "ovyra-favoris.csv",
            "text/csv",
        )

elif page == "Laboratoire IA":
    ui.page_heading(
        page,
        "Laboratoire IA",
        "Comparez les quatre architectures sur les mêmes questions et examinez les résultats de l’étude.",
    )
    ui.levels(LABELS)
    st.subheader("Comparer une question sur les 4 niveaux")
    st.caption(
        "Test manuel indépendant du benchmark officiel. Cette action effectue plusieurs appels API et peut consommer le quota du professeur."
    )
    with st.form("lab_compare"):
        q = st.text_area("Question commune")
        confirmed = st.checkbox("Je confirme vouloir exécuter les quatre niveaux.")
        run = st.form_submit_button("Comparer les architectures", type="primary")
    if run and q.strip() and confirmed:
        output = []
        for i in range(4):
            try:
                with st.spinner(f"Exécution N{i}…"):
                    output.append((i, e.ask(q, i)))
            except TechnicalError as ex:
                st.error(f"N{i} · {ex.kind}")
                break
            except Exception as ex:
                st.error(f"N{i} : {type(ex).__name__}")
                break
        st.session_state["lab_result"] = (q, output)
    if "lab_result" in st.session_state:
        q, output = st.session_state["lab_result"]
        st.write(q)
        if output:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Niveau": f"N{i}",
                            "Tokens": r["tokens"],
                            "Latence (s)": round(r["latency"], 2),
                            "Passages": len(r["retrieved"]),
                            "Outils": len(r["trace"]),
                        }
                        for i, r in output
                    ]
                ),
                hide_index=True,
                width="stretch",
            )
            for i, r in output:
                with st.expander(f"N{i} · {LABELS[i]}"):
                    display_result(r, i)
    st.divider()
    st.subheader("Qualité et couverture des données")
    complete = frame[list(NUTRI)].notna().mean().mul(100).rename("Complétude (%)")
    st.bar_chart(complete, color="#4D8878")
    st.dataframe(complete.round(1), width="stretch")
    st.bar_chart(
        frame.categorie_label.value_counts().rename("Produits"), color="#B65377"
    )
    results_panel(e)
    with st.expander("Documentation scientifique"):
        for doc in e.docs:
            if doc["id"].startswith("G"):
                st.write(doc["id"], doc["text"])
                st.caption(doc["source"])
            if doc["id"] == "G8":
                st.caption("Repères complémentaires dans le guide · 3.1.4 et 3.1.5.")
    st.markdown(
        "Données : [Open Food Facts](https://world.openfoodfacts.org/data) · [Recommandations internationales SOPK 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10477934/)."
    )

if page != "Assistant IA":
    ui.notice()
