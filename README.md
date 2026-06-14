# CloudThrift - AWS FinOps & Cost Optimization Platform

CloudThrift est une application conçue pour identifier et nettoyer automatiquement les ressources AWS inutilisées afin de réduire les coûts de facturation cloud.

## 🚀 Objectifs du Projet
- Déploiement d'une architecture Web complète (Frontend & Backend) sur AWS.
- Configuration manuelle pas-à-pas pour maîtriser les concepts AWS avant migration vers l'Infrastructure as Code (Terraform).
- Application stricte des concepts de sécurité (Moindre privilège, isolation réseau, gestion des secrets).

## 🛠️ Stack Technique
- **Frontend :** HTML / Tailwind CSS / Nginx / Docker
- **Backend :** Python (FastAPI) / Boto3 / Docker
- **Cloud (À venir) :** VPC, EC2/ECS, RDS, AWS Secrets Manager, IAM

## 📂 Structure

```
.
├── backend/          # API FastAPI + boto3
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile    # python:slim, non-root, healthcheck
├── frontend/         # Dashboard HTML/Tailwind servi par Nginx
│   ├── index.html
│   ├── nginx.conf    # reverse-proxy /api -> backend
│   └── Dockerfile
└── docker-compose.yml
```

## ▶️ Test en local

```bash
docker compose up --build
```

- Frontend : http://localhost:8080
- API (Swagger) : http://localhost:8000/docs

> Sans credentials AWS, l'app démarre en **mode démo** (données en mémoire).
> Le badge en haut à droite du dashboard indique la source des données.

## 🔌 API

| Méthode | Endpoint        | Description                                         |
|---------|-----------------|-----------------------------------------------------|
| GET     | `/api/health`   | Sonde de santé                                      |
| GET     | `/api/costs`    | Ressources inutilisées + coût total gaspillé        |
| POST    | `/api/cleanup`  | Supprime les ressources `{ "resource_ids": [...] }` |

## 🔐 Connexion à un vrai compte AWS

L'app utilise la chaîne de credentials boto3 standard. En production sur AWS :

1. Attache un **rôle IAM** à la machine/tâche (EC2, ECS, EKS...).
2. Accorde au minimum les permissions :
   `ec2:DescribeVolumes`, `ec2:DescribeAddresses`,
   `ec2:DeleteVolume`, `ec2:ReleaseAddress`.

Aucune clé en dur n'est nécessaire : le rôle IAM est résolu automatiquement.

## ⚙️ Variables d'environnement

| Variable            | Défaut       | Rôle                                  |
|---------------------|--------------|---------------------------------------|
| `AWS_REGION`        | `eu-west-3`  | Région scannée                        |
| `EBS_GB_MONTH_USD`  | `0.08`       | Tarif EBS estimé ($/Go/mois)          |
| `EIP_MONTH_USD`     | `3.60`       | Tarif Elastic IP estimé ($/mois)      |
| `DATABASE_URL`      | *(vide)*     | Optionnel — sinon mode mémoire        |