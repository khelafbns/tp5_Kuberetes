Exo1:

Q1. Un namespace isole et regroupe des ressources dans un cluster. kubectl delete namespace tp-k8s supprime tout le TP d'un coup.

Q2. Les événements sont Scheduled → Pulling → Pulled → Created → Started. L'IP du Pod s'affiche à la ligne IP: 10.244.0.3.

Q3. Le Pod n'est pas recréé, car aucun contrôleur (Deployment, ReplicaSet) ne le supervise.

Q4. Le fichier YAML est versionnable, reproductible et relisible. apply amène le cluster à l'état décrit.

Q5. requests est la quantité réservée, utilisée pour choisir le nœud. limits est le maximum autorisé. Un conteneur qui dépasse sa limite mémoire est tué (OOMKilled), puis redémarré selon la restartPolicy. Au-delà de la limite CPU, il est seulement ralenti.