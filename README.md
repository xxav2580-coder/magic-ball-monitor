# Magic Ball monitor – Air Jordan 11 "Magic Ball" (IZ1800-200) en EU 45.5 / 46

Toutes les 5 minutes, GitHub vérifie le stock 45.5 / 46 (US W13 / W13.5) au prix retail sur 9 sites :
Nike FR (SNKRS), Noir Fonce, Starcow Paris, BSTN, Asphaltgold, Afew, Footdistrict, Slam Jam, Kith EU.

- **5 premiers passages** : un mail de récap à xavier.sourdois@gmail.com (preuve que tout marche + état de chaque site).
- **Ensuite** : un mail **uniquement** si une paire est dispo → « 🚨 PAIRE DISPONIBLE » + lien direct pour acheter.

Non couverts (à gérer à la main) : Footshop (active « Notify Me ») et Kickz (anti-bot).

## Guide pas à pas

### Étape 1 – Créer le mot de passe d'application Gmail (5 min)
Le script envoie les mails depuis ton Gmail. Google exige un mot de passe spécial pour ça.
1. Ouvre https://myaccount.google.com/security (connecté avec xavier.sourdois@gmail.com).
2. Vérifie que **Validation en deux étapes** est **activée** (sinon active-la, c'est obligatoire).
3. Ouvre https://myaccount.google.com/apppasswords
4. Nom de l'application : `Magic Ball` → **Créer**.
5. Google affiche un code de 16 lettres (ex. `abcd efgh ijkl mnop`). **Copie-le** dans une note : tu en as besoin à l'étape 4. Ne le partage avec personne (ni dans le chat).

### Étape 2 – Créer un compte GitHub (si tu n'en as pas)
1. Va sur https://github.com/signup et crée ton compte (gratuit), confirme ton mail.

### Étape 3 – Créer le dépôt et y mettre les fichiers
1. Connecté à GitHub, va sur https://github.com/new
2. **Repository name** : `magic-ball-monitor`
3. Coche **Public** (obligatoire pour que les vérifications toutes les 5 min soient gratuites et illimitées ;
   ton mot de passe reste invisible, il sera rangé dans les « Secrets »).
4. Ne coche rien d'autre → **Create repository**.
5. Sur ton Mac, double-clique sur `magic-ball-monitor.zip` : un dossier `magic-ball-monitor` apparaît.
6. Ouvre ce dossier dans le Finder et appuie sur **Cmd + Maj + .** (point) : le dossier caché **`.github`** apparaît.
7. Retourne sur la page GitHub du dépôt, clique le lien **uploading an existing file**
   (ou **Add file → Upload files**).
8. Sélectionne dans le Finder **les 4 éléments** du dossier : `.github`, `monitor.py`, `requirements.txt`, `README.md`,
   et **glisse-les** dans la zone de dépôt de GitHub.
9. En bas, clique **Commit changes**.
10. Vérification : sur la page du dépôt, tu dois voir le dossier `.github`. Clique dessus → `workflows` → `monitor.yml` doit exister.
    S'il manque, refais le glisser-déposer du dossier `.github` seul.

### Étape 4 – Ajouter le mot de passe Gmail en secret
1. Dans le dépôt, clique **Settings** (onglet en haut à droite).
2. Menu de gauche : **Secrets and variables** → **Actions**.
3. Clique **New repository secret**.
4. **Name** : `SMTP_PASSWORD`
5. **Secret** : colle le code de 16 lettres de l'étape 1 (avec ou sans espaces, enlève-les par sécurité).
6. **Add secret**.

### Étape 5 – Lancer la surveillance
1. Clique l'onglet **Actions** du dépôt.
2. Si GitHub affiche un message, clique **I understand my workflows, go ahead and enable them**.
3. Dans la liste à gauche, clique **Magic Ball monitor**.
4. À droite, clique **Run workflow** → **Run workflow** (bouton vert).
5. Attends ~1 minute : une ligne apparaît avec un rond jaune puis une coche verte ✅.
6. Tu reçois le **Récap 1/5** sur xavier.sourdois@gmail.com (regarde aussi les spams la 1re fois).
7. C'est tout : la suite tourne seule toutes les 5 min (récaps 2 à 5, puis silence sauf paire dispo).

### En cas de problème
- **Croix rouge ❌ dans Actions** : clique dessus → **check** → déplie l'étape rouge et envoie une capture à Claude.
  Le cas le plus fréquent : `SMTP_PASSWORD` mal copié (« Username and Password not accepted ») → recrée un mot de passe d'application et remplace le secret.
- **Un site en ⚠️ ERREUR dans le récap** : le site bloque les serveurs GitHub ou a changé sa page → envoie le récap à Claude pour un patch.

## Réglages (fichier `.github/workflows/monitor.yml`, bouton crayon ✏️ pour modifier)
- `RECAP_RUNS: "5"` → nombre de récaps au début.
- `MAX_PRICE: "235"` → au-dessus, la paire n'est pas considérée comme du retail.
- Pour arrêter : **Actions → Magic Ball monitor → ⋯ (en haut à droite) → Disable workflow**.

## À savoir
- GitHub décale parfois les passages planifiés de quelques minutes.
- Une fois les 5 récaps passés, le script ne t'écrit plus si rien n'est dispo : c'est normal.
- GitHub met en pause les tâches planifiées d'un dépôt sans activité depuis 60 jours (il te prévient par mail ; un clic pour réactiver).
