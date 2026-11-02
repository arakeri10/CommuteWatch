# Déployer CommuteWatch avec Helm

Ce chart installe CommuteWatch (2 pods) et sa base PostgreSQL sur un cluster Kubernetes local
(minikube), en une seule commande.

## Prérequis

- [Docker Desktop](https://docs.docker.com/get-docker/), démarré
- [minikube](https://minikube.sigs.k8s.io/docs/start/) et [kubectl](https://kubernetes.io/docs/tasks/tools/)
- [Helm](https://helm.sh/docs/intro/install/) (Windows : `winget install Helm.Helm`, puis redémarrer VS Code / le terminal)
- Une clé API PRIM gratuite : <https://prim.iledefrance-mobilites.fr>

Vérifier que tout est installé :

```bash
docker version
minikube version
kubectl version --client
helm version
```

## 1. Récupérer le projet

```bash
git clone https://github.com/arakeri10/DevopsWithSRE.git
cd DevopsWithSRE
git switch feat/helm
```

## 2. Démarrer le cluster

```bash
minikube start
kubectl get nodes        # le nœud doit être "Ready"
```

## 3. Vérifier le chart (sans rien installer)

```bash
helm lint helm/commutewatch
helm template cw helm/commutewatch --set secrets.postgresPassword=test
```

`helm template` affiche le YAML Kubernetes généré. Sans mot de passe, il s'arrête volontairement
avec `secrets.postgresPassword est obligatoire`.

## 4. Installer

Remplacer `TA_CLE_PRIM` et `TON_MOT_DE_PASSE` (lettres et chiffres uniquement) :

```bash
helm install cw helm/commutewatch --set secrets.primApiKey=TA_CLE_PRIM --set secrets.postgresPassword=TON_MOT_DE_PASSE
```

Les secrets sont donnés en ligne de commande : ils ne sont jamais écrits dans le dépôt.

## 5. Vérifier

```bash
helm list                       # l'installation "cw" doit être "deployed"
kubectl get pods -w             # attendre que les 3 pods soient "Running" et "1/1" (Ctrl+C pour quitter)
kubectl get all
```

## 6. Ouvrir l'application

```bash
minikube service commutewatch --url
```

Ouvrir l'adresse affichée dans le navigateur (laisser le terminal ouvert sous Windows), puis
tester :

- `/health` : doit répondre `{"status": "healthy", "database": "up"}`
- `/docs` : documentation interactive de l'API
- `/api/lines/A/passes?limit=5` : prochains passages du RER A

## 7. Mettre à jour et revenir en arrière

```bash
helm upgrade cw helm/commutewatch --reuse-values --set app.replicas=3   # passer à 3 pods
kubectl get pods                                                       # 3 pods commutewatch
helm history cw                                                        # révisions 1 et 2
helm rollback cw 1                                                     # retour à 2 pods
helm history cw                                                        # révision 3 = rollback
```

## 8. Tout supprimer

```bash
helm uninstall cw
minikube stop
```

## Valeurs modifiables

Dans [commutewatch/values.yaml](commutewatch/values.yaml), ou avec `--set` :

| Valeur | Par défaut | Rôle |
|---|---|---|
| `app.image.repository` | `arakeri10/commutewatch` | Image Docker de l'application |
| `app.image.tag` | `appVersion` du `Chart.yaml` | Version de l'image |
| `app.replicas` | `2` | Nombre de pods de l'application |
| `app.nodePort` | `30080` | Port d'accès depuis l'extérieur du cluster |
| `postgres.image` | `postgres:18` | Image PostgreSQL |
| `postgres.database` | `commutewatch` | Nom de la base |
| `postgres.user` | `commutewatch` | Utilisateur de la base |
| `postgres.storage` | `1Gi` | Taille du volume de la base |
| `secrets.primApiKey` | vide | Clé API PRIM |
| `secrets.postgresPassword` | vide (obligatoire) | Mot de passe de la base |

PostgreSQL reste toujours à 1 pod : plusieurs pods écriraient dans le même volume et
corromperaient la base.

## En cas de problème

| Symptôme | Cause probable | Solution |
|---|---|---|
| `helm` non reconnu | Le terminal a l'ancien PATH | Fermer complètement VS Code / le terminal et le rouvrir |
| Pod en `ImagePullBackOff` | La version de l'image n'existe pas sur Docker Hub | Ajouter `--set app.image.tag=latest` |
| `already exists` à l'installation | Le déploiement de `k8s/` tourne déjà | `kubectl delete -f k8s/` et `kubectl delete secret commutewatch-secrets`, puis réinstaller |
| `provided port is already allocated` | Le port `30080` est déjà utilisé | Ajouter `--set app.nodePort=30081` |
| Pod commutewatch bloqué en `Init` | Il attend que PostgreSQL soit prêt | Patienter, ou `kubectl logs deploy/postgres` |
| `/passes` répond `503` | Clé PRIM absente | `helm upgrade cw helm/commutewatch --reuse-values --set secrets.primApiKey=TA_CLE_PRIM` |

Voir les logs de l'application :

```bash
kubectl logs deploy/commutewatch
```
