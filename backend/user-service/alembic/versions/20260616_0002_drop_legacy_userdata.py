"""Drop legacy userdata table

Revision ID: 20260616_0002
Revises: 20260615_0001
Create Date: 2026-06-16 00:02:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20260616_0002"
down_revision = "20260615_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Drop legacy userdata table that is no longer used."""
    op.drop_table("userdata")


def downgrade() -> None:
    """Recreate userdata table if rolling back (optional)."""
    # Only recreate if absolutely needed. For now, we skip this.
    # If you need it, capture the old schema and add it here.
    pass
