# TP Kubernetes — Pods, Deployments, Services, ConfigMaps et Secrets

| | |
|---|---|
| **Durée estimée** | 3 h 30 |
| **Prérequis** | TP Docker (images, volumes, réseaux, Compose) ; `kubectl` ; un cluster local (**minikube** ou **kind**) ; Docker |

## Objectifs

À l'issue de ce TP, vous saurez :

- créer et observer des **Pods**, puis les piloter avec un **Deployment** ;
- exposer une application avec un **Service**, la **mettre à l'échelle** et la **mettre à jour sans interruption** (*rolling update*) ;
- externaliser la configuration avec des **ConfigMaps** et les données sensibles avec des **Secrets**.

Les applications sont celles du TP Docker : le compteur de visites Flask + Redis (exercices 1 et 2) et l'API de tâches Flask + PostgreSQL derrière nginx (exercice 3).

## Correspondance Docker → Kubernetes

| Dans le TP Docker | Dans Kubernetes |
|---|---|
| `docker run` | Pod (créé et supervisé par un Deployment) |
| service d'un `docker-compose.yml` | Deployment + Service |
| `ports: "8080:80"` | Service (`ClusterIP`, `NodePort`…) ou `kubectl port-forward` |
| réseau Compose, nom de service comme nom d'hôte | DNS du cluster, nom du Service comme nom d'hôte |
| `environment:` / fichier `.env` | `env`, ConfigMap, Secret |
| `volumes:` (fichier de configuration monté) | volume de type ConfigMap ou Secret |
| `healthcheck:` / `depends_on: service_healthy` | `readinessProbe` / `livenessProbe` |
| `restart: unless-stopped` | `restartPolicy` + Deployment |

## Organisation du dossier

```
tp-k8s/
├── TP_Kubernetes.md          ← cet énoncé
├── app-visites/              ← application « visites » (Flask + Redis) à construire
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
├── ex1/                      ← manifestes à compléter (Pods et Deployment)
├── ex2/                      ← manifestes à compléter (Redis, Service)
└── ex3/                      ← API de tâches (code, init.sql, nginx.conf) et manifestes à compléter
    ├── api/   db/   proxy/
    ├── demo-pod.yaml
    └── api-deployment.yaml
```

Les fichiers `.yaml` fournis contiennent des consignes `# TODO` à remplacer par votre code.

## Mise en place

1. Démarrez un cluster local, au choix :
   ```bash
   minikube start
   # ou
   kind create cluster --name tp
   ```
2. Vérifiez : `kubectl get nodes`.
3. Téléchargez à l'avance les images utilisées (utile si le réseau de la salle est lent) :
   ```bash
   docker pull nginx:1.27-alpine
   docker pull redis:7-alpine
   docker pull postgres:16-alpine
   docker pull busybox:1.36
   docker pull curlimages/curl
   ```

### Variante : Docker Desktop

Si vous utilisez le Kubernetes intégré à Docker Desktop (Paramètres → **Kubernetes** → *Enable Kubernetes*, mode *kubeadm*), ces commandes remplacent celles de minikube/kind :

