# IA locale à la demande

L'idée et les choix sont dans le [README principal](../../README.md#ia-locale-à-la-demande). Cette page explique le fonctionnement détaillé, l'installation et les mesures.

## Fonctionnement

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant W as Open WebUI (HP EliteDesk 800 G3 Mini)
    participant R as Relais (HP EliteDesk 800 G3 Mini)
    participant P as PC Gamer & IA (Ollama)
    U->>W: Pose une question
    W->>R: Transmet la question
    R->>P: Wake-on-LAN
    Note over P: Démarrage de Windows et d'Ollama
    R->>P: Envoie la question
    P-->>R: Réponse au fil de l'eau
    R-->>W: Réponse
    W-->>U: Affichage
    Note over P: Plus de question : extinction
```

Le PC Gamer & IA ne s'éteint automatiquement que si **les trois conditions** sont réunies :

| Condition | But |
| --- | --- |
| Il a été allumé par le HP EliteDesk 800 G3 Mini | Ne jamais l'éteindre s'il a été allumé avec le bouton |
| Personne n'a touché au clavier ou à la souris | Ne jamais couper une utilisation en cours |
| Aucun modèle n'est chargé depuis 3 minutes | Laisser l'IA terminer |

En cas de doute (HP EliteDesk 800 G3 Mini injoignable, information manquante), le PC Gamer & IA reste allumé.

**Scripts du HP EliteDesk 800 G3 Mini**

| Fichier | Rôle |
| --- | --- |
| [`ia_reveil.py`](./ia_reveil.py) | Relais en Python, sans dépendance externe |
| [`installer-relais.sh`](./installer-relais.sh) | Installe le relais comme service systemd |
| [`installer-webui.sh`](./installer-webui.sh) | Installe Open WebUI dans un conteneur Incus |

**Scripts du PC Gamer & IA**

| Fichier | Rôle |
| --- | --- |
| [`installer-pc.ps1`](../PC-Gamer-IA/installer-pc.ps1) | Configure le Wake-on-LAN, le pare-feu et les tâches planifiées |
| [`lancer-ollama.ps1`](../PC-Gamer-IA/lancer-ollama.ps1) | Démarre Ollama avec Windows, sans ouvrir de session |
| [`gardien.ps1`](../PC-Gamer-IA/gardien.ps1) | Éteint le PC Gamer & IA quand les conditions sont réunies |
| [`presence.ps1`](../PC-Gamer-IA/presence.ps1) | Détecte l'utilisation du clavier ou de la souris |
| [`desinstaller-pc.ps1`](../PC-Gamer-IA/desinstaller-pc.ps1) | Supprime les tâches et la règle de pare-feu |

## Prérequis

- PC Gamer & IA relié en **Ethernet**, avec une adresse IP réservée
- BIOS du PC Gamer & IA : **Wake on LAN** activé et **ErP** désactivé
- **Ollama** installé sur le PC Gamer & IA, avec un modèle téléchargé
- HP EliteDesk 800 G3 Mini sous Debian avec **Python 3**, et **Incus** pour Open WebUI

## Installation

**1. Sur le PC Gamer & IA**, dans PowerShell en administrateur, avec l'adresse IP du HP EliteDesk 800 G3 Mini :

```powershell
cd Scripts\PC-Gamer-IA
powershell -ExecutionPolicy Bypass -File .\installer-pc.ps1 -ServeurIP XX.XX.XX.XX
```

Le script affiche à la fin l'adresse IP et l'adresse MAC du PC Gamer & IA.

**2. Copier les scripts sur le HP EliteDesk 800 G3 Mini :**

```bash
scp -r Scripts/HP-EliteDesk-800-G3-Mini USER@XX.XX.XX.XX:relais-ia
```

**3. Sur le HP EliteDesk 800 G3 Mini**, avec l'adresse IP et l'adresse MAC du PC Gamer & IA :

```bash
sudo bash ~/relais-ia/installer-relais.sh XX.XX.XX.XX XX:XX:XX:XX:XX:XX XX.XX.XX.XX
bash ~/relais-ia/installer-webui.sh
```

La dernière adresse, facultative, est celle de la machine du tableau de bord [Y-LAB Monitor](../Y-LAB-Monitor/README.md), si ce n'est pas le HP EliteDesk 800 G3 Mini. Le relais accepte sa propre machine, ses conteneurs et cette adresse. Il faut la redonner à chaque installation, sinon son autorisation est effacée.

Le premier compte créé dans Open WebUI devient administrateur. Il faut donc le créer dès la fin de l'installation.

## Test

PC Gamer & IA éteint, depuis le HP EliteDesk 800 G3 Mini :

```bash
curl http://127.0.0.1:11435/api/generate -d '{"model":"NOM_DU_MODELE","prompt":"Dis bonjour","stream":false}'
```

Suivre le relais :

```bash
journalctl -u ia-reveil -f
```

## Difficultés rencontrées

| Problème | Cause | Solution |
| --- | --- | --- |
| L'IA devait répondre sans session ouverte | Ollama démarre normalement avec la session Windows | Lancement par une tâche planifiée au démarrage |
| Allumage à distance souvent bloqué par Windows | Le démarrage rapide n'éteint pas complètement le PC Gamer & IA | Démarrage rapide désactivé |

## Résultats

Mesures avec le modèle **Qwen3.5 9B**, PC Gamer & IA éteint au départ :

| Étape | Durée |
| --- | --- |
| Démarrage du PC Gamer & IA, de Windows et d'Ollama | ≈ 62 s |
| Chargement du modèle | ≈ 57 s |
| Lecture de la question (premier lancement) | ≈ 21 s |
| Réflexion et réponse | ≈ 12 s |
| **Total pour la première question** | **≈ 2 min 30** |

Une fois le modèle chargé, l'IA écrit à environ **67 tokens par seconde**. Le PC Gamer & IA s'éteint ensuite tout seul, environ 10 minutes après son allumage.
