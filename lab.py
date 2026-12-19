"""Lecture des essais locaux et annotation explicite. Aucun appel API depuis ce module."""

import json
import pandas as pd
import streamlit as st
from audit import D, frozen_cases
from eval import ANNOTATIONS, key, load_series, locked, read, schedule, validate, write
from metrics import compute, score_rows, summarize

LABELS = {
    "strict": "Série stricte · 320 essais prévus",
    "pilot": "Pilote · 16 essais indépendants",
    "historical": "Historique · ancien format JSON",
    "continuation": "Reprise exploratoire · format historique",
}
RATES = {
    "accuracy": "Exactitude",
    "recall_at_5": "Recall@5",
    "citation_correct": "Citations",
    "faithful": "Fidélité",
    "abstention": "Abstention",
    "clarification": "Clarification",
    "task_success": "Task Success",
    "pass3": "Pass³",
}


def show_annotation(folder, series, rows, annotations, scored, cases, engine):
    st.subheader("Vérification humaine")
    st.caption(
        "Évaluez chaque réponse en vous appuyant sur les passages et les calculs présentés au modèle. Une case vide reste à évaluer."
    )
    with st.expander("Lire les critères d’annotation"):
        st.markdown((D / "rubric.md").read_text())
    todo = st.checkbox(
        "Afficher uniquement les essais à compléter", value=True, key=f"todo_{series}"
    )
    choices = {key(r): r for r, s in zip(rows, scored) if not todo or s["pending"]}
    if not choices:
        st.success("Toutes les annotations applicables sont remplies.")
        return
    selected = st.selectbox(
        "Essai à examiner",
        list(choices),
        format_func=lambda k: f"{k[0]} · N{k[1]} · essai {k[2]}",
        key=f"choice_{series}_{todo}",
    )
    r = choices[selected]
    c = next(x for x in cases if x["id"] == r["case"])
    level = int(r["level"])
    st.write(r["question"])
    left, right = st.columns(2)
    with left:
        st.markdown("**Réponse obtenue**")
        st.text(r["answer"])
        st.caption(
            "Statut "
            + r["status"]
            + " · Citations "
            + (", ".join(json.loads(r["citations"])) or "aucune")
        )
    with right:
        st.markdown("**Référence figée**")
        st.text(c["expected"])
        st.caption(c["rubric"])
        st.caption(
            "Statut attendu "
            + c["status"]
            + " · Passages "
            + (", ".join(c["passages"]) or "aucun")
        )
    retrieved = json.loads(r["retrieved"])
    with st.expander("Consulter les preuves et les outils"):
        for i in retrieved:
            d = engine.docmap.get(i)
            st.text(f"{i} · {d['text']}" if d else i + " inconnu")
        if not retrieved:
            st.caption("Aucun passage récupéré par recherche.")
        st.json(json.loads(r["trace"]))
        if r.get("attempts"):
            st.json(json.loads(r["attempts"]))
    suggestion = next(
        (x for x in read(folder / "assisted/annotations.csv") if key(x) == selected),
        None,
    )
    if suggestion:
        with st.expander("Comparer avec la préannotation assistée après votre lecture"):
            st.caption("Suggestion IA à vérifier, sans effet sur la grille humaine.")
            st.write(
                {
                    label: suggestion[k]
                    for k, label in [
                        ("correct", "Exactitude"),
                        ("faithful", "Fidélité"),
                        ("citation_correct", "Citations"),
                        ("task_success", "Tâche"),
                        ("comment", "Analyse"),
                    ]
                    if suggestion[k]
                }
            )
    before = next((x for x in annotations if key(x) == selected), None)
    if before is None:
        st.info("La ligne d’annotation sera disponible à la prochaine actualisation.")
        return
    fields = dict(correct="Réponse correcte")
    if level > 0 and c["kind"] in ("multi", "document"):
        fields.update(
            faithful="Réponse fidèle aux preuves",
            citation_correct="Citations correctes et suffisantes",
        )
    if level >= 2 and c["kind"] == "multi":
        fields.update(task_success="Tâche accomplie")
    uid = f"{series}_{selected}"
    with st.form("annotate_" + uid):
        new = before.copy()
        options = {"": "À évaluer", "1": "Oui", "0": "Non"}
        for col, (field, label) in zip(st.columns(len(fields)), fields.items()):
            new[field] = col.selectbox(
                label,
                list(options),
                index=list(options).index(before[field]),
                format_func=options.get,
                key=uid + field,
            )
        new["comment"] = st.text_area(
            "Justification et analyse de l’erreur",
            value=before["comment"],
            key=uid + "comment",
        )
        save = st.form_submit_button("Enregistrer et recalculer", type="primary")
    if save:
        try:
            with locked(folder):
                current = read(folder / "annotations.csv")
                if before not in current or len(current) != len(rows):
                    st.warning(
                        "Les données ont changé. Actualisez la page avant d’enregistrer."
                    )
                    return
                current[current.index(before)] = new
                score_rows(rows, current)
                write(folder / "annotations.csv", current, ANNOTATIONS)
                summarize(folder, rows, current, read(folder / "errors.csv"), series)
        except SystemExit:
            st.warning(
                "Une exécution utilise le dossier. Enregistrez votre annotation après son arrêt."
            )
            return
        except ValueError as exc:
            st.error(str(exc))
            return
        st.rerun()


