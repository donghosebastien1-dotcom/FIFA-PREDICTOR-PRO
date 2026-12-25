from flask import Flask, render_template_string, jsonify, request
from math import exp, factorial
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

app = Flask(__name__)

# ==========================================
# MODÈLE DE POISSON
# ==========================================

def poisson(lam, buts):
    return (exp(-lam) * lam**buts) / factorial(buts)


def analyser(moyenne1, moyenne2):
    scores = []

    for buts1 in range(8):
        for buts2 in range(8):
            probabilite = (
                poisson(moyenne1, buts1)
                * poisson(moyenne2, buts2)
            )

            scores.append({
                "score": f"{buts1} - {buts2}",
                "probabilite": probabilite * 100
            })

    scores.sort(
        key=lambda x: x["probabilite"],
        reverse=True
    )

    total = moyenne1 + moyenne2

    return {
        "buts_equipe_1": round(moyenne1, 2),
        "buts_equipe_2": round(moyenne2, 2),
        "total_buts": round(total, 2),
        "scores_probables": scores[:5],

        "plus_15": round(
            sum(poisson(total, i) for i in range(2, 30)) * 100,
            2
        ),

        "plus_25": round(
            sum(poisson(total, i) for i in range(3, 30)) * 100,
            2
        ),

        "plus_35": round(
            sum(poisson(total, i) for i in range(4, 30)) * 100,
            2
        )
    }


# ==========================================
# TABLEAU DE BORD
# ==========================================

HTML = """
<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FIFA PREDICTOR PRO</title>

<style>
body {
    font-family: Arial;
    background: #101827;
    color: white;
    margin: 0;
    padding: 16px;
}

header, .card {
    background: #1c2b40;
    padding: 18px;
    margin-bottom: 15px;
    border-radius: 12px;
}

header {
    text-align: center;
}

h1 {
    color: #42d9a0;
}

input, button {
    width: 100%;
    padding: 13px;
    margin-top: 8px;
    box-sizing: border-box;
    border: 0;
    border-radius: 7px;
}

button {
    background: #20bd88;
    color: #071b16;
    font-weight: bold;
    margin-top: 18px;
}

.result {
    color: #42d9a0;
    font-weight: bold;
}

.score {
    display: flex;
    justify-content: space-between;
    padding: 10px;
    border-bottom: 1px solid #39485b;
}

small {
    color: #b8c5d6;
}
</style>
</head>

<body>

<header>
<h1>FIFA PREDICTOR PRO</h1>
<p>Analyse intelligente des matchs FIFA — 1XBET</p>
</header>

<div class="card">
<h2>ANALYSE DU MATCH</h2>

<label>Équipe 1</label>
<input id="team1" placeholder="Nom de l'équipe 1">

<label>Équipe 2</label>
<input id="team2" placeholder="Nom de l'équipe 2">

<label>Moyenne historique des buts — Équipe 1</label>
<input id="g1" type="number" min="0" max="10"
step="0.1" placeholder="Exemple : 1.8">

<label>Moyenne historique des buts — Équipe 2</label>
<input id="g2" type="number" min="0" max="10"
step="0.1" placeholder="Exemple : 1.4">

<button onclick="analyserMatch()">
LANCER L'ANALYSE
</button>
</div>

<div class="card" id="resultat">
<h2>RÉSULTATS</h2>
<p>En attente des données historiques.</p>
</div>

<script>
async function analyserMatch() {

    const g1 = document.getElementById("g1").value;
    const g2 = document.getElementById("g2").value;

    const t1 = document.getElementById("team1").value || "Équipe 1";
    const t2 = document.getElementById("team2").value || "Équipe 2";

    if (
        g1 === "" || g2 === "" ||
        !Number.isFinite(Number(g1)) ||
        !Number.isFinite(Number(g2)) ||
        Number(g1) < 0 || Number(g2) < 0 ||
        Number(g1) > 10 || Number(g2) > 10
    ) {
        alert("Entre deux moyennes comprises entre 0 et 10.");
        return;
    }

    const resultat = document.getElementById("resultat");
    resultat.innerHTML = "<p>Calcul en cours...</p>";

    try {
        const response = await fetch("/api/analyse", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                moyenne1: Number(g1),
                moyenne2: Number(g2)
            })
        });

        if (!response.ok) {
            throw new Error("Erreur de calcul");
        }

        const data = await response.json();

        let scores = data.scores_probables.map(s =>
            `<div class="score">
                <b>${s.score}</b>
                <span class="result">${s.probabilite.toFixed(2)} %</span>
            </div>`
        ).join("");

        resultat.innerHTML = `
            <h2>PRÉDICTION DES BUTS</h2>

            <p>${t1} :
            <b class="result">${data.buts_equipe_1}</b>
            buts attendus</p>

            <p>${t2} :
            <b class="result">${data.buts_equipe_2}</b>
            buts attendus</p>

            <p>Total :
            <b class="result">${data.total_buts}</b>
            buts attendus</p>

            <h3>TOP 5 DES SCORES EXACTS</h3>
            ${scores}

            <h3>PROBABILITÉS DU TOTAL DE BUTS</h3>

            <p>Plus de 1,5 buts :
            <b class="result">${data.plus_15}%</b></p>

            <p>Plus de 2,5 buts :
            <b class="result">${data.plus_25}%</b></p>

            <p>Plus de 3,5 buts :
            <b class="result">${data.plus_35}%</b></p>

            <small>
            Modèle de Poisson fondé sur les moyennes saisies.
            Ces probabilités ne sont pas encore validées
            par les résultats historiques de 1XBET.
            </small>
        `;

    } catch (e) {
        resultat.innerHTML =
            "<p>Impossible de calculer. Réessaie.</p>";
    }
}
</script>

</body>
</html>
"""


