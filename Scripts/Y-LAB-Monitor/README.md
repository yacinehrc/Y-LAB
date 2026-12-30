# Y-LAB Monitor

Mon tableau de bord de supervision, en Python. Il n'affiche que ce qu'il mesure : aucune machine n'est écrite à l'avance.

L'idée et le schéma général sont dans le [README principal](../../README.md#supervision--y-lab-monitor).

## Sommaire

- [Installation](#installation)
- [Déplacer le tableau de bord sur une autre machine](#déplacer-le-tableau-de-bord-sur-une-autre-machine)
- [Détection d'un nouvel appareil](#détection-dun-nouvel-appareil)
- [Services](#services)
- [Internet](#internet)
- [Suivi des machines](#suivi-des-machines)
- [Allumer et éteindre une machine](#allumer-et-éteindre-une-machine)
- [Assistant IA](#assistant-ia)
- [Sauvegardes](#sauvegardes)
- [Domotique](#domotique)
- [Alertes Discord](#alertes-discord)
- [Stream Deck](#stream-deck)
- [Températures et électricité](#températures-et-électricité)
- [Fichiers](#fichiers)
- [Dépannage](#dépannage)
- [Difficultés rencontrées](#difficultés-rencontrées)
- [Sécurité](#sécurité)
- [Logos](#logos)

---

## Installation

Le switch doit être un **Tenda TEG2205D** (testé avec le firmware V64.47.11.70). Un autre modèle demanderait d'adapter la classe `TendaSwitch`. Sans switch compatible, le reste fonctionne avec un simple balayage du réseau.

Le tableau de bord peut tourner sur une autre machine que celle du DAS. Chez moi, il est sur le Dell Wyse 3040, et le DAS est branché au HP EliteDesk 800 G3 Mini. L'installer d'abord sur la machine du DAS, puis le [déplacer](#déplacer-le-tableau-de-bord-sur-une-autre-machine).

**1. Copier le dossier sur la machine du DAS :**

```bash
scp -r Scripts/Y-LAB-Monitor USER@XX.XX.XX.XX:ylab-monitor
```

**2. Sur cette machine :**

```bash
cd ~/ylab-monitor
sudo bash install-serveur.sh
```

Le script demande un mot de passe pour le tableau de bord, l'adresse IP et le mot de passe du switch, puis le disque où mettre les sauvegardes. Il installe aussi l'agent de cette machine. La page est ensuite disponible sur `http://XX.XX.XX.XX:8099`.

Pour changer un mot de passe plus tard : `sudo ylab-setup`.

**3. Ajouter une machine** — la brancher au switch et lui donner un nom, ouvrir sa fiche, copier la commande Linux ou Windows affichée, puis la lancer sur la machine. Les mesures arrivent en quelques secondes.

Sur un Debian minimal, installer d'abord `curl` et `sudo`. Sur Proxmox, connecté en root, retirer `sudo` de la commande.

**Mettre à jour** — copier la nouvelle version sur le Dell Wyse 3040, puis y relancer `sudo bash install-serveur.sh`. Faire la même chose sur le HP EliteDesk 800 G3 Mini : le script y met seulement à jour la sauvegarde et l'agent. Les noms, les mots de passe et l'historique sont conservés. Relancer aussi la commande d'installation de l'agent sur les autres machines.

La version d'avant les services et l'IA est gardée dans `/opt/ylab-monitor.avant`. Pour y revenir :

```bash
sudo rm -r /opt/ylab-monitor && sudo mv /opt/ylab-monitor.avant /opt/ylab-monitor
sudo systemctl restart ylab-monitor
```

### Essayer sur Windows

1. Installer Python depuis python.org.
2. Double-cliquer sur `Demarrer-Windows.bat`. Il demande les mots de passe la première fois, puis ouvre le tableau de bord. Garder sa fenêtre ouverte.
3. Double-cliquer sur `Installer-agent-Windows.bat` et répondre `O` à la question sur les capteurs.

Si Windows demande une autorisation réseau pour Python, l'accepter pour les réseaux privés, sinon les autres machines ne pourront pas envoyer leurs mesures.

---

## Déplacer le tableau de bord sur une autre machine

[`demenager.sh`](./demenager.sh) déplace le tableau de bord avec ses réglages et son historique. Le DAS, la sauvegarde et le relais IA restent sur l'ancienne machine, et la nouvelle les commande à distance.

| Élément | Machine |
| --- | --- |
| Tableau de bord, historique, alertes, résumé Discord et Domotique | Dell Wyse 3040 |
| DAS et service de sauvegarde | HP EliteDesk 800 G3 Mini |
| Relais IA | HP EliteDesk 800 G3 Mini |

Copier d'abord le dossier sur les deux machines, puis :

**1. Sur l'ancienne**, avec l'adresse de la nouvelle :

```bash
sudo bash demenager.sh depart XX.XX.XX.XX
```

**2. Copier `ylab-demenagement.tar`** sur la nouvelle, dans le dossier du tableau de bord. Le script affiche où il se trouve.

> Cette archive contient des secrets : ne jamais la publier. `arrivee` supprime la copie de la nouvelle machine à la fin. Celle de l'ancienne est à supprimer à la main.

**3. Sur la nouvelle :**

```bash
sudo bash demenager.sh arrivee ylab-demenagement.tar
```

Le script vérifie ensuite la sauvegarde, le relais IA et l'adresse de chaque service.

**4. Sur les autres ordinateurs**, relancer la commande d'installation de l'agent affichée par le nouveau tableau de bord.

**Annuler** — arrêter le tableau de bord sur la nouvelle machine, puis le relancer sur l'ancienne. Il reprend ses réglages d'avant le déménagement :

```bash
sudo systemctl disable --now ylab-monitor
sudo bash demenager.sh retour
```

La première commande se lance sur la nouvelle machine, la seconde sur l'ancienne.

> Le tableau de bord fonctionne en réel sur le Dell Wyse 3040. Le retour en arrière, le réveil du HP EliteDesk 800 G3 Mini avant une sauvegarde et la surveillance par `garde.py` n'ont été testés que sur deux machines simulées.

---

## Détection d'un nouvel appareil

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
3. **Comparaison** — une adresse MAC jamais vue sur un port déclenche une alerte. Un appareil connu qui revient est noté dans l'historique.
4. **Identification** — il cherche l'adresse IP dans la table ARP, le nom de la machine et le fabricant de la carte réseau.
5. **Affichage** — l'alerte s'ouvre sur les écrans connectés, et je peux nommer l'appareil.

Au tout premier lancement, les appareils déjà branchés sont enregistrés sans alerte.

Le port qui mène à la Box Internet regroupe tous les appareils situés derrière elle, par exemple ceux en Wi-Fi. Ils n'ouvrent pas cette alerte, sauf si l'option est activée.

**Renommer** — un clic sur un port du switch, ou sur le crayon d'une carte, change le nom et l'icône. Si la machine est éteinte ou le port vide, le nom est gardé pour le port, puis proposé quand un appareil y apparaît.

---

## Services

La barre de gauche contient cinq menus dépliables : **Services**, **Sauvegardes**, **Internet**, **Domotique** et **Consommation**. Le titre ouvre la page, le chevron déplie ou replie, et une pastille rouge compte les problèmes.

- **État** — pastille verte : le service répond. Rouge : il ne répond pas, avec la raison au survol
- **Éteint** — sa machine a été éteinte exprès. Le tableau de bord n'envoie pas d'alerte, et ce temps n'est pas compté dans la disponibilité
- **Modifier** — le crayon change le nom, l'adresse, le logo et l'ordre, ou supprime le service
- **Ajouter** — le logo est choisi d'après le nom, sinon récupéré sur le site. Une image peut aussi être importée
- **Adresses** — un service installé sur la même machine que le tableau de bord est ouvert avec l'adresse utilisée pour afficher le tableau de bord. Son lien fonctionne donc chez moi comme par Tailscale. Les services des autres machines gardent leur propre adresse
- **Disponibilité** — la page Services l'affiche sur 30 jours
- **Redémarrage** — limité à la liste `UNITS` de `agent.py`. SSH et le réseau n'en font pas partie, pour ne pas perdre l'accès au serveur

La liste de départ (Cockpit, Dev Base, Gitea, Beszel, Incus, Open WebUI) n'est créée qu'au premier lancement.

---

## Internet

La connexion est mesurée une fois par minute. La page montre le temps de réponse, les coupures et le débit. Un test de débit part chaque jour à l'heure du résumé : jusqu'à 350 Mo, chez Cloudflare.

---

## Suivi des machines

La fiche d'une machine sous Linux affiche aussi :

- les **mises à jour** Debian en attente, recherchées toutes les 6 heures et installées seulement après un clic
- les **conteneurs Incus**, à démarrer, arrêter ou redémarrer
- les **services** du système et leur état
- les **connexions SSH** acceptées et refusées des dernières 24 heures

---

## Allumer et éteindre une machine

Chaque machine a un bouton d'alimentation sur sa carte : vert si elle est allumée, gris si elle est éteinte.

- **Allumer** — le serveur envoie le signal Wake-on-LAN pendant 3 minutes, ou jusqu'à ce que la machine réponde. Elle doit être branchée en Ethernet
- **Éteindre ou redémarrer** — après une confirmation, l'agent reçoit l'ordre en réponse à sa mesure suivante. Aucun port n'est ouvert pour cela sur les machines. Windows laisse 15 secondes, et `shutdown /a` annule
- **Pas de fausse alerte** — une extinction demandée ici n'envoie rien sur Discord. Un redémarrage qui ne revient pas au bout de 7 minutes déclenche une alerte
- **PC Gamer & IA** — allumé avec ce bouton, il reste allumé : il ne s'éteint tout seul que s'il a été réveillé par le relais IA

Le serveur du tableau de bord ne peut pas se rallumer lui-même. Si l'agent d'une machine est trop ancien, le bouton affiche la commande à relancer.

Pour rallumer un Linux à distance, activer Wake-on-LAN dans son BIOS, puis sur la machine (remplacer `eno1` par sa carte) :

```bash
sudo apt install ethtool
sudo ethtool -s eno1 wol g
sudo tee /etc/systemd/system/wol.service >/dev/null <<'FIN'
[Unit]
Description=Wake-on-LAN
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/sbin/ethtool -s eno1 wol g
[Install]
WantedBy=multi-user.target
FIN
sudo systemctl enable --now wol
```

---

## Assistant IA

Le bouton « Demander à l'IA » ouvre une discussion avec l'IA locale, à travers le [relais](../HP-EliteDesk-800-G3-Mini/README.md) (port 11435). Chaque question part avec un relevé du homelab : services, machines, températures, switch, électricité et journal.

- **Le HP EliteDesk 800 G3 Mini doit être allumé** : le relais tourne dessus. Sinon, le panneau l'indique
- **Ouvrir le panneau n'allume pas le PC Gamer & IA**, seule une question l'allume. « Arrêter » coupe la réponse, mais un PC en train de s'allumer continue de démarrer
- **L'IA propose, je confirme** : elle peut suggérer d'ouvrir, d'ajouter ou de modifier un service, ou de renommer un appareil ou un port. Rien ne change sans un clic
- **Actions limitées** : elle ne peut rien supprimer, redémarrer ou installer
- **Contexte de 8192 tokens** : en passant d'Open WebUI au tableau de bord, le modèle peut se recharger (environ une minute)

Pour un autre modèle ou une autre adresse de relais, ajouter dans `/var/lib/ylab-monitor/config.json`, puis lancer `sudo systemctl restart ylab-monitor` :

```json
"ia": { "url": "http://XX.XX.XX.XX:11435", "model": "qwen3.5:9b" }
```

---

## Sauvegardes

Chaque soir à 19 h 30, les ordinateurs sont copiés l'un après l'autre sur un disque du DAS, dans `Sauvegarde/<ordinateur>/<date>/`. Le Dell Wyse 3040 commande la sauvegarde, et chaque ordinateur envoie ses fichiers directement au HP EliteDesk 800 G3 Mini.

Si le HP EliteDesk 800 G3 Mini est éteint, il est réveillé avant la sauvegarde, puis le tableau de bord attend les disques du DAS, 5 minutes au maximum. Il reste ensuite allumé. Ce réveil se désactive dans la page Sauvegardes.

- **DAS** — il doit être allumé : le tableau de bord peut réveiller le HP EliteDesk 800 G3 Mini, pas le DAS
- **Dell Wyse 3040** — ses réglages actuels ne sont pas encore inclus dans la sauvegarde du DAS

| HP EliteDesk 800 G3 Mini | Copié ? |
| --- | --- |
| Sites (`/var/www`), dossiers personnels (`/home`), `/srv` et Gitea | Oui |
| Documents de FileBrowser et ONLYOFFICE (`/srv/stockage/documents`) | Oui, deux fois : sur le DAS et sur le SSD du HP EliteDesk 800 G3 Mini |
| Bases MariaDB et SQLite | Oui |
| Conteneurs Incus | Oui |
| Vaultwarden | Oui, deux fois : son conteneur Incus et une copie vérifiée du coffre, si [`sauvegarde-coffre.sh`](../Services/sauvegarde-coffre.sh) est installé |
| Réglages du système (`/etc`, `/opt`, `/root`) | Oui |
| Films, séries et téléchargements (`/srv/stockage/media`) | **Non** |
| Le reste de `/srv/stockage` | **Non** |

**Les deux copies des documents :**

| Copie | Emplacement | Elle protège si |
| --- | --- | --- |
| 1 | DAS, avec le reste de la sauvegarde | un fichier est supprimé ou modifié par erreur |
| 2 | SSD du HP EliteDesk 800 G3 Mini, dans `/var/backups/ylab-documents` | un disque du DAS tombe en panne |

Les deux sont dans la même pièce : elles ne protègent pas d'un vol ou d'un incendie. Les autres sauvegardes sont seulement sur le DAS.

- **Autres ordinateurs** — les dossiers choisis dans la page Sauvegardes, envoyés par l'agent
- **Versions** — la dernière de chaque jour sur 7 jours, de chaque semaine sur 4 semaines, et toujours les 3 plus récentes. Un fichier inchangé n'occupe la place qu'une fois
- **PC éteint** — il reçoit 3 signaux de réveil, puis il est éteint à la fin si personne ne l'utilise. S'il ne répond pas, ce n'est pas compté comme un échec
- **Fichiers protégés** — un ordinateur peut lire ses sauvegardes sur le réseau, mais pas les modifier. Les réglages, les bases MariaDB, le coffre, les conteneurs et la deuxième copie des documents sont réservés à l'administrateur
- **Problème de disque** — la sauvegarde est refusée si le disque n'est pas monté, pour ne pas remplir celui du système. Si les documents sont introuvables, ou si le SSD manque de place, elle est signalée comme incomplète

> La sauvegarde du PC Gamer & IA a été testée en conditions réelles.

**Restaurer** — remplacer `VERSION`, et `/mnt/das1` par le disque choisi :

```bash
S="/mnt/das1/Sauvegarde/HP/VERSION"
sudo rsync -a "$S/Fichiers/var/www/" /var/www/
sudo rsync -a /var/backups/ylab-documents/VERSION/ /srv/stockage/documents/
sudo zcat "$S/Bases/mariadb.sql.gz" | sudo mariadb
sudo incus import "$S/Conteneurs/openwebui.tar.gz"
```

- Les droits d'origine des fichiers copiés sur le DAS sont notés dans `droits-Fichiers.txt.gz`. La copie du SSD garde les siens
- La commande MariaDB remplace **toutes** les bases
- Le conteneur ne doit plus exister avant `incus import`

**Changer de disque** — modifier `disque` dans `/var/lib/ylab-sauvegarde/config.json`, puis lancer `sudo systemctl restart ylab-sauvegarde`.

---

## Domotique

La page Domotique pilote ma barre LED **Battletron Smart Gaming Monitor Strip**, et les autres lumières **LSC Smart Connect** ou **Tuya**. Le serveur leur parle directement en Wi-Fi, sur le réseau local.

![Page Domotique : couleur, luminosité et compositions de la barre LED](../../Images/08-monitor-domotique.png)

- **Réglages** — allumer, éteindre, couleur, blanc et luminosité, selon ce que la lumière accepte
- **Zones et animations** — testées sur la vraie barre. Elle a 88 LEDs, mais se pilote en 20 zones au maximum
- **Compositions** — des ambiances prêtes à l'emploi, et les miennes à garder
- **État dans le menu** — point vert : allumée. Rouge : éteinte. Cercle vide : injoignable

**Relier une lumière** — l'application LSC ne donne pas la clé de la lumière. Le cloud Tuya sert seulement à la récupérer au départ :

1. Ajouter la lumière dans l'application **Smart Life**, en Wi-Fi 2,4 GHz.
2. Sur [platform.tuya.com](https://platform.tuya.com), créer un projet Cloud gratuit (Central Europe), puis lier le compte Smart Life : **Devices**, **Link App Account**.
3. Dans la page Domotique, coller l'Access ID et l'Access Secret du projet. Ils servent une seule fois et ne sont pas gardés.

![Projet Cloud Y - LAB sur la plateforme Tuya, avec le code du projet masqué](../../Images/09-tuya-projet.png)

**Consommation** — ce menu additionne toutes les prises connectées :

![Menu Consommation : watts en direct, kWh et coût des deux prises](../../Images/10-monitor-consommation.png)

> Capture du premier jour de mesure, le 30 décembre 2026 : les totaux du mois et de l'année ne comptent que quelques heures.

- **En direct** — watts, coût par heure, projection par jour, mois et an, courbe des dernières 24 heures
- **Par jour, par mois, par an** — kWh et coût mesurés, barres par prise, estimation d'après la moyenne des jours complets
- **Limite** — seul ce qui est branché sur les prises est compté, pendant que le serveur est allumé

**Prises connectées** — les prises LSC avec suivi de consommation s'ajoutent de la même façon :

- **Mesure** — watts, volts et ampères en direct, kWh et coût du jour et du mois, courbe des dernières 24 heures
- **Budget** — la mesure remplace les estimations des appareils cochés dans les réglages de la prise
- **Verrou** — une nouvelle prise ne peut pas être coupée. Le verrou est obligatoire si le serveur est branché dessus
- **Coupure** — sans verrou, elle reste refusée si un ordinateur coché est allumé ou pendant une sauvegarde
- **État** — mesure vérifiée sur mes deux prises LSC (version Matter). La coupure n'a été testée qu'avec des prises simulées, et les ampoules qu'avec des ampoules simulées

- **Clé locale** — elle reste dans `config.json`. Elle change si la lumière est rajoutée dans Smart Life : il faut alors la récupérer à nouveau
- **Alimentation USB** — une lumière branchée sur un PC s'éteint avec lui
- **Sources** — le chiffrement vient de [TinyTuya](https://github.com/jasonacox/tinytuya) 1.22.0 (MIT, dans `lib/`), avec le paquet Debian `python3-cryptography`. Le format des zones et des animations vient de [tuya-lamp-local](https://github.com/kahel-soft/tuya-lamp-local) (MIT)

---

## Alertes Discord

Un message arrive sur Discord quand quelque chose tombe en panne, puis un autre quand c'est réparé, avec la durée de la panne.

| Alerte | Seuil | Envoyée après |
| --- | --- | --- |
| **Service** | Il ne répond plus | ≈ 1 min |
| **Machine toujours allumée** | Son agent ne répond plus | ≈ 1 min |
| **Température critique** | Processeur et carte graphique 90 °C, NVMe 75 °C, disque 50 °C (réglable) | ≈ 1 min |
| **Disque fragile** | Il montre des signes de panne, dès le premier secteur illisible | ≈ 1 min |
| **Disque presque plein** | 90 % | ≈ 1 min |
| **Switch** | Il n'est plus lisible | ≈ 2 min |
| **Relais IA** | Il ne répond plus | ≈ 2 min |
| **Sauvegarde** | Elle a échoué ou elle est incomplète | À la fin de la sauvegarde |
| **Internet** | Coupure de plus d'une minute | Au retour de la connexion |
| **Appareil inconnu** | Il arrive pour la première fois sur le réseau | ≈ 1 min |
| **Budget électricité** | 80 %, puis 100 % du budget du mois | ≈ 10 min |

**Résumé quotidien** — un message arrive à 21 h avec les sauvegardes, les pannes, Internet, l'état des machines et l'électricité de la veille. Il est préparé par le serveur, sans allumer le PC Gamer & IA.

→ **Alerter pour chaque machine éteinte écarté** — le PC Gamer & IA s'éteint exprès, j'aurais reçu un message à chaque fois.

→ **Machines toujours allumées choisies** — seules celles qui sont cochées déclenchent une alerte. Par défaut, ce sont les machines sous Linux.

Le délai évite un message pour un simple redémarrage, et chaque type d'alerte peut être désactivé. Rien n'est envoyé pendant les 3 minutes qui suivent le démarrage du tableau de bord.

**Limite** — si le Dell Wyse 3040 s'éteint ou perd Internet, le tableau de bord ne peut pas prévenir sur le moment. Après une coupure Internet, les messages partent au retour de la connexion, avec l'heure de la panne. Après un arrêt de plus de 5 minutes, il indique combien de temps il a duré.

**Surveillance croisée** — sur le HP EliteDesk 800 G3 Mini, `garde.py` vérifie le tableau de bord toutes les 2 minutes et prévient sur Discord après 3 échecs. Si les deux machines sont éteintes en même temps, personne ne prévient.

**Activation :**

1. Dans Discord : **Modifier le salon**, **Intégrations**, **Webhooks**, **Nouveau webhook**, puis **Copier l'URL**
2. Dans le tableau de bord : **Activer les alertes**, coller le lien, puis **Envoyer un test**

> Ce lien permet à n'importe qui d'écrire dans le salon. Il reste dans `config.json`, sur le serveur, et ne doit jamais être publié.

---

## Stream Deck

![Page Homelab du Stream Deck : totaux, ports du switch, électricité et températures](../../Images/06-monitor-streamdeck.png)

Mon [Stream Deck](https://github.com/yacinehrc/StreamDeck_Python) est un écran tactile piloté par un script Python sur le PC Gamer & IA. Sa page Homelab demande un résumé au serveur : totaux, ports du switch, électricité et température de chaque composant. Les alertes de nouvel appareil y arrivent aussi.

Pour le relier : ⚙, onglet Homelab, puis l'adresse et le mot de passe du tableau de bord.

---

## Températures et électricité

| Composant | Linux | Windows |
| --- | --- | --- |
| Processeur, carte mère | Sondes du noyau | LibreHardwareMonitor et le pilote PawnIO |
| RAM | Sonde des barrettes (`jc42`, `spd5118`) | LibreHardwareMonitor |
| Disques internes | Noyau et `smartctl` | SMART de Windows, puis `smartctl` |
| Disques USB (DAS) | `smartctl` | `smartctl` |
| Carte NVIDIA | `nvidia-smi` | `nvidia-smi` |

L'installateur Windows propose d'installer LibreHardwareMonitor, PawnIO et smartmontools. Les disques sont lus toutes les 5 minutes, et un disque en veille n'est pas réveillé. Sans sonde, rien n'est inventé : la page affiche « pas de sonde ». C'est le cas avec certains boîtiers USB et certaines barrettes de RAM.

| Électricité | Origine |
| --- | --- |
| Processeur (Intel, AMD) et carte NVIDIA | Mesurée quand le matériel le permet |
| Reste de la machine | Estimée : carte mère, disques et pertes de l'alimentation |
| Appareils branchés sur une prise connectée | Mesurée par la prise. Cette vraie mesure remplace les estimations des appareils cochés |

- **Wattmètre** — il reste la référence : la valeur saisie avec « Modifier » remplace l'estimation. C'est aussi la façon de compter la box ou la TV
- **Prix** — par défaut 0,2001 €/kWh, Tarif Bleu EDF Base 3 ou 6 kVA, TTC, depuis le 1er août 2026. « Régler le tarif » le change. L'abonnement n'est pas inclus
- **Historique** — la consommation est détaillée mois par mois, avec un budget mensuel à définir. Elle est comptée quand le serveur tourne

---

## Fichiers

| Fichier | Rôle |
| --- | --- |
| [`server.py`](./server.py) | Interroge le switch, reçoit les mesures, garde 14 jours d'historique et fournit la page web |
| [`services.py`](./services.py) | Garde la liste des services, trouve leur logo et vérifie qu'ils répondent |
| [`ia.py`](./ia.py) | Pose les questions à l'IA locale à travers le relais |
| [`alertes.py`](./alertes.py) | Détecte les pannes et envoie les messages sur Discord |
| [`allumage.py`](./allumage.py) | Allume les machines par Wake-on-LAN, les éteint et les redémarre |
| [`nuit.py`](./nuit.py) | Lance les sauvegardes et envoie le résumé, aux heures choisies dans la page Sauvegardes (3 h et 8 h au départ) |
| [`sauvegarde.py`](./sauvegarde.py) | Service séparé, sur la machine du DAS, qui écrit et gère les versions |
| [`internet.py`](./internet.py) | Mesure la connexion, les coupures et le débit |
| [`taches.py`](./taches.py) | Transmet les ordres aux agents et suit leur résultat |
| [`domotique.py`](./domotique.py) | Pilote les lumières sur le réseau local |
| [`lib/`](./lib) | Bibliothèque TinyTuya, avec sa licence |
| [`agent.py`](./agent.py), [`agent.ps1`](./agent.ps1) | Agents Linux et Windows : envoient les mesures et exécutent les ordres autorisés |
| [`install-serveur.sh`](./install-serveur.sh) | Installe le serveur comme service systemd |
| [`demenager.sh`](./demenager.sh) | Déplace le tableau de bord sur une autre machine, ou annule le déménagement |
| [`garde.py`](./garde.py) | Prévient depuis l'ancienne machine si le tableau de bord ne répond plus |
| [`install-agent.sh`](./install-agent.sh), [`install-agent.ps1`](./install-agent.ps1) | Installent l'agent sur Linux et sur Windows |
| [`Demarrer-Windows.bat`](./Demarrer-Windows.bat) | Lance le serveur sur Windows, sans installation |
| [`Installer-agent-Windows.bat`](./Installer-agent-Windows.bat) | Lance l'installation de l'agent Windows |
| [`web/`](./web) | Page web en HTML, CSS et JavaScript sans framework, police [Rubik](https://fonts.google.com/specimen/Rubik) et logos, avec leurs licences |

Le serveur et l'agent Linux utilisent la **bibliothèque standard de Python**. Seule la page Domotique a besoin de TinyTuya et de `python3-cryptography`, installés par le script : rien à ajouter avec `pip`.

---

## Dépannage

- `journalctl -u ylab-monitor -f` : le serveur. `journalctl -u ylab-agent -f` : l'agent. `journalctl -u ylab-sauvegarde -f` : les sauvegardes
- `python3 agent.py --print` : ce que l'agent arrive à lire
- « Mot de passe du switch refusé » : le serveur n'insiste pas, pour ne pas verrouiller le switch. Lancer `sudo ylab-setup`
- Refaire le test de détection avec un appareil connu : l'éteindre, « Oublier » sur sa page, puis le rallumer

**Désinstaller un agent** — `sudo bash install-agent.sh --remove` sous Linux, `.\install-agent.ps1 -Remove` sous Windows en administrateur.

---

## Difficultés rencontrées

| Problème | Cause | Solution |
| --- | --- | --- |
| Un appareil silencieux semblait débranché | Le switch oublie une adresse MAC après quelques minutes sans trafic | L'appareil est conservé tant que l'état de son câble ne change pas |
| Chercher les adresses IP pouvait réveiller une machine éteinte | Le balayage envoie un paquet à chaque adresse | Les machines connues et éteintes sont ignorées |
| L'application LSC ne donne pas la clé de la barre LED | Cette clé est nécessaire pour la commander sur le réseau local | Barre ajoutée dans Smart Life, puis clé récupérée une fois avec un projet développeur Tuya gratuit |
| La page du tableau de bord remontait toute seule | À chaque mise à jour, le dernier bouton cliqué redevenait actif et le navigateur défilait jusqu'à lui | Le bouton reste actif, mais sans faire défiler la page |
| Le résumé Discord annonçait des pannes déjà terminées | Il listait les pannes des dernières 24 heures sans dire si elles étaient finies, et accusait chaque service quand le serveur perdait le réseau | L'état actuel est affiché en premier, et une perte de réseau donne une seule ligne |
| La barre LED devient injoignable quand le PC Gamer & IA s'éteint | Elle est alimentée par un port USB du PC Gamer & IA | Le tableau de bord l'affiche comme injoignable et explique pourquoi |
| Modifier les zones rendait la barre LED injoignable | Le tableau de bord envoyait 88 zones, une par LED, alors que la barre en attend 20 | Dessin limité à 20 zones, et connexion revérifiée avant d'afficher une panne |

---

## Sécurité

Les mesures de protection sont dans le [README principal](../../README.md#sécurité). À retenir pour l'utilisation :

- Le tableau de bord est en HTTP, pour le réseau local et Tailscale : ne pas le publier avec Cloudflare
- Les mots de passe et les jetons sont dans `/var/lib/ylab-monitor/config.json`, lisible seulement par le service
- Les agents et le Stream Deck ont chacun leur jeton : celui du Stream Deck lit le résumé et nomme un appareil, rien de plus
- La clé de la barre LED reste sur le serveur et n'est jamais envoyée à la page web
- L'agent accepte seulement ces ordres : éteindre, redémarrer, relancer un service autorisé, gérer un conteneur Incus, chercher ou installer les mises à jour, et sauvegarder

---

## Logos

Les logos de `web/logos` viennent de [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons) (licence Apache 2.0, dans le dossier). Les marques appartiennent à leurs propriétaires.
