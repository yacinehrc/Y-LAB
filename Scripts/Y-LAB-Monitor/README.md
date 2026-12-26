# Y-LAB Monitor

Dashboard de supervision du homelab. Il n'affiche que ce qu'il mesure : aucune machine n'est écrite à l'avance.

## 1. Installer le serveur

Copie ce dossier sur la machine Debian qui reste allumée (le HP), puis, dans le dossier :

```bash
sudo bash install-serveur.sh
```

Le script demande un mot de passe pour le dashboard, puis l'adresse et le mot de passe du switch.
Ouvre ensuite `http://IP-DU-SERVEUR:8099`. L'agent de cette machine est installé en même temps.

Changer un mot de passe plus tard : `sudo ylab-setup`.

### Sur Windows, sans attendre

1. Installe Python depuis python.org, si tu ne l'as pas.
2. Double-clique sur `Demarrer-Windows.bat`. Il demande les mots de passe la première fois, puis ouvre le dashboard. Garde sa fenêtre ouverte.
3. Double-clique sur `Installer-agent-Windows.bat` et réponds `O` à la question sur les capteurs : RAM, stockage et températures de ce PC arrivent dans le dashboard.

Si Windows demande une autorisation réseau pour Python, accepte pour les réseaux privés, sinon les autres machines ne pourront pas envoyer leurs mesures.

## 2. Ajouter une machine

1. Branche-la au switch : le pop-up « Nouvel appareil détecté » apparaît.
2. Donne-lui un nom.
3. Sur sa page, copie la commande Linux ou Windows et lance-la sur la machine. RAM, stockage et températures arrivent en quelques secondes.

Sur un Debian minimal, installe d'abord `curl` et `sudo`. Sur Proxmox, connecté en root, retire `sudo` de la commande.

## Mes services (barre de gauche)

- Un clic ouvre le service dans un nouvel onglet. Pastille verte : il répond. Rouge : il ne répond pas, la raison s'affiche au survol.
- Le crayon change le nom, l'adresse, le logo et la place dans la liste, ou supprime le service.
- « Ajouter un service » : le logo est choisi d'après le nom, sinon récupéré sur le site. Tu peux aussi importer une image.
- Une adresse du serveur suit celle utilisée pour ouvrir le dashboard : les liens marchent chez toi comme par Tailscale.
- Un service qui tombe ou qui revient est noté dans le journal.

La liste de départ (Cockpit, Dev Studio, Gitea, Beszel, Incus, Open WebUI) n'est créée qu'au premier lancement.

## IA locale

« Demander à l'IA » passe par le relais `ia-reveil` du serveur (port 11435), sans le modifier.

- Ouvrir le panneau n'allume pas le PC. Seule une question l'allume. Il s'éteint ensuite avec les règles habituelles du gardien.
- Chaque question part avec un relevé de l'état du homelab : services, machines, températures, switch, électricité, journal.
- Elle peut proposer d'ouvrir, d'ajouter ou de modifier un service, et de renommer un appareil ou un port. Rien ne change sans ton clic sur « Confirmer ».
- Elle ne peut rien supprimer, redémarrer ou installer.
- « Arrêter » coupe la réponse, mais un PC déjà en train de s'allumer continue de démarrer.
- Le dashboard demande un contexte de 8192 tokens. Si tu passes d'Open WebUI au dashboard, le modèle peut se recharger (environ une minute).

Autre modèle ou autre adresse de relais : ajoute dans `/var/lib/ylab-monitor/config.json`, puis `sudo systemctl restart ylab-monitor` :

```json
"ia": { "url": "http://127.0.0.1:11435", "model": "qwen3.5:9b" }
```

## Alertes Discord

1. Dans Discord, sur un serveur à toi : Modifier le salon, Intégrations, Webhooks, Nouveau webhook, Copier l'URL.
2. Dans le dashboard : « Activer les alertes », colle le lien, puis « Envoyer un test ».

| Alerte | Envoyée après |
|---|---|
| Service, machine toujours allumée | environ 1 min de panne |
| Température critique (processeur et carte graphique 90 °C, disque 60 °C, NVMe 75 °C), disque plein à 90 % | environ 1 min |
| Switch illisible, relais IA arrêté | environ 2 min |

- Un seul message par panne, puis un autre quand c'est réparé.
- Rien n'est envoyé pendant les 3 minutes qui suivent le démarrage du dashboard.
- Le PC de l'IA s'éteint normalement : il n'est pas coché dans « Machines toujours allumées ».
- Sans Internet, les messages partent au retour de la connexion, avec l'heure de la panne.
- Si le serveur lui-même s'éteint, il ne peut pas prévenir. Il envoie un message à son retour, avec la durée de l'arrêt.
- Le lien permet d'écrire dans le salon. Il reste dans `config.json`, ne le publie pas.

## Allumer et éteindre une machine

Chaque machine a un bouton d'alimentation sur sa carte : vert si elle est allumée, gris si elle est éteinte.

