Exo1:

Q1. Un namespace isole et regroupe des ressources dans un cluster. kubectl delete namespace tp-k8s supprime tout le TP d'un coup.

Q2. Les événements sont Scheduled → Pulling → Pulled → Created → Started. L'IP du Pod s'affiche à la ligne IP: 10.244.0.3.

Q3. Le Pod n'est pas recréé, car aucun contrôleur (Deployment, ReplicaSet) ne le supervise.

Q4. Le fichier YAML est versionnable, reproductible et relisible. apply amène le cluster à l'état décrit.

Q5. requests est la quantité réservée, utilisée pour choisir le nœud. limits est le maximum autorisé. Un conteneur qui dépasse sa limite mémoire est tué (OOMKilled), puis redémarré selon la restartPolicy. Au-delà de la limite CPU, il est seulement ralenti.

Q6. Le compteur ne peut pas fonctionner car le service Redis manque. Notez la valeur exacte affichée pour visites.

Q7. Le kubelet du nœud redémarre le conteneur, car restartPolicy vaut Always par défaut.

Q8. Le Pod n'est pas recréé. Il faut un contrôleur, par exemple un Deployment.

Q9. Le Deployment gère un ReplicaSet, qui maintient le nombre de Pods voulu. Le nom d'un Pod contient le hash du modèle (celui du ReplicaSet) puis un suffixe aléatoire. Le selector indique quels Pods appartiennent à l'objet, d'après leurs labels.

Q10. Un nouveau Pod remplace aussitôt le Pod supprimé, grâce au ReplicaSet.

Q11. Si la readinessProbe échoue, le Pod ne reçoit plus de trafic des Services (après environ 9 s). Si la livenessProbe échoue, le conteneur est redémarré (après environ 15 s).