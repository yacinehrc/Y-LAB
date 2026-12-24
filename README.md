# Y-LAB

<p align="center">
  <img src="./Images/00-logo.png" alt="Logo Y-LAB" width="320">
</p>

> **Y-LAB** est mon homelab : un réseau personnel pour héberger mes projets de développement et pratiquer l'administration système et réseau. Il repose aujourd'hui sur un serveur **HP EliteDesk 800 G3 Mini**, un **PC Gamer & IA** et un switch manageable **Tenda TEG2205D**.

---

## Sommaire

- [Architecture](#architecture)
- [Matériel](#matériel)
  - [HP EliteDesk 800 G3 Mini — le serveur](#hp-elitedesk-800-g3-mini--le-serveur)
  - [PC Gamer & IA — le poste de travail](#pc-gamer--ia--le-poste-de-travail)
  - [Switch Tenda TEG2205D — le réseau](#switch-tenda-teg2205d--le-réseau)
- [Services hébergés sur le serveur](#services-hébergés-sur-le-serveur)
- [Réseau](#réseau)
- [Simulation dans Packet Tracer](#simulation-dans-packet-tracer)
- [Difficultés rencontrées](#difficultés-rencontrées)
- [Perspectives d'évolution](#perspectives-dévolution)
- [Arborescence du dépôt](#arborescence-du-dépôt)
- [Conclusion](#conclusion)

---

## Architecture

![Schéma du homelab](./Images/01-topologie.png)

| Machine | Rôle | Adresse IP |
| --- | --- | --- |
| **Box Internet** | Accès à Internet et serveur DHCP | `192.168.1.1` |
| **HP EliteDesk 800 G3 Mini** | Serveur : projets, dépôts Git, supervision | `192.168.1.16` |
| **PC Gamer & IA** | Développement, jeux et IA locale | `192.168.1.21` |
| **Switch Tenda TEG2205D** | Relie toutes les machines en filaire | `192.168.1.30` |

---

## Matériel

### HP EliteDesk 800 G3 Mini — le serveur

Un mini-PC professionnel reconditionné : compact, silencieux et peu gourmand en électricité, donc adapté à un serveur allumé en permanence.

| Élément | Détail |
| --- | --- |
| **Processeur** | Intel Core i5-6500 (4 cœurs) |
| **Carte graphique** | Intel HD Graphics 530 (intégrée) |
| **Mémoire** | 8 Go DDR4 |
| **Stockage** | SSD SATA 256 Go |
| **Réseau** | Ethernet Gigabit et Wi-Fi |
| **Système** | Debian |

### PC Gamer & IA — le poste de travail

Ma machine principale, pour le développement et le jeu. Sa carte graphique permet aussi de faire tourner des modèles d'IA en local, sans envoyer de données à l'extérieur.

| Élément | Détail |
| --- | --- |
| **Carte graphique** | NVIDIA GeForce RTX 3060 |
| **Mémoire** | 32 Go DDR4 |
| **Stockage** | 4 To |
| **Système** | Windows 11 |
| **Outils IA** | Ollama et LM Studio |

### Switch Tenda TEG2205D — le réseau

Un switch manageable, configurable depuis un navigateur web.

| Élément | Détail |
| --- | --- |
| **Ports** | 5 × RJ45 Gigabit |
| **Administration** | Interface web locale |
| **Fonctions** | VLAN, QoS, IGMP Snooping, DHCP Snooping, Loop Guard |
| **Câblage** | Câbles Ethernet Cat6 plats |

---

## Services hébergés sur le serveur

<img src="./Images/02-services-serveur.png" alt="Services du serveur HP EliteDesk">

| Service | Rôle |
| --- | --- |
| **Cockpit** | Administration du serveur depuis le navigateur : état du système, services, journaux, terminal |
| **Incus** | Gestion de conteneurs et de machines virtuelles, pour isoler les projets |
| **Dev Studio** | Mon environnement de développement : création d'applications web, simulation de requête HTTP, envoie de mes dépôt sur Github ou Gitea, possibilité de mettre des sites en ligne via un tunnel Cloudflare |
| **Gitea** | Hébergement de mes dépôts Git en local |
| **Beszel** | Supervision : processeur, mémoire, disque et réseau en temps réel |
| **Tableau de bord** | Page d'accueil qui regroupe les accès à tous les services |

**Accès à distance**

→ **Tailscale** — VPN privé pour accéder au homelab depuis l'extérieur, sans ouvrir de port sur la box Internet.

→ **Tunnel Cloudflare** — met en ligne les projets que je veux rendre publics, sans exposer l'adresse IP de la maison.

Mes projets peuvent ainsi être publiés sur **GitHub**, gardés en local sur **Gitea**, ou mis en ligne avec le tunnel.

---

## Réseau

Réseau `192.168.1.0/24`, masque `255.255.255.0`, passerelle `192.168.1.1`.

**Adresses IP fixes** — elles sont réservées sur la box Internet avec des **baux DHCP statiques** : chaque adresse MAC reçoit toujours la même adresse IP, sans rien configurer sur les machines.

**Loop Guard** — activé sur le switch. Si un câble crée une boucle, le port concerné est bloqué au lieu de laisser tout le réseau saturer.

![Activation de Loop Guard](./Images/03-switch-loop-guard.png)

---

## Simulation dans Packet Tracer

Le réseau est reproduit dans **Cisco Packet Tracer 9.2.0** pour le documenter et le tester.

**Fichier :** [`Schema/schema_homelab.pkt`](./Schema/schema_homelab.pkt)

Configuration de l'adresse d'administration du switch :

```
enable
configure terminal
hostname TEG2205D
interface vlan 1
ip address 192.168.1.30 255.255.255.0
no shutdown
exit
ip default-gateway 192.168.1.1
end
write memory
```

![Configuration du switch en ligne de commande](./Images/04-switch-cli.png)

Test depuis le PC : la box Internet, le serveur et le switch répondent au `ping`.

![Résultat des pings](./Images/05-test-ping.png)

*Le premier paquet vers le switch est perdu : le PC doit d'abord trouver son adresse MAC avec une requête ARP, ce qui est normal.*

---

## Difficultés rencontrées

| Problème | Cause | Solution |
| --- | --- | --- |
| La box simulée n'était pas sur le bon réseau | Le WRT300N est en `192.168.0.1` par défaut | Adresse passée en `192.168.1.1` |
| Seulement 4 ports cuivre sur le switch simulé | Les 2 autres ports du Switch-PT sont en fibre | Un Cisco 2960 sera utilisé pour ajouter des machines |

---

## Perspectives d'évolution

- Ajouter un mini-PC pour les sauvegardes et les machines virtuelles
- Ajouter un client léger pour le DNS, l'accès distant et la supervision
- Relier l'IA locale du PC à mes applications
- Découvrir les VLAN

---

## Arborescence du dépôt

```
Y-LAB/
├── README.md
├── Schema/
│   └── schema_homelab.pkt
└── Images/
    ├── 00-logo.png
    ├── 01-topologie.png
    ├── 02-services-serveur.png
    ├── 03-switch-loop-guard.png
    ├── 04-switch-cli.png
    └── 05-test-ping.png
```

---

## Conclusion

Ce projet me permet :
- d'héberger mes projets de développement chez moi
- d'administrer un serveur Linux et ses services
- de comprendre et configurer un réseau local
- de reproduire un réseau réel dans Cisco Packet Tracer

Y-LAB est appelé à évoluer : ce dépôt sera complété à chaque nouvelle étape, dans le cadre de mon parcours **BTS SIO**.

---

*Réalisé par [Yacine Harrache](https://github.com/yacinehrc) — BTS SIO SLAM | EPSI Lille*
