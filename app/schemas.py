"""Registre des articulations disponibles.

Pour ajouter le genou : créer app/schema_genou.py sur le modèle de
schema_shoulder.py, puis l'ajouter à la liste ci-dessous.
"""
from . import schema_shoulder

SCHEMAS = {
    schema_shoulder.JOINT_ID: schema_shoulder,
}


def get(joint_id):
    return SCHEMAS[joint_id]
