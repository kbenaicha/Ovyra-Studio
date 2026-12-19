"""Vérification explicite de la connexion. Un essai facturable, exclu des séries."""

from engine import Engine
from responses import TechnicalError

if __name__ == "__main__":
    try:
        result = Engine(mode="strict").ask(
            "Réponds uniquement par connexion réussie dans le champ answer.", 0
        )
    except TechnicalError as exc:
        raise SystemExit("Vérification interrompue · " + exc.kind) from None
    print("Réponse structurée reçue ·", result["tokens"], "tokens")
