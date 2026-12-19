"""Allow study tasks without an assigned date."""

from alembic import op
import sqlalchemy as sa

revision = "15a7c9e2b401"
down_revision = "0c49e46262ce"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("study_plan_tasks") as batch:
        batch.alter_column("scheduled_date", existing_type=sa.Date(), nullable=True)
        batch.add_column(sa.Column("schedule_order", sa.Integer(), nullable=True))


def downgrade():
    # Refuse to discard unscheduled tasks or invent their dates.
    with op.batch_alter_table("study_plan_tasks") as batch:
        batch.alter_column("scheduled_date", existing_type=sa.Date(), nullable=False)
        batch.drop_column("schedule_order")
