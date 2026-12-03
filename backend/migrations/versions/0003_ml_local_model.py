"""local ML model: tour difficulty score, user preferences, model registry, prediction logs

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    with op.batch_alter_table("tours") as b:
        b.add_column(sa.Column("difficulty_score", sa.Integer))
        b.create_check_constraint("ck_tours_difficulty_score",
                                  "difficulty_score IS NULL OR difficulty_score BETWEEN 1 AND 5")

    op.create_table(
        "user_preferences",
        sa.Column("user_id", sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("experience_level", sa.String(20), nullable=False),
        sa.Column("budget_max_uah", sa.Integer),
        sa.Column("duration_days", sa.Integer),
        sa.Column("max_distance_km", sa.Integer),
        sa.Column("group_size", sa.Integer, nullable=False),
        sa.Column("interests", sa.JSON, nullable=False),
        sa.Column("departure_city", sa.String(80)),
        sa.Column("overnight_preference", sa.String(10), nullable=False),
        sa.Column("travel_date_from", sa.Date),
        sa.Column("travel_date_to", sa.Date),
        sa.Column("updated_at", TS, nullable=False),
        sa.CheckConstraint("group_size > 0", name="ck_user_prefs_group_pos"),
        sa.CheckConstraint("overnight_preference IN ('yes','no','any')", name="ck_user_prefs_overnight"),
    )

    op.create_table(
        "ml_model_versions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("version", sa.String(20), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False, unique=True),
        sa.Column("algorithm", sa.String(60), nullable=False),
        sa.Column("metrics", sa.JSON, nullable=False),
        sa.Column("artifact_path", sa.String(500), nullable=False),
        sa.Column("first_seen_at", TS, nullable=False),
    )
    op.create_index("ix_ml_model_versions_version", "ml_model_versions", ["version"])

    op.create_table(
        "ml_prediction_logs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("request_id", sa.Uuid, nullable=False, unique=True),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("is_mock", sa.Boolean, nullable=False),
        sa.Column("model_version_id", sa.Integer, sa.ForeignKey("ml_model_versions.id")),
        sa.Column("user_id", sa.Uuid, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("reference_tour_id", sa.Integer, sa.ForeignKey("tours.id")),
        sa.Column("input_features", sa.JSON, nullable=False),
        sa.Column("candidates_count", sa.Integer, nullable=False),
        sa.Column("results_count", sa.Integer, nullable=False),
        sa.Column("latency_ms", sa.Float, nullable=False),
        sa.Column("created_at", TS, nullable=False),
    )
    op.create_index("ix_ml_prediction_logs_kind", "ml_prediction_logs", ["kind"])
    op.create_index("ix_ml_prediction_logs_model_version_id", "ml_prediction_logs", ["model_version_id"])
    op.create_index("ix_ml_prediction_logs_user_id", "ml_prediction_logs", ["user_id"])
    op.create_index("ix_ml_prediction_logs_created_at", "ml_prediction_logs", ["created_at"])

    op.create_table(
        "ml_prediction_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("log_id", sa.Integer, sa.ForeignKey("ml_prediction_logs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rank", sa.Integer, nullable=False),
        sa.Column("tour_id", sa.Integer, sa.ForeignKey("tours.id"), nullable=False),
        sa.Column("departure_id", sa.Integer, sa.ForeignKey("departures.id")),
        sa.Column("score", sa.Float, nullable=False),
        sa.Column("reasons", sa.JSON, nullable=False),
        sa.Column("features", sa.JSON),
        sa.UniqueConstraint("log_id", "rank", name="uq_ml_prediction_items_rank"),
    )
    op.create_index("ix_ml_prediction_items_log_id", "ml_prediction_items", ["log_id"])
    op.create_index("ix_ml_prediction_items_tour_id", "ml_prediction_items", ["tour_id"])


def downgrade() -> None:
    op.drop_table("ml_prediction_items")
    op.drop_table("ml_prediction_logs")
    op.drop_table("ml_model_versions")
    op.drop_table("user_preferences")
    with op.batch_alter_table("tours") as b:
        b.drop_constraint("ck_tours_difficulty_score", type_="check")
        b.drop_column("difficulty_score")
