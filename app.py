import os
import html
from math import exp, factorial
from flask import Flask, render_template_string, jsonify, request
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)

PLATEFORME = "1XBET COTE D'IVOIRE"
CATEGORIE = "FIFA"

COMPETITIONS = {
    "fc26_italy_championship": "FC 26 Italy Championship",
    "fc26_england_premier_league_sim": "England Premier League (Simulation)",
    "fc26_5x5_rush_superleague_2026": "FC 26 5x5 Rush Superleague 2026",
    "fc26_4x4_english_championship": "FC 26 4x4 English Championship",
    "fc26_3x3_conference_league": "FC 26 3x3 Conference League",
    "fc26_spain_liga_sim": "Spain Liga (Simulation)"
}

# Résultats initiaux communiqués dans la conversation.
# Les identifiants seed_* sont internes et ne sont pas des IDs 1XBET.
RESULTATS_INITIAUX = [
    ("fc26_italy_championship", "FC 26 Italy Championship",
     "seed_20261226_italy_bologna_pisa",
     "Bologna 1909", "Pisa", 2, 1, "final", True),

    ("fc26_italy_championship", "FC 26 Italy Championship",
     "seed_20261226_italy_lombardia_roma",
     "Lombardia", "Roma", 2, 1, "final", True),

    ("fc26_italy_championship", "FC 26 Italy Championship",
     "seed_20261226_italy_sassuolo_lecce",
     "Sassuolo Calcio", "Lecce", 0, 3, "final", True),

    ("fc26_5x5_rush_superleague_2026",
     "FC 26 5x5 Rush Superleague 2026",
     "seed_20261226_5x5_arsenal_napoli",
     "Arsenal", "Napoli", 5, 1, "final", True),

    ("fc26_5x5_rush_superleague_2026",
     "FC 26 5x5 Rush Superleague 2026",
     "seed_20261226_5x5_heart_villarreal",
     "Heart of Midlothian", "Villarreal", 7, 6, "final", True),

    ("fc26_4x4_english_championship",
     "FC 26 4x4 English Championship",
     "seed_20261226_4x4_chelsea_liverpool",
     "Chelsea", "Liverpool", 7, 6, "final", True),

    ("fc26_3x3_conference_league",
     "FC 26 3x3 Conference League",
     "seed_20261226_3x3_braga_westham",
     "Braga", "West Ham United", 5, 8, "final", True),

    # Ces résultats restent en attente de confirmation.
    ("fc26_england_premier_league_sim",
     "England Premier League (Simulation)",
     "pending_20261226_england_chelsea_astonvilla",
     "Chelsea", "Aston Villa", 0, 2, "a_confirmer", False),

    ("fc26_england_premier_league_sim",
     "England Premier League (Simulation)",
     "pending_20261226_england_coventry_chelsea",
     "Coventry City", "Chelsea", 2, 2, "a_confirmer", False),

    ("fc26_spain_liga_sim",
     "Spain Liga (Simulation)",
     "pending_20261226_spain_rayo_atletico",
     "Rayo Vallecano", "Atletico Madrid", 1, 1, "a_confirmer", False)
]


# ==========================================
# CONNEXION NEON
# ==========================================

def connexion_db():
    url = os.environ.get("DATABASE_URL")

    if not url:
        raise RuntimeError("DATABASE_URL absente dans Render")

    return psycopg2.connect(
        url,
        sslmode="require",
        connect_timeout=10
    )


