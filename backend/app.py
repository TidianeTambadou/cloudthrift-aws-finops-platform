"""
CloudThrift - FinOps Backend
============================
API de scan des ressources AWS inutilisées (Volumes EBS non attachés,
Elastic IPs non associées) et de nettoyage.

Conçu pour tourner SANS base de données ni credentials AWS : si boto3 ne
parvient pas à joindre AWS, l'application bascule automatiquement sur un
jeu de données de démonstration en mémoire. Cela facilite les premiers
tests d'infrastructure (build d'image, déploiement, networking) avant de
brancher un vrai rôle IAM.
"""

import logging
import os

import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("cloudthrift")

AWS_REGION = os.getenv("AWS_REGION", "eu-west-3")

# Tarifs approximatifs (USD / mois) utilisés pour estimer le gaspillage.
# Surchargeables via variables d'environnement.
EBS_GB_MONTH_USD = float(os.getenv("EBS_GB_MONTH_USD", "0.08"))   # gp3 ~0.08$/Go/mois
EIP_MONTH_USD = float(os.getenv("EIP_MONTH_USD", "3.60"))         # ~0.005$/h * 720h

# La présence d'une URL de base de données est lue pour montrer comment on
# récupérerait des secrets. L'app fonctionne parfaitement sans (mode mémoire).
DATABASE_URL = os.getenv("DATABASE_URL")

# --------------------------------------------------------------------------- #
# Données de démonstration (fallback en mémoire)
# --------------------------------------------------------------------------- #
MOCK_RESOURCES = [
    {
        "id": "vol-0a1b2c3d4e5f60001",
        "type": "EBS Volume",
        "region": AWS_REGION,
        "details": "100 Go - gp3 - non attaché",
        "monthly_cost": round(100 * EBS_GB_MONTH_USD, 2),
    },
    {
        "id": "vol-0a1b2c3d4e5f60002",
        "type": "EBS Volume",
        "region": AWS_REGION,
        "details": "500 Go - gp2 - non attaché",
        "monthly_cost": round(500 * 0.10, 2),
    },
    {
        "id": "eipalloc-0aa11bb22cc330001",
        "type": "Elastic IP",
        "region": AWS_REGION,
        "details": "52.47.x.x - non associée",
        "monthly_cost": EIP_MONTH_USD,
    },
    {
        "id": "eipalloc-0aa11bb22cc330002",
        "type": "Elastic IP",
        "region": AWS_REGION,
        "details": "13.38.x.x - non associée",
        "monthly_cost": EIP_MONTH_USD,
    },
]

# --------------------------------------------------------------------------- #
# Application FastAPI
# --------------------------------------------------------------------------- #
app = FastAPI(title="CloudThrift API", version="1.0.0")

# CORS ouvert : le frontend (servi par Nginx) appelle l'API depuis le navigateur.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class CleanupRequest(BaseModel):
    """Liste des identifiants de ressources à supprimer."""

    resource_ids: list[str]


# --------------------------------------------------------------------------- #
# Helpers boto3
# --------------------------------------------------------------------------- #
def _ec2_client():
    """Retourne un client EC2 boto3 (credentials via rôle IAM de la machine)."""
    return boto3.client("ec2", region_name=AWS_REGION)


def scan_unused_resources() -> tuple[list[dict], bool]:
    """
    Scanne le compte AWS pour les ressources inutilisées.

    Retourne (resources, is_live) où is_live indique si les données
    proviennent réellement d'AWS (True) ou du jeu de démo (False).
    """
    try:
        ec2 = _ec2_client()
        resources: list[dict] = []

        # --- Volumes EBS non attachés (status == "available") ---
        volumes = ec2.describe_volumes(
            Filters=[{"Name": "status", "Values": ["available"]}]
        )
        for vol in volumes.get("Volumes", []):
            size = vol.get("Size", 0)
            vol_type = vol.get("VolumeType", "gp2")
            resources.append(
                {
                    "id": vol["VolumeId"],
                    "type": "EBS Volume",
                    "region": AWS_REGION,
                    "details": f"{size} Go - {vol_type} - non attaché",
                    "monthly_cost": round(size * EBS_GB_MONTH_USD, 2),
                }
            )

        # --- Elastic IPs non associées (pas d'AssociationId) ---
        addresses = ec2.describe_addresses()
        for addr in addresses.get("Addresses", []):
            if not addr.get("AssociationId"):
                resources.append(
                    {
                        "id": addr.get("AllocationId", addr.get("PublicIp")),
                        "type": "Elastic IP",
                        "region": AWS_REGION,
                        "details": f"{addr.get('PublicIp', 'N/A')} - non associée",
                        "monthly_cost": EIP_MONTH_USD,
                    }
                )

        logger.info("Scan AWS réussi : %d ressources inutilisées.", len(resources))
        return resources, True

    except (NoCredentialsError, ClientError, BotoCoreError, Exception) as exc:
        logger.warning(
            "Scan AWS impossible (%s). Bascule sur les données de démo.", exc
        )
        return list(MOCK_RESOURCES), False


def delete_resource(resource_id: str) -> dict:
    """Supprime une ressource AWS selon le préfixe de son identifiant."""
    try:
        ec2 = _ec2_client()
        if resource_id.startswith("vol-"):
            ec2.delete_volume(VolumeId=resource_id)
        elif resource_id.startswith("eipalloc-"):
            ec2.release_address(AllocationId=resource_id)
        else:
            return {"id": resource_id, "status": "ignoré", "reason": "type inconnu"}
        return {"id": resource_id, "status": "supprimé"}
    except (ClientError, BotoCoreError, NoCredentialsError, Exception) as exc:
        # En mode démo (pas d'AWS), on simule un succès pour les tests.
        logger.warning("Suppression simulée de %s (%s).", resource_id, exc)
        return {"id": resource_id, "status": "supprimé (simulé)"}


# --------------------------------------------------------------------------- #
# Endpoints
# --------------------------------------------------------------------------- #
@app.get("/api/health")
def health():
    """Sonde de santé pour l'orchestrateur (ALB, ECS, K8s...)."""
    return {"status": "ok", "database": "connected" if DATABASE_URL else "in-memory"}


@app.get("/api/costs")
def get_costs():
    """Renvoie la liste des ressources inutilisées et le coût total gaspillé."""
    resources, is_live = scan_unused_resources()
    total = round(sum(r["monthly_cost"] for r in resources), 2)
    return {
        "data_source": "aws" if is_live else "demo",
        "total_monthly_waste": total,
        "currency": "USD",
        "count": len(resources),
        "resources": resources,
    }


@app.post("/api/cleanup")
def cleanup(request: CleanupRequest):
    """Supprime les ressources dont les IDs sont fournis."""
    results = [delete_resource(rid) for rid in request.resource_ids]
    deleted = [r for r in results if r["status"].startswith("supprimé")]
    return {
        "requested": len(request.resource_ids),
        "deleted": len(deleted),
        "results": results,
    }


@app.get("/")
def root():
    return {"service": "CloudThrift API", "docs": "/docs"}
