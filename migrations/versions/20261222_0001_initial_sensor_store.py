"""Create sensor registry and thermal observation tables."""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20261222_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sensors",
        sa.Column("sensor_id", sa.String(length=64), primary_key=True),
        sa.Column("display_name", sa.String(length=120), nullable=True),
        sa.Column("site_type", sa.String(length=16), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.String(length=40), nullable=False),
    )
    op.create_table(
        "sensor_readings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "sensor_id",
            sa.String(length=64),
            sa.ForeignKey("sensors.sensor_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("observed_at", sa.String(length=40), nullable=False),
        sa.Column("air_temp_c", sa.Float(), nullable=False),
        sa.Column("relative_humidity_pct", sa.Float(), nullable=False),
        sa.Column("surface_temp_c", sa.Float(), nullable=True),
        sa.Column("wind_speed_m_s", sa.Float(), nullable=True),
        sa.Column("heat_index_c", sa.Float(), nullable=False),
        sa.Column("heat_risk", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.String(length=40), nullable=False),
        sa.UniqueConstraint("sensor_id", "observed_at", name="uq_sensor_reading_timestamp"),
    )
    op.create_index(
        "ix_sensor_readings_sensor_timestamp",
        "sensor_readings",
        ["sensor_id", "observed_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_sensor_readings_sensor_timestamp", table_name="sensor_readings")
    op.drop_table("sensor_readings")
    op.drop_table("sensors")