def recorded_comparison(rows, series):
    st.subheader("Comparer les réponses enregistrées")
    st.caption(
        "Lecture locale sans appel API. N0 et N1 ne disposent que du premier essai."
    )
    options = sorted({r["case"] for r in rows})
    case = st.selectbox("Question du jeu figé", options, key=f"recorded_{series}")
    selected = [r for r in rows if r["case"] == case]
    trials = sorted({int(r["trial"]) for r in selected})
    trial = 1
    if len(trials) > 1:
        trial = st.radio(
            "Essai des agents", trials, horizontal=True, key=f"agent_{series}"
        )
    st.write(selected[0]["question"])
    visible = {
        int(r["level"]): r
        for r in selected
        if int(r["trial"]) == (trial if int(r["level"]) >= 2 else 1)
    }
    for pair in ((0, 1), (2, 3)):
        for col, level in zip(st.columns(2), pair):
            with col.container(border=True):
                r = visible.get(level)
                st.markdown(
                    f"**N{level} · "
                    + ["LLM seul", "RAG", "Agent", "Agent et reclassement"][level]
                    + "**"
                )
                if r is None:
                    st.caption("Essai absent de la série.")
                    continue
                st.text(r["answer"])
                st.caption(
                    f"{r['status']} · {float(r['latency']):.2f} s · {r['tokens']} tokens"
                )
                trace = json.loads(r["trace"])
                st.caption(
                    "Outils · " + (" → ".join(t["tool"] for t in trace) or "aucun")
                )
                st.caption(
                    "Citations · " + (", ".join(json.loads(r["citations"])) or "aucune")
                )
                with st.expander("Détail des recherches et calculs"):
                    st.json({"retrieved": json.loads(r["retrieved"]), "trace": trace})


def results_panel(engine):
    st.subheader("Résultats expérimentaux")
    try:
        cases = frozen_cases()
    except (ValueError, OSError):
        st.error(
            "Le corpus ou les questions ne correspondent pas aux empreintes du gel."
        )
        return
    available = [
        s
        for s in LABELS
        if (D / s / "results.csv").exists()
        or (s == "historical" and (D / "results.csv").exists())
    ]
    if not available:
        st.info("Le jeu de 40 questions est prêt. Aucun essai disponible.")
        return
    series = st.selectbox("Série", available, format_func=LABELS.get)
    st.button("Actualiser les résultats")
    folder = D / series
    try:
        rows = load_series(folder, series, cases)
        plan = list(schedule(cases, series))
        validate(rows, plan, series)
        anns = read(folder / "annotations.csv")
        errors = read(folder / "errors.csv")
        out, scored, paired = compute(rows, anns, errors, series)
    except (ValueError, KeyError, OSError):
        st.error("Vérifiez les fichiers de cette série et le format des annotations.")
        return
    a, b, c, d = st.columns(4)
    a.metric("Cas gelés", len(cases))
    b.metric("Essais", f"{len(rows)} / {len(plan)}")
    c.metric("Entièrement annotés", sum(not x["pending"] for x in scored))
    d.metric("Erreurs techniques", len(errors))
    st.progress(len(rows) / len(plan))
    if series != "strict" or not all(m["complete"] for m in out):
        st.info(
            "Résultats provisoires. Les indicateurs sans observation ou sans annotation restent vides. Les séries sont séparées."
        )
    suggested = read(folder / "assisted/annotations.csv")
    assisted = bool(suggested) and st.toggle(
        "Voir les scores provisoires issus de la préannotation IA"
    )
    if assisted:
        st.warning(
            "Préannotation assistée. Les indicateurs ci-dessous restent à valider. La grille de saisie conserve vos propres décisions."
        )
        out, _, paired = compute(rows, suggested, errors, series)
    frame = pd.DataFrame(out).set_index("level")
    frame.index = [f"N{i}" for i in frame.index]
    summary = frame[
        ["completed", "latency", "tokens", "tokens_total", "cost_estimated_usd"]
    ].rename(
        columns={
            "completed": "Essais",
            "latency": "Latence moyenne (s)",
            "tokens": "Tokens moyens",
            "tokens_total": "Tokens connus",
            "cost_estimated_usd": "Coût estimé (USD)",
        }
    )
    st.dataframe(
        summary,
        width="stretch",
        column_config={
            "Coût estimé (USD)": st.column_config.NumberColumn(format="%.6f")
        },
    )
    st.caption(
        "Les moyennes portent sur les essais enregistrés. Les totaux incluent les échecs techniques chiffrables. Le relevé du compte fait foi."
    )
    if any(m["unpriced_rows"] for m in out):
        st.caption(
            "Une partie de la consommation ne peut pas être tarifée avec les informations disponibles."
        )
    rates = frame[list(RATES)].apply(pd.to_numeric).mul(100).rename(columns=RATES)
    st.dataframe(rates.round(2), width="stretch")
    st.caption(
        "Pourcentages calculés sur les observations disponibles. Pass³ exige trois réussites sur trois pour chaque cas multi-étapes."
    )
    with st.expander("Dénominateurs et comparaison par cas"):
        st.dataframe(
            frame[[k + "_n" for k in RATES]].rename(
                columns={k + "_n": v for k, v in RATES.items()}
            ),
            width="stretch",
        )
        st.dataframe(pd.DataFrame(paired), hide_index=True, width="stretch")
    plot = rates.dropna(axis=1, how="all")
    if not plot.empty:
        st.bar_chart(plot)
    x, y = st.columns(2)
    for col, name in zip((x, y), ("Latence moyenne (s)", "Tokens moyens")):
        col.bar_chart(summary[[name]].dropna())
    st.download_button(
        "Exporter les métriques",
        pd.DataFrame(out).to_csv(index=False).encode("utf-8-sig"),
        "ovyra-" + series + ("-preannotation" if assisted else "") + ".csv",
        "text/csv",
    )
    if rows:
        recorded_comparison(rows, series)
        show_annotation(folder, series, rows, anns, scored, cases, engine)