- **Allumer** : le serveur envoie le signal Wake-on-LAN pendant 3 minutes, ou jusqu'à ce que la machine réponde. Elle doit être branchée en Ethernet.
- **Éteindre ou redémarrer** : une fenêtre demande confirmation, puis l'agent de la machine reçoit l'ordre. Windows laisse 15 secondes, et `shutdown /a` annule.
- L'agent doit être à jour. Sinon, le bouton affiche la commande à relancer.
- Une extinction demandée ici n'envoie pas d'alerte Discord. Un redémarrage qui ne revient pas au bout de 7 minutes en envoie une.
- Le serveur du dashboard ne peut pas se rallumer lui-même.
- Un PC allumé avec ce bouton reste allumé : le gardien n'éteint que les démarrages demandés par le relais IA.

Pour rallumer un Linux à distance, active Wake-on-LAN dans son BIOS, puis sur la machine (remplace `eno1` par sa carte) :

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

## Donner un nom à un appareil

Clique sur un port du switch, ou sur le crayon d'une carte : tu changes le nom et l'icône.
Si la machine est éteinte ou le port vide, le nom est gardé pour le port, puis proposé quand un appareil y apparaît.

## Mettre à jour

Copie la nouvelle version du dossier sur le serveur et relance `sudo bash install-serveur.sh`. Noms, mots de passe et historique sont conservés.

La version d'avant les services et l'IA est gardée dans `/opt/ylab-monitor.avant`. Pour y revenir :

```bash
sudo rm -r /opt/ylab-monitor && sudo mv /opt/ylab-monitor.avant /opt/ylab-monitor
sudo systemctl restart ylab-monitor
```

## Températures

| Composant | Linux | Windows |
|---|---|---|
| Processeur, carte mère | sondes du noyau | LibreHardwareMonitor et le pilote PawnIO |
| RAM | sonde des barrettes (`jc42`, `spd5118`) | LibreHardwareMonitor |
| Disques internes | noyau et `smartctl` | SMART de Windows, puis `smartctl` |
| Disques USB (DAS) | `smartctl` | `smartctl` |
| Carte NVIDIA | `nvidia-smi` | `nvidia-smi` |

L'installateur Windows propose d'installer LibreHardwareMonitor, PawnIO et smartmontools. Les disques sont lus toutes les 5 minutes, et un disque en veille n'est pas réveillé.
Certains boîtiers USB bloquent la lecture SMART : le dashboard affiche alors « pas de sonde ».
La RAM n'a une température que si les barrettes ont une sonde.

## Stream Deck

StreamDeck Python peut afficher ce dashboard dans sa page Homelab : ⚙, onglet Homelab, puis l'adresse et le mot de passe du dashboard.

## Électricité

- Mesuré : la puce du processeur (Intel, AMD) et la carte NVIDIA.
- Estimé : le reste de la machine, les disques et les pertes de l'alimentation. C'est indiqué « estimation ».
- Avec un wattmètre, clique sur « Modifier » et saisis la valeur : elle remplace l'estimation. C'est aussi la façon de compter la box ou la TV.
- Prix par défaut : 0,2001 €/kWh, Tarif Bleu EDF Base 3 ou 6 kVA, TTC, depuis le 1er août 2026. « Régler le tarif » le change.
- Les kWh sont comptés quand le serveur tourne. L'abonnement n'est pas inclus.

## Déménager le serveur vers une autre machine

Installe le serveur sur la nouvelle machine, puis relance la commande d'agent de chaque machine : elle remplace l'ancienne adresse.
Pour garder noms et historique, arrête `ylab-monitor` des deux côtés et copie `/var/lib/ylab-monitor` avant (`sudo chown -R ylab:ylab /var/lib/ylab-monitor` après la copie).

## Dépannage

- `journalctl -u ylab-monitor -f` : le serveur. `journalctl -u ylab-agent -f` : l'agent.
- `python3 agent.py --print` : ce que l'agent arrive à lire.
- « Mot de passe du switch refusé » : le serveur n'insiste pas, pour ne pas verrouiller le switch. Lance `sudo ylab-setup`.
- Refaire le test du pop-up avec un appareil connu : éteins-le, « Oublier » sur sa page, rallume-le.

## Sécurité

Le dashboard est en http, pour ton réseau local et Tailscale. Ne le publie pas avec Cloudflare.
Le mot de passe du switch est dans `/var/lib/ylab-monitor/config.json`, lisible seulement par le service.
Le serveur ne fait que lire le switch, il ne change aucun réglage.
L'agent n'accepte que deux ordres du dashboard : éteindre et redémarrer. Il faut être connecté au dashboard pour les donner.

Désinstaller un agent : `sudo bash install-agent.sh --remove` sous Linux, `.\install-agent.ps1 -Remove` sous Windows en administrateur.

## Logos

Les logos de `web/logos` viennent de [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons) (licence Apache 2.0, dans le dossier). Les marques appartiennent à leurs propriétaires.
