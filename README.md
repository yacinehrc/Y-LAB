# Y-LAB

<p align="center">
  <img src="./Images/00-logo.png" alt="Logo Y-LAB" width="320">
</p>

> **Y-LAB** est mon homelab : un réseau personnel pour héberger mes projets de développement et pratiquer l'administration système et réseau. Il repose sur un serveur **HP EliteDesk 800 G3 Mini**, un **PC Gamer & IA** et un switch manageable **Tenda TEG2205D**, avec une **IA locale à la demande** : le PC est éteint, le serveur l'allume quand une question arrive, puis il s'éteint tout seul.

---

## Sommaire

- [Architecture](#architecture)
- [Matériel](#matériel)
- [Services hébergés sur le serveur](#services-hébergés-sur-le-serveur)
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

| Machine | Rôle | Fonctionnement |
| --- | --- | --- |
| **Box Internet** | Accès à Internet et serveur DHCP | Allumée en permanence |
| **Switch Tenda TEG2205D** | Relie toutes les machines en filaire | Allumé en permanence |
| **HP EliteDesk 800 G3 Mini** | Serveur : projets, dépôts Git, supervision, relais IA | Allumé en permanence |
| **PC Gamer & IA** | Développement, jeux et IA locale | Allumé à la demande |

> Dans la documentation, les adresses sont remplacées par `XX.XX.XX.XX` (IP) et `XX:XX:XX:XX:XX:XX` (MAC), et le compte par `USER`.

---

## Matériel

### HP EliteDesk 800 G3 Mini — le serveur

| Élément | Détail |
| --- | --- |
| **Processeur** | Intel Core i5-6500 (4 cœurs) |
| **Mémoire** | 8 Go DDR4 |
| **Stockage** | SSD SATA 256 Go |
| **Réseau** | Ethernet Gigabit et Wi-Fi |
| **Système** | Debian 13 |

### PC Gamer & IA — le poste de travail

| Élément | Détail |
| --- | --- |
| **Carte graphique** | NVIDIA GeForce RTX 3060 |
| **Mémoire** | 32 Go DDR4 |
| **Stockage** | 4 To |
| **Système** | Windows 11 |
| **IA** | Ollama |

### Switch Tenda TEG2205D — le réseau

| Élément | Détail |
| --- | --- |
| **Ports** | 5 × RJ45 Gigabit |
| **Administration** | Interface web locale |
| **Fonctions** | VLAN, QoS, IGMP Snooping, DHCP Snooping, Loop Guard |

---

## Services hébergés sur le serveur

<img src="./Images/02-services-serveur.png" alt="Services du serveur HP EliteDesk">

| Service | Rôle |
| --- | --- |
| **Cockpit** | Administration du serveur depuis le navigateur |
| **Incus** | Conteneurs et machines virtuelles, pour isoler les projets |
| **Dev Studio** | Mon environnement de développement : création d'applications web, simulation de requêtes HTTP, envoi de mes dépôts sur GitHub ou Gitea, possibilité de mettre des sites en ligne via un tunnel Cloudflare |
| **Gitea** | Hébergement de mes dépôts Git en local |
| **Beszel** | Supervision : processeur, mémoire, disque et réseau |
| **Tableau de bord** | Page d'accueil qui regroupe les accès à tous les services |
| **Open WebUI** | Interface de discussion avec l'IA locale |
| **Relais IA** | Allume le PC quand une question arrive et transmet la réponse |

**Accès à distance** — **Tailscale** pour l'administration, et un **tunnel Cloudflare** réservé aux projets que je veux rendre publics.

---

## Réseau

**Adresses IP fixes** — elles sont réservées sur la box Internet avec des **baux DHCP statiques** : chaque adresse MAC reçoit toujours la même adresse IP, sans rien configurer sur les machines.

**Loop Guard** — activé sur le switch. Si un câble crée une boucle, le port concerné est bloqué au lieu de laisser tout le réseau saturer.

![Activation de Loop Guard](./Images/03-switch-loop-guard.png)

**Simulation** — le réseau est reproduit dans **Cisco Packet Tracer 9.2.0** : [`Schema/schema_homelab.pkt`](./Schema/schema_homelab.pkt)

---

## IA locale à la demande

Une carte graphique permet de faire tourner une IA chez soi, sans envoyer ses données à l'extérieur. Mais laisser un PC allumé en permanence pour quelques questions par jour consomme beaucoup d'électricité.

→ **PC allumé en permanence écarté** — trop de consommation pour peu d'utilisation.

→ **Mise en veille écartée** — plus rapide à réveiller, mais je voulais un PC réellement éteint.

→ **Extinction complète choisie** — le PC est allumé à distance avec le **Wake-on-LAN**, uniquement quand une question arrive.

### Fonctionnement

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant W as Open WebUI (serveur)
    participant R as Relais (serveur)
    participant P as PC (Ollama)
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

Le PC ne s'éteint automatiquement que si **les trois conditions** sont réunies :

| Condition | But |
| --- | --- |
| Il a été allumé par le serveur | Ne jamais éteindre un PC allumé avec le bouton |
| Personne n'a touché au clavier ou à la souris | Ne jamais couper une utilisation en cours |
| Aucun modèle n'est chargé depuis 3 minutes | Laisser l'IA terminer |

En cas de doute (serveur injoignable, information manquante), le PC reste allumé.

**Scripts du serveur**

| Fichier | Rôle |
| --- | --- |
| [`ia_reveil.py`](./Scripts/Serveur/ia_reveil.py) | Relais en Python, sans dépendance externe |
| [`installer-relais.sh`](./Scripts/Serveur/installer-relais.sh) | Installe le relais comme service systemd |
| [`installer-webui.sh`](./Scripts/Serveur/installer-webui.sh) | Installe Open WebUI dans un conteneur Incus |

**Scripts du PC**

| Fichier | Rôle |
| --- | --- |
| [`installer-pc.ps1`](./Scripts/PC/installer-pc.ps1) | Configure le Wake-on-LAN, le pare-feu et les tâches planifiées |
| [`lancer-ollama.ps1`](./Scripts/PC/lancer-ollama.ps1) | Démarre Ollama avec Windows, sans ouvrir de session |
| [`gardien.ps1`](./Scripts/PC/gardien.ps1) | Éteint le PC quand les conditions sont réunies |
| [`presence.ps1`](./Scripts/PC/presence.ps1) | Détecte l'utilisation du clavier ou de la souris |
| [`desinstaller-pc.ps1`](./Scripts/PC/desinstaller-pc.ps1) | Supprime les tâches et la règle de pare-feu |

### Prérequis

- PC relié en **Ethernet**, avec une adresse IP réservée
- BIOS : **Wake on LAN** activé et **ErP** désactivé
- **Ollama** installé sur le PC, avec un modèle téléchargé
- Serveur sous Debian avec **Python 3**, et **Incus** pour Open WebUI

### Installation

**1. Sur le PC**, dans PowerShell en administrateur, avec l'adresse IP du serveur :

```powershell
cd Scripts\PC
powershell -ExecutionPolicy Bypass -File .\installer-pc.ps1 -ServeurIP XX.XX.XX.XX
```

Le script affiche à la fin l'adresse IP et l'adresse MAC du PC.

**2. Copier les scripts sur le serveur :**

```bash
scp -r Scripts/Serveur USER@XX.XX.XX.XX:relais-ia
```

**3. Sur le serveur**, avec l'adresse IP et l'adresse MAC du PC :

```bash
sudo bash ~/relais-ia/installer-relais.sh XX.XX.XX.XX XX:XX:XX:XX:XX:XX
bash ~/relais-ia/installer-webui.sh
```

Le premier compte créé dans Open WebUI devient administrateur. Il faut donc le créer dès la fin de l'installation.

### Test

PC éteint, depuis le serveur :

```bash
curl http://127.0.0.1:11435/api/generate -d '{"model":"NOM_DU_MODELE","prompt":"Dis bonjour","stream":false}'
```

Suivre le relais :

```bash
journalctl -u ia-reveil -f
```

### Résultats

Mesures avec le modèle **Qwen3.5 9B**, PC éteint au départ :

| Étape | Durée |
| --- | --- |
| Démarrage du PC, de Windows et d'Ollama | ≈ 62 s |
| Chargement du modèle | ≈ 57 s |
| Lecture de la question (premier lancement) | ≈ 21 s |
| Réflexion et réponse | ≈ 12 s |
| **Total pour la première question** | **≈ 2 min 30** |

Une fois le modèle chargé, l'IA écrit à environ **67 tokens par seconde**. Le PC s'éteint ensuite tout seul, environ 10 minutes après son allumage.

---

## Sécurité

| Mesure | Détail |
| --- | --- |
| **Aucun port ouvert** sur la box Internet | L'accès à distance passe uniquement par le VPN |
| **IA jamais exposée publiquement** | Ollama et le relais n'ont pas de mot de passe : ils ne passent pas par le tunnel |
| **Pare-feu du PC** | Seul le serveur peut joindre Ollama |
| **Relais filtré** | Il refuse les machines du réseau local et n'accepte que le serveur et ses conteneurs |
| **Actions limitées** | Le relais bloque le téléchargement, la création et la suppression de modèles |
| **Moindre privilège** | Le relais et Open WebUI tournent avec des comptes de service sans droits administrateur |
| **Isolation** | Open WebUI est installé dans son propre conteneur |
| **Dépôt anonymisé** | Aucun compte, adresse MAC ni mot de passe publié, et les adresses IP sont masquées dans les scripts et la documentation |

---

## Difficultés rencontrées

| Problème | Cause | Solution |
| --- | --- | --- |
| Ouvrir la page de discussion aurait allumé le PC | L'interface demande la liste des modèles à chaque ouverture | Le relais garde la liste en mémoire et n'allume le PC que pour une vraie question |
| L'IA devait répondre sans session ouverte | Ollama démarre normalement avec la session Windows | Lancement par une tâche planifiée au démarrage |
| Le PC ne s'éteignait pas tout seul | Une session était détectée alors que personne n'utilisait le PC | Détection de l'activité réelle du clavier et de la souris |
| Allumage à distance souvent bloqué par Windows | Le démarrage rapide n'éteint pas complètement le PC | Démarrage rapide désactivé |

---

## Perspectives d'évolution

- Réduire le temps de chargement du modèle avec un stockage plus rapide
- Relier l'IA locale à mes propres applications
- Ajouter un mini-PC pour les sauvegardes et les machines virtuelles
- Ajouter un client léger pour le DNS et la supervision
- Découvrir les VLAN

---

## Arborescence du dépôt

```
Y-LAB/
├── README.md
├── Images/
│   ├── 00-logo.png
│   ├── 01-topologie.png
│   ├── 02-services-serveur.png
│   └── 03-switch-loop-guard.png
├── Schema/
│   └── schema_homelab.pkt
└── Scripts/
    ├── PC/
    │   ├── desinstaller-pc.ps1
    │   ├── gardien.ps1
    │   ├── installer-pc.ps1
    │   ├── lancer-ollama.ps1
    │   └── presence.ps1
    └── Serveur/
        ├── ia_reveil.py
        ├── installer-relais.sh
        └── installer-webui.sh
```

---

## Conclusion

Ce projet me permet :
- d'héberger mes projets de développement chez moi
- d'administrer un serveur Linux et ses services
- de comprendre et configurer un réseau local
- d'utiliser une IA locale sans laisser un PC allumé en permanence
- d'automatiser des tâches avec Bash, Python et PowerShell

Y-LAB est appelé à évoluer : ce dépôt sera complété à chaque nouvelle étape.

---

*Réalisé par [yacinehrc](https://github.com/yacinehrc) — BTS SIO SLAM*
