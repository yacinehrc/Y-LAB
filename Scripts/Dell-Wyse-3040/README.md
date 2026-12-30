# Dell Wyse 3040

Le rôle de cette machine et le choix de ses services sont dans le [README principal](../../README.md#sur-le-dell-wyse-3040).

```mermaid
flowchart LR
    V["Visiteurs"]
    A["Mes appareils"]
    subgraph DELL["Dell Wyse 3040"]
        T["Tunnel Cloudflare"] --> C["Caddy<br/>sites statiques"]
        S["Tailscale Serve<br/>HTTPS"] --> F["FreshRSS<br/>Docker"]
        G["Gatus<br/>Docker"]
    end
    V --> T
    A -- "Tailscale" --> S
    A -- "réseau local" --> G
    G -- "vérifie" --> HP["HP EliteDesk 800 G3 Mini"]
    G -- "pannes" --> D["Discord"]
```

| Fichier | Rôle |
| --- | --- |
| [`preparer-dell.sh`](./preparer-dell.sh) | Désactive le pilote qui bloque, met Debian à jour et limite la taille des journaux |
| [`gatus.sh`](./gatus.sh) | Installe Gatus et les alertes Discord |
| [`freshrss.sh`](./freshrss.sh) | Installe FreshRSS avec mes premiers flux |
| [`sites.sh`](./sites.sh) | Installe Caddy, le tunnel Cloudflare et la commande `site` |

## Installation

**1. Installer Debian 13** sans interface graphique. Dans l'installation experte, répondre **oui** à l'installation forcée de GRUB sur le chemin EFI des supports amovibles.

**2. Copier les scripts**, depuis un autre ordinateur :

```bash
scp -r Scripts/Dell-Wyse-3040 USER@XX.XX.XX.XX:dell
```

**3. Préparer le Dell Wyse 3040**, en `root` (`su -`), puis redémarrer :

```bash
bash /home/USER/dell/preparer-dell.sh
usermod -aG sudo USER
reboot
```

**4. Installer [Tailscale](https://tailscale.com/download/linux)** et relier la machine à son compte, avec MagicDNS et les certificats HTTPS activés.

**5. Installer les services**, dans cet ordre :

```bash
cd ~/dell
sudo bash gatus.sh XX.XX.XX.XX NOM_DU_HP
sudo bash freshrss.sh USER
sudo bash sites.sh
```

- `gatus.sh` : l'adresse IP du HP EliteDesk 800 G3 Mini, puis son nom dans Tailscale. Il demande le lien Discord
- `freshrss.sh` : le nom du compte à créer. Il affiche son mot de passe une seule fois
- `sites.sh` : il demande le jeton d'un tunnel créé dans Cloudflare

Le lien et le jeton restent invisibles pendant la saisie.

**6. Installer l'agent Y-LAB Monitor**, avec le [guide du tableau de bord](../Y-LAB-Monitor/README.md).

## Gérer les sites

| Commande | Effet |
| --- | --- |
| `sudo site ajouter nom.domaine.fr` | Crée le site et une page de test |
| `sudo site retirer nom.domaine.fr` | Ferme le site, sans supprimer ses fichiers |
| `sudo site liste` | Affiche les sites |

Les fichiers vont dans `/srv/sites/nom.domaine.fr`. Dans Cloudflare, relier le nom de domaine du tunnel à `http://localhost:8088`.

## Mises à jour

Les scripts activent les mises à jour automatiques de Debian et de `cloudflared`. Les versions de Gatus et de FreshRSS sont fixées dans les scripts : changer le numéro, puis relancer le script. Les données sont gardées.

## Difficultés rencontrées

| Problème | Cause | Solution |
| --- | --- | --- |
| Debian peut ne pas démarrer après l'installation | L'UEFI du Dell Wyse 3040 cherche GRUB à un seul endroit | Installation forcée sur le chemin EFI des supports amovibles |
| La commande `docker` manquait sous Debian 13 | Elle est dans un paquet séparé | Ajout du paquet `docker-cli` |
