# Réseau : simulation et switch

Le plan d'adressage est dans le [README principal](../README.md#architecture).

## Simulation Cisco Packet Tracer

Le réseau est reproduit dans **Cisco Packet Tracer 9.2.0** : [`schema_homelab.pkt`](./schema_homelab.pkt). La simulation date d'avant l'arrivée du Dell Wyse 3040, qui n'y figure pas.

![Topologie dans Packet Tracer : la Box Internet, le HP EliteDesk 800 G3 Mini et le PC Gamer & IA reliés au switch](../Images/01-topologie.png)

> Les deux captures suivantes viennent de la **simulation**, pas du vrai matériel. Le vrai Tenda TEG2205D n'a pas de ligne de commande : il s'administre par sa page web.

**Configuration du switch simulé** — nom, adresse IP et passerelle :

![Ligne de commande du switch simulé dans Packet Tracer](../Images/03-switch-cli.png)

**Test dans la simulation** — depuis le PC Gamer & IA, la Box Internet, le HP EliteDesk 800 G3 Mini et le switch répondent au `ping` :

![Résultat des pings dans Packet Tracer : les trois adresses répondent](../Images/04-test-ping.png)

## Le vrai switch : Tenda TEG2205D

**Loop Guard** — activé dans sa page web. Si un câble crée une boucle, le port concerné est bloqué au lieu de laisser tout le réseau saturer.

![Loop Guard activé dans la page web du switch Tenda](../Images/02-switch-loop-guard.png)
