"""quiz question key/kind + tour category, departure city, accommodation

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("tours") as b:
        b.add_column(sa.Column("category", sa.String(60)))
        b.add_column(sa.Column("departure_city", sa.String(80)))
        b.add_column(sa.Column("accommodation", sa.String(80)))
        b.create_index("ix_tours_departure_city", ["departure_city"])
    with op.batch_alter_table("quiz_questions") as b:
        b.add_column(sa.Column("key", sa.String(40)))
        b.add_column(sa.Column("kind", sa.String(20), nullable=False, server_default="choice"))
        b.create_unique_constraint("uq_quiz_questions_key", ["key"])


def downgrade() -> None:
    with op.batch_alter_table("quiz_questions") as b:
        b.drop_constraint("uq_quiz_questions_key", type_="unique")
        b.drop_column("kind")
        b.drop_column("key")
    with op.batch_alter_table("tours") as b:
        b.drop_index("ix_tours_departure_city")
        b.drop_column("accommodation")
        b.drop_column("departure_city")
        b.drop_column("category")
