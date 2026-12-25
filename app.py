
from flask import Flask, render_template_string, jsonify

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FIFA PREDICTOR PRO</title>
<style>
body {font-family:Arial;background:#101827;color:white;margin:0;padding:18px}
header {text-align:center;padding:20px;background:#172b45;border-radius:12px}
h1 {color:#42d9a0}
.card {background:#1c2b40;padding:18px;margin-top:15px;border-radius:12px}
label {display:block;margin-top:12px}
input,button {width:100%;padding:12px;margin-top:7px;box-sizing:border-box;border-radius:7px;border:0}
button {background:#20bd88;color:#071b16;font-weight:bold;margin-top:18px}
.result {font-size:23px;color:#42d9a0;font-weight:bold}
small {color:#b8c5d6}
</style>
</head>
<body>
<header>
<h1>FIFA PREDICTOR PRO</h1>
<p>Analyse des matchs FIFA — 1XBET</p>
</header>

<div class="card">
<h2>PRÉDICTION DES BUTS</h2>
<label>Équipe 1</label>
<input id="team1" placeholder="Nom de la première équipe">
<label>Équipe 2</label>
<input id="team2" placeholder="Nom de la deuxième équipe">
<label>Buts historiques de l'équipe 1 (moyenne)</label>
<input id="goals1" type="number" min="0" step="0.1" placeholder="Exemple : 1.8">
<label>Buts historiques de l'équipe 2 (moyenne)</label>
<input id="goals2" type="number" min="0" step="0.1" placeholder="Exemple : 1.4">
<button onclick="predict()">ANALYSER LE MATCH</button>
</div>

<div class="card" id="output">
<h2>RÉSULTAT DE L'ANALYSE</h2>
<p>En attente de données historiques.</p>
<small>Aucune prédiction fiable sans données vérifiées.</small>
</div>

<script>
function predict() {
 const a = document.getElementById("goals1").value;
 const b = document.getElementById("goals2").value;
 const t1 = document.getElementById("team1").value || "Équipe 1";
 const t2 = document.getElementById("team2").value || "Équipe 2";

 if (a === "" || b === "" || Number(a) < 0 || Number(b) < 0) {
   alert("Entre les deux moyennes de buts historiques.");
   return;
 }

 const x = Number(a);
 const y = Number(b);
 const total = x + y;
 const score1 = Math.round(x);
 const score2 = Math.round(y);

 document.getElementById("output").innerHTML =
 "<h2>PRÉDICTION INDICATIVE</h2>" +
 "<p>" + t1 + " : <span class='result'>" + x.toFixed(1) + " but(s)</span></p>" +
 "<p>" + t2 + " : <span class='result'>" + y.toFixed(1) + " but(s)</span></p>" +
 "<p>Total estimé : <span class='result'>" + total.toFixed(1) + " buts</span></p>" +
 "<p>Score indicatif : <span class='result'>" + score1 + " - " + score2 + "</span></p>" +
 "<small>Calcul simple basé sur les moyennes saisies. Ce n'est pas encore un modèle IA et aucune garantie de résultat.</small>";
}
</script>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML)

@app.route("/api/status")
def status():
    return jsonify({
        "application": "FIFA PREDICTOR PRO",
        "version": "1.0",
        "status": "OK",
        "analyse": "Buts et score indicatif",
        "intelligence_artificielle": "En développement",
        "collecte_automatique": False
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
  
