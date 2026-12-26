# Services du HP EliteDesk 800 G3 Mini

Le schéma des services est dans le [README principal](../../README.md#services).

| Fichier | Rôle |
| --- | --- |
| [`coffre.sh`](./coffre.sh) | Installe Vaultwarden dans Docker, puis ferme les inscriptions |
| [`sauvegarde-coffre.sh`](./sauvegarde-coffre.sh) | Installe la copie vérifiée de Vaultwarden |
| [`jellyfin.sh`](./jellyfin.sh) | Installe Jellyfin et lui donne accès aux films en lecture seule |
| [`qbittorrent.sh`](./qbittorrent.sh) | Installe qBittorrent, après Jellyfin |
| [`documents.sh`](./documents.sh) | Installe FileBrowser Quantum et ONLYOFFICE Docs, puis les relie |

Chaque installation a son propre conteneur Incus. FileBrowser et ONLYOFFICE partagent le même, car ils travaillent ensemble.

## Stockage

Les 3 disques de 1 To du DAS sont réunis avec [**mergerfs**](https://trapexit.github.io/mergerfs/) et montés sur `/srv/stockage`. Ils apparaissent comme un seul espace, partagé sur le réseau avec [**Samba**](https://www.samba.org/).

| Dossier | Utilisé par |
| --- | --- |
| `/srv/stockage/media` | Jellyfin en lecture seule, et qBittorrent |
| `/srv/stockage/documents` | FileBrowser et ONLYOFFICE |

Ce qui est sauvegardé est expliqué dans le [guide de Y-LAB Monitor](../Y-LAB-Monitor/README.md#sauvegardes).

## Installation

**Prérequis** — HP EliteDesk 800 G3 Mini sous Debian avec **Incus** et **Tailscale** (MagicDNS et certificats HTTPS activés), et le stockage monté.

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

Chaque script affiche l'adresse du service à la fin. `documents.sh` et `qbittorrent.sh` affichent aussi le mot de passe du compte `admin`, une seule fois.

**3. Fermer les inscriptions de Vaultwarden**, dès que le compte est créé :

```bash
sudo bash coffre.sh fermer
```

Pour mettre à jour Vaultwarden, relancer aussi `sudo bash coffre.sh fermer`. Sans `fermer`, le script ouvre de nouveau les inscriptions.

**4. Installer la copie vérifiée du coffre**, une fois le compte créé :

```bash
sudo bash sauvegarde-coffre.sh
```

Le script fait une première copie, l'ouvre et vérifie qu'elle contient bien le compte. Ensuite, Y-LAB Monitor la relance chaque nuit.