| Étape | Avec Docker Desktop |
|---|---|
| Démarrer le cluster | Activer Kubernetes dans les paramètres, puis `kubectl config use-context docker-desktop` |
| Charger les images (`visites:v1`, `visites:v2`, `tasks-api:v1`) | **Rien à faire** : les images construites avec `docker build` sont directement visibles du cluster. Ignorez les lignes `kind load…` / `minikube image load…` |
| Accès NodePort (exercice 2, étape 7) | `http://localhost:<nodePort>` à la place de `minikube service … --url` |
| Autoscaling (bonus de l'exercice 2) | *metrics-server* n'est pas installé par défaut : à ajouter vous-même |
| Nettoyage final | `kubectl delete namespace tp-k8s` (pour repartir de zéro : *Reset Kubernetes Cluster* dans les paramètres) |

Si vous choisissez le mode *kind* (cluster multi-nœuds) de Docker Desktop, le chargement des images peut redevenir nécessaire : utilisez alors `kind load docker-image`.

**Terminal sous Windows :** utilisez de préférence **WSL2** (Ubuntu), où toutes les commandes de ce TP fonctionnent telles quelles. Sous PowerShell, appelez `curl.exe` (et non `curl`, alias d'une autre commande), remplacez les boucles `for i in $(seq 1 10); do …; done` par `1..10 | % { curl.exe -s http://localhost:8080 }`, et le décodage `base64 -d` par `[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String("…"))`.

## Conventions

- Les commandes sont à lancer **depuis la racine du TP** (le dossier `tp-k8s/`).
- Toutes les ressources sont créées dans le namespace **`tp-k8s`** ; elles seront supprimées d'un coup en fin de TP.
- Les images construites localement (`visites`, `tasks-api`) doivent être **chargées dans le cluster** :
  ```bash
  kind load docker-image NOM:TAG --name tp      # kind
  minikube image load NOM:TAG                   # minikube
  ```
  Les manifestes utilisent `imagePullPolicy: IfNotPresent` pour que Kubernetes n'essaie pas de télécharger ces images sur Docker Hub.
- Les questions sont numérotées **Q1, Q2…** dans chaque exercice : répondez-y dans votre compte rendu.
- Astuce : `kubectl <commande> --help` et `kubectl explain pod.spec.containers` documentent toutes les options et tous les champs YAML.

## Barème indicatif

| Exercice | Thème | Points |
|---|---|---|
| 1 | Pods et Deployments | 6 |
| 2 | Services, scaling et rolling update | 8 |
| 3 | ConfigMaps et Secrets | 6 |

---

## Exercice 1 — Pods et Deployments

**Objectif :** créer un Pod, comprendre ses limites, puis le confier à un Deployment qui le supervise.

### Partie A — Prise en main du cluster

1. Affichez les informations du cluster : `kubectl cluster-info` et `kubectl get nodes -o wide`.
2. Créez le namespace du TP et faites-en le namespace par défaut :
   ```bash
   kubectl create namespace tp-k8s
   kubectl config set-context --current --namespace=tp-k8s
   ```

> **Q1.** À quoi sert un namespace ? Quelle commande supprimera d'un seul coup toutes les ressources du TP ?

### Partie B — Premier Pod

3. Lancez un Pod nginx de façon **impérative** :
   ```bash
   kubectl run nginx-pod --image=nginx:1.27-alpine --port=80
   ```
4. Observez-le : `kubectl get pods -o wide`, puis `kubectl describe pod nginx-pod`.
5. Consultez ses journaux, entrez dedans et testez-le depuis votre machine :
   ```bash
   kubectl logs nginx-pod
   kubectl exec -it nginx-pod -- sh        # tapez exit pour sortir
   kubectl port-forward pod/nginx-pod 8080:80      # dans un 2e terminal : curl http://localhost:8080
   ```

> **Q2.** Dans la section `Events` de `kubectl describe`, quelles sont les étapes successives de la création du Pod ? Quelle IP possède le Pod ?

6. Supprimez le Pod : `kubectl delete pod nginx-pod`, puis listez les Pods.

> **Q3.** Le Pod est-il recréé ? Pourquoi ?

7. Recréez-le de façon **déclarative** : complétez `ex1/pod-nginx.yaml` (label `app: nginx`, port 80, requests/limits), puis :
   ```bash
   kubectl apply -f ex1/pod-nginx.yaml
   kubectl get pod nginx-pod -o yaml
   ```
   Astuce : `kubectl run nginx-pod --image=nginx:1.27-alpine --dry-run=client -o yaml` génère un squelette de manifeste.

> **Q4.** Pourquoi préfère-t-on la méthode déclarative (`apply -f`) à la méthode impérative (`run`) ?
>
> **Q5.** Que signifient `requests` et `limits` ? Que se passe-t-il si un conteneur dépasse sa limite de mémoire ?

### Partie C — Un Pod pour l'application « visites »

8. Construisez l'image et chargez-la dans le cluster :
   ```bash
   docker build -t visites:v1 app-visites
   kind load docker-image visites:v1 --name tp     # ou : minikube image load visites:v1
   ```
9. Complétez `ex1/pod-visites.yaml`, appliquez-le et testez-le :
   ```bash
   kubectl apply -f ex1/pod-visites.yaml
   kubectl port-forward pod/visites-pod 8080:5000
   curl http://localhost:8080/
   ```

> **Q6.** Que vaut `visites` dans la réponse ? Pourquoi ? (Comparez avec le TP Docker : quel service manque ?)

10. Provoquez un plantage : `curl http://localhost:8080/crash`, puis `kubectl get pods` et `kubectl describe pod visites-pod` (rubrique `Last State`).

> **Q7.** Qui a redémarré le conteneur ? Quelle valeur de `restartPolicy` explique ce comportement ?

11. Supprimez le Pod : `kubectl delete pod visites-pod`.

> **Q8.** Est-il recréé ? Que faudrait-il pour qu'un Pod supprimé (ou la perte d'un nœud) soit automatiquement compensé ?

### Partie D — Deployment

12. Complétez `ex1/deployment-visites.yaml` (selector, labels du template, sondes, ressources), puis appliquez-le :
    ```bash
    kubectl apply -f ex1/deployment-visites.yaml
    kubectl get deployments,replicasets,pods
    kubectl get pods --show-labels
    ```

> **Q9.** Décrivez la hiérarchie Deployment → ReplicaSet → Pod. D'où vient le suffixe aléatoire des noms de Pods ? Quel est le rôle du `selector` ?

13. Dans un terminal, suivez les Pods : `kubectl get pods -w`. Dans un autre, supprimez l'un d'eux : `kubectl delete pod <nom-d-un-pod>`.

> **Q10.** Que constatez-vous ? Quel objet est à l'origine de ce comportement ?

14. Plantage brutal puis panne applicative (relancez le `port-forward` après chaque panne) :
    ```bash
    kubectl port-forward deploy/visites 8080:5000
    curl http://localhost:8080/crash        # dans un autre terminal
    kubectl get pods -w                     # observez RESTARTS
    kubectl port-forward deploy/visites 8080:5000
    curl http://localhost:8080/sick
    kubectl get pods -w                     # observez la colonne READY puis RESTARTS (~15 s)
    ```

> **Q11.** Quelle est la différence entre une `readinessProbe` et une `livenessProbe` ? Décrivez ce qui arrive au Pod « malade » : à quel moment cesse-t-il de recevoir du trafic, à quel moment est-il redémarré ?

**Bonus.** Retirez un Pod du Deployment sans le supprimer : `kubectl label pod <nom> app=autre --overwrite`. Que fait le Deployment ? Que devient le Pod modifié ?

**Nettoyage de l'exercice :**
```bash
kubectl delete deployment visites
kubectl delete pod nginx-pod
```

## Exercice 2 — Services, scaling et rolling update

**Objectif :** reproduire dans Kubernetes l'application Flask + Redis du TP Docker (exercice 4), l'exposer, la mettre à l'échelle et la mettre à jour sans interruption.

### Partie A — Redis et son Service interne

1. Complétez `ex2/redis.yaml` : un Deployment (déjà donné) **et** un Service `ClusterIP` nommé `redis` (port 6379). Appliquez-le :
   ```bash
   kubectl apply -f ex2/redis.yaml
   kubectl get pods,svc
   kubectl get endpoints redis
   ```
   (Les versions récentes de `kubectl` signalent que `Endpoints` est remplacé par `EndpointSlice` : `kubectl get endpointslices` donne la même information.)

> **Q1.** Quel est le rôle d'un Service ? Pourquoi ne pas utiliser directement l'adresse IP d'un Pod ?
>
> **Q2.** Qui peut joindre un Service de type `ClusterIP` ?

### Partie B — L'application « visites » derrière un Service

2. Copiez `ex1/deployment-visites.yaml` vers `ex2/visites-deployment.yaml` et modifiez-le : **3 réplicas** et variable d'environnement `REDIS_HOST=redis`. Appliquez-le.
3. Complétez `ex2/visites-service.yaml` (ClusterIP, port 80 → `targetPort` 5000), appliquez-le, puis :
   ```bash
   kubectl get pods
   kubectl get svc,endpoints visites
   ```
4. Testez la résolution DNS depuis le cluster :
   ```bash
   kubectl run tmp --rm -it --restart=Never --image=busybox:1.36 -- nslookup redis
   kubectl run tmp --rm -it --restart=Never --image=busybox:1.36 -- nslookup visites
   ```

> **Q3.** Quel est le nom DNS complet (FQDN) du Service `visites` ? Quelle fonctionnalité de Docker Compose retrouvez-vous ici ?

5. Testez la répartition de charge **depuis l'intérieur du cluster** :
   ```bash
   kubectl run client --rm -it --restart=Never --image=curlimages/curl -- \
     sh -c 'for i in $(seq 1 12); do curl -s http://visites; done'
   ```

> **Q4.** Que remarquez-vous sur les valeurs de `pod=` et de `visites=` ? Pourquoi le compteur est-il commun à tous les Pods ?

### Partie C — Accès depuis l'extérieur

6. Depuis votre machine :
   ```bash
   kubectl port-forward svc/visites 8080:80
   for i in $(seq 1 10); do curl -s http://localhost:8080; done     # dans un autre terminal
   ```

> **Q5.** Pourquoi obtenez-vous toujours le même Pod, alors qu'il y en a trois derrière le Service ?

7. Passez le Service en type `NodePort` (modifiez le fichier YAML puis `kubectl apply`) et relevez le port attribué avec `kubectl get svc visites` (colonne `PORT(S)`, de la forme `80:3xxxx/TCP`). Accédez à l'application :
   ```bash
   minikube service visites --url          # minikube
   # kind (Linux) : curl http://<INTERNAL-IP du nœud>:<nodePort>   (voir kubectl get nodes -o wide)
   ```

> **Q6.** Donnez en une phrase la différence entre les types `ClusterIP`, `NodePort` et `LoadBalancer`.

8. Remettez le Service en `ClusterIP`.

### Partie D — Scaling

9. Mise à l'échelle impérative, avec observation :
   ```bash
   kubectl scale deployment visites --replicas=5
   kubectl get pods -w
   kubectl get endpoints visites
   ```
   Relancez le test de répartition de charge de l'étape 5.
10. Mise à l'échelle déclarative : passez `replicas` à 2 dans `ex2/visites-deployment.yaml`, puis `kubectl apply -f ex2/visites-deployment.yaml`.
11. Mettez 0 réplica (`kubectl scale deployment visites --replicas=0`), regardez `kubectl get endpoints visites`, puis relancez le test de l'étape 5.

> **Q7.** Que contient l'objet `Endpoints` à 0 réplica ? Que répond le Service ?
>
> **Q8.** Pourquoi vaut-il mieux modifier le fichier YAML puis faire `apply` plutôt qu'utiliser `kubectl scale` ?

12. Remettez 3 réplicas (dans le fichier, puis `apply`).

**Bonus.** Autoscaling : `kubectl autoscale deployment visites --cpu-percent=50 --min=2 --max=6` (nécessite *metrics-server* : `minikube addons enable metrics-server`). Générez de la charge avec une boucle `curl` et observez `kubectl get hpa -w`.

### Partie E — Rolling update

13. Ajoutez au `spec` du Deployment la stratégie de mise à jour, puis appliquez :
    ```yaml
    strategy:
      type: RollingUpdate
      rollingUpdate:
        maxSurge: 1
        maxUnavailable: 0
    ```
14. Construisez une **version 2** de l'image (même code, version différente) et chargez-la :
    ```bash
    docker build -t visites:v2 --build-arg APP_VERSION=v2 app-visites
    kind load docker-image visites:v2 --name tp     # ou : minikube image load visites:v2
    ```
15. Terminal 1 : lancez un client qui interroge le Service en boucle.
    ```bash
    kubectl run watcher --restart=Never --image=curlimages/curl -- \
      sh -c 'while true; do curl -s -m 2 http://visites || echo ECHEC; sleep 0.5; done'
    kubectl logs -f watcher
    ```
    Terminal 2 : lancez la mise à jour et observez-la.
    ```bash
    kubectl annotate deployment visites kubernetes.io/change-cause="passage en v2"
    kubectl set image deployment/visites web=visites:v2
    kubectl rollout status deployment/visites
    kubectl get pods
    kubectl get rs
    ```

> **Q9.** Décrivez l'évolution des Pods et des ReplicaSets pendant la mise à jour. Y a-t-il eu des `ECHEC` dans le client ? Expliquez le rôle de `maxSurge`, de `maxUnavailable` et de la `readinessProbe`.

16. Consultez l'historique : `kubectl rollout history deployment/visites`.
17. Déployez une version **inexistante** et observez :
    ```bash
    kubectl set image deployment/visites web=visites:v3
    kubectl get pods
    kubectl rollout status deployment/visites --timeout=30s
    kubectl describe pod <pod-en-erreur>
    ```
    Pendant ce temps, regardez les journaux du client `watcher`.

> **Q10.** Quel statut a le nouveau Pod ? Pourquoi l'application reste-t-elle disponible ?

18. Revenez en arrière : `kubectl rollout undo deployment/visites`, puis vérifiez la version servie (`kubectl logs watcher --tail=5`) et l'historique.

> **Q11.** Quelle version tourne après l'`undo`, et pourquoi ? Comment revenir à une révision précise ?

**Nettoyage de l'exercice :**
```bash
kubectl delete pod watcher --ignore-not-found
kubectl delete -f ex2/
```

## Exercice 3 — ConfigMaps et Secrets

**Objectif :** externaliser la configuration et les identifiants, puis déployer l'API de tâches du TP Docker (exercice 5) dans Kubernetes.

### Partie A — Découverte avec un Pod de démonstration

1. Créez un ConfigMap et un Secret :
   ```bash
   kubectl create configmap demo-config --from-literal=COULEUR=bleu --from-literal=MESSAGE="Bonjour"
   kubectl create secret generic demo-secret --from-literal=TOKEN=abc123
   kubectl get configmap demo-config -o yaml
   kubectl get secret demo-secret -o yaml
   kubectl describe secret demo-secret
   ```
2. Décodez la valeur du Secret :
   ```bash
   kubectl get secret demo-secret -o jsonpath='{.data.TOKEN}' | base64 -d
   ```

> **Q1.** Dans quel format les valeurs d'un Secret sont-elles stockées ? Est-ce du chiffrement ?

3. Complétez `ex3/demo-pod.yaml` (variables d'environnement issues du ConfigMap, Secret monté dans `/etc/secret`), appliquez-le et vérifiez :
   ```bash
   kubectl apply -f ex3/demo-pod.yaml
   kubectl exec demo -- env | grep -E 'COULEUR|MESSAGE'
   kubectl exec demo -- ls /etc/secret
   kubectl exec demo -- cat /etc/secret/TOKEN
   ```

> **Q2.** Citez les deux manières de consommer un ConfigMap ou un Secret dans un Pod. Que contient le dossier `/etc/secret` ?

4. Supprimez la démonstration : `kubectl delete pod demo`.

### Partie B — Déploiement de l'API de tâches

**Architecture à réaliser :**

```
(port-forward / NodePort) ──► Service proxy ──► Deployment proxy (nginx)
                                                      │
                                              Service api ──► Deployment api (2 réplicas)
                                                                    │
                                                            Service db ──► Deployment db (PostgreSQL)
```

| Objet | Nom | Contenu |
|---|---|---|
| ConfigMap | `db-config` | `POSTGRES_DB=tasksdb`, `DB_HOST=db`, `DB_PORT=5432` |
| Secret | `db-credentials` | `POSTGRES_USER=tpuser`, `POSTGRES_PASSWORD=changeme` |
| ConfigMap | `db-init` | fichier `init.sql` (monté dans `/docker-entrypoint-initdb.d`) |
| ConfigMap | `proxy-conf` | fichier `default.conf` (= `proxy/nginx.conf`, monté dans `/etc/nginx/conf.d`) |

5. Construisez et chargez l'image de l'API :
   ```bash
   docker build -t tasks-api:v1 ex3/api
   kind load docker-image tasks-api:v1 --name tp     # ou : minikube image load tasks-api:v1
   ```
6. Créez les ConfigMaps et le Secret :
   ```bash
   kubectl create configmap db-config --from-literal=POSTGRES_DB=tasksdb \
     --from-literal=DB_HOST=db --from-literal=DB_PORT=5432
   kubectl create secret generic db-credentials \
     --from-literal=POSTGRES_USER=tpuser --from-literal=POSTGRES_PASSWORD=changeme
   kubectl create configmap db-init --from-file=init.sql=ex3/db/init.sql
   kubectl create configmap proxy-conf --from-file=default.conf=ex3/proxy/nginx.conf
   kubectl get configmap,secret
   ```
7. Écrivez les manifestes suivants (dans `ex3/`) :
   - **`db.yaml`** : Deployment (1 réplica, `postgres:16-alpine`, stratégie `Recreate`) + Service `db` (5432). Les variables `POSTGRES_DB`, `POSTGRES_USER` et `POSTGRES_PASSWORD` proviennent du ConfigMap et du Secret (`valueFrom`). Montez `db-init` en lecture seule dans `/docker-entrypoint-initdb.d` et un volume `emptyDir` dans `/var/lib/postgresql/data`. Ajoutez une `readinessProbe` `pg_isready`.
   - **`api-deployment.yaml`** (fourni à compléter) : Deployment à 2 réplicas + Service `api` ; configuration par `envFrom` (ConfigMap **et** Secret).
   - **`proxy.yaml`** : Deployment `nginx:1.27-alpine` qui monte `proxy-conf` dans `/etc/nginx/conf.d`, + Service `proxy` de type `NodePort` (port 80).
8. Déployez et vérifiez :
   ```bash
   kubectl apply -f ex3/db.yaml
   kubectl apply -f ex3/api-deployment.yaml
   kubectl apply -f ex3/proxy.yaml
   kubectl get pods,svc
   kubectl logs deploy/db
   kubectl exec deploy/api -- env | grep -E 'POSTGRES|DB_'
   ```

> **Q3.** Dans `docker-compose.yml` (TP Docker, exercice 5), à quoi correspondaient le fichier `.env` et les volumes `./db/init.sql` et `./proxy/nginx.conf` ? Quels objets Kubernetes les remplacent ?
>
> **Q4.** Pourquoi le nom d'hôte `db` fonctionne-t-il dans `DB_HOST` et dans `nginx.conf` (`http://api:5000`) ?

### Partie C — Tests

9. Testez l'API à travers le proxy :
   ```bash
   kubectl port-forward svc/proxy 8080:80
   curl http://localhost:8080/tasks
   curl -X POST -H "Content-Type: application/json" -d '{"title":"Réviser Kubernetes"}' http://localhost:8080/tasks
   curl -X PUT http://localhost:8080/tasks/1/done
   ```
10. Supprimez le Pod de la base : `kubectl delete pod -l app=db`, attendez qu'il soit `Ready`, puis `curl http://localhost:8080/tasks`.

> **Q5.** Vos tâches sont-elles conservées ? Pourquoi les deux tâches initiales sont-elles de retour ? Quel objet Kubernetes faudrait-il utiliser pour conserver les données (comparez avec les volumes du TP Docker) ?

### Partie D — Modifier la configuration

11. **Variable d'environnement.** Cassez volontairement la configuration :
    ```bash
    kubectl patch configmap db-config --type merge -p '{"data":{"DB_HOST":"db-inconnue"}}'
    kubectl exec deploy/api -- env | grep DB_HOST
    curl http://localhost:8080/tasks
    kubectl rollout restart deployment/api
    kubectl rollout status deployment/api
    curl http://localhost:8080/tasks
    ```

> **Q6.** La modification du ConfigMap est-elle visible immédiatement dans les Pods de l'API ? Que faut-il faire pour qu'elle soit prise en compte ? Que répond l'API après le redémarrage, et pourquoi les nouveaux Pods ont-ils été déclarés `Ready` malgré tout ?

12. Réparez : remettez `DB_HOST=db` (même commande `patch`), puis `kubectl rollout restart deployment/api`.
13. **Fichier de configuration.** Ajoutez la ligne `add_header X-Served-By tp-k8s;` dans le bloc `location /` de `proxy-conf` :
    ```bash
    kubectl edit configmap proxy-conf
    kubectl exec deploy/proxy -- cat /etc/nginx/conf.d/default.conf       # répétez jusqu'à voir le changement (≈ 1 min)
    kubectl exec deploy/proxy -- nginx -s reload
    curl -i http://localhost:8080/tasks
    ```

> **Q7.** Un ConfigMap monté en volume est-il mis à jour dans le Pod ? Est-ce suffisant pour que nginx utilise la nouvelle configuration ?

### Partie E — Sécurité des Secrets

> **Q8.** Un Secret est encodé en base64 : qui peut le lire dans le cluster ? Citez au moins deux mesures pour mieux protéger les Secrets (RBAC, chiffrement au repos, gestionnaire externe…).
>
> **Q9.** Pourquoi vaut-il mieux séparer ConfigMap et Secret plutôt que de tout mettre dans un seul objet ? Que faire du fichier `secret-db.yaml` avec Git ?
>
> **Q10.** Quand préférer monter un Secret en fichier plutôt que de l'injecter en variable d'environnement ?

**Nettoyage final du TP :**
```bash
kubectl delete namespace tp-k8s
kind delete cluster --name tp      # ou : minikube delete (Docker Desktop : rien d'autre à supprimer)
```

---

## Annexe — Aide-mémoire `kubectl`

| Besoin | Commande |
|---|---|
| Lister des objets | `kubectl get pods\|deploy\|rs\|svc\|cm\|secret [-o wide] [--show-labels] [-w]` |
| Détails et événements | `kubectl describe TYPE NOM` |
| Créer / mettre à jour | `kubectl apply -f fichier.yaml` (ou dossier) |
| Supprimer | `kubectl delete TYPE NOM` / `kubectl delete -f fichier.yaml` |
| Journaux | `kubectl logs [-f] POD` / `kubectl logs deploy/NOM` |
| Shell / commande dans un Pod | `kubectl exec -it POD -- sh` |
| Accès depuis l'hôte | `kubectl port-forward pod/NOM\|svc/NOM\|deploy/NOM HOTE:CONTENEUR` |
| Mise à l'échelle | `kubectl scale deploy NOM --replicas=N` |
| Mise à jour de l'image | `kubectl set image deploy/NOM CONTENEUR=IMAGE:TAG` |
| Suivi / historique / retour arrière | `kubectl rollout status\|history\|undo deploy/NOM` |
| Redémarrage progressif | `kubectl rollout restart deploy/NOM` |
| Générer un manifeste | `kubectl run\|create ... --dry-run=client -o yaml` |
| Documentation des champs | `kubectl explain pod.spec.containers` |
| Namespace par défaut | `kubectl config set-context --current --namespace=NS` |
