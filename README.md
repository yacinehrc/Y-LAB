# Y-LAB

<p align="center">
  <img width="1493" height="640" alt="image" src="https://github.com/user-attachments/assets/e9809909-a87d-43d9-9c28-ade883c8d1b1" />

</p>

> **Y-LAB** est mon homelab : un réseau personnel pour héberger mes projets de développement et pratiquer l'administration système et réseau. Il repose sur un serveur **HP EliteDesk 800 G3 Mini**, un **PC Gamer & IA** et un switch manageable **Tenda TEG2205D**, avec une **IA locale à la demande** : le PC Gamer & IA est éteint, le HP EliteDesk 800 G3 Mini l'allume quand une question arrive, puis il s'éteint tout seul. L'ensemble est surveillé par **Y-LAB Monitor**, mon tableau de bord en Python relié au switch, qui sauvegarde mes données chaque nuit et me prévient sur Discord en cas de panne.

**Visiter le homelab en 3D : [y-lab.yacineharrache.fr](https://y-lab.yacineharrache.fr/)**

---

## Sommaire

- [Site web](#site-web)
- [Architecture](#architecture)
- [Matériel](#matériel)
- [Consommation électrique](#consommation-électrique)
- [Services hébergés sur le HP EliteDesk 800 G3 Mini](#services-hébergés-sur-le-hp-elitedesk-800-g3-mini)
  - [Schéma des services](#schéma-des-services)
  - [Installation des services](#installation-des-services)
  - [Services à venir](#services-à-venir)
- [Stockage](#stockage)
- [Réseau](#réseau)
- [IA locale à la demande](#ia-locale-à-la-demande)
  - [Fonctionnement](#fonctionnement)
  - [Prérequis](#prérequis)
  - [Installation](#installation)
  - [Test](#test)
  - [Résultats](#résultats)
- [Supervision : Y-LAB Monitor](#supervision--y-lab-monitor)
  - [L'idée](#lidée)
  - [Conception](#conception)
  - [Détection d'un nouvel appareil](#détection-dun-nouvel-appareil)
  - [Mes services](#mes-services)
  - [Internet](#internet)
  - [Suivi des machines](#suivi-des-machines)
  - [Allumer et éteindre une machine](#allumer-et-éteindre-une-machine)
  - [Assistant IA](#assistant-ia)
  - [Sauvegardes](#sauvegardes)
  - [Alertes Discord](#alertes-discord)
  - [Affichage sur le Stream Deck](#affichage-sur-le-stream-deck)
  - [Mesuré ou estimé](#mesuré-ou-estimé)
  - [Fichiers](#fichiers)
  - [Installation du monitor](#installation-du-monitor)
- [Sécurité](#sécurité)
- [Difficultés rencontrées](#difficultés-rencontrées)
- [Perspectives d'évolution](#perspectives-dévolution)
- [Arborescence du dépôt](#arborescence-du-dépôt)
- [Conclusion](#conclusion)

---

## Site web

[![Le rack Y-LAB en 3D](./Images/07-site-3d.jpg)](https://y-lab.yacineharrache.fr/)

[**y-lab.yacineharrache.fr**](https://y-lab.yacineharrache.fr/) présente le homelab en 3D. Le rack se démonte pièce par pièce au défilement, puis chaque machine peut être observée de près. Le site montre aussi le réseau, les services et une estimation de la consommation électrique.

Il présente le homelab **complet**, avec les machines à venir.

---

## Architecture

![Schéma du homelab](./Images/01-topologie.png)

| Machine | Port | Rôle | Adresse IP | Fonctionnement | État |
| --- | --- | --- | --- | --- | --- |
| **Switch Tenda TEG2205D** | – | Relie toutes les machines en filaire | `192.168.1.30` | Allumé en permanence | En service |
| **Box Internet** | 1 | Accès à Internet et serveur DHCP | `192.168.1.1` | Allumée en permanence | En service |
| **HP EliteDesk 800 G3 Mini** | 2 | Projets, dépôts Git, fichiers, films, supervision et relais IA | `192.168.1.16` | Allumé en permanence | En service |
| **Dell Wyse 3040** | 3 | DNS et surveillance des services | `192.168.1.17` | Allumé en permanence | À venir |
| **Lenovo ThinkCentre M700 Tiny** | 4 | Labo Active Directory | `192.168.1.18` | Allumé à la demande | À venir |
| **PC Gamer & IA** | 5 | Développement, jeux et IA locale | `192.168.1.21` | Allumé à la demande | En service |

Le schéma ci-dessus montre les machines en service. Voici le homelab complet :

```mermaid
flowchart TB
    B["Box Internet<br/>192.168.1.1"]
    S["Switch Tenda TEG2205D<br/>192.168.1.30"]
    H["HP EliteDesk 800 G3 Mini<br/>192.168.1.16"]
    W["Dell Wyse 3040<br/>192.168.1.17"]
    L["Lenovo M700 Tiny<br/>192.168.1.18"]
    P["PC Gamer & IA<br/>192.168.1.21"]
    D[("DAS<br/>3 × 1 To")]
    B -- "port 1" --- S
    S -- "port 2" --- H
    S -. "port 3" .- W
    S -. "port 4" .- L
    S -- "port 5" --- P
    H -- "USB" --- D
```

En pointillés : à venir.

> Dans les scripts et les commandes, remplacer `XX.XX.XX.XX` par l'adresse IP, `XX:XX:XX:XX:XX:XX` par l'adresse MAC et `USER` par le compte utilisateur.

---

## Matériel

### HP EliteDesk 800 G3 Mini

| Élément | Détail |
| --- | --- |
| **Processeur** | Intel Core i5-6500 (4 cœurs) |
| **Mémoire** | 8 Go DDR4 |
| **Stockage** | SSD SATA 256 Go |
| **Stockage externe** | DAS Cenmate 3 baies en USB, 3 disques de 1 To |
| **Réseau** | Ethernet Gigabit et Wi-Fi |
| **Système** | Debian 13 |

### Dell Wyse 3040 (à venir)

| Élément | Détail |
| --- | --- |
| **Processeur** | Intel Atom x5, sans ventilateur |
| **Mémoire** | 2 Go |
| **Système** | Debian 13 |

### Lenovo ThinkCentre M700 Tiny (à venir)

| Élément | Détail |
| --- | --- |
| **Processeur** | Intel Core i3-6100T |
| **Mémoire** | 16 Go |
| **Stockage** | SSD |
| **Système** | Proxmox VE |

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

### Rack imprimé en 3D

Le rack en **PLA** est conçu pour les trois mini-PC, le DAS, le switch et leurs alimentations : 17 pièces qui s'emboîtent, sans une seule vis. Le PC Gamer & IA reste à l'extérieur.

---

## Consommation électrique

Seul le strict minimum reste allumé. Le reste est réveillé à la demande.

| Machine | Puissance estimée |
| --- | --- |
| **HP EliteDesk 800 G3 Mini** | ≈ 14 W au repos |
| **Dell Wyse 3040** | ≈ 3,3 W au repos |
| **Switch Tenda TEG2205D** | ≈ 3 W au repos |
| **Lenovo M700 Tiny et DAS** | ≈ 40 W pendant une session de labo |

| Scénario pour décembre 2026 | Coût estimé |
| --- | --- |
| **À la demande** : 2,5 h de labo et 2 h d'IA par jour | **6,39 €** (32 kWh) |
| **Tout allumé**, 24 h/24 | 17,39 € |

Ces chiffres décrivent le homelab complet, avec les machines à venir, et ont été calculés avec le DAS relié au Lenovo. Ce sont des estimations, à affiner au wattmètre, avec le Tarif Bleu EDF option Base à 0,2001 € TTC le kWh, hors abonnement. Le [site](https://y-lab.yacineharrache.fr/) permet de changer les durées d'utilisation.

---

## Services hébergés sur le HP EliteDesk 800 G3 Mini

| Service | Rôle |
| --- | --- |
| [**Cockpit**](https://cockpit-project.org/) | Administration du HP EliteDesk 800 G3 Mini depuis le navigateur |
| [**Incus**](https://linuxcontainers.org/incus/) | Conteneurs et machines virtuelles, pour isoler les projets |
| [**Dev Studio**](https://dev-studio.yacineharrache.fr/) | Mon environnement de développement : création d'applications web, simulation de requêtes HTTP, envoi de mes dépôts sur GitHub ou Gitea, possibilité de mettre des sites en ligne via un tunnel Cloudflare |
| [**Gitea**](https://about.gitea.com/) | Hébergement de mes dépôts Git en local |
| [**Beszel**](https://beszel.dev/) | Supervision : processeur, mémoire, disque et réseau |
| [**Y-LAB Monitor**](#supervision--y-lab-monitor) | Mon tableau de bord en Python : ports du switch, nouveaux appareils, machines, électricité, accès à tous les services, sauvegardes et alertes Discord |
| **Tableau de bord** | Page d'accueil qui regroupe les accès à tous les services |
| [**Open WebUI**](https://openwebui.com/) | Interface de discussion avec l'IA locale |
| [**Vaultwarden**](https://github.com/dani-garcia/vaultwarden) | Gestionnaire de mots de passe |
| [**Jellyfin**](https://jellyfin.org/) | Films et séries |
| [**qBittorrent**](https://www.qbittorrent.org/) | Téléchargement de fichiers par BitTorrent |
| [**FileBrowser Quantum**](https://filebrowserquantum.com/) | Mes fichiers dans le navigateur |
| [**ONLYOFFICE Docs**](https://www.onlyoffice.com/) | Édition des documents Word, Excel et PowerPoint, depuis FileBrowser |
| **Relais IA** | Allume le PC Gamer & IA quand une question arrive et transmet la réponse |

**Accès à distance** — [**Tailscale**](https://tailscale.com/) pour l'administration, et un [**tunnel Cloudflare**](https://developers.cloudflare.com/cloudflare-one/) réservé aux projets que je veux rendre publics. Vaultwarden, FileBrowser et ONLYOFFICE sont accessibles en HTTPS avec [**Tailscale Serve**](https://tailscale.com/kb/1312/serve), uniquement depuis mes appareils reliés au VPN.

### Schéma des services

Chaque installation a son propre conteneur Incus. FileBrowser et ONLYOFFICE partagent le même, car ils travaillent ensemble.

```mermaid
flowchart LR
    A["Mes appareils"]
    subgraph HP["HP EliteDesk 800 G3 Mini"]
        T["Tailscale Serve<br/>HTTPS"]
        subgraph C1["Conteneur Incus : coffre"]
            V["Vaultwarden<br/>Docker"]
        end
        subgraph C2["Conteneur Incus : documents"]
            F["FileBrowser Quantum<br/>systemd"]
            O["ONLYOFFICE Docs<br/>Docker"]
        end
        subgraph C3["Conteneur Incus : jellyfin"]
            J["Jellyfin<br/>paquet officiel"]
        end
        subgraph C4["Conteneur Incus : qbittorrent"]
            Q["qBittorrent<br/>systemd"]
        end
        D[("Stockage mergerfs<br/>3 × 1 To")]
    end
    A -- "Tailscale" --> T
    T --> V
    T --> F
    T --> O
    A -- "réseau local" --> J
    A -- "réseau local" --> Q
    F <-- "secret JWT" --> O
    F -- "lecture et écriture" --> D
    J -- "lecture seule" --> D
    Q -- "lecture et écriture" --> D
    A -- "Samba" --> D
```

### Installation des services

| Fichier | Rôle |
| --- | --- |
| [`coffre.sh`](./Scripts/Services/coffre.sh) | Installe Vaultwarden, puis ferme les inscriptions |
| [`jellyfin.sh`](./Scripts/Services/jellyfin.sh) | Installe Jellyfin et lui donne accès aux films en lecture seule |
| [`qbittorrent.sh`](./Scripts/Services/qbittorrent.sh) | Installe qBittorrent, après Jellyfin |
| [`documents.sh`](./Scripts/Services/documents.sh) | Installe FileBrowser Quantum et ONLYOFFICE Docs, puis les relie |

**Prérequis** — HP EliteDesk 800 G3 Mini sous Debian avec **Incus** et **Tailscale** (MagicDNS et certificats HTTPS activés), et le [stockage](#stockage) monté sur `/srv/stockage`.

**1. Copier les scripts sur le HP EliteDesk 800 G3 Mini :**

```bash
scp -r Scripts/Services USER@XX.XX.XX.XX:services
```

**2. Sur le HP EliteDesk 800 G3 Mini**, avec le compte qui doit garder l'accès aux fichiers :

```bash
cd ~/services
sudo bash coffre.sh
sudo bash jellyfin.sh USER
sudo bash qbittorrent.sh USER
sudo bash documents.sh USER
```

Chaque script affiche l'adresse du service à la fin. `documents.sh` et `qbittorrent.sh` affichent aussi le mot de passe du compte `admin`, une seule fois. Si `jellyfin.sh` est relancé, relancer ensuite `qbittorrent.sh` pour lui rendre ses droits sur les dossiers.

**3. Fermer les inscriptions de Vaultwarden**, dès que le compte est créé :

```bash
sudo bash coffre.sh fermer
```

Pour mettre à jour Vaultwarden, relancer aussi `sudo bash coffre.sh fermer`. Sans `fermer`, le script ouvre de nouveau les inscriptions.

### Services à venir

| Service | Machine | Rôle |
| --- | --- | --- |
| [**Pi-hole**](https://pi-hole.net/) | Dell Wyse 3040 | DNS et blocage des publicités |
| [**Gatus**](https://gatus.io/) | Dell Wyse 3040 | Vérifie que chaque service répond |
| [**Proxmox VE**](https://www.proxmox.com/) | Lenovo ThinkCentre M700 Tiny | Machines virtuelles du labo |
| **Active Directory** | Lenovo ThinkCentre M700 Tiny | Deux contrôleurs de domaine et un client Windows 11 |

---

## Stockage

Les 3 disques de 1 To du DAS sont réunis avec [**mergerfs**](https://trapexit.github.io/mergerfs/) : ils apparaissent comme un seul espace, partagé sur le réseau avec [**Samba**](https://www.samba.org/).

| Dossier | Utilisé par |
| --- | --- |
| `/srv/stockage/media` | Jellyfin en lecture seule, et qBittorrent |
| `/srv/stockage/documents` | FileBrowser et ONLYOFFICE |

**Limite** — mergerfs n'apporte **aucune redondance**. Si un disque tombe en panne, les fichiers qui étaient dessus sont perdus. Les [sauvegardes](#sauvegardes) sont aussi sur un disque du DAS : elles protègent les ordinateurs, pas le DAS lui-même.

---

## Réseau

Réseau `192.168.1.0/24`, masque `255.255.255.0`, passerelle `192.168.1.1`.

**Adresses IP fixes** — elles sont réservées sur la Box Internet avec des **baux DHCP statiques** : chaque adresse MAC reçoit toujours la même adresse IP, sans rien configurer sur les machines.

**Loop Guard** — activé sur le switch. Si un câble crée une boucle, le port concerné est bloqué au lieu de laisser tout le réseau saturer.

![Activation de Loop Guard](./Images/02-switch-loop-guard.png)

**Simulation** — le réseau est reproduit dans **Cisco Packet Tracer 9.2.0** : [`Schema/schema_homelab.pkt`](./Schema/schema_homelab.pkt)

Configuration du switch en ligne de commande :

![Configuration du switch en ligne de commande](./Images/03-switch-cli.png)

Test depuis le PC Gamer & IA : la Box Internet, le HP EliteDesk 800 G3 Mini et le switch répondent au `ping`.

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

## Supervision : Y-LAB Monitor

**Y-LAB Monitor** est mon propre tableau de bord de supervision. Il montre en direct ce qui est branché sur le switch, l'état de chaque machine et de chaque service, et la consommation électrique estimée. Il sauvegarde mes données chaque nuit, répond à mes questions avec l'IA locale et me prévient sur Discord en cas de panne. Je peux le consulter depuis le navigateur du PC Gamer & IA et sur mon Stream Deck.

<img width="1903" height="956" alt="image" src="https://github.com/user-attachments/assets/bf015ab3-6dcb-4062-961d-c85ea7c5bae5" />

### L'idée

Les outils de supervision classiques affichent les machines qu'on leur a déclarées. Je voulais l'inverse : **brancher un câble et voir l'appareil apparaître tout seul**. Le switch sait déjà quel appareil se trouve sur quel port. J'ai donc relié un script Python à son interface d'administration pour lui poser la question en continu.

→ **Liste de machines écrite à la main écartée** — il faudrait la modifier à chaque changement.

→ **Simple balayage du réseau écarté** — il trouve les adresses IP, mais pas le port du switch.

→ **Lecture directe du switch choisie** — il donne l'adresse MAC, le port, l'état du câble et le débit.

### Conception

```mermaid
flowchart LR
    S["Switch Tenda TEG2205D"]
    A1["Agent Linux<br/>agent.py"]
    A2["Agent Windows<br/>agent.ps1"]
    subgraph HP["HP EliteDesk 800 G3 Mini"]
        M["Serveur Y-LAB Monitor<br/>server.py"]
        D[("SQLite")]
    end
    W["Navigateur du PC Gamer & IA"]
    K["Stream Deck<br/>page Homelab"]
    M -- "lit les ports et les adresses MAC" --> S
    A1 -- "envoie ses mesures" --> M
    A2 -- "envoie ses mesures" --> M
    M <--> D
    M -- "mise à jour en direct" --> W
    M -- "résumé" --> K
    M -- "pannes" --> C["Discord"]
    M -- "questions" --> R["Relais IA"]
    M -- "chaque nuit" --> B["Sauvegarde<br/>disque du DAS"]
```

| Partie | Rôle |
| --- | --- |
| **Serveur** (`server.py`) | Interroge le switch, reçoit les mesures, garde 14 jours d'historique et fournit la page web |
| **Services** (`services.py`) | Garde la liste des services, trouve leur logo et vérifie qu'ils répondent |
| **Assistant** (`ia.py`) | Pose les questions à l'IA locale à travers le relais, avec un relevé de l'état du homelab |
| **Alertes** (`alertes.py`) | Détecte les pannes et envoie les messages sur Discord |
| **Alimentation** (`allumage.py`) | Allume les machines par Wake-on-LAN, les éteint et les redémarre |
| **Nuit** (`nuit.py`) | Lance les sauvegardes à 3 h et envoie le résumé à 8 h |
| **Sauvegarde** (`sauvegarde.py`) | Service séparé qui écrit les versions sur le disque du DAS |
| **Internet** (`internet.py`) | Mesure la connexion, les coupures et le débit |
| **Tâches** (`taches.py`) | Transmet les ordres aux agents et suit leur résultat |
| **Agents** (`agent.py`, `agent.ps1`) | Installés sur chaque machine, ils envoient leurs mesures et exécutent les ordres autorisés |
| **Page web** (`web/index.html`) | Affiche le switch, ses câbles et les machines, en HTML, CSS et JavaScript sans framework |
| **Stream Deck** | Affiche un résumé sur la page Homelab de mon projet [StreamDeck Python](https://github.com/yacinehrc/StreamDeck_Python) |

Le serveur et l'agent Linux n'utilisent que la **bibliothèque standard de Python** : aucun module à installer avec `pip`.

### Détection d'un nouvel appareil

```mermaid
sequenceDiagram
    participant N as Nouvel appareil
    participant S as Switch
    participant M as Y-LAB Monitor
    participant E as PC et Stream Deck
    N->>S: Branchement du câble
    loop Toutes les 3 s (15 s si aucun écran n'est ouvert)
        M->>S: Lecture des ports et des adresses MAC
        S-->>M: Adresse MAC et numéro de port
    end
    Note over M: Adresse MAC inconnue sur un port
    M-->>E: Alerte « Nouvel appareil »
    E->>M: Je lui donne un nom
```

1. **Connexion** — le script se connecte au switch comme le fait sa page d'administration, puis garde la session ouverte.
2. **Lecture** — il récupère trois informations : les caractéristiques du switch, l'état des ports et la table des adresses MAC.
3. **Comparaison** — il compare le résultat avec les appareils déjà connus. Une adresse MAC jamais vue sur un port déclenche une alerte, un appareil connu qui revient est noté dans l'historique.
4. **Identification** — il cherche l'adresse IP dans la table ARP, le nom de la machine et le fabricant de la carte réseau.
5. **Affichage** — l'alerte s'ouvre sur les écrans connectés, et je peux nommer l'appareil.

Au tout premier lancement, les appareils déjà branchés sont enregistrés sans alerte.

Le port qui mène à la Box Internet regroupe tous les appareils situés derrière elle, par exemple ceux en Wi-Fi. Ils ne déclenchent pas d'alerte, sauf si l'option est activée.

### Mes services

La barre de gauche contient trois menus dépliables : **Services**, **Sauvegardes** et **Internet**. Le titre ouvre la page, et une pastille rouge compte les problèmes.

Une pastille verte indique que le service répond, une rouge qu'il ne répond pas, avec la raison au survol. Tout se modifie dans la page : nom, adresse, logo et ordre.

Un service hébergé sur le serveur est ouvert avec l'adresse utilisée pour afficher le tableau de bord. Les liens fonctionnent donc chez moi comme par Tailscale.

La page **Services** affiche la disponibilité de chaque service sur 30 jours et permet de redémarrer ceux qui sont autorisés. SSH et le réseau n'en font pas partie, pour ne pas perdre l'accès au serveur.

### Internet

La connexion est mesurée une fois par minute. La page montre le temps de réponse, les coupures et le débit, avec un test automatique chaque matin.

### Suivi des machines

La fiche d'une machine sous Linux affiche aussi :

- les **mises à jour** Debian en attente, recherchées toutes les 6 heures et installées seulement après un clic
- les **conteneurs Incus**, à démarrer, arrêter ou redémarrer
- les **services** du système et leur état
- les **connexions SSH** acceptées et refusées des dernières 24 heures

La **consommation électrique** est détaillée mois par mois, avec un budget mensuel à définir.

### Allumer et éteindre une machine

Chaque machine a un bouton d'alimentation sur sa carte : vert si elle est allumée, gris si elle est éteinte.

- **Allumer** — le serveur envoie le signal Wake-on-LAN pendant 3 minutes, ou jusqu'à ce que la machine réponde. Elle doit être branchée en Ethernet
- **Éteindre ou redémarrer** — après une confirmation, l'agent de la machine reçoit l'ordre en réponse à sa mesure suivante. Aucun port n'est ouvert pour cela sur les machines
- **Pas de fausse alerte** — une extinction demandée ici n'envoie rien sur Discord. Un redémarrage qui ne revient pas au bout de 7 minutes déclenche une alerte

Le serveur du tableau de bord ne peut pas se rallumer lui-même.

### Assistant IA

Le bouton « Demander à l'IA » ouvre une discussion avec l'IA locale, à travers le [relais](#ia-locale-à-la-demande). Chaque question part avec un relevé du homelab : services, machines, températures, switch, électricité et journal.

- **Ouvrir le panneau n'allume pas le PC Gamer & IA**, seule une question l'allume
- **L'IA propose, je confirme** : elle peut suggérer d'ouvrir, d'ajouter ou de modifier un service, ou de renommer un appareil ou un port. Rien ne change sans un clic
- **Actions limitées** : elle ne peut rien supprimer, redémarrer ou installer

### Sauvegardes

Chaque nuit à 3 h, les ordinateurs sont copiés l'un après l'autre sur un disque du DAS.

| Ordinateur | Contenu |
| --- | --- |
| **HP EliteDesk 800 G3 Mini** | Sites, Gitea, bases MariaDB, conteneurs Incus (dont Vaultwarden) et réglages du système |
| **PC Gamer & IA** | Dossiers choisis dans la page Sauvegardes |

- **Versions** — la dernière de chaque jour sur 7 jours, puis de chaque semaine sur 4 semaines. Un fichier inchangé n'occupe la place qu'une fois
- **PC éteint** — il est réveillé pour la sauvegarde, puis éteint à la fin si personne ne l'utilise. S'il ne répond pas, ce n'est pas compté comme un échec
- **Fichiers protégés** — un ordinateur peut lire ses sauvegardes sur le réseau, mais pas les modifier. Les réglages, les bases MariaDB et les conteneurs sont réservés à l'administrateur
- **Disque absent** — la sauvegarde est refusée si le disque n'est pas monté, pour ne pas remplir celui du système

> La sauvegarde du PC Gamer & IA est développée, mais pas encore testée en conditions réelles.

### Alertes Discord

Un message arrive sur Discord quand quelque chose tombe en panne, puis un autre quand c'est réparé, avec la durée de la panne.

| Alerte | Seuil | Envoyée après |
| --- | --- | --- |
| **Service** | Il ne répond plus | ≈ 1 min |
| **Machine toujours allumée** | Son agent ne répond plus | ≈ 1 min |
| **Température critique** | Processeur et carte graphique 90 °C, NVMe 75 °C, disque 50 °C (réglable) | ≈ 1 min |
| **Disque fragile** | Il montre des signes de panne | ≈ 1 min |
| **Disque presque plein** | 90 % | ≈ 1 min |
| **Switch** | Il n'est plus lisible | ≈ 2 min |
| **Relais IA** | Il ne répond plus | ≈ 2 min |
| **Sauvegarde** | Elle a échoué ou elle est incomplète | À la fin de la sauvegarde |
| **Internet** | Coupure de plus d'une minute | Au retour de la connexion |
| **Appareil inconnu** | Il arrive pour la première fois sur le réseau | ≈ 1 min |
| **Budget électricité** | 80 %, puis 100 % du budget du mois | ≈ 10 min |

**Résumé du matin** — un message arrive à 8 h avec les sauvegardes, les pannes, Internet, l'état des machines et l'électricité de la veille. Il est préparé par le serveur, sans allumer le PC Gamer & IA.

→ **Alerter pour chaque machine éteinte écarté** — le PC Gamer & IA s'éteint exprès, j'aurais reçu un message à chaque fois.

→ **Machines toujours allumées choisies** — seules celles qui sont cochées déclenchent une alerte. Par défaut, ce sont les machines sous Linux.

Le délai évite un message pour un simple redémarrage, et chaque type d'alerte peut être désactivé.

**Limite** — si le HP EliteDesk 800 G3 Mini s'éteint ou perd Internet, il ne peut pas prévenir sur le moment. Après une coupure Internet, les messages partent au retour de la connexion. Après un arrêt de plus de 5 minutes, il indique combien de temps il a duré.

**Activation :**

1. Dans Discord : **Modifier le salon**, **Intégrations**, **Webhooks**, **Nouveau webhook**, puis **Copier l'URL**
2. Dans le tableau de bord : **Activer les alertes**, coller le lien, puis **Envoyer un test**

> Ce lien permet à n'importe qui d'écrire dans le salon. Il reste sur le serveur et ne doit jamais être publié.

### Affichage sur le Stream Deck

![Page Homelab du Stream Deck](./Images/06-monitor-streamdeck.png)

Le [Stream Deck](https://github.com/yacinehrc/StreamDeck_Python) est un écran tactile piloté par un script Python sur le PC Gamer & IA. Sa page Homelab demande un résumé au serveur : totaux, ports du switch, électricité et température de chaque composant. Les alertes de nouvel appareil y arrivent aussi.

### Mesuré ou estimé

| Donnée | Origine |
| --- | --- |
| **Processeur, mémoire, disques, réseau** | Mesurés par l'agent |
| **Températures** | Sondes du matériel. Sans sonde, rien n'est inventé |
| **Électricité du processeur et de la carte graphique** | Mesurée quand le matériel le permet |
| **Électricité du reste de la machine** | Estimée : carte mère, disques et pertes de l'alimentation |

Un wattmètre reste la référence : la valeur relevée peut être saisie à la main et remplace alors l'estimation.

### Fichiers

| Fichier | Rôle |
| --- | --- |
| [`server.py`](./Scripts/Y-LAB-Monitor/server.py) | Serveur : lecture du switch, détection, historique et page web |
| [`services.py`](./Scripts/Y-LAB-Monitor/services.py) | Liste des services, logos et vérification |
| [`ia.py`](./Scripts/Y-LAB-Monitor/ia.py) | Assistant relié à l'IA locale |
| [`alertes.py`](./Scripts/Y-LAB-Monitor/alertes.py) | Alertes Discord |
| [`allumage.py`](./Scripts/Y-LAB-Monitor/allumage.py) | Allumage, extinction et redémarrage des machines |
| [`nuit.py`](./Scripts/Y-LAB-Monitor/nuit.py) | Sauvegardes de la nuit et résumé du matin |
| [`sauvegarde.py`](./Scripts/Y-LAB-Monitor/sauvegarde.py) | Service de sauvegarde et gestion des versions |
| [`internet.py`](./Scripts/Y-LAB-Monitor/internet.py) | Coupures et débit de la connexion |
| [`taches.py`](./Scripts/Y-LAB-Monitor/taches.py) | Ordres envoyés aux agents |
| [`agent.py`](./Scripts/Y-LAB-Monitor/agent.py) | Agent Linux |
| [`agent.ps1`](./Scripts/Y-LAB-Monitor/agent.ps1) | Agent Windows |
| [`install-serveur.sh`](./Scripts/Y-LAB-Monitor/install-serveur.sh) | Installe le serveur comme service systemd |
| [`install-agent.sh`](./Scripts/Y-LAB-Monitor/install-agent.sh) | Installe l'agent sur Linux |
| [`install-agent.ps1`](./Scripts/Y-LAB-Monitor/install-agent.ps1) | Installe l'agent sur Windows |
| [`Demarrer-Windows.bat`](./Scripts/Y-LAB-Monitor/Demarrer-Windows.bat) | Lance le serveur sur Windows, sans installation |
| [`Installer-agent-Windows.bat`](./Scripts/Y-LAB-Monitor/Installer-agent-Windows.bat) | Lance l'installation de l'agent Windows |
| [`web/`](./Scripts/Y-LAB-Monitor/web) | Page web, police [Rubik](https://fonts.google.com/specimen/Rubik) et logos [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons), avec leurs licences |
| [`README.md`](./Scripts/Y-LAB-Monitor/README.md) | Guide d'utilisation et dépannage |

### Installation du monitor

Le switch doit être un **Tenda TEG2205D** (testé avec le firmware V64.47.11.70). Un autre modèle demanderait d'adapter la classe `TendaSwitch`. Sans switch compatible, le reste fonctionne avec un simple balayage du réseau.

**1. Copier le dossier sur le HP EliteDesk 800 G3 Mini :**

```bash
scp -r Scripts/Y-LAB-Monitor USER@XX.XX.XX.XX:ylab-monitor
```

**2. Sur le HP EliteDesk 800 G3 Mini :**

```bash
cd ~/ylab-monitor
sudo bash install-serveur.sh
```

Le script demande un mot de passe pour le tableau de bord, puis l'adresse IP et le mot de passe du switch, et le disque où mettre les sauvegardes. La page est ensuite disponible sur `http://XX.XX.XX.XX:8099`.

**3. Ajouter une machine** — ouvrir sa fiche dans le tableau de bord, copier la commande Linux ou Windows affichée, puis la lancer sur la machine.

**Mettre à jour** — copier la nouvelle version, puis relancer `sudo bash install-serveur.sh`. Les noms, les mots de passe et l'historique sont conservés. Relancer aussi la commande d'installation de l'agent sur les autres machines.

Suivre le serveur :

```bash
journalctl -u ylab-monitor -f
```

---

## Sécurité

| Mesure | Détail |
| --- | --- |
| **Aucun port ouvert** sur la Box Internet | L'accès à distance passe uniquement par le VPN |
| **Pare-feu du PC Gamer & IA** | Seul le HP EliteDesk 800 G3 Mini peut joindre Ollama |
| **Relais filtré** | Il refuse les machines du réseau local et n'accepte que le HP EliteDesk 800 G3 Mini et ses conteneurs |
| **Actions limitées** | Le relais bloque le téléchargement, la création et la suppression de modèles |
| **Moindre privilège** | Le relais et Open WebUI tournent avec des comptes de service sans droits administrateur |
| **Isolation** | Open WebUI, Vaultwarden, Jellyfin, qBittorrent et l'ensemble FileBrowser et ONLYOFFICE ont chacun leur conteneur Incus, non privilégié |
| **HTTPS privé** | Vaultwarden, FileBrowser et ONLYOFFICE passent par Tailscale Serve, jamais par Internet |
| **Coffre fermé** | Les inscriptions et les invitations de Vaultwarden sont désactivées |
| **Films en lecture seule** | Jellyfin ne peut ni modifier ni supprimer un fichier du stockage |
| **Lien FileBrowser et ONLYOFFICE** | Protégé par un secret JWT, créé pendant l'installation |
| **Switch en lecture seule** | Y-LAB Monitor se connecte et lit, il ne modifie aucun réglage |
| **Tableau de bord protégé** | Mot de passe haché, blocage après 5 essais, jamais exposé sur Internet |
| **Jetons séparés** | Les agents et le Stream Deck ont chacun leur jeton : celui du Stream Deck lit le résumé et nomme un appareil, rien de plus |
| **Agent limité** | Il n'exécute qu'une liste fixe d'ordres, donnés depuis le tableau de bord après connexion |
| **Sauvegardes protégées** | Elles appartiennent à l'administrateur, et chaque copie d'un ordinateur utilise un accès à usage unique |
| **Lien Discord protégé** | Il reste sur le serveur et n'est jamais renvoyé à la page web |
| **IA sans pouvoir direct** | Elle propose une action, qui n'est exécutée qu'après une confirmation |
| **Secrets hors du dépôt** | Mots de passe, jetons, lien Discord et base de données restent sur le serveur, exclus par `.gitignore` |

---

## Difficultés rencontrées

| Problème | Cause | Solution |
| --- | --- | --- |
| Ouvrir la page de discussion aurait allumé le PC Gamer & IA | L'interface demande la liste des modèles à chaque ouverture | Le relais garde la liste en mémoire et n'allume le PC Gamer & IA que pour une vraie question |
| L'IA devait répondre sans session ouverte | Ollama démarre normalement avec la session Windows | Lancement par une tâche planifiée au démarrage |
| Le PC Gamer & IA ne s'éteignait pas tout seul | La détection de session ne suffisait pas pour savoir s'il était utilisé | Détection de l'activité réelle du clavier et de la souris |
| Allumage à distance souvent bloqué par Windows | Le démarrage rapide n'éteint pas complètement le PC Gamer & IA | Démarrage rapide désactivé |
| Aucune API documentée pour lire le switch | L'administration passe uniquement par sa page web | Le script reprend les mêmes requêtes que cette page |
| Un mauvais mot de passe pouvait verrouiller le switch | Le switch se bloque après plusieurs échecs | Le script s'arrête au premier refus et l'affiche |
| Un appareil silencieux semblait débranché | Le switch oublie une adresse MAC après quelques minutes sans trafic | L'appareil est conservé tant que l'état de son câble ne change pas |
| Chercher les adresses IP pouvait réveiller une machine éteinte | Le balayage envoie un paquet à chaque adresse | Les machines connues et éteintes sont ignorées |
| Une alerte serait partie à chaque extinction du PC Gamer & IA | Il s'éteint volontairement après chaque utilisation de l'IA | Seules les machines cochées « toujours allumées » déclenchent une alerte |
| Docker pouvait se bloquer dans un conteneur Incus | Le conteneur n'a pas tous les droits sur le réseau | Réseau `host` dans le conteneur et imbrication activée (`security.nesting`) |
| Un conteneur non privilégié ne pouvait pas écrire sur le stockage | Ses identifiants sont décalés par rapport à ceux du serveur | Dossier donné à l'identifiant décalé du conteneur, avec un groupe commun |
| Le bouton Fermer de FileBrowser couvrait la barre d'ONLYOFFICE | Les deux interfaces utilisent la même zone de l'écran | Bouton déplacé avec une feuille de style |

---

## Perspectives d'évolution

Le HP EliteDesk 800 G3 Mini reste allumé en permanence sous Debian. Le Wyse et le Lenovo ne sont pas encore installés.

- Réduire le temps de chargement du modèle avec un stockage plus rapide
- Relier l'IA locale à mes propres applications
- Ajouter un Dell Wyse 3040, allumé en permanence : Pi-hole et Gatus
- Ajouter un Lenovo ThinkCentre M700 Tiny sous Proxmox VE, allumé à la demande : labo Active Directory
- Tester la sauvegarde du PC Gamer & IA en conditions réelles
- Mesurer la consommation réelle au wattmètre

---

## Arborescence du dépôt

```
Y-LAB/
├── .gitattributes
├── .gitignore
├── README.md
├── Images/
│   ├── 00-logo.png
│   ├── 01-topologie.png
│   ├── 02-switch-loop-guard.png
│   ├── 03-switch-cli.png
│   ├── 04-test-ping.png
│   ├── 05-monitor-web.png
│   ├── 06-monitor-streamdeck.png
│   └── 07-site-3d.jpg
├── Schema/
│   └── schema_homelab.pkt
└── Scripts/
    ├── HP-EliteDesk-800-G3-Mini/
    │   ├── ia_reveil.py
    │   ├── installer-relais.sh
    │   └── installer-webui.sh
    ├── PC-Gamer-IA/
    │   ├── desinstaller-pc.ps1
    │   ├── gardien.ps1
    │   ├── installer-pc.ps1
    │   ├── lancer-ollama.ps1
    │   └── presence.ps1
    ├── Services/
    │   ├── coffre.sh
    │   ├── documents.sh
    │   ├── jellyfin.sh
    │   └── qbittorrent.sh
    └── Y-LAB-Monitor/
        ├── Demarrer-Windows.bat
        ├── Installer-agent-Windows.bat
        ├── README.md
        ├── agent.ps1
        ├── agent.py
        ├── alertes.py
        ├── allumage.py
        ├── ia.py
        ├── install-agent.ps1
        ├── install-agent.sh
        ├── install-serveur.sh
        ├── internet.py
        ├── nuit.py
        ├── sauvegarde.py
        ├── server.py
        ├── services.py
        ├── taches.py
        └── web/
            ├── favicon.ico
            ├── favicon.svg
            ├── icon-180.png
            ├── index.html
            ├── logos/
            ├── rubik-LICENSE.txt
            └── rubik.woff2
```

---

## Conclusion

Ce projet me permet :
- d'héberger mes projets de développement chez moi
- d'administrer un serveur Linux et ses services
- d'isoler mes services dans des conteneurs, avec Incus et Docker
- de garder mes mots de passe, mes documents et mes films chez moi
- de comprendre et configurer un réseau local
- d'utiliser une IA locale sans laisser le PC Gamer & IA allumé en permanence
- de superviser mon réseau avec un outil que j'ai conçu, et d'être prévenu en cas de panne
- de sauvegarder mes données automatiquement chaque nuit
- d'automatiser des tâches avec Bash, Python et PowerShell

Y-LAB est appelé à évoluer : ce dépôt sera complété à chaque nouvelle étape.

---

*Réalisé par [Yacine Harrache](https://github.com/yacinehrc) — Étudiant en 2ème année de BTS SIO SLAM | EPSI Lille*
