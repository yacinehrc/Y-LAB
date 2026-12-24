# Y-LAB

<p align="center">
  <img src="./Images/00-logo.png" alt="Logo Y-LAB" width="320">
</p>

> **Y-LAB** est mon homelab : un réseau personnel pour héberger mes projets de développement et pratiquer l'administration système et réseau. Il repose sur un serveur **HP EliteDesk 800 G3 Mini**, un **PC Gamer & IA** et un switch manageable **Tenda TEG2205D**, avec une **IA locale à la demande** : le PC Gamer & IA est éteint, le HP EliteDesk 800 G3 Mini l'allume quand une question arrive, puis il s'éteint tout seul.

---

## Sommaire

- [Architecture](#architecture)
- [Matériel](#matériel)
- [Services hébergés sur le HP EliteDesk 800 G3 Mini](#services-hébergés-sur-le-hp-elitedesk-800-g3-mini)
- [Réseau](#réseau)
- [IA locale à la demande](#ia-locale-à-la-demande)
  - [Fonctionnement](#fonctionnement)
  - [Prérequis](#prérequis)
  - [Installation](#installation)
  - [Test](#test)
  - [Résultats](#résultats)
- [Sécurité](#sécurité)
- [Difficultés rencontrées](#difficultés-rencontrées)
- [Perspectives d'évolution](#perspectives-dévolution)
- [Arborescence du dépôt](#arborescence-du-dépôt)
- [Conclusion](#conclusion)

---

## Architecture

![Schéma du homelab](./Images/01-topologie.png)

| Machine | Rôle | Adresse IP | Fonctionnement |
| --- | --- | --- | --- |
| **Box Internet** | Accès à Internet et serveur DHCP | `192.168.1.1` | Allumée en permanence |
| **Switch Tenda TEG2205D** | Relie toutes les machines en filaire | `192.168.1.30` | Allumé en permanence |
| **HP EliteDesk 800 G3 Mini** | Projets, dépôts Git, supervision et relais IA | `192.168.1.16` | Allumé en permanence |
| **PC Gamer & IA** | Développement, jeux et IA locale | `192.168.1.21` | Allumé à la demande |

> Dans les scripts et les commandes, remplacer `XX.XX.XX.XX` par l'adresse IP, `XX:XX:XX:XX:XX:XX` par l'adresse MAC et `USER` par le compte utilisateur.

---

## Matériel

### HP EliteDesk 800 G3 Mini

| Élément | Détail |
| --- | --- |
| **Processeur** | Intel Core i5-6500 (4 cœurs) |
| **Mémoire** | 8 Go DDR4 |
| **Stockage** | SSD SATA 256 Go |
| **Réseau** | Ethernet Gigabit et Wi-Fi |
| **Système** | Debian 13 |

### PC Gamer & IA

| Élément | Détail |
| --- | --- |
| **Carte graphique** | NVIDIA GeForce RTX 3060 |
| **Mémoire** | 32 Go DDR4 |
| **Stockage** | 4 To |
| **Système** | Windows 11 |
| **IA** | Ollama |

### Switch Tenda TEG2205D

| Élément | Détail |
| --- | --- |
| **Ports** | 5 × RJ45 Gigabit |
| **Administration** | Interface web locale |
| **Fonctions** | VLAN, QoS, IGMP Snooping, DHCP Snooping, Loop Guard |

---

## Services hébergés sur le HP EliteDesk 800 G3 Mini

| Service | Rôle |
| --- | --- |
| [**Cockpit**](https://cockpit-project.org/) | Administration du HP EliteDesk 800 G3 Mini depuis le navigateur |
| [**Incus**](https://linuxcontainers.org/incus/) | Conteneurs et machines virtuelles, pour isoler les projets |
| **Dev Studio** | Mon environnement de développement : création d'applications web, simulation de requêtes HTTP, envoi de mes dépôts sur GitHub ou Gitea, possibilité de mettre des sites en ligne via un tunnel Cloudflare |
| [**Gitea**](https://about.gitea.com/) | Hébergement de mes dépôts Git en local |
| [**Beszel**](https://beszel.dev/) | Supervision : processeur, mémoire, disque et réseau |
| **Tableau de bord** | Page d'accueil qui regroupe les accès à tous les services |
| [**Open WebUI**](https://openwebui.com/) | Interface de discussion avec l'IA locale |
| **Relais IA** | Allume le PC Gamer & IA quand une question arrive et transmet la réponse |

**Accès à distance** — [**Tailscale**](https://tailscale.com/) pour l'administration, et un [**tunnel Cloudflare**](https://developers.cloudflare.com/cloudflare-one/) réservé aux projets que je veux rendre publics.

---

## Réseau

Réseau `192.168.1.0/24`, masque `255.255.255.0`, passerelle `192.168.1.1`.

**Adresses IP fixes** — elles sont réservées sur la box Internet avec des **baux DHCP statiques** : chaque adresse MAC reçoit toujours la même adresse IP, sans rien configurer sur les machines.

**Loop Guard** — activé sur le switch. Si un câble crée une boucle, le port concerné est bloqué au lieu de laisser tout le réseau saturer.

![Activation de Loop Guard](./Images/02-switch-loop-guard.png)

**Simulation** — le réseau est reproduit dans **Cisco Packet Tracer 9.2.0** : [`Schema/schema_homelab.pkt`](./Schema/schema_homelab.pkt)

Configuration du switch en ligne de commande :

![Configuration du switch en ligne de commande](./Images/03-switch-cli.png)

Test depuis le PC Gamer & IA : la box Internet, le HP EliteDesk 800 G3 Mini et le switch répondent au `ping`.

![Résultat des pings](./Images/04-test-ping.png)

---

## IA locale à la demande

Une carte graphique permet de faire tourner une IA chez soi, sans envoyer ses données à l'extérieur. Mais laisser le PC Gamer & IA allumé en permanence pour quelques questions par jour consomme beaucoup d'électricité.

→ **PC Gamer & IA allumé en permanence écarté** — trop de consommation pour peu d'utilisation.

→ **Mise en veille écartée** — plus rapide à réveiller, mais je voulais une machine réellement éteinte.

→ **Extinction complète choisie** — le PC Gamer & IA est allumé à distance avec le **Wake-on-LAN**, uniquement quand une question arrive.

### Fonctionnement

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
| [`ia_reveil.py`](./Scripts/HP-EliteDesk-800-G3-Mini/ia_reveil.py) | Relais en Python, sans dépendance externe |
| [`installer-relais.sh`](./Scripts/HP-EliteDesk-800-G3-Mini/installer-relais.sh) | Installe le relais comme service systemd |
| [`installer-webui.sh`](./Scripts/HP-EliteDesk-800-G3-Mini/installer-webui.sh) | Installe Open WebUI dans un conteneur Incus |

**Scripts du PC Gamer & IA**

| Fichier | Rôle |
| --- | --- |
| [`installer-pc.ps1`](./Scripts/PC-Gamer-IA/installer-pc.ps1) | Configure le Wake-on-LAN, le pare-feu et les tâches planifiées |
| [`lancer-ollama.ps1`](./Scripts/PC-Gamer-IA/lancer-ollama.ps1) | Démarre Ollama avec Windows, sans ouvrir de session |
| [`gardien.ps1`](./Scripts/PC-Gamer-IA/gardien.ps1) | Éteint le PC Gamer & IA quand les conditions sont réunies |
| [`presence.ps1`](./Scripts/PC-Gamer-IA/presence.ps1) | Détecte l'utilisation du clavier ou de la souris |
| [`desinstaller-pc.ps1`](./Scripts/PC-Gamer-IA/desinstaller-pc.ps1) | Supprime les tâches et la règle de pare-feu |

### Prérequis

- PC Gamer & IA relié en **Ethernet**, avec une adresse IP réservée
- BIOS du PC Gamer & IA : **Wake on LAN** activé et **ErP** désactivé
- **Ollama** installé sur le PC Gamer & IA, avec un modèle téléchargé
- HP EliteDesk 800 G3 Mini sous Debian avec **Python 3**, et **Incus** pour Open WebUI

### Installation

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
sudo bash ~/relais-ia/installer-relais.sh XX.XX.XX.XX XX:XX:XX:XX:XX:XX
bash ~/relais-ia/installer-webui.sh
```

Le premier compte créé dans Open WebUI devient administrateur. Il faut donc le créer dès la fin de l'installation.

### Test

PC Gamer & IA éteint, depuis le HP EliteDesk 800 G3 Mini :

```bash
curl http://127.0.0.1:11435/api/generate -d '{"model":"NOM_DU_MODELE","prompt":"Dis bonjour","stream":false}'
```

Suivre le relais :

```bash
journalctl -u ia-reveil -f
```

### Résultats

Mesures avec le modèle **Qwen3.5 9B**, PC Gamer & IA éteint au départ :

| Étape | Durée |
| --- | --- |
| Démarrage du PC Gamer & IA, de Windows et d'Ollama | ≈ 62 s |
| Chargement du modèle | ≈ 57 s |
| Lecture de la question (premier lancement) | ≈ 21 s |
| Réflexion et réponse | ≈ 12 s |
| **Total pour la première question** | **≈ 2 min 30** |

Une fois le modèle chargé, l'IA écrit à environ **67 tokens par seconde**. Le PC Gamer & IA s'éteint ensuite tout seul, environ 10 minutes après son allumage.

---

## Sécurité

| Mesure | Détail |
| --- | --- |
| **Aucun port ouvert** sur la box Internet | L'accès à distance passe uniquement par le VPN |
| **Pare-feu du PC Gamer & IA** | Seul le HP EliteDesk 800 G3 Mini peut joindre Ollama |
| **Relais filtré** | Il refuse les machines du réseau local et n'accepte que le HP EliteDesk 800 G3 Mini et ses conteneurs |
| **Actions limitées** | Le relais bloque le téléchargement, la création et la suppression de modèles |
| **Moindre privilège** | Le relais et Open WebUI tournent avec des comptes de service sans droits administrateur |
| **Isolation** | Open WebUI est installé dans son propre conteneur |

---

## Difficultés rencontrées

| Problème | Cause | Solution |
| --- | --- | --- |
| Ouvrir la page de discussion aurait allumé le PC Gamer & IA | L'interface demande la liste des modèles à chaque ouverture | Le relais garde la liste en mémoire et n'allume le PC Gamer & IA que pour une vraie question |
| L'IA devait répondre sans session ouverte | Ollama démarre normalement avec la session Windows | Lancement par une tâche planifiée au démarrage |
| Le PC Gamer & IA ne s'éteignait pas tout seul | La détection de session ne suffisait pas pour savoir s'il était utilisé | Détection de l'activité réelle du clavier et de la souris |
| Allumage à distance souvent bloqué par Windows | Le démarrage rapide n'éteint pas complètement le PC Gamer & IA | Démarrage rapide désactivé |

---

## Perspectives d'évolution

- Réduire le temps de chargement du modèle avec un stockage plus rapide
- Relier l'IA locale à mes propres applications
- Ajouter un mini-PC pour les sauvegardes et les machines virtuelles
- Ajouter un client léger pour le DNS et la supervision

---

## Arborescence du dépôt

```
Y-LAB/
├── README.md
├── Images/
│   ├── 00-logo.png
│   ├── 01-topologie.png
│   ├── 02-switch-loop-guard.png
│   ├── 03-switch-cli.png
│   └── 04-test-ping.png
├── Schema/
│   └── schema_homelab.pkt
└── Scripts/
    ├── HP-EliteDesk-800-G3-Mini/
    │   ├── ia_reveil.py
    │   ├── installer-relais.sh
    │   └── installer-webui.sh
    └── PC-Gamer-IA/
        ├── desinstaller-pc.ps1
        ├── gardien.ps1
        ├── installer-pc.ps1
        ├── lancer-ollama.ps1
        └── presence.ps1
```

---

## Conclusion

Ce projet me permet :
- d'héberger mes projets de développement chez moi
- d'administrer un serveur Linux et ses services
- de comprendre et configurer un réseau local
- d'utiliser une IA locale sans laisser le PC Gamer & IA allumé en permanence
- d'automatiser des tâches avec Bash, Python et PowerShell

Y-LAB est appelé à évoluer : ce dépôt sera complété à chaque nouvelle étape.

---

*Réalisé par [Yacine Harrache](https://github.com/yacinehrc) — Étudiant en 2ème année de BTS SIO SLAM | EPSI Lille*