@app.route("/")
def home():
    return render_template_string(HTML)


# ==========================================
# API D'ANALYSE
# ==========================================

@app.route("/api/analyse", methods=["POST"])
def api_analyse():

    donnees = request.get_json(silent=True)

    if not donnees:
        return jsonify({
            "erreur": "Données JSON manquantes"
        }), 400

    try:
        moyenne1 = float(donnees["moyenne1"])
        moyenne2 = float(donnees["moyenne2"])

    except (KeyError, TypeError, ValueError):
        return jsonify({
            "erreur": "Moyennes invalides"
        }), 400

    if not (
        0 <= moyenne1 <= 10
        and 0 <= moyenne2 <= 10
    ):
        return jsonify({
            "erreur": "Moyenne invalide"
        }), 400

    return jsonify(analyser(moyenne1, moyenne2))


# ==========================================
# STATUT DU ROBOT
# ==========================================

@app.route("/api/status")
def status():

    return jsonify({
        "application": "FIFA PREDICTOR PRO",
        "version": "2.0",
        "status": "OK",
        "modele": "Poisson",
        "collecte_automatique": False,
        "plateforme_autorisee": "1XBET COTE D'IVOIRE",
        "categorie_autorisee": "FIFA",
        "championnat_test": "FC 26 England Championship",
        "collecteur": "Test de connexion uniquement"
    })


# ==========================================
# TEST DE LECTURE DE LA PAGE 1XBET
# ==========================================

@app.route("/api/test-1xbet")
def test_1xbet():

    url = (
        "https://1xbet.ci/fr/live/fifa/"
        "3042743-fc-26-england-championship"
    )

    requete = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "text/html,application/xhtml+xml"
        }
    )

    try:
        with urlopen(requete, timeout=20) as reponse:

            contenu = reponse.read(2000000).decode(
                "utf-8",
                errors="ignore"
            )

            indicateurs = {
                "FC 26": "FC 26" in contenu,
                "Championship": "Championship" in contenu,
                "ID championnat": "3042743" in contenu
            }

            return jsonify({
                "test": "Connexion publique 1XBET",
                "http": reponse.status,
                "page_lisible": len(contenu) > 1000,
                "taille_page": len(contenu),
                "adresse_finale": reponse.geturl(),
                "indicateurs": indicateurs,
                "score_enregistre": False,
                "collecte_automatique": False
            })

    except HTTPError as erreur:

        return jsonify({
            "test": "Connexion publique 1XBET",
            "http": erreur.code,
            "page_lisible": False,
            "erreur": "Le site a refusé ou limité la requête",
            "collecte_automatique": False
        })

    except URLError as erreur:

        return jsonify({
            "test": "Connexion publique 1XBET",
            "page_lisible": False,
            "erreur": str(erreur.reason),
            "collecte_automatique": False
        })

    except Exception as erreur:

        return jsonify({
            "test": "Connexion publique 1XBET",
            "page_lisible": False,
            "erreur": str(erreur),
            "collecte_automatique": False
        })


# ==========================================
# DÉMARRAGE
# ==========================================

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
    
