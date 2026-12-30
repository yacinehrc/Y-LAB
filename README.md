# Y-LAB

<p align="center">
  <img width="1493" height="640" alt="image" src="https://github.com/user-attachments/assets/e9809909-a87d-43d9-9c28-ade883c8d1b1" />

</p>

> **Y-LAB** est mon homelab : un réseau personnel pour héberger mes projets de développement et pratiquer l'administration système et réseau. Il repose sur un serveur **HP EliteDesk 800 G3 Mini**, un **Dell Wyse 3040**, un **PC Gamer & IA** et un switch manageable **Tenda TEG2205D**. L'**IA locale** n'allume le PC Gamer & IA que lorsqu'une question arrive, et **Y-LAB Monitor**, mon tableau de bord en Python, surveille l'ensemble, sauvegarde mes données chaque soir et me prévient sur Discord en cas de panne.

![Y-LAB Monitor : les ports du switch, les machines branchées et leurs mesures en direct](./Images/05-monitor-web.png)

**Visiter le homelab en 3D : [y-lab.yacineharrache.fr](https://y-lab.yacineharrache.fr/)**

---

## Sommaire

- [Architecture](#architecture)
- [Matériel](#matériel)
- [Services](#services)
- [IA locale à la demande](#ia-locale-à-la-demande)
- [Supervision : Y-LAB Monitor](#supervision--y-lab-monitor)
- [Difficultés rencontrées](#difficultés-rencontrées)
- [Sécurité](#sécurité)
- [Compétences mobilisées](#compétences-mobilisées)
- [Évolution](#évolution)
- [Objectifs et bilan](#objectifs-et-bilan)
- [Perspectives d'évolution](#perspectives-dévolution)
- [Arborescence du dépôt](#arborescence-du-dépôt)
- [Licence](#licence)
- [Conclusion](#conclusion)

---

## Architecture

```mermaid
flowchart TB
    B["Box Internet<br/>192.168.1.1"]
    S["Switch Tenda TEG2205D<br/>192.168.1.30"]
    H["HP EliteDesk 800 G3 Mini<br/>192.168.1.16"]
    W["Dell Wyse 3040<br/>192.168.1.15"]
    P["PC Gamer & IA<br/>192.168.1.21"]
    D[("DAS<br/>3 × 1 To")]
    B -- "port 1" --- S
    S -- "port 2" --- H
    S --- W
    S -- "port 5" --- P
    H -- "USB" --- D
```

| Machine | Rôle | Adresse IP | Fonctionnement |
| --- | --- | --- | --- |
| **Box Internet** | Accès à Internet et serveur DHCP | `192.168.1.1` | Allumée en permanence |
| **Switch Tenda TEG2205D** | Relie toutes les machines en filaire | `192.168.1.30` | Allumé en permanence |
| **HP EliteDesk 800 G3 Mini** | Projets, dépôts Git, fichiers, films, sauvegardes et relais IA | `192.168.1.16` | Allumé en permanence |
| **Dell Wyse 3040** | Supervision avec Y-LAB Monitor et Gatus, veille technologique et hébergement de sites statiques | `192.168.1.15` | Allumé en permanence |
| **PC Gamer & IA** | Développement, jeux et IA locale | `192.168.1.21` | Allumé à la demande |

Réseau `192.168.1.0/24`, masque `255.255.255.0`, passerelle `192.168.1.1`. Les adresses IP sont réservées sur la Box Internet avec des **baux DHCP statiques** : chaque adresse MAC reçoit toujours la même adresse IP, sans rien configurer sur les machines.

J'ai aussi reproduit ce réseau dans Cisco Packet Tracer : **[simulation, tests et réglages du switch](./Schema/README.md)**

---

## Matériel

| Machine | Processeur ou carte graphique | Mémoire | Stockage | Système |
| --- | --- | --- | --- | --- |
| **HP EliteDesk 800 G3 Mini** | Intel Core i5-6500 (4 cœurs) | 8 Go DDR4 | SSD SATA 256 Go, et DAS Cenmate 3 baies en USB (3 × 1 To) | Debian 13 |
| **Dell Wyse 3040** | Intel Atom x5-Z8350 (4 cœurs), sans ventilateur | 2 Go | 16 Go internes | Debian 13 |
| **PC Gamer & IA** | NVIDIA GeForce RTX 3060 | 32 Go DDR4 | 4 To | Windows 11 |

- **Réseau** — les machines sont reliées en Ethernet. Le HP EliteDesk 800 G3 Mini a aussi le Wi-Fi
- **Switch** — 5 ports RJ45 Gigabit, administrés par une page web locale : VLAN, QoS, IGMP Snooping, DHCP Snooping et Loop Guard
- **Consommation estimée au repos** — ≈ 14 W pour le HP EliteDesk 800 G3 Mini sans le DAS, ≈ 3 W pour le switch. Le DAS et le Dell Wyse 3040, allumés en permanence, restent à mesurer

### Rack imprimé en 3D

[![Le rack Y-LAB en 3D sur le site](./Images/07-site-3d.jpg)](https://y-lab.yacineharrache.fr/)

Le rack en **PLA** est conçu pour trois mini-PC, le DAS, le switch et leurs alimentations : 17 pièces qui s'emboîtent, sans une seule vis. Le PC Gamer & IA reste à l'extérieur. Il n'est **pas encore en service** : aujourd'hui, les machines sont posées sur un meuble.

Le [site](https://y-lab.yacineharrache.fr/) montre les deux en 3D : la page **Actuel** présente le homelab d'aujourd'hui et chaque appareil de près, la page **Futur** montre le rack avec le Lenovo ThinkCentre M700 Tiny.

---

## Services

### Sur le HP EliteDesk 800 G3 Mini

| Service | Rôle |
| --- | --- |
| [**Cockpit**](https://cockpit-project.org/) | Administration du HP EliteDesk 800 G3 Mini depuis le navigateur |
| [**Incus**](https://linuxcontainers.org/incus/) | Conteneurs et machines virtuelles, pour isoler les projets |
| [**Dev Base**](https://dev-base.yacineharrache.fr/) | Mon environnement de développement : création d'applications web, simulation de requêtes HTTP, envoi de mes dépôts sur GitHub ou Gitea, possibilité de mettre des sites en ligne via un tunnel Cloudflare |
| [**Gitea**](https://about.gitea.com/) | Hébergement de mes dépôts Git en local |
| [**Beszel**](https://beszel.dev/) | Supervision : processeur, mémoire, disque et réseau |
| **Sauvegarde** | Copie mes données sur le DAS, sur ordre de Y-LAB Monitor |
| [**Open WebUI**](https://openwebui.com/) | Interface de discussion avec l'IA locale |
| [**Vaultwarden**](https://github.com/dani-garcia/vaultwarden) | Gestionnaire de mots de passe |
| [**Jellyfin**](https://jellyfin.org/) | Films et séries |
| [**qBittorrent**](https://www.qbittorrent.org/) | Téléchargement de fichiers par BitTorrent |
| [**FileBrowser Quantum**](https://filebrowserquantum.com/) | Mes fichiers dans le navigateur |
| [**ONLYOFFICE Docs**](https://www.onlyoffice.com/) | Édition des documents Word, Excel et PowerPoint, depuis FileBrowser |
| **Relais IA** | Allume le PC Gamer & IA quand une question arrive et transmet la réponse |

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

### Sur le Dell Wyse 3040

| Service | Rôle |
| --- | --- |
| [**Y-LAB Monitor**](#supervision--y-lab-monitor) | Mon tableau de bord en Python : ports du switch, nouveaux appareils, machines, électricité, consommation réelle, éclairage, accès à tous les services, sauvegardes et alertes Discord |
| [**Gatus**](https://gatus.io/) | Vérifie que le HP EliteDesk 800 G3 Mini, ses services et Y-LAB Monitor répondent |
| [**FreshRSS**](https://freshrss.org/) | Ma veille technologique, en privé |
| [**Dev Base Mini**](https://dev-base.yacineharrache.fr/#mini) | Ma version légère de Dev Base, pour déposer un site et le mettre en ligne |
| [**Caddy**](https://caddyserver.com/) | Serveur web pour mes sites statiques, relié à son propre tunnel Cloudflare |

**Pourquoi Y-LAB Monitor sur cette machine ?** Il reste disponible quand le HP EliteDesk 800 G3 Mini est éteint, et le Dell Wyse 3040 a assez de ressources : environ 1,4 Go de mémoire disponible sur 2 Go avant l'installation.

**Pourquoi Gatus en plus de Y-LAB Monitor ?** Gatus me prévient sur Discord si le HP EliteDesk 800 G3 Mini ou Y-LAB Monitor ne répond plus. Les deux tournent sur le Dell Wyse 3040 : si cette machine tombe en panne, c'est le HP EliteDesk 800 G3 Mini qui prévient. Deux limites : si les deux machines sont éteintes en même temps, personne ne prévient, et Gatus envoie une alerte quand le HP EliteDesk 800 G3 Mini est éteint, même si c'est voulu.

![Dev Base Mini : la zone de dépôt et la liste des sites](./Images/15-dev-base-mini-sites.png)

**Pourquoi Dev Base Mini ?** Je développe un site sur Dev Base, puis je dépose sa version construite sur une petite machine allumée jour et nuit. [Présentation et captures](./Scripts/Dell-Wyse-3040/README.md#dev-base-mini)

**Pourquoi héberger les sites à part ?** Pour séparer les sites publics de mes données. L'hébergement est prêt, mais mes sites sont encore sur le HP EliteDesk 800 G3 Mini.

**[Installation du Dell Wyse 3040](./Scripts/Dell-Wyse-3040/README.md)**

### Accès et stockage

**Accès à distance** — [**Tailscale**](https://tailscale.com/) pour l'administration, et un [**tunnel Cloudflare**](https://developers.cloudflare.com/cloudflare-one/) réservé aux projets que je veux rendre publics. Vaultwarden, FileBrowser, ONLYOFFICE et FreshRSS sont accessibles en HTTPS avec [**Tailscale Serve**](https://tailscale.com/kb/1312/serve), uniquement depuis mes appareils reliés au VPN.

**Stockage** — les 3 disques du DAS sont réunis avec mergerfs, qui n'apporte **aucune redondance** : si un disque tombe en panne, les fichiers qui étaient dessus sont perdus. Mes documents ont donc une deuxième copie, hors du DAS.

**[Installation des services et stockage](./Scripts/Services/README.md)**

---

## IA locale à la demande

Une carte graphique permet de faire tourner une IA chez soi, sans envoyer ses données à l'extérieur. Mais laisser le PC Gamer & IA allumé en permanence pour quelques questions par jour consomme beaucoup d'électricité.

→ **PC Gamer & IA allumé en permanence écarté** — trop de consommation pour peu d'utilisation.

→ **Mise en veille écartée** — plus rapide à réveiller, mais je voulais une machine réellement éteinte.

→ **Extinction complète choisie** — le PC Gamer & IA est allumé à distance avec le **Wake-on-LAN**, uniquement quand une question arrive.

```mermaid
flowchart LR
    Q["Question dans<br/>Open WebUI"] --> R["Relais<br/>HP EliteDesk 800 G3 Mini"]
    R -- "Wake-on-LAN" --> P["PC Gamer & IA<br/>Ollama"]
    P -- "réponse" --> R
    P -- "plus de question" --> E["Extinction<br/>automatique"]
```

Le PC Gamer & IA ne s'éteint tout seul que si le relais l'a allumé et que personne ne l'utilise.

**Résultat** — environ 2 min 30 pour la première question, PC Gamer & IA éteint au départ. Une fois le modèle chargé, l'IA écrit à environ 67 tokens par seconde.

**[Fonctionnement détaillé, installation et mesures](./Scripts/HP-EliteDesk-800-G3-Mini/README.md)**

---

## Supervision : Y-LAB Monitor

Les outils de supervision classiques affichent les machines qu'on leur a déclarées. Je voulais l'inverse : **brancher un câble et voir l'appareil apparaître tout seul**. Le switch sait déjà quel appareil se trouve sur quel port. J'ai donc relié un script Python à son interface d'administration pour lui poser la question en continu.

→ **Liste de machines écrite à la main écartée** — il faudrait la modifier à chaque changement.

→ **Simple balayage du réseau écarté** — il trouve les adresses IP, mais pas le port du switch.

→ **Lecture directe du switch choisie** — il donne l'adresse MAC, le port, l'état du câble et le débit.

```mermaid
flowchart LR
    S["Switch Tenda TEG2205D"]
    A1["Agent Linux<br/>agent.py"]
    A2["Agent Windows<br/>agent.ps1"]
    subgraph DELL["Dell Wyse 3040"]
        M["Serveur Y-LAB Monitor<br/>server.py"]
        D[("SQLite")]
    end
    subgraph HP["HP EliteDesk 800 G3 Mini"]
        R["Relais IA"]
        B["Sauvegarde"]
        G["Surveillance<br/>garde.py"]
        X[("DAS")]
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
    M -- "questions" --> R
    M -- "commandes" --> L["Barre LED Wi-Fi"]
    M -- "lit la consommation" --> E["Prises connectées Wi-Fi"]
    M -- "chaque soir" --> B
    B --> X
    G -- "vérifie" --> M
    G -- "panne du tableau de bord" --> C
```

**Détection** — le script lit les ports et les adresses MAC du switch toutes les 3 secondes quand un écran est ouvert. Une adresse MAC inconnue sur un port ouvre une alerte « Nouvel appareil », et je lui donne un nom.

**Résultat** — une seule page, sur le navigateur et sur mon [Stream Deck](https://github.com/yacinehrc/StreamDeck_Python), pour :

- voir l'état des machines, des services et de la connexion Internet
- allumer, éteindre et mettre à jour les machines
- piloter l'éclairage du bureau
- mesurer la consommation réelle avec deux prises connectées, une pour le bureau et une pour le homelab
- sauvegarder mes données chaque soir, avec plusieurs versions
- recevoir les pannes et un résumé quotidien sur Discord
- poser une question à l'IA locale sur l'état du homelab

La sauvegarde du PC Gamer & IA a été testée en conditions réelles : 145 822 fichiers, 49,3 Go copiés en une nuit.

**Sources** — la page Domotique s'appuie sur [TinyTuya](https://github.com/jasonacox/tinytuya) et sur [tuya-lamp-local](https://github.com/kahel-soft/tuya-lamp-local), tous les deux sous licence MIT.

**[Guide complet de Y-LAB Monitor](./Scripts/Y-LAB-Monitor/README.md)**

---

## Difficultés rencontrées

| Problème | Cause | Solution |
| --- | --- | --- |
| Ouvrir la page de discussion aurait allumé le PC Gamer & IA | L'interface demande la liste des modèles à chaque ouverture | Le relais garde la liste en mémoire et n'allume le PC Gamer & IA que pour une vraie question |
| Le PC Gamer & IA ne s'éteignait pas tout seul | La détection de session ne suffisait pas pour savoir s'il était utilisé | Détection de l'activité réelle du clavier et de la souris |
| Aucune API documentée pour lire le switch | L'administration passe uniquement par sa page web | Le script reprend les mêmes requêtes que cette page |
| Un mauvais mot de passe pouvait verrouiller le switch | Le switch se bloque après plusieurs échecs | Le script s'arrête au premier refus et l'affiche |
| Une alerte serait partie à chaque extinction du PC Gamer & IA | Il s'éteint volontairement après chaque utilisation de l'IA | Seules les machines cochées « toujours allumées » déclenchent une alerte |
| Docker pouvait se bloquer dans un conteneur Incus | Le conteneur n'a pas tous les droits sur le réseau | Réseau `host` dans le conteneur et imbrication activée (`security.nesting`) |
| Un conteneur non privilégié ne pouvait pas écrire sur le stockage | Ses identifiants sont décalés par rapport à ceux du serveur | Dossier donné à l'identifiant décalé du conteneur, avec un groupe commun |
| Jellyfin, qBittorrent et FileBrowser restaient éteints après un redémarrage | Le HP EliteDesk 800 G3 Mini démarrait plus vite que le DAS | Un service attend que tous les disques soient montés avant de les lancer |
| Le Dell Wyse 3040 se bloquait au redémarrage | Le pilote `dw_dmac` du noyau Linux | Pilote désactivé |

Les autres difficultés sont dans le guide concerné : [Dell Wyse 3040](./Scripts/Dell-Wyse-3040/README.md#difficultés-rencontrées), [IA locale](./Scripts/HP-EliteDesk-800-G3-Mini/README.md#difficultés-rencontrées), [services](./Scripts/Services/README.md#difficulté-rencontrée) et [Y-LAB Monitor](./Scripts/Y-LAB-Monitor/README.md#difficultés-rencontrées).

---

## Sécurité

| Mesure | Détail |
| --- | --- |
| **Aucun port ouvert** sur la Box Internet | L'administration à distance passe par le VPN Tailscale. Les sites que je rends publics passent par un tunnel Cloudflare, sans ouvrir de port |
| **Pare-feu du PC Gamer & IA** | Seul le HP EliteDesk 800 G3 Mini peut joindre Ollama |
| **Relais filtré** | Il n'accepte que le HP EliteDesk 800 G3 Mini, ses conteneurs et le Dell Wyse 3040. Les autres machines du réseau local sont refusées. Il bloque aussi le téléchargement, la création et la suppression de modèles |
| **Moindre privilège** | Le relais et Open WebUI tournent avec des comptes de service sans droits administrateur |
| **Isolation** | Open WebUI, Vaultwarden, Jellyfin, qBittorrent et l'ensemble FileBrowser et ONLYOFFICE ont chacun leur conteneur Incus, non privilégié |
| **Sites publics à part** | Leur hébergement est sur le Dell Wyse 3040, une autre machine que celle de mes données |
| **Serveur web fermé** | Caddy n'écoute que sur le Dell Wyse 3040 lui-même : on n'y accède que par le tunnel |
| **Fichiers cachés bloqués** | Le serveur web refuse d'envoyer `.env`, `.git` et tous les fichiers cachés |
| **HTTPS privé** | Vaultwarden, FileBrowser, ONLYOFFICE et FreshRSS passent par Tailscale Serve, jamais par Internet |
| **Coffre fermé** | Les inscriptions et les invitations de Vaultwarden sont désactivées |
| **Films en lecture seule** | Jellyfin ne peut ni modifier ni supprimer un fichier du stockage |
| **Lien FileBrowser et ONLYOFFICE** | Protégé par un secret JWT, créé pendant l'installation |
| **Switch en lecture seule** | Y-LAB Monitor se connecte et lit, il ne modifie aucun réglage |
| **Tableau de bord protégé** | Mot de passe haché, blocage après 5 essais, jamais exposé sur Internet |
| **Sauvegarde filtrée** | Elle n'obéit qu'au HP EliteDesk 800 G3 Mini et à l'adresse du Dell Wyse 3040, avec une clé |
| **Sauvegardes protégées** | Elles appartiennent à l'administrateur, et chaque copie d'un ordinateur utilise un accès à usage unique |
| **Lien Discord et jeton Cloudflare** | Ils restent sur les serveurs, lisibles par l'administrateur ou le service seulement, jamais envoyés à une page web |
| **IA sans pouvoir direct** | Elle propose une action, qui n'est exécutée qu'après une confirmation |
| **Secrets hors du dépôt** | Mots de passe, jetons, lien Discord et base de données restent sur le serveur, exclus par `.gitignore` |

---

## Compétences mobilisées

| Compétence | Preuve dans le dépôt |
| --- | --- |
| Administrer un serveur Linux | [`preparer-dell.sh`](./Scripts/Dell-Wyse-3040/preparer-dell.sh) |
| Isoler des services avec Incus et Docker | [`documents.sh`](./Scripts/Services/documents.sh) |
| Publier un site sans ouvrir de port | [`sites.sh`](./Scripts/Dell-Wyse-3040/sites.sh) |
| Développer en Python avec une base SQLite | [`server.py`](./Scripts/Y-LAB-Monitor/server.py) |
| Développer une page web sans framework | [`index.html`](./Scripts/Y-LAB-Monitor/web/index.html) |
| Automatiser Windows avec PowerShell | [`installer-pc.ps1`](./Scripts/PC-Gamer-IA/installer-pc.ps1) |
| Superviser et alerter | [`gatus.sh`](./Scripts/Dell-Wyse-3040/gatus.sh) |
| Sauvegarder des données | [`sauvegarde.py`](./Scripts/Y-LAB-Monitor/sauvegarde.py) |

---

## Évolution

Le homelab en photos, du premier montage à aujourd'hui.

| 1. Le premier montage | 2. La préparation |
| --- | --- |
| ![Le DAS, le HP EliteDesk 800 G3 Mini et le switch posés sur un petit meuble blanc](./Images/11-evolution-premier-montage.jpg) | ![Le bureau avec le rack en 3D, une présentation sur le Dell Wyse 3040 et des notes sur papier](./Images/12-evolution-preparation.jpg) |
| Le HP EliteDesk 800 G3 Mini, le DAS et le switch, avant l'arrivée du Dell Wyse 3040 | 24 décembre 2026 : le rack en 3D à l'écran, le rôle de chaque machine sur papier. Le plan a changé depuis |
| **3. L'installation du Dell Wyse 3040** | **4. Aujourd'hui** |
| ![L'installateur de Debian à l'écran, le Dell Wyse 3040 branché au switch](./Images/13-evolution-installation-dell.jpg) | ![Le switch, le Dell Wyse 3040, le HP EliteDesk 800 G3 Mini et le DAS branchés sur le meuble](./Images/14-evolution-actuel.jpg) |
| Debian s'installe, avec le Dell Wyse 3040 branché au switch | 30 décembre 2026 : les deux mini-PC, le DAS et le switch, posés sur un meuble |

---

## Objectifs et bilan

Ce que je voulais faire au départ, et où j'en suis au 30 décembre 2026.

| Objectif | Bilan | Pourquoi |
| --- | --- | --- |
| Héberger mes projets et mes dépôts Git chez moi | ✅ Atteint | Dev Base et Gitea tournent sur le HP EliteDesk 800 G3 Mini |
| Utiliser une IA locale sans laisser le PC Gamer & IA allumé | ✅ Atteint | Le relais l'allume à la première question, puis il s'éteint tout seul |
| Accéder au homelab à distance sans ouvrir de port | ✅ Atteint | Tailscale pour l'administration, Cloudflare pour les sites publics |
| Être prévenu en cas de panne | ✅ Atteint | Surveillance croisée : le Dell Wyse 3040 surveille le HP EliteDesk 800 G3 Mini avec Y-LAB Monitor et Gatus, et le HP EliteDesk 800 G3 Mini surveille le tableau de bord |
| Garder mes mots de passe et mes documents chez moi | ✅ Atteint | Vaultwarden, FileBrowser et ONLYOFFICE, sauvegardés chaque soir |
| Séparer les sites publics de mes données | 🟠 En partie | L'hébergement est prêt sur le Dell Wyse 3040, mes sites sont encore à déplacer |
| Héberger mes photos | ❌ Pas encore | J'ai retiré Immich du HP EliteDesk 800 G3 Mini, je préfère l'installer plus tard sur le Lenovo ThinkCentre M700 Tiny |

**Ce qui a changé en route** : le HP EliteDesk 800 G3 Mini devait être le labo, allumé à la demande. Il est devenu le serveur principal, allumé en permanence, et le labo est prévu sur le Lenovo ThinkCentre M700 Tiny.

---

## Perspectives d'évolution

Le **Lenovo ThinkCentre M700 Tiny** (Intel Core i3-6100T, 16 Go, SSD) est reçu, mais **pas configuré** : je n'en ai pas besoin pour l'instant. Il pourrait accueillir [**Proxmox VE**](https://www.proxmox.com/) pour un labo Active Directory.

Je veux aussi :

- réduire le temps de chargement du modèle avec un stockage plus rapide
- relier l'IA locale à mes propres applications
- déplacer mes sites statiques sur le Dell Wyse 3040
- mesurer la consommation réelle du DAS et du Dell Wyse 3040
- inclure les réglages du Dell Wyse 3040 dans la sauvegarde du DAS

---

## Arborescence du dépôt

| Dossier | Contenu |
| --- | --- |
| [`Images/`](./Images) | Captures et images des README |
| [`Schema/`](./Schema) | Réseau reproduit dans Packet Tracer, et réglages du switch |
| [`Scripts/Dell-Wyse-3040/`](./Scripts/Dell-Wyse-3040) | Préparation du Dell Wyse 3040, Gatus, FreshRSS et hébergement des sites |
| [`Scripts/HP-EliteDesk-800-G3-Mini/`](./Scripts/HP-EliteDesk-800-G3-Mini) | Relais IA et Open WebUI |
| [`Scripts/PC-Gamer-IA/`](./Scripts/PC-Gamer-IA) | Démarrage d'Ollama et extinction automatique |
| [`Scripts/Services/`](./Scripts/Services) | Installation des services dans leurs conteneurs |
| [`Scripts/Y-LAB-Monitor/`](./Scripts/Y-LAB-Monitor) | Code et guide du tableau de bord |

> Dans les scripts et les commandes, remplacer `XX.XX.XX.XX` par l'adresse IP, `XX:XX:XX:XX:XX:XX` par l'adresse MAC et `USER` par le compte utilisateur.

---

## Licence

Mon code est sous licence [MIT](./LICENSE). Les éléments des autres gardent la leur : la police Rubik ([SIL OFL 1.1](./Scripts/Y-LAB-Monitor/web/rubik-LICENSE.txt)), les logos ([Apache 2.0](./Scripts/Y-LAB-Monitor/web/logos/LICENSE.txt)) et TinyTuya ([MIT](./Scripts/Y-LAB-Monitor/lib/tinytuya/LICENSE)).

---

## Conclusion

Ce projet me permet :
- d'héberger mes projets de développement chez moi
- d'administrer deux serveurs Linux et leurs services
- d'isoler mes services dans des conteneurs, avec Incus et Docker
- de garder mes mots de passe, mes documents et mes films chez moi, avec une sauvegarde automatique chaque soir
- de comprendre et configurer un réseau local
- d'utiliser une IA locale sans laisser le PC Gamer & IA allumé en permanence
- de superviser mon réseau avec un outil que j'ai conçu, et d'être prévenu en cas de panne
- d'automatiser des tâches avec Bash, Python et PowerShell

Y-LAB est appelé à évoluer : ce dépôt sera complété à chaque nouvelle étape.

---

*Réalisé par [Yacine Harrache](https://github.com/yacinehrc) — Étudiant en 2ème année de BTS SIO SLAM | EPSI Lille*