def initialiser_db():
    with connexion_db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS fifa_resultats (
                    id BIGSERIAL PRIMARY KEY,
                    plateforme TEXT NOT NULL,
                    categorie TEXT NOT NULL,
                    competition_id TEXT NOT NULL,
                    competition TEXT NOT NULL,
                    match_id TEXT NOT NULL,
                    equipe1 TEXT NOT NULL,
                    equipe2 TEXT NOT NULL,
                    buts1 INTEGER NOT NULL,
                    buts2 INTEGER NOT NULL,
                    corners1 INTEGER,
                    corners2 INTEGER,
                    statut TEXT NOT NULL DEFAULT 'final',
                    verifie BOOLEAN NOT NULL DEFAULT FALSE,
                    date_enregistrement TIMESTAMPTZ
                        NOT NULL DEFAULT NOW(),
                    UNIQUE (plateforme, competition_id, match_id)
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_fifa_equipes
                ON fifa_resultats (LOWER(equipe1), LOWER(equipe2))
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_fifa_competition
                ON fifa_resultats (
                    plateforme,
                    categorie,
                    competition_id,
                    statut,
                    verifie
                )
            """)

            # Import initial sans écraser les anciens résultats.
            for ligne in RESULTATS_INITIAUX:
                (competition_id, competition, match_id,
                 e1, e2, b1, b2, statut, verifie) = ligne

                cur.execute("""
                    INSERT INTO fifa_resultats (
                        plateforme, categorie, competition_id,
                        competition, match_id, equipe1, equipe2,
                        buts1, buts2, corners1, corners2,
                        statut, verifie
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, NULL, NULL, %s, %s
                    )
                    ON CONFLICT (
                        plateforme, competition_id, match_id
                    ) DO NOTHING
                """, (
                    PLATEFORME, CATEGORIE, competition_id,
                    competition, match_id, e1, e2,
                    b1, b2, statut, verifie
                ))


# ==========================================
# CALCUL DE POISSON
# ==========================================

def poisson(lam, buts):
    return exp(-lam) * (lam ** buts) / factorial(buts)


def distribution(lam, maximum=15):
    return [poisson(lam, i) for i in range(maximum + 1)]


def calculer_scores(moyenne1, moyenne2):
    scores = []
    dist1 = distribution(moyenne1)
    dist2 = distribution(moyenne2)

    victoire1 = 0
    nul = 0
    victoire2 = 0

    for b1 in range(len(dist1)):
        for b2 in range(len(dist2)):
            p = dist1[b1] * dist2[b2]

            if b1 > b2:
                victoire1 += p
            elif b1 == b2:
                nul += p
            else:
                victoire2 += p

            scores.append({
                "score": f"{b1} - {b2}",
                "probabilite": round(p * 100, 2)
            })

    total = moyenne1 + moyenne2
    dist_total = distribution(total, 40)

    scores.sort(
        key=lambda x: x["probabilite"],
        reverse=True
    )

    return {
        "buts_equipe_1": round(moyenne1, 2),
        "buts_equipe_2": round(moyenne2, 2),
        "total_buts": round(total, 2),
        "scores_probables": scores[:5],
        "victoire1": round(victoire1 * 100, 2),
        "nul": round(nul * 100, 2),
        "victoire2": round(victoire2 * 100, 2),
        "plus_15": round(sum(dist_total[2:]) * 100, 2),
        "plus_25": round(sum(dist_total[3:]) * 100, 2),
        "plus_35": round(sum(dist_total[4:]) * 100, 2)
    }


# ==========================================
# STATISTIQUES HISTORIQUES
# ==========================================

def statistiques_equipe(nom, resultats):
    buts_marques = []
    buts_encaisses = []
    corners_obtenus = []
    corners_encaisses = []

    for match in resultats:
        if match["equipe1"].strip().lower() == nom.strip().lower():
            buts_marques.append(match["buts1"])
            buts_encaisses.append(match["buts2"])

            if match["corners1"] is not None:
                corners_obtenus.append(match["corners1"])

            if match["corners2"] is not None:
                corners_encaisses.append(match["corners2"])

        elif match["equipe2"].strip().lower() == nom.strip().lower():
            buts_marques.append(match["buts2"])
            buts_encaisses.append(match["buts1"])

            if match["corners2"] is not None:
                corners_obtenus.append(match["corners2"])

            if match["corners1"] is not None:
                corners_encaisses.append(match["corners1"])

    def moyenne(valeurs):
        return sum(valeurs) / len(valeurs) if valeurs else None

    return {
        "nombre_matchs": len(buts_marques),
        "buts_marques": moyenne(buts_marques),
        "buts_encaisses": moyenne(buts_encaisses),
        "corners_obtenus": moyenne(corners_obtenus),
        "corners_encaisses": moyenne(corners_encaisses),
        "nombre_matchs_corners": min(
            len(corners_obtenus),
            len(corners_encaisses)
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
    font-family: Arial, sans-serif;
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
header { text-align: center; }
h1 { color: #42d9a0; }
input, select, button {
    width: 100%;
    padding: 13px;
    margin-top: 9px;
    box-sizing: border-box;
    border: 0;
    border-radius: 7px;
}
input, select {
    background: white;
    color: #111;
}
button {
    background: #20bd88;
    color: #071b16;
    font-weight: bold;
    margin-top: 18px;
}
.result { color: #42d9a0; font-weight: bold; }
.score {
    display: flex;
    justify-content: space-between;
    padding: 10px;
    border-bottom: 1px solid #39485b;
}
small, .muted { color: #b8c5d6; }
a { color: #42d9a0; }
</style>
</head>
<body>

<header>
<h1>FIFA PREDICTOR PRO</h1>
<p>Analyse des matchs FIFA — 1XBET Côte d'Ivoire</p>
</header>

<div class="card">
<h2>ANALYSE DU MATCH</h2>

<label>Compétition</label>
<select id="competition">
{% for identifiant, nom in competitions.items() %}
<option value="{{ identifiant }}">{{ nom }}</option>
{% endfor %}
</select>

<label>Équipe 1</label>
<input id="team1" placeholder="Nom exact de l'équipe 1">

<label>Équipe 2</label>
<input id="team2" placeholder="Nom exact de l'équipe 2">

<button onclick="analyserMatch()">LANCER L'ANALYSE</button>
</div>

<div class="card" id="resultat">
<h2>RÉSULTATS</h2>
<p class="muted">Choisis la compétition et saisis les deux équipes.</p>
</div>

<div class="card">
<p><a href="/admin">Espace d'enregistrement des résultats terminés</a></p>
<p><a href="/api/status">État du robot</a></p>
<small>
Les prédictions utilisent uniquement les résultats définitifs
vérifiés de la compétition sélectionnée.
</small>
</div>

<script>
function echapper(s) {
    return String(s).replace(/[&<>"']/g, c => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;",
        '"': "&quot;", "'": "&#39;"
    })[c]);
}

async function analyserMatch() {
    const t1 = document.getElementById("team1").value.trim();
    const t2 = document.getElementById("team2").value.trim();
    const competition = document.getElementById("competition").value;
    const zone = document.getElementById("resultat");

    if (!t1 || !t2 || t1.toLowerCase() === t2.toLowerCase()) {
        alert("Entre deux noms d'équipes différents.");
        return;
    }

    zone.innerHTML = "<p>Recherche dans l'historique de cette compétition...</p>";

    try {
        const response = await fetch("/api/analyse", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                equipe1: t1,
                equipe2: t2,
                competition_id: competition
            })
        });

        const data = await response.json();

        if (!response.ok) {
            zone.innerHTML =
                "<h2>DONNÉES INSUFFISANTES</h2><p>" +
                echapper(data.erreur || "Analyse impossible.") +
                "</p><p>Historique de " + echapper(t1) + " : " +
                (data.matchs_equipe1 ?? 0) + " match(s).</p>" +
                "<p>Historique de " + echapper(t2) + " : " +
                (data.matchs_equipe2 ?? 0) + " match(s).</p>";
            return;
        }

        const scores = data.scores_probables.map(s =>
            `<div class="score">
                <b>${echapper(s.score)}</b>
                <span class="result">${s.probabilite}%</span>
            </div>`
        ).join("");

        let corners = "<p>Statistiques de corners insuffisantes ou indisponibles.</p>";

        if (data.corners) {
            corners = `
                <p>${echapper(t1)} : <b class="result">${data.corners.equipe1}</b></p>
                <p>${echapper(t2)} : <b class="result">${data.corners.equipe2}</b></p>
                <p>Total attendu : <b class="result">${data.corners.total}</b></p>
            `;
        }

        zone.innerHTML = `
            <h2>PRÉDICTION</h2>
            <p><b>${echapper(data.competition)}</b></p>
            <p>${echapper(t1)} : <b class="result">${data.buts_equipe_1}</b> buts attendus</p>
            <p>${echapper(t2)} : <b class="result">${data.buts_equipe_2}</b> buts attendus</p>
            <p>Total attendu : <b class="result">${data.total_buts}</b> buts</p>

            <h3>TOP 5 DES SCORES EXACTS</h3>
            ${scores}

            <h3>ISSUE DU MATCH</h3>
            <p>Victoire ${echapper(t1)} : <b class="result">${data.victoire1}%</b></p>
            <p>Match nul : <b class="result">${data.nul}%</b></p>
            <p>Victoire ${echapper(t2)} : <b class="result">${data.victoire2}%</b></p>

            <h3>TOTAL DE BUTS</h3>
            <p>Plus de 1,5 : <b class="result">${data.plus_15}%</b></p>
            <p>Plus de 2,5 : <b class="result">${data.plus_25}%</b></p>
            <p>Plus de 3,5 : <b class="result">${data.plus_35}%</b></p>

            <h3>CORNERS</h3>
            ${corners}

            <h3>HISTORIQUE UTILISÉ</h3>
            <p>${echapper(t1)} : ${data.echantillon.equipe1} match(s)</p>
            <p>${echapper(t2)} : ${data.echantillon.equipe2} match(s)</p>

            <p class="muted">
            Fiabilité non encore mesurée par des tests rétrospectifs.
            Ces probabilités sont indicatives et ne garantissent pas le résultat.
            </p>
        `;

    } catch (e) {
        zone.innerHTML = "<p>Erreur de connexion. Réessaie.</p>";
    }
}
</script>
</body>
</html>
"""


# ==========================================
# FORMULAIRE ADMINISTRATEUR
# ==========================================

ADMIN_HTML = """
<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Enregistrer un résultat FIFA</title>
<style>
body {font-family:Arial;background:#101827;color:white;padding:16px}
.card {background:#1c2b40;padding:18px;border-radius:12px}
input,select {width:100%;padding:12px;margin:7px 0;box-sizing:border-box}
button {width:100%;padding:14px;background:#20bd88;border:0;border-radius:7px;margin-top:15px}
a {color:#42d9a0}
label {display:block;margin-top:10px}
</style>
</head>
<body>
<div class="card">
<h2>ENREGISTRER UN RÉSULTAT FIFA TERMINÉ</h2>

<form method="POST" action="/admin/enregistrer">
<label>Clé administrateur</label>
<input type="password" name="admin_key" required>

<label>Compétition</label>
<select name="competition_id" required>
{% for identifiant, nom in competitions.items() %}
<option value="{{ identifiant }}">{{ nom }}</option>
{% endfor %}
</select>

<label>Nom de la compétition</label>
<input name="competition" required>

<label>ID unique du match</label>
<input name="match_id" placeholder="Exemple : 1xbet_123456" required>

<label>Équipe 1</label>
<input name="equipe1" required>

<label>Équipe 2</label>
<input name="equipe2" required>

<label>Buts équipe 1</label>
<input type="number" name="buts1" min="0" max="30" required>

<label>Buts équipe 2</label>
<input type="number" name="buts2" min="0" max="30" required>

<label>Corners équipe 1 (laisser vide si inconnus)</label>
<input type="number" name="corners1" min="0" max="50">

<label>Corners équipe 2 (laisser vide si inconnus)</label>
<input type="number" name="corners2" min="0" max="50">

<label>
<input type="checkbox" name="verifie" value="oui" required>
J'ai vérifié que ce résultat est définitif et provient de 1XBET Côte d'Ivoire, catégorie FIFA.
</label>

<button type="submit">ENREGISTRER LE RÉSULTAT</button>
</form>

<p><a href="/">Retour au tableau de bord</a></p>
</div>
</body>
</html>
"""


# ==========================================
# ROUTES
# ==========================================

@app.route("/")
def home():
    return render_template_string(HTML, competitions=COMPETITIONS)


@app.route("/admin")
def admin():
    return render_template_string(ADMIN_HTML, competitions=COMPETITIONS)


@app.route("/admin/enregistrer", methods=["POST"])
def enregistrer():
    cle_attendue = os.environ.get("ADMIN_KEY")
    cle_recue = request.form.get("admin_key", "")

    if not cle_attendue:
        return "ADMIN_KEY n'est pas configurée dans Render.", 503

    if cle_recue != cle_attendue:
        return "Clé administrateur incorrecte.", 403

    try:
        competition_id = request.form["competition_id"].strip()
        competition = request.form["competition"].strip()
        match_id = request.form["match_id"].strip()
        equipe1 = request.form["equipe1"].strip()
        equipe2 = request.form["equipe2"].strip()
        buts1 = int(request.form["buts1"])
        buts2 = int(request.form["buts2"])

        c1 = request.form.get("corners1", "").strip()
        c2 = request.form.get("corners2", "").strip()

        corners1 = int(c1) if c1 else None
        corners2 = int(c2) if c2 else None

        if competition_id not in COMPETITIONS:
            raise ValueError("Compétition non reconnue.")

        if not all([competition, match_id, equipe1, equipe2]):
            raise ValueError("Un champ obligatoire est vide.")

        if equipe1.lower() == equipe2.lower():
            raise ValueError("Les deux équipes doivent être différentes.")

        if not (0 <= buts1 <= 30 and 0 <= buts2 <= 30):
            raise ValueError("Nombre de buts invalide.")

        if corners1 is not None and not 0 <= corners1 <= 50:
            raise ValueError("Corners équipe 1 invalides.")

        if corners2 is not None and not 0 <= corners2 <= 50:
            raise ValueError("Corners équipe 2 invalides.")

        if request.form.get("verifie") != "oui":
            raise ValueError("La confirmation de vérification est obligatoire.")

        initialiser_db()

        with connexion_db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO fifa_resultats (
                        plateforme, categorie, competition_id,
                        competition, match_id, equipe1, equipe2,
                        buts1, buts2, corners1, corners2,
                        statut, verifie
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, 'final', TRUE
                    )
                    ON CONFLICT (
                        plateforme, competition_id, match_id
                    ) DO NOTHING
                """, (
                    PLATEFORME, CATEGORIE, competition_id,
                    competition, match_id, equipe1, equipe2,
                    buts1, buts2, corners1, corners2
                ))

                ajoute = cur.rowcount

        if ajoute == 0:
            return "Ce match existe déjà dans cette compétition. Aucun doublon ajouté.", 409

        return """
        <h2>Résultat enregistré avec succès.</h2>
        <p>Le match est conservé dans Neon.</p>
        <a href="/admin">Enregistrer un autre résultat</a> |
        <a href="/">Tableau de bord</a>
        """

    except ValueError as erreur:
        return html.escape(str(erreur)), 400

    except Exception:
        app
